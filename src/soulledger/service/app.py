"""Local SoulLedger API."""

import logging
from contextlib import asynccontextmanager
from dataclasses import dataclass
from threading import Lock
from time import time
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from lightgbm.basic import LightGBMError

from soulledger import config
from soulledger.api import DeadlockAPIClient, DeadlockAPIError
from soulledger.assets import GameAssets, Hero, Item, load_assets
from soulledger.features import build_priors
from soulledger.service.matchup import MatchupRequest, MatchupResponse, predict_matchup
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


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Keep an offline startup short, even if the upstream sends Retry-After.
    with DeadlockAPIClient(timeout=5, max_retries=0) as client:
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
        except (OSError, ValueError, KeyError, TypeError, LightGBMError) as exc:
            logger.warning("Could not load win model: %s", exc)
            model = None
        yield {
            "assets": assets,
            "client": client,
            "model": model,
            "matchup_lock": Lock(),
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
    assets = _assets(request)
    try:
        body.validate_roster(assets)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    model = request.state.model
    if model is None:
        raise HTTPException(
            503,
            "Win model unavailable. Place a trained model at models/win_model.json and restart SoulLedger.",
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
