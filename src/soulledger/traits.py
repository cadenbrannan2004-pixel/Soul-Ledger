"""Reviewed signature abilities and draft tendencies, never a live build inference."""

import hashlib
import json
import re
from dataclasses import dataclass

from soulledger.assets import Ability, GameAssets, kit_version, property_number
from soulledger.recommender import Tag


@dataclass(frozen=True)
class Review:
    name: str
    version: str  # Full kit, including numbers.
    mechanics: str  # Same structure and rule evidence after balance edits.
    damage: str
    additions: tuple[str, ...]
    games: int
    # Median shares of hero damage by source, not resistance type.
    mix: tuple[int, int, int]
    judgment: str


REVIEWS = {
    1: Review(
        "Infernus",
        "fd6b0d0700688f65",
        "a7f145ffa3789924",
        "Spirit",
        ("Mobile",),
        29,
        (22, 75, 1),
        "Afterburn rewards repeated hits with spirit burn. Flame Dash escapes or engages.",
    ),
    2: Review(
        "Seven",
        "b98946d8e2db4ba8",
        "0adb5eef756d696e",
        "Spirit",
        (),
        24,
        (18, 80, 1),
        "Lightning Ball and Storm Cloud sustain area damage. Power Surge adds shock to bullets.",
    ),
    3: Review(
        "Vindicta",
        "9b9c6459a2f32d81",
        "79c9ac09db3d8410",
        "Mixed",
        (),
        21,
        (40, 55, 1),
        "Flight boosts shots with spirit damage. Assassinate and sustained fire both matter.",
    ),
    4: Review(
        "Lady Geist",
        "bbe16ce94ac43aab",
        "116674c67bd0a5ee",
        "Spirit",
        (),
        31,
        (7, 77, 1),
        "Essence Bomb and Malice supply repeated casts. Life Drain provides sustain. Soul Exchange swaps health.",
    ),
    6: Review(
        "Abrams",
        "b29b6a46cc48781f",
        "e1829e9f55e7d8a1",
        "Melee",
        ("Tank",),
        27,
        (18, 25, 49),
        "Shoulder Charge sets up punches. Infernal Resilience regenerates incoming damage.",
    ),
    7: Review(
        "Wraith",
        "50eabaf2c1779059",
        "09db0bcaba4f2c47",
        "Gun",
        ("Mobile",),
        24,
        (42, 57, 1),
        "Full Auto and weapon hits fuel Card Trick. Project Mind is a direct escape.",
    ),
    8: Review(
        "McGinnis",
        "9f7434ec8d81d4ea",
        "7716fcd91afa781f",
        "Spirit",
        (),
        21,
        (17, 81, 1),
        "Mini Turret and Heavy Barrage support a caster default despite possible gun builds.",
    ),
    10: Review(
        "Paradox",
        "9c3eb3017d0d342f",
        "092f9ab1a4c71edb",
        "Mixed",
        (),
        25,
        (30, 67, 1),
        "Kinetic Carbine scales with weapon damage but deals spirit damage. Swap is displacement.",
    ),
    11: Review(
        "Dynamo",
        "ba999e029a53c3dc",
        "38f907213825418c",
        "Mixed",
        (),
        22,
        (20, 70, 4),
        "Singularity and Kinetic Pulse threaten control first. Low gun share alone cannot establish a damage carry.",
    ),
    12: Review(
        "Kelvin",
        "92a26209c81e1d0b",
        "e402c1a2a3bc51d6",
        "Mixed",
        (),
        26,
        (12, 80, 3),
        "Arctic Beam and Frost Grenade mix damage with support. Ice Path creates temporary terrain.",
    ),
    13: Review(
        "Haze",
        "d49c0f2da2b56055",
        "a784479f03b81b8f",
        "Gun",
        (),
        23,
        (79, 19, 1),
        "Fixation and Bullet Dance amplify gunfire. Smoke Bomb hides her before engagement.",
    ),
    14: Review(
        "Holliday",
        "34d11553b29515f8",
        "f802759099a8a838",
        "Gun",
        (),
        23,
        (53, 43, 3),
        "Crackshot rewards headshots. Bounce Pad can launch anyone and is not sustained flight.",
    ),
    15: Review(
        "Bebop",
        "c76c818986ecb456",
        "49cbcde3ed1b69c1",
        "Spirit",
        (),
        22,
        (14, 74, 12),
        "Sticky Bomb and Hyper Beam outweigh the melee uppercut.",
    ),
    16: Review(
        "Calico",
        "6516e61f6523e695",
        "41edc6435678c2c0",
        "Mixed",
        ("Mobile",),
        26,
        (20, 49, 22),
        "Leaping Slash mixes melee with Gloom Bombs. Ava hides the minimap icon only. Slash heals a small amount.",
    ),
    17: Review(
        "Grey Talon",
        "ec68286bc310399c",
        "1733ef60b5f5d1a4",
        "Spirit",
        (),
        23,
        (21, 72, 1),
        "Charged Shot and Guided Owl complement a short multishot window. Spirit Snare curses.",
    ),
    18: Review(
        "Mo & Krill",
        "e957d58cd6b99098",
        "e5e30636d073ec35",
        "Spirit",
        ("Tank",),
        24,
        (12, 80, 3),
        "Scorn and Combo pair sustain with ability damage. Burrow adds armor and Combo can permanently grow health.",
    ),
    19: Review(
        "Shiv",
        "b544391a0969929e",
        "664d83f600728ad6",
        "Spirit",
        ("Tank", "Mobile"),
        27,
        (13, 79, 3),
        "Serrated Knives bleed and Slice and Dice dashes. Bloodletting defers and clears damage.",
    ),
    20: Review(
        "Ivy",
        "cfc294ab99ed3bb6",
        "85b9ca60d2e364d8",
        "Mixed",
        (),
        22,
        (36, 60, 3),
        "Air Drop and Stone Form provide utility. Replication needs a healing source and Stone Form heals briefly.",
    ),
    25: Review(
        "Warden",
        "0542963a19e8d8c5",
        "f5c2f5cb3dc4e5a1",
        "Mixed",
        ("Tank",),
        27,
        (46, 47, 3),
        "Willpower and Last Stand supply protection and sustain alongside weapon fire.",
    ),
    27: Review(
        "Yamato",
        "4a77e6d159f71ffd",
        "3fb65b296d616608",
        "Spirit",
        ("Mobile",),
        22,
        (13, 70, 18),
        "Power Slash and Crimson Slash complement Flying Slash pursuit. A small hit heal and kill resets are conditional.",
    ),
    31: Review(
        "Lash",
        "5e96f5c264e9ae07",
        "f528ccfaf30f7455",
        "Spirit",
        ("Mobile",),
        27,
        (11, 81, 3),
        "Grapple resets aerial movement for Ground Strike. Flog healing needs targets. Brief dives differ from hovering.",
    ),
    35: Review(
        "Viscous",
        "48194b5c7100de52",
        "0006ceb3245c9137",
        "Mixed",
        ("Tank",),
        21,
        (12, 67, 18),
        "Puddle Punch deals melee damage. Goo Ball grants both resists. The Cube protects a single target briefly.",
    ),
    50: Review(
        "Pocket",
        "1ddcb4480faf697c",
        "4c2ab031a04bd17a",
        "Spirit",
        ("Mobile",),
        24,
        (14, 80, 3),
        "Barrage and Affliction pressure groups. Flying Cloak enables teleporting.",
    ),
    52: Review(
        "Mirage",
        "f41e64ca7e1a2071",
        "d7908851133ed7ee",
        "Mixed",
        ("Mobile",),
        30,
        (30, 64, 2),
        "Djinn’s Mark mixes shot buildup and ability damage. Dust Devil moves him and briefly lifts enemies. Traveler lists ways to stop him.",
    ),
    58: Review(
        "Vyper",
        "b4f71626213865ab",
        "b640fac6426e13b1",
        "Gun",
        ("Mobile",),
        31,
        (53, 46, 1),
        "Slither extends slides while shooting. Slows can hinder pursuit even if ability locks miss slides.",
    ),
    60: Review(
        "Sinclair",
        "7cf62a3d39e7ee13",
        "e396af398a2be5e0",
        "Spirit",
        ("Mobile",),
        25,
        (14, 84, 1),
        "Vexing Bolt gains a second caster. Spectral Assistant allows swaps. Copied ultimates are unknown.",
    ),
    63: Review(
        "Mina",
        "b81659e32134c34e",
        "0d64c4b2ddb0a4e1",
        "Spirit",
        ("Mobile",),
        28,
        (12, 85, 1),
        "Love Bites adds spirit bursts. Sanguine Retreat provides a brief recast escape.",
    ),
    64: Review(
        "Drifter",
        "a52c6e9ce1a2e11b",
        "e96cfc9fc4c72d97",
        "Mixed",
        ("Mobile",),
        28,
        (30, 41, 24),
        "Rend mixes melee and spirit. Stalker’s Mark closes gaps. Eternal Night limits vision without invisibility.",
    ),
    65: Review(
        "Venator",
        "43beb30e3c597610",
        "3b556ec234e76f2e",
        "Gun",
        (),
        29,
        (68, 4, 8),
        "Gutshot and Ira Domini deal weapon damage. The final stake also deals pure damage.",
    ),
    66: Review(
        "Victor",
        "38dd4d57a34b61c3",
        "b036e144a8071538",
        "Spirit",
        ("Tank",),
        24,
        (14, 81, 4),
        "Aura of Suffering and Pain Battery deal spirit damage. Reanimation gives him another health pool.",
    ),
    67: Review(
        "Paige",
        "218d41f48c06c85c",
        "0a5ad6737c9d6e64",
        "Mixed",
        (),
        26,
        (17, 77, 2),
        "Bookwyrm deals spirit damage but Plot Armor and Rallying Charge support allies. The long-range heal is conditional.",
    ),
    69: Review(
        "The Doorman",
        "103f606b8a5017bb",
        "9c7e6a4179b3b724",
        "Spirit",
        (),
        25,
        (17, 76, 5),
        "Call Bell and Luggage Cart supply spirit damage. Doorway is shared terrain.",
    ),
    72: Review(
        "Billy",
        "50a779cf4a52f91d",
        "cbc6c621930722fb",
        "Melee",
        (),
        26,
        (20, 34, 42),
        "Bashdown and Blasted reward punches. Chain Gang limits movement.",
    ),
    76: Review(
        "Graves",
        "340af8748d2982bd",
        "b91dd91334acf567",
        "Spirit",
        (),
        27,
        (14, 81, 3),
        "Deadheads repeatedly deal spirit damage and Grasping Hands controls space.",
    ),
    77: Review(
        "Apollo",
        "90fcae79f9dc9ccb",
        "633879035c862cbd",
        "Spirit",
        ("Mobile",),
        27,
        (7, 88, 2),
        "Flawless Advance lunges scale with spirit. Riposte provides another dash.",
    ),
    78: Review(
        "Deadman Danny",
        "c899c3f146c80894",
        "f12e9cefd048146b",
        "Mixed",
        (),
        23,
        (37, 62, 0),
        "Jettison Fuel mixes weapon and spirit damage. Chimera’s failed dive can stun its user.",
    ),
    79: Review(
        "Rem",
        "9a19c82e4f38a3f3",
        "deb1806bdc0ce16a",
        "Mixed",
        (),
        23,
        (15, 78, 3),
        "Tag Along and Lil Helpers focus on support. Naptime causes sleep.",
    ),
    80: Review(
        "Silver",
        "4d7daf52759b8c0f",
        "6fc8326296b0621a",
        "Gun",
        ("Tank",),
        24,
        (55, 16, 29),
        "Slam Fire empowers shots. Lycan Curse gives max health and shifts her toward melee.",
    ),
    81: Review(
        "Celeste",
        "8033a05d681d4978",
        "4ff34550f3310ba5",
        "Spirit",
        (),
        28,
        (14, 81, 2),
        "Light Eater and Radiant Daggers deal spirit damage. Dazzling Trick silences on barrier break.",
    ),
    84: Review(
        "Rat King",
        "2ec7c46a3fb5f992",
        "0c9e16c1f81a6f56",
        "Gun",
        ("Tank",),
        28,
        (80, 13, 4),
        "Scrap Grenade deals bullet damage. Royal Pestments scales with max health and deflects shots.",
    ),
    85: Review(
        "Solomon",
        "b91532eea85f3608",
        "a80081327c059f6d",
        "Spirit",
        (),
        25,
        (8, 89, 1),
        "Setup Bishop and Rook Battery deal spirit damage. Develop Queen has a stun property but lacks base text.",
    ),
    86: Review(
        "Violet",
        "13594b27fd8348be",
        "02daad259ba7001e",
        "Spirit",
        (),
        21,
        (19, 78, 1),
        "Flow State and Still Life deal spirit damage. Abstract Landscape punishes leaving.",
    ),
    87: Review(
        "Nurse Harrow",
        "5b072038d492ad62",
        "503476188fd4b8b9",
        "Mixed",
        (),
        31,
        (28, 68, 2),
        "Healing Needles and Wretched Vapors support allies. Leech Therapy adds spirit damage.",
    ),
    88: Review(
        "Baba",
        "5b484ad88ddcb86d",
        "08c0e1d7c10f68ea",
        "Spirit",
        ("Mobile",),
        27,
        (5, 74, 17),
        "Threadsap deals spirit damage. Granny Long Legs adds speed and jump height. Brew can roll silence.",
    ),
}


