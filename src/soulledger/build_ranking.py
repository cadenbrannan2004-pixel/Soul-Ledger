"""Community builds for a hero, ranked on their own record. No opponents needed."""

from collections import Counter
from dataclasses import dataclass
from datetime import UTC, datetime
from math import sqrt

from soulledger.analytics import (
    KNOWN_MAJOR_PATCH,
    Build,
    Filters,
    HeroBuildStats,
    builds,
    hero_build_stats,
    latest_major_patch,
)
from soulledger.api import DeadlockAPIClient, DeadlockAPIError
from soulledger.assets import GameAssets, property_number
from soulledger.recommender import Tag, item_reasons
from soulledger.traits import hero_traits

CAVEAT = (
    "A build's win rate partly reflects who plays it. "
    "It does not show that the build causes wins."
)

# Evidence counts players, because one devoted player's games aren't independent.
# Adding 200 average players best predicted the next nine days (docs/BUILD_RANKING.md).
PULL_PLAYERS = 200
# Two standard errors of luck come off every record.
MARGIN = 2
# Builds sharing this much of their items and maxing the same ability first are copies.
COPY_OVERLAP = 0.8

# Enemy traits and the M3-1 tags that answer them.
ANSWERS = (
    ("healing", {"Healing"}, Tag.ANTI_HEAL),
    ("bullet damage", {"Gun"}, Tag.BULLET_DEFENSE),
    ("spirit damage", {"Spirit"}, Tag.SPIRIT_RESIST),
    ("melee damage", {"Melee"}, Tag.MELEE_RESIST),
    ("high health", {"Tank"}, Tag.ANTI_TANK),
    ("flight", {"Flight"}, Tag.ANTI_AIR),
    ("stealth", {"Stealth"}, Tag.REVEAL),
    ("mobility", {"Mobile"}, Tag.SLOW),
    ("crowd control", {"Stun", "Sleep", "Root", "Silence"}, Tag.CC_IMMUNITY),
)
# Echo Shard's 5% resist is no reason to pick a build.
MIN_RESIST = 15
RESISTS = {Tag.BULLET_DEFENSE, Tag.SPIRIT_RESIST, Tag.MELEE_RESIST}


@dataclass(frozen=True)
class PathItem:
    item_id: int
    name: str
    available: bool


@dataclass(frozen=True)
class PathSection:
    name: str
    optional: bool
    items: tuple[PathItem, ...]


@dataclass(frozen=True)
class AbilityStep:
    ability_id: int
    name: str
    unlock: bool
    cost: int


@dataclass(frozen=True)
class FitNote:
    """Items answering an enemy trait. No items means the build has a gap."""

    tag: Tag
    item_ids: tuple[int, ...]
    enemy_ids: tuple[int, ...]
    text: str


@dataclass(frozen=True)
class RankedBuild:
    build_id: int
    name: str
    author_account_id: int
    last_updated: int
    wins: int
    matches: int
    players: int
    win_rate: float
    pick_share: float
    score: float
    proven: bool
    reason: str
    outdated: tuple[str, ...]
    ability_order: tuple[AbilityStep, ...]
    item_path: tuple[PathSection, ...]
    copies: tuple[int, ...]
    fit: tuple[FitNote, ...]


@dataclass(frozen=True)
class BuildRanking:
    hero_id: int
    average_win_rate: float | None
    window_start: int
    major_patch: int
    builds: tuple[RankedBuild, ...]
    warnings: tuple[str, ...]
    summary: str
    caveat: str = CAVEAT


def score(row: HeroBuildStats, average: float) -> float:
    """Win rate above the hero's average that luck is unlikely to explain."""
    people = row.players + PULL_PLAYERS
    edge = (row.wins / row.matches - average) * row.players / people
    return edge - MARGIN * sqrt(average * (1 - average) / people)


def _items(build: Build) -> set[int]:
    return {i for section in build.item_path for i in section.item_ids}


def _first_max(build: Build) -> int | None:
    spent = Counter()
    for event in build.ability_order:
        spent[event.ability_id] += not event.unlock
        if spent[event.ability_id] == 3:
            return event.ability_id
    return None


def _is_copy(a: Build, b: Build) -> bool:
    x, y = _items(a), _items(b)
    maxes = {_first_max(a), _first_max(b)} - {None}
    return len(maxes) < 2 and len(x & y) >= COPY_OVERLAP * max(1, len(x | y))


def _day(timestamp: int) -> str:
    return datetime.fromtimestamp(timestamp, UTC).date().isoformat()


def _path(build: Build, assets: GameAssets) -> tuple[PathSection, ...]:
    def entry(item_id: int) -> PathItem:
        item = assets.items.by_id.get(item_id)
        if item is None:
            return PathItem(item_id, f"Unknown item {item_id}", False)
        return PathItem(item_id, item.name, item.shopable)

    return tuple(
        PathSection(s.name, s.optional, tuple(map(entry, s.item_ids)))
        for s in build.item_path
    )


def _outdated(
    build: Build, path: tuple[PathSection, ...], major_patch: int
) -> tuple[str, ...]:
    notes = []
    if build.last_updated < major_patch:
        notes.append(
            f"Last updated {_day(build.last_updated)}, before the major patch on {_day(major_patch)}."
        )
    gone = dict.fromkeys(i.name for s in path for i in s.items if not i.available)
    if gone:
        notes.append(f"No longer in the shop: {', '.join(gone)}.")
    return tuple(notes)


