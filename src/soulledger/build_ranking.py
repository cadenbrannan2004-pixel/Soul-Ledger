"""Community builds for a hero, ranked on their own record. No opponents needed."""

import re
from collections import Counter
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from math import sqrt
from typing import Literal

from soulledger.analytics import (
    DAY,
    KNOWN_MAJOR_PATCH,
    Build,
    Filters,
    HeroBuildStats,
    NoBuildStats,
    builds,
    hero_build_stats,
    latest_major_patch,
    previous_window,
)
from soulledger.api import DeadlineExceeded, DeadlockAPIClient, DeadlockAPIError
from soulledger.assets import GameAssets, property_number
from soulledger.recommender import Reason, Tag, item_reasons
from soulledger.traits import CONTROL, CONTROL_GAPS, hero_traits

CAVEAT = (
    "A build's win rate partly reflects who plays it. "
    "It does not show that the build causes wins. "
    "The record may include games played on earlier versions of the build."
)

# Evidence counts players, because one devoted player's games aren't independent.
# Adding 200 average players best predicted the next nine days (docs/BUILD_RANKING.md).
PULL_PLAYERS = 200
# Two standard errors of luck come off every record.
MARGIN = 2
# Builds sharing this much of their items and maxing the same ability first are copies.
COPY_OVERLAP = 0.8

# Enemy traits, the need they create and what an answer looks like. The last part is
# shown when nothing is found, so keep it in step with _answers.
NEEDS = (
    ("Healing", {"Healing"}, "healing reduction"),
    (
        "Bullet damage",
        {"Gun", "Mixed"},
        "15% bullet resist, bullet immunity, a disarm, or a cut to fire rate or damage",
    ),
    (
        "Spirit damage",
        {"Spirit", "Mixed"},
        "15% spirit resist, or a cut to spirit hits, spirit power or damage",
    ),
    ("Melee damage", {"Melee"}, "15% melee resist or a cut to damage"),
    (
        "High health",
        {"Tank"},
        "health-based damage, 8% resist reduction, or a way to ignore resistance",
    ),
    ("Flight", {"Flight"}, "a longer stun in the air or a pull to the ground"),
    ("Stealth", {"Stealth"}, "a reveal"),
    ("Mobility", {"Mobile"}, "a movement slow"),
    (
        "Crowd control",
        CONTROL,
        "immunity, 20% debuff resist, or a barrier or cleanse that control triggers",
    ),
)
TAG_NEEDS = {
    Tag.ANTI_HEAL: ("Healing",),
    Tag.BULLET_DEFENSE: ("Bullet damage",),
    # Not every kind of damage reduction affects every kind of damage.
    Tag.DISARM: ("Bullet damage",),
    "FireRateSlow": ("Bullet damage",),
    "OutgoingDamagePenaltyPercent": ("Bullet damage", "Spirit damage", "Melee damage"),
    "TechDamageReduction": ("Spirit damage",),
    "TechPowerReduction": ("Spirit damage",),
    "steals spirit power": ("Spirit damage",),
    "SpiritDamageReductionProc": ("Spirit damage",),
    Tag.SPIRIT_RESIST: ("Spirit damage",),
    Tag.MELEE_RESIST: ("Melee damage",),
    Tag.ANTI_TANK: ("High health",),
    Tag.ANTI_AIR: ("Flight",),
    Tag.REVEAL: ("Stealth",),
    # Every normal item that locks movement skills also slows.
    Tag.SLOW: ("Mobility",),
}
# Echo Shard's 5% resist is no reason to pick a build. Each key is a tag or a property.
MIN_STAT = {
    Tag.BULLET_DEFENSE: 15,
    Tag.SPIRIT_RESIST: 15,
    Tag.MELEE_RESIST: 15,
    Tag.DEBUFF_RESIST: 20,
    "BulletArmorReduction": 8,
    "BulletResistReduction": 8,
    "MagicResistReduction": 8,
    "TechArmorDamageReduction": 8,
}
# Not a need: enemies whose control an item only answers once they upgrade it.
AFTER_UPGRADE = "After an upgrade"
# Fury Trance resists spirit damage but silences the buyer. M3-3 skips it too.
EXCLUDED = {1409190604}