def evidence(kit: tuple[Ability, ...]) -> dict[str, str]:
    """Positive mechanics only. E.g. Traveler lists CC that interrupts the caster."""
    result = {}
    for ability in kit:
        text = ability.text.casefold()
        stats = ability.properties
        if (
            property_number(stats.get("StunDuration")) >= 0.75
            and "stun" in text
            or any(
                cue in text
                for cue in (
                    "stunning them",
                    "applying stun , and pulling",
                    "lifted and stunned",
                    "pulling , and applying stun",
                    "stuns enemies on impact",
                )
            )
        ):
            # Half votes: Viscous stuns for 0.5s and Victor only after dying.
            if 0 < property_number(stats.get("StunDuration")) < 0.75:
                result["Brief stun"] = ability.name
            elif "after taking lethal damage" in text:
                result["Stun after death"] = ability.name
            else:
                result["Stun"] = ability.name
        # Require an outgoing disable, not a similarly named animation,
        # a friendly tether, or the caster's own lift on a movement skill.
        for trait, stat, cue in (
            ("Lift", "LiftDuration", "lift an enemy hero"),
            ("Hex", "HexDuration", "hex"),
            ("Petrify", "PetrifyDuration", "petrify"),
            ("Chain", "AbilityDuration", "chained enemies"),
            ("Tether", "ChainDuration", "tethers enemies"),
            ("Fear", "DebuffDuration", "flee in fear"),
            ("Time stop", "DebuffDuration", "stuck in slow motion"),
            ("Banish", "AbilityDuration", "baroness hotel"),
            ("Disarm", "AbilityDuration", "disarms enemies"),
            ("Movement lock", "DebuffDuration", "preventing movement abilities"),
            ("Hook", "RestrictionDuration", "reeling them in"),
            ("Grab", "StunDuration", "grab an enemy"),
            # The wiki lists both as triggers (docs/INTERACTIONS.md).
            ("Brief lift", "EnemyLiftDuration", "lifting them up in the air"),
            ("Swap", "SwapTime", "swaps your position with the target enemy"),
        ):
            if property_number(stats.get(stat)) > 0 and cue in text:
                result[trait] = ability.name
        if "silence enemies within" in text or "silences enemies for" in text:
            result["Upgraded silence"] = ability.name
        if property_number(stats.get("SleepDuration")) > 0 and "sleep" in text:
            result["Sleep"] = ability.name
        if (
            property_number(stats.get("ImmobilizeDuration")) >= 1
            and "immobiliz" in text
        ):
            result["Root"] = ability.name
        if (
            any(
                cue in text
                for cue in (
                    "applying silence",
                    "silences nearby enemies",
                    "silences, disarms",
                )
            )
            or property_number(stats.get("SilenceDuration")) > 0
            and "silence" in text
        ):
            result["Silence"] = ability.name
        if (
            "becoming invisible" in text
            and property_number(stats.get("InvisFadeToDuration")) > 0
        ):
            result["Stealth"] = ability.name
        if any(
            cue in text
            for cue in (
                "into the air and fly",
                "allowing you to glide",
                "take flight with",
                "mantle to fly",
            )
        ):
            result["Flight"] = ability.name
        # Sustained, repeatable or team healing. Exclude low flat hit heals,
        # conditional kills and the many references to an opponent's health.
        if any(
            property_number(stats.get(k)) >= threshold
            for k, threshold in (
                ("HealingPerSecond", 25),
                ("ExternalBonusHealthRegen", 25),
                ("BonusHealthRegen", 60),
                ("HealRegen", 20),
                ("LifeDrainHealthMult", 75),
                ("HealingFactor", 50),
                ("DamageHealMult", 1),
                ("TotalHealthRegen", 80),
                ("HealthStealPctHero", 50),
            )
        ) and any(cue in text for cue in ("heal", "regeneration")):
            result["Healing"] = ability.name
    return result