def _item_tags(item_id: int, assets: GameAssets) -> set[Tag]:
    """A set, so an item with both an innate and an active mode counts once."""
    tags = set()
    for effect in assets.item_effects.get(item_id, ()):
        for reason in item_reasons(item_id, (effect,)):
            value = effect.properties.get(reason.evidence)
            if (
                reason.tag in RESISTS
                and value is not None
                and not reason.evidence.endswith("PerStack")
                and property_number(value) < MIN_RESIST
            ):
                continue
            tags.add(reason.tag)
    return tags


def _fit(
    path: tuple[PathSection, ...],
    enemies: dict[int, frozenset[str]],
    assets: GameAssets,
) -> tuple[FitNote, ...]:
    available = {i.item_id: i.name for s in path for i in s.items if i.available}
    tags = {item_id: _item_tags(item_id, assets) for item_id in available}
    notes = []
    for need, traits, tag in ANSWERS:
        targets = tuple(key for key, has in enemies.items() if traits & has)
        if not targets:
            continue
        answers = tuple(key for key in available if tag in tags[key])
        names = ", ".join(assets.heroes.by_id[key].name for key in targets)
        items = ", ".join(available[key] for key in answers)
        text = f"{tag}: {items or 'nothing in this build'} for {need} from {names}."
        notes.append(FitNote(tag, answers, targets, text))
    return tuple(notes)


def _describe(row: HeroBuildStats, average: float, hero: str, value: float) -> str:
    gap = 100 * (row.wins / row.matches - average)
    side = "above" if gap >= 0 else "below"
    luck = (
        f"at least {100 * value:.1f} points after allowing for luck"
        if value > 0
        else "within the range luck could explain"
        if gap >= 0
        else "not a proven improvement"
    )
    return (
        f"Won {100 * row.wins / row.matches:.1f}% of {row.matches:,} games "
        f"across {row.players:,} players, "
        f"{abs(gap):.1f} points {side} the {100 * average:.1f}% average for {hero}, {luck}."
    )


def rank_builds(
    client: DeadlockAPIClient,
    hero_id: int,
    assets: GameAssets,
    *,
    enemies: tuple[int, ...] = (),
    filters: Filters = Filters(),
    limit: int = 5,
) -> BuildRanking:
    """Rank by record alone. Enemies only add fit notes and never change the order."""
    hero = assets.heroes.by_id.get(hero_id)
    if hero is None:
        raise ValueError(f"Unknown hero {hero_id}")
    warnings = []
    try:
        major_patch = latest_major_patch(client)
    except (DeadlockAPIError, ValueError):
        major_patch = KNOWN_MAJOR_PATCH
        warnings.append("Patch notes are unavailable. A newer major patch may exist.")
    window_start = filters.params()["min_unix_timestamp"]
    if window_start < major_patch:
        warnings.append(
            f"Includes games played before the major patch on {_day(major_patch)}."
        )
    reviewed = {}
    for key in dict.fromkeys(enemies):
        traits = hero_traits(assets, key)
        if traits is None:
            enemy = assets.heroes.by_id.get(key)
            warnings.append(
                f"No reviewed traits for {enemy.name if enemy else f'Hero {key}'}."
            )
        else:
            reviewed[key] = traits

    stats = hero_build_stats(client, [hero_id], filters=filters)
    stats = [r for r in stats if r.hero_id == hero_id and r.matches]
    if not stats:
        return BuildRanking(
            hero_id,
            None,
            window_start,
            major_patch,
            (),
            tuple(warnings),
            f"No community build for {hero.name} has enough recorded games.",
        )
    games = sum(r.matches for r in stats)
    average = sum(r.wins for r in stats) / games
    stats.sort(key=lambda r: (-score(r, average), r.hero_build_id))

    chosen: list[tuple[HeroBuildStats, Build, list[int]]] = []
    # A build costs one lookup, so stop well short of a hero's full list.
    for row in stats[: limit * 4]:
        if len(chosen) == limit:
            break
        try:
            found = builds(client, hero_id=hero_id, build_id=row.hero_build_id)
        except ValueError:
            found = []
        if not found:
            warnings.append(f"Build {row.hero_build_id} could not be read.")
            continue
        build = found[0]
        twin = next((c for c in chosen if _is_copy(c[1], build)), None)
        if twin:
            twin[2].append(row.hero_build_id)
        else:
            chosen.append((row, build, []))

    ranked = []
    for row, build, copies in chosen:
        path = _path(build, assets)
        value = score(row, average)
        ranked.append(
            RankedBuild(
                build_id=build.hero_build_id,
                name=build.name,
                author_account_id=build.author_account_id,
                last_updated=build.last_updated,
                wins=row.wins,
                matches=row.matches,
                players=row.players,
                win_rate=row.wins / row.matches,
                pick_share=row.matches / games,
                score=value,
                proven=value > 0,
                reason=_describe(row, average, hero.name, value),
                outdated=_outdated(build, path, major_patch),
                ability_order=tuple(
                    AbilityStep(
                        e.ability_id,
                        assets.ability_names.get(
                            e.ability_id, f"Unknown ability {e.ability_id}"
                        ),
                        e.unlock,
                        e.cost,
                    )
                    for e in build.ability_order
                ),
                item_path=path,
                copies=tuple(copies),
                fit=_fit(path, reviewed, assets),
            )
        )
    proven = sum(b.proven for b in ranked)
    summary = (
        f"{proven} of {len(ranked)} builds beat the {hero.name} average by more than luck."
        if proven
        else f"No {hero.name} build has clearly beaten the average yet."
    )
    return BuildRanking(
        hero_id,
        average,
        window_start,
        major_patch,
        tuple(ranked),
        tuple(warnings),
        summary,
    )
