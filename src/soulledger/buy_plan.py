"""Situational purchases for hero select, independent of community builds."""

from dataclasses import dataclass
from itertools import product
from math import sqrt
from typing import Literal

from soulledger.analytics import PurchaseHistory
from soulledger.assets import GameAssets, Item, ItemEffect, property_number
from soulledger.features import Priors
from soulledger.recommender import Reason, Tag, item_reasons
from soulledger.threats import Threat, rank_threats
from soulledger.timeline import MatchState
from soulledger.traits import (
    CONTROL,
    CONTROL_GAPS,
    SECONDARY_CONTROL,
    hero_traits,
)


@dataclass(frozen=True)
class Purchase:
    item: Item
    tag: Tag
    mode: Literal["innate", "passive", "active"]
    timing: str
    reason: str
    enemy_ids: tuple[int, ...]
    components: tuple[Item, ...]
    buy_separately: bool
    needs: tuple[str, ...]
    effects: tuple[Reason, ...]

    @property
    def when(self) -> str:
        """Combined wording for the printable example plans."""
        if self.buy_separately:
            return self.timing + ", buy separately at full price"
        if self.components:
            return (
                self.timing
                + ", build from "
                + " and ".join(c.name for c in self.components)
            )
        return self.timing


@dataclass(frozen=True)
class SkippedNeed:
    need: str
    enemy_ids: tuple[int, ...]
    score: float
    threshold: float
    reason: Literal["below_threshold", "no_supported_item", "plan_full"]


@dataclass(frozen=True)
class BuyPlan:
    purchases: tuple[Purchase, ...]
    missing_traits: tuple[int, ...]
    warnings: tuple[str, ...]
    summary: str
    status: Literal["ready", "no_special_purchases", "insufficient_evidence"]
    skipped: tuple[SkippedNeed, ...]


@dataclass(frozen=True)
class Answer:
    """Reviewed uses with a meaningful minimum effect in the displayed mode."""

    item_id: int
    tag: Tag
    mode: str
    stat: str
    minimum: float
    action: str
    # An unusual proc or play style needs stronger purchase evidence.
    fit_floor: float = 0.01