# Compare scalar properties and standalone tooltip numbers only. A number
# embedded in an identifier, a new unit or an unfamiliar format stays literal.
_NUMBER = re.compile(
    r"(?<![\w.])([+-]?)([0-9]+(?:\.[0-9]+)?|\.[0-9]+)([ms%]?)(?!\w|\.[0-9])"
)


def _magnitude(match: re.Match, *, duration: bool) -> tuple:
    sign, digits, unit = match.groups()
    value = float(digits)
    # Keep zero and direction distinct. A zero may switch off a mechanic.
    if value == 0:
        return (match[0],)
    # Control, stealth, flight and healing rules often check only presence.
    # Protect the shortest reviewed lift (0.2s) and the brief/full stun
    # boundary (0.75s).
    if duration and unit in ("", "s"):
        if value < 0.2:
            return (match[0],)
        return (sign, unit, "brief" if value < 0.75 else "full")
    return (sign, unit)


def _wording(text: str, timed: bool) -> list:
    parts = []
    end = 0
    for match in _NUMBER.finditer(text):
        parts.extend((text[end : match.start()], _magnitude(match, duration=timed)))
        end = match.end()
    return [*parts, text[end:]]


def mechanics_version(kit: tuple[Ability, ...]) -> str:
    """Pin each ability's rules and structure independently of balance values."""
    rows = []
    for ability in kit:
        rules = evidence((ability,))
        timed = bool(TIMED & rules.keys())
        properties = {}
        for key, raw in ability.properties.items():
            value = _NUMBER.fullmatch(raw)
            if not value:
                properties[key] = raw
            elif (
                key == "AbilityCooldownBetweenCharge"
                and not value[3]
                and (float(raw) == -1 or float(raw) >= 0)
            ):
                # The API uses both -1 and 0 for this timing field.
                properties[key] = ("charge delay",)
            else:
                duration = timed and key.endswith(("Duration", "Time"))
                properties[key] = _magnitude(value, duration=duration)
        rows.append(
            (
                ability.key,
                ability.name,
                _wording(ability.text, timed),
                properties,
                rules,
            )
        )
    return hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()[:16]


