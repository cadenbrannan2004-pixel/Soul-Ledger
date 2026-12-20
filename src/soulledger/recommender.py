"""Buyer-facing reasons from the shop tooltip, keyed by stable upgrade ID."""

from dataclasses import dataclass
from enum import StrEnum

from soulledger.assets import GameAssets, ItemEffect, property_number


class Tag(StrEnum):
    ANTI_TANK = "Anti-tank"
    SLOW = "Movement slow"
    REVEAL = "Reveal"
    ANTI_HEAL = "Anti-heal"
    SILENCE = "Silence or curse"
    DISARM = "Disarm"
    MOBILITY_LOCK = "Mobility lock"
    BULLET_DEFENSE = "Bullet defense"
    CC_IMMUNITY = "CC immunity"
    ABILITY_DEFENSE = "Ability defense"
    DAMAGE_REDUCTION = "Enemy damage reduction"
    ANTI_AIR = "Anti-air"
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
    "DeflectionPercent": Tag.BULLET_DEFENSE,
    "BulletDamageReflectedPct": Tag.BULLET_DEFENSE,
    "EvasionWhileSliding": Tag.BULLET_DEFENSE,
    "SpellParryDuration": Tag.ABILITY_DEFENSE,
    "SpiritDamageReductionProc": Tag.ABILITY_DEFENSE,
    "BulletResist": Tag.BULLET_DEFENSE,
    "BuffBulletResist": Tag.BULLET_DEFENSE,
    "BulletResistBelowThreshold": Tag.BULLET_DEFENSE,
    "BulletResistPerStack": Tag.BULLET_DEFENSE,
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
    3729138568: Override(
        "Celestial Blessing",
        "cleanse that replenishes your allies",
        (Tag.CLEANSE,),
        "active",
        "The owner confirms the global ally cleanse also cleanses the buyer.",
    ),
    2108215830: Override(
        "Heroic Aura",
        "bullet resist to nearby friendly units",
        (Tag.BULLET_DEFENSE,),
        "passive",
        "The owner confirms buyer protection but believes only the buyer benefits. The tooltip says nearby friendly units.",
    ),
    2319629810: Override(
        "Shadow Strike",
        "steal bullet and spirit resistance",
        (Tag.BULLET_DEFENSE, Tag.SPIRIT_RESIST),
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


def _enemy_damage(text: str, stats: dict[str, str | None]) -> str | None:
    """Distinguish weakening an opponent from paying a damage cost yourself."""
    if property_number(stats.get("FireRateSlow")) > 0 and (
        "their fire rate" in text or ("enemies'" in text and "fire rate" in text)
    ):
        return "FireRateSlow"
    # Focus Lens shows the penalty in its enemy-targeted stats but omits it
    # from the prose. Ignore an incidental mention of an enemy in a self cost.
    if (
        "target an enemy" in text
        and property_number(stats.get("TechPowerReduction")) < 0
    ):
        return "TechPowerReduction"
    if (
        "target's outgoing spirit damage" in text
        and property_number(stats.get("TechDamageReduction")) < 0
    ):
        return "TechDamageReduction"
    if property_number(stats.get("OutgoingDamagePenaltyPercent")) < 0 and (
        "enemy's damage output" in text or "target's outgoing damage" in text
    ):
        return "OutgoingDamagePenaltyPercent"
    return None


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
        if key in _GAINS and property_number(value) > 0:
            yield _GAINS[key], key
        elif key in ("HealAmpReceivePenaltyPercent", "HealAmpRegenPenaltyPercent"):
            # A negative value alone also matches the buyer's Cheat Death penalty.
            if hostile and property_number(value) < 0:
                yield Tag.ANTI_HEAL, key
        elif hostile and key == "StatusEffectEMP":
            yield Tag.SILENCE, key
        elif hostile and key == "StatusEffectDisarmed":
            yield Tag.DISARM, key
    # Health scaling and resistance bypass work against different defenses.
    # Preserve the actual mechanism for the ranker.
    for key in (
        "DotHealthPercent",
        "CurrentHealthDamage",
        "MaxHealthPercentAsDPS",
        "HealthStealPctHero",
        "HealthPctDamage",
    ):
        if property_number(stats.get(key)) > 0 and (
            hostile or "ignores spirit resistance" in text
        ):
            yield Tag.ANTI_TANK, key
    if (
        "ignoring their bullet resistance" in text
        and property_number(stats.get("ProcChance")) > 0
    ):
        yield Tag.ANTI_TANK, "bypasses bullet resistance"
    if "steal bullet and spirit resistance" in text or "steals spirit resist" in text:
        yield Tag.ANTI_TANK, "resistance theft"
    if "revealed through walls" in text and hostile:
        yield Tag.REVEAL, "track wounded enemies through walls"
    if "mystic slow effects" in text or "slowing targets" in text:
        yield Tag.SLOW, "applies a slow"
    if hostile or "landing a headshot" in text:
        for key in (
            "BulletArmorReduction",
            "BulletResistReduction",
            "MagicResistReduction",
            "TechArmorDamageReduction",
        ):
            if property_number(stats.get(key)) < 0:
                yield Tag.ANTI_TANK, key
    if hostile or "applies movement slow" in text:
        for key in ("SlowPercent", "MovementSpeedSlow", "MaxSlowPercent"):
            if property_number(stats.get(key)) > 0:
                yield Tag.SLOW, key
    if hostile:
        if evidence := _enemy_damage(text, stats):
            yield Tag.DAMAGE_REDUCTION, evidence
        if "increased against airborne targets" in text:
            yield Tag.ANTI_AIR, "longer airborne stun"
        if "pull them to the ground" in text:
            yield Tag.ANTI_AIR, "grounds the target"
    if (
        "steals spirit resist and spirit power" in text
        and property_number(stats.get("TechPowerGain")) > 0
    ):
        yield Tag.DAMAGE_REDUCTION, "steals spirit power"
    if "become immune to bullets" in text:
        yield Tag.BULLET_DEFENSE, "bullet immunity"
    if (
        "become unstoppable" in text
        or "grants you unstoppable" in text
        or "become immune to stun" in text
    ):
        yield Tag.CC_IMMUNITY, "temporary control immunity"
    if "become invulnerable" in text or "become untargetable and invincible" in text:
        yield Tag.ABILITY_DEFENSE, "temporary invulnerability"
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
    """Keep each activation mode even when the same item also grants an innate stat."""
    found = {}
    override = OVERRIDES.get(item_id)
    for effect in effects:
        for tag, evidence in _rules(effect):
            found.setdefault((tag, effect.mode), Reason(tag, effect.mode, evidence))
        if override and override.cue in effect.text.casefold():
            for tag in override.tags:
                found[tag, override.mode] = Reason(
                    tag, override.mode, override.reason, is_override=True
                )
    modes = {"innate": 0, "passive": 1, "active": 2}
    return tuple(sorted(found.values(), key=lambda r: (r.tag, modes[r.mode])))


def shop_reasons(assets: GameAssets) -> dict[int, tuple[Reason, ...]]:
    """Include every shop upgrade, even when no buyer counter is known."""
    return {
        item.id: item_reasons(item.id, assets.item_effects.get(item.id, ()))
        for item in assets.items.values()
        if item.shopable
    }
