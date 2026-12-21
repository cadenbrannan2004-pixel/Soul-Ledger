"""Cached matchup, purchase, patch and community build data from the Deadlock API."""

import re
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass, fields
from datetime import datetime
from typing import Any, Literal, TypeVar

from soulledger.api import DEFAULT_TTL_S, DeadlockAPIClient, DeadlockAPIError

DAY = 86400
GameMode = Literal["normal", "street_brawl"]


@dataclass(frozen=True)
class Filters:
    """Unix seconds and average badge bounds. Anchor historical queries at their end."""

    min_unix_timestamp: int | None = None
    max_unix_timestamp: int | None = None
    min_average_badge: int | None = None
    max_average_badge: int | None = None

    def params(self) -> dict[str, int | None]:
        start = self.min_unix_timestamp
        if start is None:
            end = self.max_unix_timestamp
            if end is None:
                end = int(time.time())
            # One stable cache key per UTC day, including for the whole-day WPA API.
            start = (end // DAY - 14) * DAY
        return {
            "min_unix_timestamp": start,
            "max_unix_timestamp": self.max_unix_timestamp,
            "min_average_badge": self.min_average_badge,
            "max_average_badge": self.max_average_badge,
        }


@dataclass(frozen=True)
class HeroCounterStats:
    hero_id: int
    enemy_hero_id: int
    wins: int
    matches_played: int


@dataclass(frozen=True)
class HeroSynergyStats:
    hero_id1: int
    hero_id2: int
    wins: int
    matches_played: int


@dataclass(frozen=True)
class ItemWpaStats:
    item_id: int
    wpa: float
    wpa_low: float
    wpa_high: float
    grade: str
    purchases: int
    effective_purchases: float
    standard_error: float


@dataclass(frozen=True)
class HeroBuildStats:
    hero_id: int
    hero_build_id: int
    wins: int
    losses: int
    matches: int
    players: int


@dataclass(frozen=True)
class ItemGroup:
    name: str
    optional: bool
    item_ids: tuple[int, ...]


@dataclass(frozen=True)
class AbilityEvent:
    """Unlock an ability, or spend points on it. Upgrades cost 1, 2 then 5 points."""

    ability_id: int
    unlock: bool
    cost: int


@dataclass(frozen=True)
class Build:
    """A build ID is only unique within its hero."""

    hero_build_id: int
    hero_id: int
    name: str
    version: int
    last_updated: int
    num_favorites: int | None
    num_weekly_favorites: int | None
    ability_order: tuple[AbilityEvent, ...]
    item_path: tuple[ItemGroup, ...]


T = TypeVar("T", HeroCounterStats, HeroSynergyStats, ItemWpaStats, HeroBuildStats)
Saved = TypeVar("Saved")


def previous_window(
    start: int, read: Callable[[int], Saved]
) -> tuple[int, Saved] | None:
    """Try the last two weeks of daily cache keys, newest first, without fetching."""
    for days in range(1, 15):
        earlier = start - days * DAY
        try:
            return earlier, read(earlier)
        except ValueError:
            continue
    return None


class NoBuildStats(ValueError):
    """No games for the requested hero in a build stats response."""


def _stats(
    client: DeadlockAPIClient,
    endpoint: str,
    model: type[T],
    filters: Filters,
    ttl_s: float | None,
    require_data: bool = False,
    cache_only: bool = False,
    **params: Any,
) -> list[T]:
    # Validate before caching. A completed day's response never expires.
    names = [field.name for field in fields(model)]

    def parse(rows: Any) -> list[T]:
        if not isinstance(rows, list):
            raise ValueError(f"Expected a list for {endpoint}")
        try:
            result = [model(**{name: row[name] for name in names}) for row in rows]
        except (TypeError, KeyError) as exc:
            raise ValueError(f"Invalid row for {endpoint}") from exc
        if model is not ItemWpaStats:
            played = "matches" if model is HeroBuildStats else "matches_played"
            for row in result:
                if any(type(getattr(row, name)) is not int for name in names) or not (
                    0 <= row.wins <= getattr(row, played)
                ):
                    raise ValueError(f"Invalid match counts for {endpoint}")
                if (
                    isinstance(row, HeroBuildStats)
                    and not 0 <= row.players <= row.matches
                ):
                    raise ValueError("Invalid community build player count")
            if model is HeroBuildStats:
                heroes = set(params["hero_ids"].split(","))
                if not any(
                    str(row.hero_id) in heroes and row.matches for row in result
                ):
                    raise NoBuildStats("No community build games")
            if require_data and not any(getattr(row, played) for row in result):
                raise ValueError(f"No matches for {endpoint}")
        return result

    return client.get_json(
        f"/v1/analytics/{endpoint}",
        params={**filters.params(), **params},
        stale_if_error=model is HeroBuildStats,
        cache_only=cache_only,
        ttl_s=ttl_s,
        parse=parse,
    )


def _ids(values: Iterable[int]) -> str:
    joined = ",".join(map(str, sorted(set(values))))
    if not joined:
        raise ValueError("Expected at least one hero ID")
    return joined


def hero_counter_stats(
    client: DeadlockAPIClient,
    *,
    filters: Filters = Filters(),
    game_mode: GameMode = "normal",
    min_matches: int = 20,
    same_lane_filter: bool = False,
    require_data: bool = False,
    ttl_s: float | None = DEFAULT_TTL_S,
) -> list[HeroCounterStats]:
    return _stats(
        client,
        "hero-counter-stats",
        HeroCounterStats,
        filters,
        ttl_s,
        game_mode=game_mode,
        min_matches=min_matches,
        same_lane_filter=same_lane_filter,
        require_data=require_data,
    )


def hero_synergy_stats(
    client: DeadlockAPIClient,
    *,
    filters: Filters = Filters(),
    game_mode: GameMode = "normal",
    min_matches: int = 20,
    same_lane_filter: bool = False,
    require_data: bool = False,
    ttl_s: float | None = DEFAULT_TTL_S,
) -> list[HeroSynergyStats]:
    return _stats(
        client,
        "hero-synergy-stats",
        HeroSynergyStats,
        filters,
        ttl_s,
        game_mode=game_mode,
        min_matches=min_matches,
        same_lane_filter=same_lane_filter,
        require_data=require_data,
    )


def item_wpa_stats(
    client: DeadlockAPIClient,
    *,
    hero_ids: Iterable[int] | None = None,
    filters: Filters = Filters(),
    min_purchases: int = 20,
    ttl_s: float | None = DEFAULT_TTL_S,
) -> list[ItemWpaStats] | None:
    """Experimental WPA in percentage points. None means the endpoint is unavailable."""
    try:
        return _stats(
            client,
            "item-wpa-stats",
            ItemWpaStats,
            filters,
            ttl_s,
            hero_ids=_ids(hero_ids) if hero_ids is not None else None,
            min_purchases=min_purchases,
        )
    except DeadlockAPIError as exc:
        if exc.status_code in (404, 410):
            return None
        raise


def hero_build_stats(
    client: DeadlockAPIClient,
    hero_ids: Iterable[int],
    *,
    filters: Filters = Filters(),
    game_mode: GameMode = "normal",
    min_matches: int = 20,
    ttl_s: float | None = DEFAULT_TTL_S,
    cache_only: bool = False,
) -> list[HeroBuildStats]:
    return _stats(
        client,
        "hero-build-stats",
        HeroBuildStats,
        filters,
        ttl_s,
        hero_ids=_ids(hero_ids),
        cache_only=cache_only,
        game_mode=game_mode,
        min_matches=min_matches,
    )


def _count(value: Any) -> int:
    if type(value) is not int or value < 0:
        raise ValueError(f"Expected a whole number, got {value!r}")
    return value


def _build(row: dict[str, Any]) -> Build:
    def label(value: Any) -> str:
        if not isinstance(value, str):
            raise ValueError("Invalid community build or section name")
        return value

    hero = row["hero_build"]
    details = hero["details"]
    order = details.get("ability_order") or {}
    return Build(
        hero_build_id=_count(hero["hero_build_id"]),
        hero_id=_count(hero["hero_id"]),
        name=label(hero["name"]),
        version=hero["version"],
        last_updated=_count(hero["last_updated_timestamp"]),
        num_favorites=row.get("num_favorites"),
        num_weekly_favorites=row.get("num_weekly_favorites"),
        ability_order=tuple(
            AbilityEvent(
                _count(change["ability_id"]),
                # Currency 2 unlocks an ability and currency 1 upgrades it.
                unlock=change["currency_type"] == 2,
                cost=_count(-change["delta"]),
            )
            for change in order.get("currency_changes") or []
        ),
        item_path=tuple(
            ItemGroup(
                label(group["name"]),
                bool(group.get("optional")),
                tuple(_count(mod["ability_id"]) for mod in group.get("mods") or []),
            )
            for group in details["mod_categories"]
        ),
    )


def builds(
    client: DeadlockAPIClient,
    *,
    hero_id: int | None = None,
    build_id: int | None = None,
    start: int = 0,
    limit: int = 100,
    ttl_s: float | None = DEFAULT_TTL_S,
) -> list[Build]:
    """Latest build versions, ranked by weekly favorites. Pair build_id with hero_id."""

    def parse(rows: Any) -> list[Build]:
        try:
            found = [_build(row) for row in rows]
            if build_id is not None and not any(
                b.hero_build_id == build_id
                and (hero_id is None or b.hero_id == hero_id)
                for b in found
            ):
                raise ValueError("Requested build missing")
            return found
        except (AttributeError, KeyError, TypeError) as exc:
            raise ValueError("Invalid community build") from exc

    return client.get_json(
        "/v1/builds",
        stale_if_error=build_id is not None,
        params={
            "hero_id": hero_id,
            "build_id": build_id,
            "start": start,
            "limit": limit,
            "only_latest": True,
            "sort_by": "weekly_favorites",
            "sort_direction": "desc",
        },
        ttl_s=ttl_s,
        parse=parse,
    )


# November 26, 2026. The feed holds ten Steam posts, so a big patch scrolls off
# before the big-days list records it. Raise this when that happens.
KNOWN_MAJOR_PATCH = 1795713708
_CHANGE = re.compile(r"<li\b|>\s*-\s")


def latest_major_patch(client: DeadlockAPIClient) -> int:
    """When the latest big patch shipped, in Unix seconds.

    The curated list omits the October 30 and November 26, 2026 patches and
    Valve titled the latter "Minor Update", so also count the listed changes.
    """

    def seconds(value: str) -> int:
        return int(datetime.fromisoformat(value).timestamp())

    def big_days(rows: Any) -> list[int]:
        try:
            return [seconds(day) for day in rows]
        except (AttributeError, TypeError) as exc:
            raise ValueError("Invalid patch dates") from exc

    def big_posts(rows: Any) -> list[int]:
        if not rows:
            raise ValueError("No patch notes")
        # Forum posts only link to Steam and their dates move with each edit.
        try:
            return [
                seconds(row["pub_date"])
                for row in rows
                if row["source"] == "steam"
                and len(_CHANGE.findall(row["content"])) >= 100
            ]
        except (AttributeError, KeyError, TypeError) as exc:
            raise ValueError("Invalid patch notes") from exc

    days = client.get_json("/v1/patches/big-days", parse=big_days, stale_if_error=True)
    posts = client.get_json("/v2/patches", parse=big_posts, stale_if_error=True)
    return max([KNOWN_MAJOR_PATCH, *days, *posts])


@dataclass(frozen=True)
class PurchaseHistory:
    """Matches with a purchase by hero and item. No causal win estimate."""

    window_end: int
    by_hero: dict[int, dict[int, int]]


def purchase_history(client: DeadlockAPIClient, cutoff: int) -> PurchaseHistory:
    """Share a single hero-bucketed query for the 14 complete days before draft."""
    return _purchase_window(client, cutoff // DAY * DAY, cache_only=False)


def saved_purchase_history(
    client: DeadlockAPIClient, midnight: int
) -> PurchaseHistory | None:
    """Reuse yesterday's saved window without a network request.

    Older windows, or one reaching back before the last major patch, would
    quietly mix in purchases from a different game.
    """
    yesterday = midnight - DAY
    if yesterday - 14 * DAY < KNOWN_MAJOR_PATCH:
        return None
    try:
        return _purchase_window(client, yesterday, cache_only=True)
    except ValueError:
        return None


def _purchase_window(
    client: DeadlockAPIClient, midnight: int, *, cache_only: bool
) -> PurchaseHistory:
    filters = Filters(midnight - 14 * DAY, midnight - 1)

    def parse(rows: Any) -> PurchaseHistory:
        # An empty response would hide every plan for the day once cached.
        if not isinstance(rows, list) or not rows:
            raise ValueError("Expected item stats by hero")
        counts: dict[int, dict[int, int]] = {}
        for row in rows:
            if not isinstance(row, dict) or any(
                type(row.get(k)) is not int or row[k] <= 0
                for k in ("bucket", "item_id", "matches")
            ):
                raise ValueError("Invalid hero purchase count")
            group = counts.setdefault(row["bucket"], {})
            if row["item_id"] in group:
                raise ValueError("Duplicate hero purchase count")
            group[row["item_id"]] = row["matches"]
        return PurchaseHistory(midnight - 1, counts)

    return client.get_json(
        "/v1/analytics/item-stats",
        cache_only=cache_only,
        params={
            **filters.params(),
            "bucket": "hero",
            "min_matches": 20,
            "game_mode": "normal",
        },
        ttl_s=None,
        parse=parse,
    )
