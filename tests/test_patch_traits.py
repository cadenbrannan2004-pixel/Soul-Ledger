"""Decide whether a reviewed signature still supports draft advice after a patch."""

from dataclasses import replace

import pytest

from soulledger.assets import signatures
from soulledger.traits import evidence, hero_traits


@pytest.fixture
def heroes(audit, recorded_draft):
    return audit.recorded_heroes(
        audit.hero_recording(recorded_draft["heroes"], recorded_draft["items"])
    )


def edit(assets, hero_id, slot, **changes):
    kit = list(assets.kits[hero_id])
    kit[slot] = replace(kit[slot], **changes)
    assets.kits[hero_id] = tuple(kit)


def test_balance_numbers_keep_the_review_but_not_a_clean_audit(heroes, audit):
    before = hero_traits(heroes, 2)
    charge = heroes.kits[2][1]
    # Static Charge in version 6807 had +0.9s in the upgrade description.
    edit(
        heroes,
        2,
        1,
        properties=charge.properties | {"Damage": "36.5", "StunDuration": "0.8"},
        text=charge.text.replace("+1.1s", "+0.9s"),
    )
    warnings = []
    assert hero_traits(heroes, 2, warnings) == before == {"Spirit", "Stun"}
    assert warnings == [
        "Numbers for Seven changed since the review. Advice may be slightly off."
    ]
    changes = audit.hero_warnings(heroes)
    assert len(changes) == 1 and "Numbers changed for Seven (2)" in changes[0]


def test_charge_delay_and_range_with_same_unit_still_qualify(heroes):
    a = heroes.kits[12][0]
    edit(
        heroes,
        12,
        0,
        properties=a.properties | {"AbilityCooldownBetweenCharge": "0", "Radius": "7m"},
    )
    assert "Healing" in hero_traits(heroes, 12)


@pytest.mark.parametrize(
    "change",
    [
        "added",
        "removed",
        "replaced",
        "reordered",
        "renamed",
        "effect",
        "lost stat",
        "unit",
        "wording",
        "direction",
        "ambiguous",
        "toggle",
    ],
)
def test_non_balance_changes_drop_an_otherwise_matching_review(heroes, change):
    a, b, c, d = heroes.kits[2]
    stats = b.properties
    kit = {
        "added": (a, b, c, d, a),
        "removed": (a, b, c),
        "replaced": (a, replace(b, key="other_charge"), c, d),
        "reordered": (a, b, d, c),
        "renamed": (a, replace(b, name="New Charge"), c, d),
        "effect": (a, replace(b, properties=stats | {"Disarm": "1"}), c, d),
        "lost stat": (
            a,
            replace(b, properties={k: v for k, v in stats.items() if k != "Damage"}),
            c,
            d,
        ),
        "unit": (a, replace(b, text=b.text.replace("+7m", "+7s")), c, d),
        "wording": (a, replace(b, text=b.text.replace("damages", "heals")), c, d),
        "direction": (a, replace(b, text=b.text.replace("+160", "-160")), c, d),
        "ambiguous": (a, replace(b, properties=stats | {"Damage": "NaN"}), c, d),
        "toggle": (a, replace(b, properties=stats | {"Damage": "0"}), c, d),
    }[change]
    assert evidence(kit).keys() == evidence(heroes.kits[2]).keys()
    heroes.kits[2] = kit
    assert hero_traits(heroes, 2) is None


def test_unknown_fifth_signature_is_not_silently_ignored():
    slots = {f"signature{i}": f"a{i}" for i in range(1, 6)}
    assert signatures({"items": slots}) == ()


@pytest.mark.parametrize(
    "hero,slot,key,value",
    [(6, 0, "HealingFactor", "49"), (2, 1, "StunDuration", "0.74")],
)
def test_numeric_edit_cannot_change_rule_evidence(heroes, hero, slot, key, value):
    kit = heroes.kits[hero]
    edit(heroes, hero, slot, properties=kit[slot].properties | {key: value})
    assert evidence(kit) != evidence(heroes.kits[hero])
    assert hero_traits(heroes, hero) is None


@pytest.mark.parametrize(
    "hero,key", [(7, "LiftDuration"), (13, "SleepDuration"), (52, "EnemyLiftDuration")]
)
def test_almost_zero_control_drops_even_if_the_rule_still_fires(heroes, hero, key):
    kit = heroes.kits[hero]
    slot = next(i for i, a in enumerate(kit) if key in a.properties)
    edit(heroes, hero, slot, properties=kit[slot].properties | {key: "0.01"})
    assert evidence(kit) == evidence(heroes.kits[hero])
    assert hero_traits(heroes, hero) is None


def test_almost_zero_control_in_upgrade_text_also_drops(heroes):
    a = heroes.kits[2][1]
    edit(heroes, 2, 1, text=a.text.replace("+1.1s", "+0.01s"))
    assert hero_traits(heroes, 2) is None
