"""Situational purchases for hero select, independent of community builds."""

from dataclasses import dataclass
from math import sqrt

from soulledger.analytics import PurchaseHistory
from soulledger.assets import GameAssets, Item, property_number
from soulledger.features import Priors
from soulledger.recommender import Tag, item_reasons
from soulledger.threats import Threat, rank_threats
from soulledger.timeline import MatchState
from soulledger.traits import hero_traits


@dataclass(frozen=True)
class Purchase:
    item: Item
    tag: Tag
    mode: str
    when: str
    reason: str
    enemy_ids: tuple[int, ...]
    components: tuple[Item, ...]


@dataclass(frozen=True)
class BuyPlan:
    purchases: tuple[Purchase, ...]
    missing_traits: tuple[int, ...]
    warnings: tuple[str, ...]
    summary: str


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
            "Activate ahead of control from {names}, before you get stunned",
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
            "Hit {names} with close gunfire to track the wound through walls",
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
            673001892,
            Tag.ANTI_TANK,
            "passive",
            "ProcChance",
            50,
            "Pierce bullet resistance if {names} stack it",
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
            "Slow {names} before an escape and lock movement abilities",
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

# One flyer or stealth hero has a distinct answer. Common damage types
# require concentration before spending a slot.
THRESHOLDS = {
    "Gun": 2,
    "Spirit": 4,
    "Melee": 2,
    "Healing": 2,
    "Control": 3,
    "Tank": 2,
    "Mobile": 2,
    "Flight": 1,
    "Stealth": 1,
}
CONTROL = {"Stun", "Root", "Sleep", "Silence"}


def _strength(assets: GameAssets, answer: Answer) -> float:
    effects = assets.item_effects.get(answer.item_id, ())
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


def _weight(targets: list[Threat], ranked: list[Threat]) -> float:
    top = ranked[0].score
    return sum(
        1
        + 0.6 * t.counters_you
        + 0.45 * (t.score == top and top > max(0, ranked[-1].score))
        for t in targets
    )


def _candidates(
    assets: GameAssets,
    counts: dict[int, int],
    best: int,
    needs: dict[str, list[Threat]],
    weights: dict[str, float],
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
            strength = _strength(assets, option)
            if not strength:
                continue
            if option.tag == Tag.CC_IMMUNITY:
                if len(needs[need]) < 4:
                    continue
                strength *= 1.45
            score = strength * (0.65 + sqrt(fit)) / (1 + 0.09 * (item.tier - 1))
            yield weight, score, need, option, item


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
    needs = {key: [] for key in ANSWERS}
    missing = []
    warnings = []

    def name(key: int) -> str:
        hero = assets.heroes.by_id.get(key)
        return hero.name if hero else f"Hero {key}"

    for threat in ranked:
        traits = hero_traits(assets, threat.hero_id)
        if traits is None:
            missing.append(threat.hero_id)
            warnings.append(f"No reviewed traits for {name(threat.hero_id)}.")
            continue
        for need, targets in needs.items():
            if need in traits or (need == "Control" and CONTROL & traits):
                targets.append(threat)
    counts = history.by_hero.get(hero_id, {}) if history else {}
    best = max(
        (n for key, n in counts.items() if _sold(assets.items.by_id.get(key))),
        default=0,
    )
    buyer_known = hero_traits(assets, hero_id) is not None
    if best < 20 or not buyer_known:
        if not buyer_known:
            missing.append(hero_id)
            warnings.append(f"No reviewed traits for {name(hero_id)}.")
        return BuyPlan(
            (),
            tuple(missing),
            tuple(warnings),
            f"Cannot verify item fit for {name(hero_id)}.",
        )
    weights = {
        k: w
        for k, group in needs.items()
        if (w := _weight(group, ranked)) >= THRESHOLDS[k]
    }
    candidates = _candidates(assets, counts, best, needs, weights)
    chosen = []
    covered = set()
    used_components = set()
    for _, _, need, option, item in sorted(
        candidates, key=lambda c: (-c[0], -c[1], c[4].id)
    ):
        # A bleed or Decay can answer both high health and healing. Avoid
        # adding a second anti-heal item when the first choice already covers it.
        addresses = (
            {"Tank", "Healing"} if item.id in (3696726732, 3144988365) else {need}
        )
        if addresses & covered:
            continue
        targets = needs[need]
        names = " or ".join(name(t.hero_id) for t in targets[:2])
        components = tuple(
            assets.items.by_id[k]
            for k in assets.components.get(item.id, ())
            if _sold(assets.items.by_id.get(k))
            and assets.items.by_id[k].cost < item.cost
        )
        # Don't plan to spend the same component twice (e.g. two Grit upgrades).
        if any(c.id in used_components for c in components):
            continue
        used_components.update(c.id for c in components)
        when = {1: "Lane", 2: "Early fights", 3: "Midgame", 4: "Late fights"}[item.tier]
        if components:
            when += ", build from " + " and ".join(c.name for c in components)
        chosen.append(
            Purchase(
                item,
                option.tag,
                option.mode,
                when,
                option.action.format(names=names) + ".",
                tuple(t.hero_id for t in targets),
                components,
            )
        )
        covered.update(addresses)
        if len(chosen) == 5:
            break
    chosen.sort(key=lambda entry: entry.item.cost)
    if chosen:
        summary = "Situational buys based on the draft and past purchases. Keep your core build."
    elif missing:
        summary = "No supported counter buy for the reviewed enemies."
    elif weights:
        summary = "No well-supported counter purchase for this hero."
    else:
        summary = "No special counter purchase needed. Follow your usual build."
    return BuyPlan(tuple(chosen), tuple(missing), tuple(warnings), summary)