def hero_traits(
    assets: GameAssets, hero_id: int, warnings: list[str] | None = None
) -> frozenset[str] | None:
    hero = assets.heroes.by_id.get(hero_id)
    review = REVIEWS.get(hero_id)
    kit = assets.kits.get(hero_id, ())
    if not hero or not review or hero.name != review.name or len(kit) != 4:
        return None
    if kit_version(kit) != review.version:
        if mechanics_version(kit) != review.mechanics:
            return None
        if warnings is not None:
            warnings.append(
                f"Numbers for {hero.name} changed since the review. Advice may be slightly off."
            )
    return frozenset([review.damage, *review.additions, *evidence(kit)])


# Partial votes are upgrade-dependent, conditional, brief, or restrict movement only.
SECONDARY_CONTROL = {
    "Upgraded silence",
    "Grab",
    "Hook",
    "Movement lock",
    "Brief lift",
    "Swap",
    "Brief stun",
    "Stun after death",
}
CONTROL = {
    "Stun",
    "Root",
    "Sleep",
    "Silence",
    "Lift",
    "Hex",
    "Petrify",
    "Chain",
    "Tether",
    "Fear",
    "Time stop",
    "Banish",
    "Disarm",
} | SECONDARY_CONTROL
# Effects whose rules pass at any positive duration, so a near-zero one would
# keep the trait while removing the effect.
TIMED = CONTROL | {"Stealth", "Flight", "Healing"}
# Heroes whose control a protection misses. The trigger lists on these pages decide,
# read December 19, 2026 and recorded in docs/INTERACTIONS.md:
# https://deadlock.wiki/Debuff_Reducer, https://deadlock.wiki/Reactive_Barrier,
# https://deadlock.wiki/Indomitable and https://deadlock.wiki/Unstoppable.
# They list every other control hero.
CONTROL_GAPS = {
    # Dynamo's Singularity, Apollo's Itani Lo Sahn, and the pull of Bebop's
    # Grapple Arm. The wiki shortens only that arm's slow and upgrade debuff.
    Tag.DEBUFF_RESIST: {11, 15, 77},
    # Nurse Harrow's Lurking Terrors.
    Tag.BARRIER: {87},
    # Indomitable's automatic cleanse, not cleanses in general. The page says
    # Singularity and Itani Lo Sahn do not trigger it.
    Tag.CLEANSE: {11, 77},
}