# One choice per need. A floor with a negative sign requires a penalty at
# least that strong. Check the tag as well as the stat on every asset refresh.
ANSWERS = {
    "Healing": (
        Answer(
            2603935618,
            Tag.ANTI_HEAL,
            "passive",
            "HealAmpReceivePenaltyPercent",
            -30,
            "Hit {names} with spirit damage to reduce healing received",
            0.04,
        ),
        Answer(
            3696726732,
            Tag.ANTI_HEAL,
            "passive",
            "HealAmpReceivePenaltyPercent",
            -35,
            "Build up bullet hits to cut healing on {names}",
            0.05,
        ),
        Answer(
            3144988365,
            Tag.ANTI_HEAL,
            "active",
            "HealAmpReceivePenaltyPercent",
            -40,
            "Target {names} before a big heal",
        ),
    ),
    "Control": (
        Answer(
            1047818222,
            Tag.DEBUFF_RESIST,
            "passive",
            "StatusResistancePercent",
            20,
            "Shorten debuffs from {names}",
        ),
        Answer(
            1644605047,
            Tag.BARRIER,
            "passive",
            "VexBarrierCombatBarrier",
            250,
            "Gain a barrier against control from {names}",
        ),
        Answer(
            3357231760,
            Tag.CC_IMMUNITY,
            "active",
            "AbilityDuration",
            4,
            "Activate before control from {names} lands",
            0.08,
        ),
    ),
    "Gun": (
        Answer(
            3140772621,
            Tag.BULLET_DEFENSE,
            "innate",
            "BulletResist",
            25,
            "Resist sustained gunfire from {names}",
        ),
        Answer(
            1378931225,
            Tag.BULLET_DEFENSE,
            "active",
            "AbilityDuration",
            3,
            "Time bullet immunity for bursts from {names}",
        ),
        Answer(
            805079544,
            Tag.BULLET_DEFENSE,
            "passive",
            "CombatBarrier",
            250,
            "Gain a barrier after a weapon burst from {names}",
        ),
        Answer(
            2061878743,
            Tag.DISARM,
            "active",
            "AbilityDuration",
            3,
            "Disarm {names} before a volley",
        ),
    ),
    "Spirit": (
        Answer(
            2163598980,
            Tag.SPIRIT_RESIST,
            "innate",
            "TechResist",
            25,
            "Resist repeated spirit hits from {names}",
        ),
        Answer(
            112198670,
            Tag.SPIRIT_RESIST,
            "passive",
            "CombatBarrier",
            250,
            "Gain a barrier after a spirit burst from {names}",
        ),
    ),
    "Melee": (
        Answer(
            4204808176,
            Tag.MELEE_RESIST,
            "innate",
            "MeleeResistPercent",
            18,
            "Reduce melee damage from {names}",
        ),
    ),
    "Flight": (
        Answer(
            1254091416,
            Tag.ANTI_AIR,
            "active",
            "AbilityCastRange",
            30,
            "Cast early to stun {names} in the air after a delay",
        ),
        Answer(
            1371725689,
            Tag.ANTI_AIR,
            "active",
            "AbilityCastRange",
            20,
            "Dive onto {names} to pull them down",
            0.05,
        ),
    ),
    "Stealth": (
        Answer(
            98582110,
            Tag.REVEAL,
            "passive",
            "DebuffDuration",
            4,
            "Track {names} through walls only after a close-range weapon hit",
            0.08,
        ),
    ),
    "Tank": (
        Answer(
            2121044373,
            Tag.ANTI_TANK,
            "passive",
            "CurrentHealthDamage",
            5,
            "Land a heavy ability hit on {names} for health-based damage",
            0.05,
        ),
        Answer(
            1282141666,
            Tag.ANTI_TANK,
            "passive",
            "HealthStealPctHero",
            2,
            "Keep shooting {names} to steal max health",
            0.05,
        ),
        Answer(
            2081037738,
            Tag.ANTI_TANK,
            "passive",
            "TechArmorDamageReduction",
            -8,
            "Use spirit hits to lower spirit resist on {names}",
            0.05,
        ),
        Answer(
            2971868509,
            Tag.ANTI_TANK,
            "passive",
            "BulletArmorReduction",
            -10,
            "Use spirit hits to lower bullet resist on {names}",
            0.05,
        ),
        Answer(
            3696726732,
            Tag.ANTI_TANK,
            "passive",
            "DotHealthPercent",
            1.5,
            "Build up bullet hits to bleed {names} for max-health damage",
            0.05,
        ),
        Answer(
            3144988365,
            Tag.ANTI_TANK,
            "active",
            "DotHealthPercent",
            1.5,
            "Cast on {names} at high health for stronger damage over time",
        ),
    ),
    "Mobile": (
        Answer(
            1813726886,
            Tag.MOBILITY_LOCK,
            "active",
            "AbilityDuration",
            3,
            "Block {names} by casting first",
        ),
        Answer(
            1102081447,
            Tag.SLOW,
            "passive",
            "MovementSpeedSlow",
            20,
            "Land spirit damage to slow {names}",
            0.04,
        ),
        Answer(
            393974127,
            Tag.SLOW,
            "passive",
            "SlowPercent",
            20,
            "Build up bullet hits to slow {names}",
            0.04,
        ),
        Answer(
            1976391348,
            Tag.SLOW,
            "active",
            "MovementSpeedSlow",
            35,
            "Slow {names} at close range",
            0.05,
        ),
    ),
}

# Toxic Bullets and Decay do both jobs with one purchase.
SHARED_NEEDS = {"Healing", "Tank"}
SHARED = {a.item_id for a in ANSWERS["Healing"]} & {a.item_id for a in ANSWERS["Tank"]}

# One flyer can qualify, but only with strong buyer evidence for the item.
# 7% is the upper quartile of Knockdown fit across the 44 reviewed heroes.
# At 300 reference purchases that share clears the 20-purchase reporting floor.
SINGLE_FLYER_FIT = 0.07
SINGLE_FLYER_MIN_REFERENCE = 300

THRESHOLDS = {
    "Gun": 2,
    "Spirit": 4,
    "Melee": 2,
    "Healing": 2,
    "Control": 5.25,
    "Tank": 2,
    "Mobile": 2.6,
    "Flight": 1,
    "Stealth": 1,
}
# Only reviewed mobile heroes with an interruptible movement cast qualify.
# The movement flag alone includes Vyper's passive and misses teleport recasts.
LOCKABLE = {
    1: "Flame Dash",
    7: "Project Mind",
    16: "Leaping Slash",
    19: "Slice and Dice",
    27: "Flying Slash",
    31: "Grapple",
    50: "Flying Cloak teleport",
    52: "Dust Devil",
    60: "Spectral Assistant swap",
    63: "Sanguine Retreat",
    64: "Stalker's Mark teleport",
    77: "Flawless Advance",
}


def _answers(tag: Tag, hero_id: int) -> bool:
    if tag == Tag.MOBILITY_LOCK:
        return hero_id in LOCKABLE
    return hero_id not in CONTROL_GAPS.get(tag, ())