@dataclass(frozen=True)
class PathItem:
    item_id: int
    name: str
    available: bool
    effects: tuple[Reason, ...] = ()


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
class FitAnswer:
    """An item and the enemies it is known to work on."""

    item_id: int
    optional: bool
    enemy_ids: tuple[int, ...]
    after_upgrade: tuple[int, ...] = ()


@dataclass(frozen=True)
class FitNote:
    """What one need asks of a build. Unanswered means unconfirmed, not impossible."""

    need: str
    enemy_ids: tuple[int, ...]
    answers: tuple[FitAnswer, ...]
    unanswered: tuple[int, ...]
    text: str
    after_upgrade: tuple[int, ...] = ()


@dataclass(frozen=True)
class RankedBuild:
    build_id: int
    name: str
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
    status: Literal["ready", "insufficient_evidence", "unavailable"]
    caveat: str = CAVEAT


def score(row: HeroBuildStats, average: float) -> float:
    """Win rate above the hero's average that luck is unlikely to explain."""
    people = row.players + PULL_PLAYERS
    edge = (row.wins / row.matches - average) * row.players / people
    return edge - MARGIN * sqrt(average * (1 - average) / people)


def _items(build: Build) -> set[int]:
    return {i for section in build.item_path for i in section.item_ids}


def _without_leftovers(build: Build, assets: GameAssets) -> Build:
    """Keep the author's ability order and drop the steps recorded after it.

    A third of listed builds start over or add other heroes' abilities. Players
    follow the first run (docs/BUILD_RANKING.md).
    """
    kit = {a.name for a in assets.kits.get(build.hero_id, ())}
    steps = []
    taken = Counter()
    for event in build.ability_order:
        # Skip the check when a signature is missing from the assets.
        if len(kit) >= 4 and assets.ability_names.get(event.ability_id) not in kit:
            continue
        taken[event.ability_id, event.unlock] += 1
        # Each ability unlocks once and upgrades three times.
        if taken[event.ability_id, event.unlock] > (1 if event.unlock else 3):
            break
        steps.append(event)
    return replace(build, ability_order=tuple(steps))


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


def _section_name(name: str) -> str:
    """Turn the game's default "#Citadel_HeroBuilds_EarlyGame" into "Early Game"."""
    if not name.startswith("#Citadel_"):
        return name
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name.rsplit("_", 1)[-1])


