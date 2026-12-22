"""Local SoulLedger API."""

import asyncio
import logging
from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import asynccontextmanager
from dataclasses import dataclass, replace
from threading import Lock
from time import monotonic, time
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, ConfigDict, StrictInt

from soulledger import config
from soulledger.analytics import (
    DAY,
    PurchaseHistory,
    purchase_history,
    saved_purchase_history,
)
from soulledger.api import DeadlockAPIClient, DeadlockAPIError
from soulledger.assets import GameAssets, Hero, Item, load_assets
from soulledger.build_ranking import BuildRanking, rank_builds
from soulledger.buy_plan import BuyPlan, buy_plan
from soulledger.features import build_priors
from soulledger.service.matchup import (
    MatchupRequest,
    MatchupResponse,
    Roster,
    predict_matchup,
)
from soulledger.train_win_model import WinModel

logger = logging.getLogger(__name__)
BUILD_LOOKUP_BUDGET_S = 9
BUILD_RESPONSE_TIMEOUT_S = 14
PURCHASE_TIMEOUT_S = 10
# The item catalog is about 500 KB compressed, so allow a slow first start.
ASSET_TIMEOUT_S = 30


@dataclass(frozen=True)
class Health:
    status: Literal["ok", "degraded"]
    assets_loaded: bool
    model_loaded: bool


@dataclass(frozen=True)
class ErrorResponse:
    detail: str


class BuildsRequest(BaseModel):
    """Choose a hero alone or add six opponents for fit notes."""

    model_config = ConfigDict(extra="forbid")
    hero_id: StrictInt
    enemy_team: Roster | None = None


def _load_history(client: DeadlockAPIClient, midnight: int) -> PurchaseHistory:
    try:
        return purchase_history(client, midnight)
    except (DeadlockAPIError, OSError, ValueError):
        saved = saved_purchase_history(client, midnight)
        if saved is None:
            raise
        return saved


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Each client has a single owner at a time. Wait for the purchase worker
    # before closing its client, even when a matchup failed first.
    with (
        DeadlockAPIClient(timeout=5, max_retries=0) as client,
        DeadlockAPIClient(timeout=PURCHASE_TIMEOUT_S, max_retries=0) as purchases,
        ThreadPoolExecutor(max_workers=1) as worker,
    ):
        history_lock = Lock()
        day = None
        pending: Future[PurchaseHistory] | None = None

        def history(start: int) -> Future[PurchaseHistory]:
            nonlocal day, pending
            midnight = start // DAY * DAY
            with history_lock:
                # Everyone waiting for this day shares one attempt. A saved
                # older window is useful now but must not suppress a retry.
                if pending is not None and day == midnight:
                    if not pending.done():
                        return pending
                    if (
                        pending.exception() is None
                        and pending.result().window_end == midnight - 1
                    ):
                        return pending
                day = midnight
                pending = worker.submit(_load_history, purchases, midnight)
                return pending

        try:
            with DeadlockAPIClient(timeout=ASSET_TIMEOUT_S, max_retries=0) as startup:
                assets = load_assets(
                    startup,
                    ttl_s=24 * 60 * 60,
                    force_refresh=config.env("REFRESH_ASSETS", "") == "1",
                    stale_if_error=True,
                    require_catalog=True,
                )
        except (DeadlockAPIError, OSError, ValueError) as exc:
            logger.warning("Could not load game assets: %s", exc)
            assets = None
        try:
            model = WinModel.load()
        except (OSError, ValueError) as exc:
            logger.warning("Could not load win model: %s", exc)
            model = None
        try:
            yield {
                "assets": assets,
                "client": client,
                "model": model,
                "matchup_lock": Lock(),
                "history": history,
            }
        finally:
            # Stop a slow purchase download so shutdown need not wait for it.
            purchases.cancelled = True


app = FastAPI(title="SoulLedger", lifespan=lifespan)
ASSET_ERRORS = {503: {"model": ErrorResponse, "description": "Game assets unavailable"}}


def _assets(request: Request) -> GameAssets:
    assets = request.state.assets
    if assets is None:
        raise HTTPException(
            status_code=503,
            detail="Game assets unavailable. Check the service log and restart SoulLedger.",
        )
    return assets


def _draft_assets(request: Request, body: MatchupRequest) -> GameAssets:
    assets = _assets(request)
    try:
        body.validate_roster(assets)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return assets


@app.get("/api/health", operation_id="getHealth")
def health(request: Request) -> Health:
    """Report startup readiness without contacting the Deadlock API."""
    assets = request.state.assets is not None
    model = request.state.model is not None
    return Health("ok" if assets and model else "degraded", assets, model)


@app.get("/api/heroes", operation_id="listHeroes", responses=ASSET_ERRORS)
def heroes(request: Request) -> list[Hero]:
    """All heroes by name, including disabled heroes. Filter on selectable for picks."""
    return _assets(request).heroes.values()