def effect_strength(effects: tuple[ItemEffect, ...], answer: Answer) -> float:
    for effect in effects:
        if effect.mode != answer.mode:
            continue
        value = effect.properties.get(answer.stat) or ""
        if answer.stat == "AbilityCastRange":
            value = value.removesuffix("m")
        ratio = property_number(value) / answer.minimum
        if ratio >= 1 and any(
            r.tag == answer.tag and r.mode == answer.mode
            for r in item_reasons(answer.item_id, (effect,))
        ):
            return min(1.4, ratio)
    return 0


def _sold(item: Item | None) -> bool:
    return bool(item and item.shopable and 1 <= item.tier <= 4 and item.cost > 0)


def _votes(
    ranked: list[Threat], reviewed: dict[int, frozenset[str]]
) -> dict[str, dict[int, float]]:
    """One vote per enemy per need, preserving threat rank for the reason."""
    votes = {need: {} for need in ANSWERS}
    top = ranked[0].score
    for t in ranked:
        traits = reviewed.get(t.hero_id, frozenset())
        weight = (
            1
            + 0.6 * t.counters_you
            + 0.45 * (t.score == top and top > max(0, ranked[-1].score))
        )
        for need in traits & votes.keys():
            votes[need][t.hero_id] = weight
        if control := CONTROL & traits:
            votes["Control"][t.hero_id] = weight * (
                0.5 if control <= SECONDARY_CONTROL else 1
            )
    return votes


def _candidates(
    assets: GameAssets,
    counts: dict[int, int],
    best: int,
    needs: dict[str, list[Threat]],
    weights: dict[str, float],
    reviewed: dict[int, frozenset[str]],
    votes: dict[str, dict[int, float]],
):
    for need, weight in weights.items():
        for option in ANSWERS[need]:
            item = assets.items.by_id.get(option.item_id)
            if not _sold(item):
                continue
            purchases = counts.get(item.id, 0)
            fit = purchases / best
            if purchases < 20 or fit < option.fit_floor:
                continue
            if (
                need == "Flight"
                and len(needs[need]) == 1
                and (best < SINGLE_FLYER_MIN_REFERENCE or fit < SINGLE_FLYER_FIT)
            ):
                continue
            strength = effect_strength(
                assets.item_effects.get(option.item_id, ()), option
            )
            if not strength:
                continue
            targets = [t for t in needs[need] if _answers(option.tag, t.hero_id)]
            if not targets:
                continue
            # A specific counter gets credit only for the enemies it can answer.
            if option.tag == Tag.CC_IMMUNITY:
                if len(targets) < 4:
                    continue
                strength *= 1.45
            score = strength * (0.65 + sqrt(fit)) / (1 + 0.09 * (item.tier - 1))
            support = sum(votes[need][t.hero_id] for t in targets)
            score *= support / weight
            yield weight / THRESHOLDS[need], score, need, option, item, targets


def _explain(
    need: str,
    option: Answer,
    targets: list[Threat],
    needs: dict[str, list[Threat]],
    covered: set[str],
    reviewed: dict[int, frozenset[str]],
    assets: GameAssets,
    ranked: list[Threat],
):
    def name(t: Threat) -> str:
        return assets.heroes.by_id[t.hero_id].name

    # Toxic Bullets and Decay share a trigger for two different effects.
    # Recheck both against the current catalog before claiming both.
    if need in SHARED_NEEDS <= needs.keys() - covered:
        other = "Healing" if need == "Tank" else "Tank"
        partner = next((o for o in ANSWERS[other] if o.item_id == option.item_id), None)
        if partner and effect_strength(
            assets.item_effects.get(option.item_id, ()), partner
        ):
            tank = needs["Tank"][0]
            healer = next(
                (t for t in needs["Healing"] if t != tank), needs["Healing"][0]
            )
            if healer == tank:
                tank = next((t for t in needs["Tank"] if t != healer), tank)
            trigger = "Stack bullet hits" if option.mode == "passive" else "Cast Decay"
            hp = "max" if option.mode == "passive" else "current"
            reason = f"{trigger} for {hp}-health damage on {name(tank)} and reduced healing on {name(healer)}"
            union = [t for t in ranked if t in targets or t in needs[other]]
            return union, {"Healing", "Tank"}, reason

    def label(t: Threat) -> str:
        if option.tag == Tag.MOBILITY_LOCK:
            return f"{name(t)}’s {LOCKABLE[t.hero_id]}"
        control = CONTROL & reviewed[t.hero_id]
        # Debuff resist shortens Paradox's upgraded silence but not the swap.
        if option.tag == Tag.DEBUFF_RESIST:
            control -= {"Swap"}
        if need == "Control" and control == {"Upgraded silence"}:
            return f"{name(t)} (after upgrade)"
        return name(t)

    names = " or ".join(label(t) for t in targets[:2])
    return targets, {need}, option.action.format(names=names)


