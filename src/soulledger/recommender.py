"""Buyer-facing reasons from the shop tooltip, keyed by stable upgrade ID."""

from dataclasses import dataclass
from enum import StrEnum
from math import isfinite

from soulledger.assets import GameAssets, ItemEffect


class Tag(StrEnum):
    ANTI_HEAL = "Anti-heal"
    SILENCE = "Silence or curse"
    DISARM = "Disarm"
    MOBILITY_LOCK = "Mobility lock"
    BULLET_RESIST = "Bullet resist"
    SPIRIT_RESIST = "Spirit resist"
    MELEE_RESIST = "Melee resist"
    SLOW_RESIST = "Slow resist"
    DEBUFF_RESIST = "Debuff resist"
    CLEANSE = "Cleanse"
    BARRIER = "Barrier"


@dataclass(frozen=True)
class Reason:
    tag: Tag
    mode: str
    evidence: str
    is_override: bool = False


# Only player-facing gains. Neither resistance shred nor NPC armor belongs here.
_GAINS = {
    "BulletResist": Tag.BULLET_RESIST,
    "BuffBulletResist": Tag.BULLET_RESIST,
    "BulletResistBelowThreshold": Tag.BULLET_RESIST,
    "BulletResistPerStack": Tag.BULLET_RESIST,
    "TechResist": Tag.SPIRIT_RESIST,
    "BuffTechResist": Tag.SPIRIT_RESIST,
    "TechResistBelowThreshold": Tag.SPIRIT_RESIST,
    "TechArmorGain": Tag.SPIRIT_RESIST,
    "MeleeResistPercent": Tag.MELEE_RESIST,
    "SlowResistancePercent": Tag.SLOW_RESIST,
    "StatusResistancePercent": Tag.DEBUFF_RESIST,
    "InnateStatusResistancePercent": Tag.DEBUFF_RESIST,
    "FervorStatusResistancePercent": Tag.DEBUFF_RESIST,
    "CombatBarrier": Tag.BARRIER,
    "GuardianWardCombatBarrier": Tag.BARRIER,
    "VexBarrierCombatBarrier": Tag.BARRIER,
}


@dataclass(frozen=True)
class Override:
    name: str
    cue: str
    tags: tuple[Tag, ...]
    mode: str
    reason: str


# Require the original mechanic as well as the ID so a rework can retire a rule.
OVERRIDES = {
    2319629810: Override(
        "Shadow Strike",
        "steal bullet and spirit resistance",
        (Tag.BULLET_RESIST, Tag.SPIRIT_RESIST),
        "passive",
        "A melee hit from stamina stealth steals both resists. The tooltip says active, but activation is passive.",
    ),
    1152158042: Override(
        "Vortex Web",
        "applying slowing hex",
        (Tag.MOBILITY_LOCK,),
        "active",
        "The active applies Slowing Hex, which locks movement abilities and items.",
    ),
}


def _number(value: str | None) -> float:
    try:
        number = float(value or 0)
    except ValueError:
        return 0
    return number if isfinite(number) else 0


def _rules(effect: ItemEffect):
    text = effect.text.casefold()
    stats = effect.properties
    # Buyer protection includes explicitly self-castable friendly buffs.
    friendly = any(word in text for word in ("friendly", "allies", "an ally", "allied"))
    if friendly and "self" not in text and "you and" not in text:
        return
    hostile = any(
        word in text for word in ("enemy", "enemies", "target", "their", "victim")
    )
    for key, value in stats.items():
        if key in _GAINS and _number(value) > 0:
            yield _GAINS[key], key
        elif key in ("HealAmpReceivePenaltyPercent", "HealAmpRegenPenaltyPercent"):
            # A negative value alone also matches the buyer's Cheat Death penalty.
            if hostile and _number(value) < 0:
                yield Tag.ANTI_HEAL, key
        elif hostile and key == "StatusEffectEMP":
            yield Tag.SILENCE, key
        elif hostile and key == "StatusEffectDisarmed":
            yield Tag.DISARM, key
    if "prevents stamina usage and healing effects on enemies" in text:
        yield Tag.ANTI_HEAL, "blocks enemy healing"
        yield Tag.MOBILITY_LOCK, "blocks enemy stamina"
    if "silences their movement-based" in text:
        yield Tag.MOBILITY_LOCK, "silences movement skills"
    if "you are immune to slows" in text:
        yield Tag.SLOW_RESIST, "slow immunity in flight"
    if any(
        cue in text
        for cue in (
            "remove all non-stun debuffs",
            "purge all non-ultimate negative effects",
            "automatically cleansed",
        )
    ):
        yield Tag.CLEANSE, "removes debuffs"


def item_reasons(item_id: int, effects: tuple[ItemEffect, ...]) -> tuple[Reason, ...]:
    """One reason per tag, preferring an innate benefit to a triggered bonus."""
    found = {}
    override = OVERRIDES.get(item_id)
    for effect in effects:
        for tag, evidence in _rules(effect):
            if tag not in found or effect.mode == "innate":
                found[tag] = Reason(tag, effect.mode, evidence)
        if override and override.cue in effect.text.casefold():
            for tag in override.tags:
                found[tag] = Reason(
                    tag, override.mode, override.reason, is_override=True
                )
    return tuple(found[tag] for tag in sorted(found))


def shop_reasons(assets: GameAssets) -> dict[int, tuple[Reason, ...]]:
    """Include every shop upgrade, even when no buyer counter is known."""
    return {
        item.id: item_reasons(item.id, assets.item_effects.get(item.id, ()))
        for item in assets.items.values()
        if item.shopable
    }
