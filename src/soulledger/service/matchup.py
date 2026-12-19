"""Hero-select predictions from the player's perspective."""

from collections import defaultdict
from dataclasses import dataclass
from math import fsum
from statistics import fmean
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt

from soulledger import explain, features, threats
from soulledger.assets import GameAssets
from soulledger.timeline import TEAMS, MatchState, PlayerState, TeamState
from soulledger.train_win_model import WinModel

Roster = Annotated[list[StrictInt], Field(min_length=6, max_length=6)]
Side = Literal["Team0", "Team1"]
MIN_PROBABILITY_CHANGE = 0.005  # Half a percentage point.


class MatchupRequest(BaseModel):
    """Supply twelve distinct hero IDs. Omit side to average both assignments."""

    model_config = ConfigDict(extra="forbid")
    your_team: Roster
    enemy_team: Roster
    hero_id: StrictInt = Field(description="Your hero, included in your_team.")
    side: Side | None = None

    def validate_roster(self, assets: GameAssets) -> None:
        roster = set(self.your_team + self.enemy_team)
        if len(roster) != 12:
            raise ValueError("Expected 12 distinct heroes across both teams.")
        if unknown := roster - assets.heroes.by_id.keys():
            raise ValueError(f"Unknown hero IDs: {sorted(unknown)}.")
        if self.hero_id not in self.your_team:
            raise ValueError("hero_id must be in your_team.")

    def draft(self, start: int, side: str) -> MatchState:
        # Slots follow the request order even when the side changes.
        enemy = "Team1" if side == "Team0" else "Team0"
        players = tuple(
            PlayerState(i, side if i < 6 else enemy, hero, (), 0, 0, None)
            for i, hero in enumerate(self.your_team + self.enemy_team)
        )
        return MatchState(
            0, start, 0, players, tuple(TeamState(t, None, ()) for t in TEAMS)
        )


@dataclass(frozen=True)
class PickWarning:
    code: Literal["unmodeled_pick"]
    hero_id: int
    hero_name: str


@dataclass(frozen=True)
class MatchupResponse:
    """Base probability + factor contributions + other = your win probability.

    Contributions are signed changes in probability (0.01 is one percentage point).
    """

    side: Side | None
    win_probability: Annotated[float, Field(ge=0, le=1)]
    base_probability: Annotated[float, Field(ge=0, le=1)]
    factors: Annotated[list[explain.Factor], Field(max_length=3)]
    other: float
    threats: Annotated[list[threats.Threat], Field(min_length=6, max_length=6)]
    warnings: list[PickWarning]


def _probability_scale(
    model: WinModel, result: explain.Explanation
) -> tuple[float, float, float]:
    """Allocate the calibrated change proportionally across raw contributions."""
    sign = 1 if result.team == "Team0" else -1
    base = float(model.calibrate(sign * result.base_value))
    prediction = float(model.calibrate(sign * result.raw_score))
    if sign < 0:
        base, prediction = 1 - base, 1 - prediction
    delta = result.raw_score - result.base_value
    # Limit of the secant when positive and negative contributions cancel.
    scale = (
        (prediction - base) / delta
        if abs(delta) > 1e-8
        else model.slope * base * (1 - base)
    )
    return base, prediction, scale


def _combine(
    results: list[explain.Explanation],
    model: WinModel,
    own_heroes: list[int],
    names: dict[int, str],
    rates: list[float],
) -> tuple[float, float, list[explain.Factor]]:
    bases, predictions = [], []
    groups = defaultdict(list)
    picked = defaultdict(float)
    for result in results:
        base, prediction, scale = _probability_scale(model, result)
        bases.append(base)
        predictions.append(prediction)
        weight = scale / len(results)
        # Keep individual picks even if their group nets to zero on this side.
        for hero, value in result.pick_contributions.items():
            picked[hero] += value * weight
        for factor in result.factors:
            groups[factor.key].append((factor.contribution * weight, factor.text))

    factors = []
    for key, group in groups.items():
        # A reason hidden on one side stays in that side's remainder.
        amount = fsum(value for value, _ in group)
        if abs(amount) < MIN_PROBABILITY_CHANGE:
            continue
        text = group[0][1]
        if key == "picks":
            text = explain.describe_picks(picked, amount, own_heroes, names)
        elif key == "matchups" and (
            len(group) != len(results) or any(label != text for _, label in group)
        ):
            # One display increment can be a rounding difference.
            if len(rates) == 2 and abs(rates[0] - rates[1]) <= 0.001 + 1e-12:
                mean = fmean(rates)
                if f"{mean:.1%}" == "50.0%":
                    continue  # Keep a rounded tie in the remainder.
                text = explain.describe_matchup(mean)
            else:
                text = "Matchup history is uneven, so this is a rough estimate."
        favors = "your team" if amount > 0 else "enemy team"
        factors.append(explain.Factor(key, text, amount, favors))
    factors.sort(key=lambda f: -abs(f.contribution))
    return fmean(bases), fmean(predictions), factors


def predict_matchup(
    request: MatchupRequest,
    start: int,
    assets: GameAssets,
    priors: features.Priors,
    model: WinModel,
) -> MatchupResponse:
    names = {h.id: h.name for h in assets.heroes.by_id.values()}
    sides = (request.side,) if request.side else TEAMS
    drafts = [request.draft(start, side) for side in sides]
    warnings = [
        PickWarning("unmodeled_pick", p.hero_id, names[p.hero_id])
        for p in drafts[0].players
        if p.hero_id not in model.hero_ids
    ]
    results = []
    rates = []
    for draft, side in zip(drafts, sides, strict=True):
        vector = features.snapshot(draft, 0, priors, model_hero_ids=model.hero_ids)
        if (rate := vector["counter_rate"]) is not None:
            rates.append(rate if side == "Team0" else 1 - rate)
        results.append(
            explain.top_factors(
                vector,
                # Apply the display threshold only after calibration and averaging.
                min_contribution=0,
                team=side,
                model=model,
                hero_names=names,
            )
        )
    base, probability, factors = _combine(
        results, model, request.your_team, names, rates
    )
    return MatchupResponse(
        side=request.side,
        win_probability=probability,
        base_probability=base,
        factors=factors,
        other=probability - base - fsum(f.contribution for f in factors),
        threats=threats.rank_threats(drafts[0], request.hero_id, priors),
        warnings=warnings,
    )