def buy_plan(
    state: MatchState,
    hero_id: int,
    priors: Priors,
    assets: GameAssets,
    history: PurchaseHistory | None,
) -> BuyPlan:
    """Rank the needs, choose compatible counters, then order for purchase."""
    if len({player.hero_id for player in state.players}) != 12:
        raise ValueError("Expected twelve distinct draft heroes")
    if state.time_s != 0:
        raise ValueError("Buy plans require a draft")
    if history and history.window_end >= state.start_time:
        raise ValueError("Purchase history must end before the draft")
    ranked = rank_threats(state, hero_id, priors)
    missing = []
    warnings = []

    def name(key: int) -> str:
        hero = assets.heroes.by_id.get(key)
        return hero.name if hero else f"Hero {key}"

    reviewed = {}
    for threat in ranked:
        traits = hero_traits(assets, threat.hero_id, warnings)
        if traits is None:
            missing.append(threat.hero_id)
            warnings.append(f"No reviewed traits for {name(threat.hero_id)}.")
            continue
        reviewed[threat.hero_id] = traits
    counts = history.by_hero.get(hero_id, {}) if history else {}
    best = max(
        (n for key, n in counts.items() if _sold(assets.items.by_id.get(key))),
        default=0,
    )
    if hero_traits(assets, hero_id, warnings) is None:
        warnings.append(
            f"No current review for {name(hero_id)}. The plan relies on past purchases."
        )
    if best < 20:
        return BuyPlan(
            (),
            tuple(missing),
            tuple(warnings),
            f"Cannot verify item fit for {name(hero_id)}.",
            "insufficient_evidence",
            (),
        )
    votes = _votes(ranked, reviewed)
    full_control = [
        key for key, traits in reviewed.items() if CONTROL & traits - SECONDARY_CONTROL
    ]
    weights = {
        k: w
        for k, group in votes.items()
        if (w := sum(group.values())) >= THRESHOLDS[k]
        or (k == "Control" and len(full_control) >= 5)
    }
    needs = {k: [t for t in ranked if t.hero_id in votes[k]] for k in weights}
    candidates = _candidates(assets, counts, best, needs, weights, reviewed, votes)
    chosen = []
    covered = set()
    used_components = set()
    ranking = sorted(candidates, key=lambda c: (-c[0], -c[1], c[4].id))
    for last_resort, choice in product((False, True), ranking):
        _, _, need, option, item, targets = choice
        if need in covered:
            continue
        # Beside Healbane, Decay pays for healing reduction twice. Use a shared
        # item for one need only when nothing else answers it.
        if item.id in SHARED and SHARED_NEEDS & covered and not last_resort:
            continue
        targets, addresses, reason = _explain(
            need, option, targets, needs, covered, reviewed, assets, ranked
        )
        components = tuple(
            assets.items.by_id[k]
            for k in assets.components.get(item.id, ())
            if _sold(assets.items.by_id.get(k))
            and assets.items.by_id[k].cost < item.cost
        )
        timing = {1: "Lane", 2: "Early fights", 3: "Midgame", 4: "Late fights"}[
            item.tier
        ]
        # Two upgrades may coexist, but a single Grit can't pay for both.
        separate = any(c.id in used_components for c in components)
        if separate:
            components = ()
        used_components.update(c.id for c in components)
        chosen.append(
            Purchase(
                item=item,
                tag=option.tag,
                mode=option.mode,
                timing=timing,
                reason=reason + ".",
                enemy_ids=tuple(t.hero_id for t in targets),
                components=components,
                buy_separately=separate,
                needs=tuple(sorted(addresses)),
                effects=item_reasons(item.id, assets.item_effects[item.id]),
            )
        )
        covered.update(addresses)
        if len(chosen) == 5:
            break
    chosen.sort(key=lambda entry: entry.item.cost)
    supported = {candidate[2] for candidate in ranking}
    skipped = []
    for need, group in votes.items():
        if not group or need in covered:
            continue
        if need not in weights:
            reason = "below_threshold"
        elif need not in supported:
            reason = "no_supported_item"
        else:
            reason = "plan_full"
        skipped.append(
            SkippedNeed(
                need=need,
                enemy_ids=tuple(group),
                score=round(sum(group.values()), 3),
                threshold=THRESHOLDS[need],
                reason=reason,
            )
        )
    status = "insufficient_evidence"
    if chosen:
        status = "ready"
        summary = "Situational buys based on the draft and past purchases. Keep your core build."
    elif missing:
        summary = "No supported counter buy for the reviewed enemies."
    elif weights:
        summary = "No well-supported counter purchase for this hero."
    else:
        status = "no_special_purchases"
        summary = "No special counter purchase needed. Follow your usual build."
    return BuyPlan(
        tuple(chosen), tuple(missing), tuple(warnings), summary, status, tuple(skipped)
    )