def _path(build: Build, assets: GameAssets) -> tuple[PathSection, ...]:
    def entry(item_id: int) -> PathItem:
        item = assets.items.by_id.get(item_id)
        if item is None:
            return PathItem(item_id, f"Unknown item {item_id}", False)
        effects = (
            item_reasons(item_id, assets.item_effects.get(item_id, ()))
            if item.shopable
            else ()
        )
        return PathItem(item_id, item.name, item.shopable, effects)

    return tuple(
        PathSection(_section_name(s.name), s.optional, tuple(map(entry, s.item_ids)))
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


def _answers(
    item_id: int, enemies: dict[int, frozenset[str]], assets: GameAssets
) -> dict[str, set[int]]:
    """Enemies an item works on by need, however many effects it has for that need."""
    found: dict[str, set[int]] = {}
    protections = set()
    for effect in assets.item_effects.get(item_id, ()):
        reasons = {}
        for reason in item_reasons(item_id, (effect,)):
            value = effect.properties.get(reason.evidence)
            floor = MIN_STAT.get(reason.evidence, MIN_STAT.get(reason.tag, 0))
            # Crushing Fists cuts 5% per hit and stacks six times.
            stacks = property_number(effect.properties.get("MaxStacks")) or 1
            if (
                value is None
                or reason.evidence.endswith("PerStack")
                or abs(property_number(value)) * stacks >= floor
            ):
                reasons[reason.tag] = reason.evidence
        for tag, evidence in reasons.items():
            for need in TAG_NEEDS.get(tag, TAG_NEEDS.get(evidence, ())):
                found.setdefault(need, set()).update(enemies)
        # Most barriers and cleanses ignore control. Reactive Barrier and
        # Indomitable respond to it, on slightly different lists.
        shields = [t for t in (Tag.CC_IMMUNITY, Tag.DEBUFF_RESIST) if t in reasons]
        if reasons.get(Tag.BARRIER) == "VexBarrierCombatBarrier":
            shields.append(Tag.CLEANSE if Tag.CLEANSE in reasons else Tag.BARRIER)
        protections.update(shields)
        for tag in shields:
            found.setdefault("Crowd control", set()).update(
                enemies.keys() - CONTROL_GAPS.get(tag, set())
            )
    # Debuff resist shortens Paradox's upgraded silence but not the swap.
    if protections == {Tag.DEBUFF_RESIST}:
        found[AFTER_UPGRADE] = {
            key
            for key, traits in enemies.items()
            if traits & CONTROL == {"Upgraded silence", "Swap"}
        }
    return found


def _fit(
    path: tuple[PathSection, ...],
    enemies: dict[int, frozenset[str]],
    assets: GameAssets,
) -> tuple[FitNote, ...]:
    def names(keys, after_upgrade=()) -> str:
        return ", ".join(
            assets.heroes.by_id[key].name
            + (" (after an upgrade)" if key in after_upgrade else "")
            for key in keys
        )

    def label(answer, targets) -> str:
        notes = ["optional"] if answer.optional else []
        hit = answer.enemy_ids
        missed = tuple(key for key in targets if key not in hit)
        later = answer.after_upgrade
        if later and missed and len(hit) == 1:
            notes.append(f"only {names(hit)} after an upgrade")
        else:
            if later:
                notes.append(f"{names(later)} after an upgrade")
            if missed and (later or len(missed) < len(hit)):
                notes.append(f"not {names(missed)}")
            elif missed:
                notes.append(f"{names(hit)} only")
        name = items[answer.item_id]
        return f"{name} ({', '.join(notes)})" if notes else name

    # Tier 5 items only exist in Street Brawl.
    items = {
        i.item_id: i.name
        for section in path
        for i in section.items
        if i.available
        and i.item_id not in EXCLUDED
        and assets.items.by_id[i.item_id].tier < 5
    }
    required = {i.item_id for s in path if not s.optional for i in s.items}
    works = {item_id: _answers(item_id, enemies, assets) for item_id in items}
    notes = []
    for need, traits, wanted in NEEDS:
        targets = tuple(key for key, has in enemies.items() if traits & has)
        if not targets:
            continue
        answers = tuple(
            FitAnswer(
                item_id,
                item_id not in required,
                hit,
                tuple(k for k in hit if k in works[item_id].get(AFTER_UPGRADE, ()))
                if need == "Crowd control"
                else (),
            )
            for item_id in items
            if (hit := tuple(k for k in targets if k in works[item_id].get(need, ())))
        )
        covered = {key for answer in answers for key in answer.enemy_ids}
        unanswered = tuple(key for key in targets if key not in covered)
        # A silence that needs a late upgrade is easy to overrate at hero select.
        late = [
            k
            for k in targets
            if need == "Crowd control" and enemies[k] & CONTROL == {"Upgraded silence"}
        ]
        text = f"{need} from {names(targets, late)}:"
        if answers:
            text += " " + ", ".join(label(a, targets) for a in answers) + "."
        if unanswered:
            text += (
                f" No confirmed answer to {names(unanswered)} (looked for {wanted})."
            )
        notes.append(
            FitNote(need, targets, answers, unanswered, text, after_upgrade=tuple(late))
        )
    return tuple(notes)


def _describe(row: HeroBuildStats, average: float, hero: str, value: float) -> str:
    gap = 100 * (row.wins / row.matches - average)
    side = "above" if gap >= 0 else "below"
    luck = (
        f"a cautious lead of {100 * value:.1f} points after allowing for luck"
        if value > 0
        else "within the range luck could explain"
        if gap >= 0
        else "not a proven improvement"
    )
    return (
        f"Won {100 * row.wins / row.matches:.1f}% of {row.matches:,} games "
        f"across {row.players:,} players, "
        f"{abs(gap):.1f} points {side} the {100 * average:.1f}% average for {hero} "
        f"among players using a community build, {luck}."
    )


def _age(seconds: float) -> str:
    for duration, unit in ((DAY, "day"), (3600, "hour"), (60, "minute")):
        if seconds >= duration:
            count = int(seconds // duration)
            return f"{count} {unit}{'s' if count != 1 else ''}"
    return "less than a minute"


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
    client.oldest_fallback_s = None
    window_start = filters.params()["min_unix_timestamp"]
    # The selected hero never influences fit. Surface a balance warning even
    # when browsing without a roster.
    hero_traits(assets, hero_id, warnings)
    reviewed = {}
    for key in dict.fromkeys(enemies):
        traits = hero_traits(assets, key, warnings)
        if traits is None:
            enemy = assets.heroes.by_id.get(key)
            warnings.append(
                f"No reviewed traits for {enemy.name if enemy else f'Hero {key}'}."
            )
        else:
            reviewed[key] = traits

    try:
        stats = hero_build_stats(
            client, [hero_id], filters=replace(filters, min_unix_timestamp=window_start)
        )
    except (DeadlockAPIError, OSError, ValueError) as exc:
        # An explicit historical comparison must keep its exact dates.
        saved = None
        if filters == Filters():
            saved = previous_window(
                window_start,
                lambda start: hero_build_stats(
                    client, [hero_id], filters=Filters(start), cache_only=True
                ),
            )
        if saved:
            window_start, stats = saved
        elif isinstance(exc, NoBuildStats) and (
            not hero.selectable or filters != Filters()
        ):
            stats = []
        else:
            raise
    stats = [r for r in stats if r.hero_id == hero_id and r.matches]
    if not stats:
        return BuildRanking(
            hero_id,
            None,
            window_start,
            KNOWN_MAJOR_PATCH,
            (),
            tuple(warnings),
            f"No community build for {hero.name} has enough recorded games.",
            "insufficient_evidence",
        )
    games = sum(r.matches for r in stats)
    average = sum(r.wins for r in stats) / games
    stats.sort(key=lambda r: (-score(r, average), r.hero_build_id))

    chosen: list[tuple[HeroBuildStats, Build, list[int]]] = []
    failures = 0
    cut_short = False
    # A build costs one lookup, so stop well short of a hero's full list.
    for row in stats[: limit * 4]:
        if len(chosen) == limit:
            break
        try:
            found = builds(client, hero_id=hero_id, build_id=row.hero_build_id)
            failures = 0
        except DeadlineExceeded:
            warnings.append("Build lookups took too long, so the list is cut short.")
            cut_short = True
            break
        except ValueError:
            found, failures = [], 0
        except (DeadlockAPIError, OSError):
            found, failures = [], failures + 1
        wanted = (hero_id, row.hero_build_id)
        build = next((b for b in found if (b.hero_id, b.hero_build_id) == wanted), None)
        if build is None:
            warnings.append(f"Build {row.hero_build_id} could not be read.")
            if failures == 2:
                warnings.append("Build lookups are failing, so the list is cut short.")
                break
            continue
        build = _without_leftovers(build, assets)
        twin = next((c for c in chosen if _is_copy(c[1], build)), None)
        if twin:
            twin[2].append(row.hero_build_id)
        else:
            chosen.append((row, build, []))

    # Spend the request budget on actual builds before optional patch notes.
    try:
        major_patch = latest_major_patch(client)
    except (DeadlockAPIError, OSError, ValueError) as exc:
        major_patch = KNOWN_MAJOR_PATCH
        # The cut-short warning already says time ran out.
        if not (cut_short and isinstance(exc, DeadlineExceeded)):
            warnings.append(
                "Patch notes are unavailable. A newer major patch may exist."
            )
    if window_start < major_patch:
        warnings.append(
            f"Includes games played before the major patch on {_day(major_patch)}."
        )
    if client.oldest_fallback_s is not None:
        age = _age(client.oldest_fallback_s)
        warnings.append(
            f"Using saved ranking data. The oldest saved response is {age} old."
        )
    ranked = []
    for row, build, copies in chosen:
        path = _path(build, assets)
        value = score(row, average)
        ranked.append(
            RankedBuild(
                build_id=build.hero_build_id,
                name=build.name,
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
    if not ranked:
        summary = f"None of the {hero.name} builds could be read. Try again later."
    elif proven:
        summary = (
            f"{proven} of {len(ranked)} builds shown beat the average for {hero.name} "
            "by a margin luck is unlikely to explain."
        )
    elif score(stats[0], average) > 0:
        summary = f"No proven {hero.name} build could be read. Showing other builds."
    else:
        summary = f"No {hero.name} build has clearly beaten the average yet."
    return BuildRanking(
        hero_id,
        average,
        window_start,
        major_patch,
        tuple(ranked),
        tuple(warnings),
        summary,
        "ready" if ranked else "unavailable",
    )