@app.get("/api/items", operation_id="listItems", responses=ASSET_ERRORS)
def items(request: Request) -> list[Item]:
    """All upgrades by name, including legacy IDs. Filter on shopable for purchases."""
    return _assets(request).items.values()


@app.post(
    "/api/matchup",
    operation_id="predictMatchup",
    responses={
        400: {"model": ErrorResponse, "description": "Invalid roster"},
        503: {
            "model": ErrorResponse,
            "description": "Assets, win model or matchup data unavailable",
        },
    },
)
def matchup(body: MatchupRequest, request: Request) -> MatchupResponse:
    """Predict your team's draft win probability and rank threats to your hero."""
    assets = _draft_assets(request, body)
    model = request.state.model
    if model is None:
        raise HTTPException(
            503,
            "Win model unavailable. Restore models/win_model.json from Git and restart SoulLedger.",
        )
    # Serialize cold cache fills and access to the shared booster for this local user.
    with request.state.matchup_lock:
        start = int(time())
        try:
            priors = build_priors(
                request.state.client, start, assets, require_data=True
            )
        except (DeadlockAPIError, OSError, ValueError) as exc:
            logger.warning("Could not load matchup data: %s", exc)
            raise HTTPException(
                503,
                "Matchup data unavailable. Check the Deadlock API connection and retry.",
            ) from exc
        return predict_matchup(body, start, assets, priors, model)


RECOMMENDATION_ERRORS = {
    400: {"model": ErrorResponse, "description": "Invalid hero or roster"},
    503: {"model": ErrorResponse, "description": "Required data unavailable"},
}


@app.post("/api/buy-plan", operation_id="getBuyPlan", responses=RECOMMENDATION_ERRORS)
def draft_plan(body: MatchupRequest, request: Request) -> BuyPlan:
    """Suggest situational purchases for a complete draft, independent of the model."""
    assets = _draft_assets(request, body)
    start = int(time())
    history = request.state.history(start)
    try:
        with request.state.matchup_lock:
            priors = build_priors(
                request.state.client, start, assets, require_data=True
            )
        # Never block predictions while waiting for the purchase table.
        # The download limits its body, not trickled headers, so bound this too.
        purchases = history.result(timeout=PURCHASE_TIMEOUT_S + 1)
    except (DeadlockAPIError, OSError, ValueError) as exc:
        reason = str(exc) or "purchase history took too long"
        logger.warning("Could not load buy plan data: %s", reason)
        raise HTTPException(
            503, "Recommended items unavailable. Try again later."
        ) from exc
    draft = body.draft(start, body.side or "Team0")
    plan = buy_plan(draft, body.hero_id, priors, assets, purchases)
    if purchases.window_end < start // DAY * DAY - 1:
        days = (start - purchases.window_end - 1) // DAY
        note = f"Using saved purchase history from {days} day{'s' if days != 1 else ''} ago."
        return replace(plan, warnings=(*plan.warnings, note))
    return plan


@app.post("/api/builds", operation_id="rankBuilds", responses=RECOMMENDATION_ERRORS)
async def community_builds(body: BuildsRequest, request: Request) -> BuildRanking:
    """Rank community builds by record. Opponents only add fit notes."""
    assets = _assets(request)
    enemies = tuple(body.enemy_team or ())
    picks = {body.hero_id, *enemies}
    if len(picks) != 1 + len(enemies):
        raise HTTPException(400, "Expected distinct heroes including your hero.")
    if unknown := picks - assets.heroes.by_id.keys():
        raise HTTPException(400, f"Unknown hero IDs: {sorted(unknown)}.")

    client = DeadlockAPIClient(
        timeout=5, max_retries=0, deadline=monotonic() + BUILD_LOOKUP_BUDGET_S
    )

    def load() -> BuildRanking:
        with client:
            return rank_builds(client, body.hero_id, assets, enemies=enemies)

    work = asyncio.ensure_future(asyncio.to_thread(load))
    # Resolves once the player leaves, for example by switching heroes.
    gone = asyncio.ensure_future(request.receive())
    try:
        done, _ = await asyncio.wait(
            {work, gone},
            timeout=BUILD_RESPONSE_TIMEOUT_S,
            return_when=asyncio.FIRST_COMPLETED,
        )
        if gone in done and work not in done:
            logger.info("Player left before community builds loaded")
            raise HTTPException(503, "Community builds cancelled.")
        if work not in done:
            raise TimeoutError("Community builds took too long")
        return work.result()
    except (DeadlockAPIError, OSError, ValueError) as exc:
        logger.warning("Could not load community builds: %s", exc)
        raise HTTPException(
            503, "Community builds unavailable. Try again later."
        ) from exc
    finally:
        # Nobody is waiting any more: the worker drops its call at the next
        # chunk and starts no other, which frees a shared thread.
        client.cancelled = True
        work.cancel()  # Only stops waiting. The thread sees cancelled.
        gone.cancel()
