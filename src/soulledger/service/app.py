"""Local SoulLedger API."""

import logging
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from dataclasses import dataclass
from functools import lru_cache
from threading import Lock
from time import time
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, ConfigDict, StrictInt

from soulledger import config
from soulledger.analytics import DAY, purchase_history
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


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Each client has a single owner at a time. Wait for the purchase worker
    # before closing its client, even when a matchup failed first.
    with (
        DeadlockAPIClient(timeout=5, max_retries=0) as client,
        DeadlockAPIClient(timeout=10, max_retries=0) as purchases,
        DeadlockAPIClient(timeout=5, max_retries=0) as builds,
        ThreadPoolExecutor(max_workers=1) as worker,
    ):

        @lru_cache(maxsize=1)
        def history(midnight: int):
            return purchase_history(purchases, midnight)

        try:
            assets = load_assets(
                client,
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
        yield {
            "assets": assets,
            "client": client,
            "model": model,
            "matchup_lock": Lock(),
            "history": lambda start: worker.submit(history, start // DAY * DAY),
            "builds_client": builds,
            "builds_lock": Lock(),
        }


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
        purchases = history.result()
    except (DeadlockAPIError, OSError, ValueError) as exc:
        logger.warning("Could not load buy plan data: %s", exc)
        raise HTTPException(503, "Buy plan data unavailable. Try again later.") from exc
    draft = body.draft(start, body.side or "Team0")
    return buy_plan(draft, body.hero_id, priors, assets, purchases)


@app.post("/api/builds", operation_id="rankBuilds", responses=RECOMMENDATION_ERRORS)
def community_builds(body: BuildsRequest, request: Request) -> BuildRanking:
    """Rank community builds by record. Opponents only add fit notes."""
    assets = _assets(request)
    enemies = tuple(body.enemy_team or ())
    picks = {body.hero_id, *enemies}
    if len(picks) != 1 + len(enemies):
        raise HTTPException(400, "Expected distinct heroes including your hero.")
    if unknown := picks - assets.heroes.by_id.keys():
        raise HTTPException(400, f"Unknown hero IDs: {sorted(unknown)}.")
    with request.state.builds_lock:
        try:
            return rank_builds(
                request.state.builds_client, body.hero_id, assets, enemies=enemies
            )
        except (DeadlockAPIError, OSError, ValueError) as exc:
            logger.warning("Could not load community builds: %s", exc)
            raise HTTPException(
                503, "Community builds unavailable. Try again later."
            ) from exc
