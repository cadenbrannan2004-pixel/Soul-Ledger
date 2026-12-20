"""Exercise the recorded shop through the same parser used by the service."""

import json
from pathlib import Path

import httpx
import pytest

from soulledger.api import DeadlockAPIClient
from soulledger.assets import ItemEffect, item_effects, load_assets
from soulledger.recommender import OVERRIDES, Tag, item_reasons, shop_reasons


@pytest.fixture
def audit(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    import audit_item_tags

    return audit_item_tags


@pytest.fixture
def rows(audit):
    return json.loads(audit.FIXTURE.read_text())


def load_shop(tmp_path, rows):
    def respond(request):
        return httpx.Response(
            200, json=rows if request.url.path == "/v1/assets/items" else []
        )

    with DeadlockAPIClient(
        cache_dir=tmp_path, transport=httpx.MockTransport(respond)
    ) as client:
        return load_assets(client)


def test_complete_recorded_shop_and_review_table(audit, rows, tmp_path):
    assets = load_shop(tmp_path, rows)
    reasons = shop_reasons(assets)
    assert set(reasons) == {r["id"] for r in rows}
    assert all(
        len(tags) == len({(r.tag, r.mode) for r in tags}) for tags in reasons.values()
    )
    assert {r.tag for tags in reasons.values() for r in tags} == set(Tag)
    assert audit.recording(rows) == rows
    reviewed = audit.REPORT.read_text()
    assert audit.report(rows) == reviewed
    assert not audit.inactive_overrides(rows)
    for row in rows:
        assert reasons[row["id"]] == item_reasons(row["id"], item_effects(row))
        if not reasons[row["id"]]:
            assert f"| {row['name']} | {row['item_tier']} | Untagged |" in reviewed


@pytest.mark.parametrize(
    "name, expected",
    [
        ("Healbane", {Tag.ANTI_HEAL: "passive"}),
        ("Decay", {Tag.ANTI_TANK: "active", Tag.ANTI_HEAL: "active"}),
        ("Crippling Headshot", {Tag.ANTI_TANK: "passive", Tag.ANTI_HEAL: "passive"}),
        ("Cheat Death", {Tag.BULLET_DEFENSE: "innate", Tag.CLEANSE: "passive"}),
        ("Cursed Relic", {Tag.SILENCE: "active", Tag.DISARM: "active"}),
        (
            "Silencer",
            {
                Tag.SPIRIT_RESIST: "innate",
                Tag.SILENCE: "passive",
                Tag.DAMAGE_REDUCTION: "passive",
            },
        ),
        ("Fury Trance", {Tag.SPIRIT_RESIST: "active"}),
        ("Slowing Hex", {Tag.SLOW: "active", Tag.MOBILITY_LOCK: "active"}),
        (
            "Colossus",
            {
                Tag.SLOW: "active",
                Tag.BULLET_DEFENSE: "active",
                Tag.SPIRIT_RESIST: "active",
            },
        ),
        (
            "Bullet Resist Shredder",
            {Tag.ANTI_TANK: "passive", Tag.BULLET_DEFENSE: "innate"},
        ),
        ("Divine Barrier", {Tag.BARRIER: "active", Tag.CLEANSE: "active"}),
        ("Spirit Shielding", {Tag.BARRIER: "passive", Tag.SPIRIT_RESIST: "passive"}),
        (
            "Juggernaut",
            {
                Tag.MELEE_RESIST: "innate",
                Tag.SLOW_RESIST: "innate",
                Tag.DAMAGE_REDUCTION: "passive",
            },
        ),
        (
            "Nullification Burst",
            {
                Tag.DEBUFF_RESIST: "innate",
                Tag.MOBILITY_LOCK: "active",
                Tag.ANTI_HEAL: "active",
            },
        ),
        (
            "Spirit Shredder",
            {
                Tag.ANTI_TANK: "passive",
            },
        ),
        ("Leech", {}),
        ("Golden Goose Egg", {}),
        ("Seraphim Wings", {}),
        (
            "Weakening Headshot",
            {
                Tag.ANTI_TANK: "passive",
            },
        ),
        ("Refresher", {}),  # Positive old stats missing from the tooltip.
        ("Monster Rounds", {}),  # NPC armor only.
        ("Healing Booster", {}),
        ("Healing Nova", {}),
        (
            "Celestial Blessing",
            {
                Tag.CLEANSE: "active",
            },
        ),
        (
            "Heroic Aura",
            {
                Tag.BULLET_DEFENSE: "passive",
            },
        ),
        ("Rapid Rounds", {}),
    ],
)
def test_counter_direction_and_activation(rows, name, expected):
    row = next(row for row in rows if row["name"] == name)
    reasons = item_reasons(row["id"], item_effects(row))
    assert {(r.tag, r.mode) for r in reasons} == set(expected.items())


def test_heroic_aura_protects_nearby_friendly_units_including_the_buyer(rows):
    row = next(row for row in rows if row["name"] == "Heroic Aura")
    (reason,) = item_reasons(row["id"], item_effects(row))
    assert "nearby friendly units, including the buyer" in reason.evidence


def test_overrides_require_both_id_and_mechanic(rows):
    catalog = {row["id"]: row for row in rows}
    for key, override in OVERRIDES.items():
        row = catalog[key]
        assert row["name"] == override.name
        effects = item_effects(row)
        manual = [r for r in item_reasons(key, effects) if r.is_override]
        assert {r.tag for r in manual} == set(override.tags)
        assert all(r.evidence and r.mode == override.mode for r in manual)
        assert not any(r.is_override for r in item_reasons(-1, effects))
        assert item_reasons(key, (ItemEffect("active", "Reworked", {}),)) == ()


def test_patch_changes_stay_visible_without_breaking_catalog(audit, rows, tmp_path):
    old = rows[:2]
    added = dict(old[0], id=2, name="New", tooltip_sections=None)
    changed = dict(old[1], tooltip_sections=[None, {"section_attributes": ["bad"]}])
    legacy = dict(old[0], id=3, shopable=False)
    assets = load_shop(tmp_path, [added, changed, legacy, {"type": "weapon"}])
    assert shop_reasons(assets) == {added["id"]: (), changed["id"]: ()}
    assert set(audit.changes(old, [changed, added])) == {
        "Added New (2)",
        f"Removed {old[0]['name']} ({old[0]['id']})",
        f"Changed {changed['name']} ({changed['id']})",
    }


def test_new_item_uses_visible_properties_and_strips_markup():
    row = {
        "properties": {"BulletResist": {"value": "10"}, "TechResist": {"value": "nan"}},
        "tooltip_sections": [
            {
                "section_type": "active",
                "section_attributes": [
                    {
                        "loc_string": "<b>Disarms</b> an enemy.<svg><path /></svg>",
                        "properties": ["TechResist", None],
                        "important_properties": ["StatusEffectDisarmed"],
                    }
                ],
            }
        ],
    }
    effects = item_effects(row)
    assert effects[0].text == "Disarms an enemy."
    assert [r.tag for r in item_reasons(987, effects)] == [Tag.DISARM]


@pytest.mark.parametrize("marker", ["StatusEffectEMP", "StatusEffectDisarmed"])
def test_status_marker_requires_hostile_target(marker):
    effect = ItemEffect("active", "Silences and disarms you.", {marker: None})
    assert item_reasons(123, (effect,)) == ()


def test_innate_after_trigger_keeps_both_modes():
    effects = (
        ItemEffect(
            "passive",
            "Gain extra resistance below half health.",
            {"TechResistBelowThreshold": "15"},
        ),
        ItemEffect("innate", "", {"TechResist": "30"}),
    )
    reasons = item_reasons(123, effects)
    assert {(r.tag, r.mode, r.evidence) for r in reasons} == {
        (Tag.SPIRIT_RESIST, "innate", "TechResist"),
        (Tag.SPIRIT_RESIST, "passive", "TechResistBelowThreshold"),
    }
    assert item_reasons(123, effects[::-1]) == reasons


def test_audit_missing_optional_fields(audit, rows):
    item = {key: rows[0][key] for key in ("id", "type", "name", "shopable")}
    minimal = audit.recording([item])
    damaged = audit.recording(
        [
            dict(
                item,
                properties=None,
                tooltip_sections=[None, {}, {"section_attributes": None}],
            )
        ]
    )
    for recorded in (minimal, damaged):
        assert item_effects(recorded[0]) == ()
        assert "Untagged" in audit.report(recorded)


def test_audit_warns_about_missing_and_reworked_overrides(audit, rows):
    by_id = {r["id"]: r for r in rows}
    del by_id[2319629810]
    by_id[1152158042]["tooltip_sections"] = []
    current = list(by_id.values())
    warnings = audit.inactive_overrides(current)
    assert "Shadow Strike" in warnings[2319629810] and "missing" in warnings[2319629810]
    assert "Vortex Web" in warnings[1152158042] and "cue" in warnings[1152158042]
    output = audit.report(current)
    assert "overrides supply 2" in output
    assert "A melee hit from stamina stealth" not in output
    assert "The active applies Slowing Hex" not in output
    assert all(message in output for message in warnings.values())


@pytest.mark.parametrize(
    "tag, mode, names",
    [
        (Tag.CC_IMMUNITY, "active", {"Unstoppable", "Unstable Concoction"}),
        (Tag.CC_IMMUNITY, "passive", {"Cloak of Opportunity"}),
        (Tag.ABILITY_DEFENSE, "active", {"Ethereal Shift", "Prism Blast"}),
        (Tag.ABILITY_DEFENSE, "passive", {"Counterspell", "Spellbreaker"}),
        (Tag.DAMAGE_REDUCTION, "active", {"Rusted Barrel", "Spirit Sap", "Focus Lens"}),
        (
            Tag.DAMAGE_REDUCTION,
            "passive",
            {
                "Suppressor",
                "Hunter's Aura",
                "Juggernaut",
                "Silencer",
                "Inhibitor",
                "Haunting Shot",
                "Spirit Snatch",
            },
        ),
        (Tag.ANTI_AIR, "active", {"Knockdown", "Phantom Strike"}),
    ],
)
def test_new_counters_match_reviewed_tooltips(rows, tag, mode, names):
    assert {
        row["name"]
        for row in rows
        if any(
            r.tag == tag and r.mode == mode
            for r in item_reasons(row["id"], item_effects(row))
        )
    } == names


@pytest.mark.parametrize(
    "name, expected",
    [
        ("Metal Skin", {"innate": "BulletResist", "active": "bullet immunity"}),
        (
            "Return Fire",
            {"innate": "BulletResist", "active": "BulletDamageReflectedPct"},
        ),
        ("Plated Armor", {"passive": "DeflectionPercent"}),
        ("Electric Slippers", {"passive": "EvasionWhileSliding"}),
        (
            "Bullet Resilience",
            {"innate": "BulletResist", "passive": "BulletResistBelowThreshold"},
        ),
    ],
)
def test_bullet_defense_keeps_each_mechanism(rows, name, expected):
    item = next(row for row in rows if row["name"] == name)
    reasons = item_reasons(item["id"], item_effects(item))
    assert {
        r.mode: r.evidence for r in reasons if r.tag == Tag.BULLET_DEFENSE
    } == expected


def test_report_counts_once_per_item_tag(audit, rows):
    skin = next(row for row in rows if row["name"] == "Metal Skin")
    output = audit.report([skin])
    assert "Bullet defense (innate + active)" in output
    assert "| Bullet defense | 1 |" in output
    assert "Rules supply 1 item–tag" in output


@pytest.mark.parametrize(
    "key, value",
    [
        ("FireRateSlow", "15"),
        ("TechPowerReduction", "-20"),
        ("TechDamageReduction", "-30"),
        ("OutgoingDamagePenaltyPercent", "-25"),
    ],
)
def test_enemy_mention_does_not_turn_a_self_cost_into_a_counter(key, value):
    effect = ItemEffect(
        "active",
        "After hitting an enemy, your Fire Rate and Spirit Power decrease.",
        {key: value},
    )
    assert item_reasons(123, (effect,)) == ()


@pytest.mark.parametrize(
    "tag, names",
    [
        (
            Tag.ANTI_TANK,
            [
                "Armor Piercer",
                "Tankbuster",
                "Bullet Resist Shredder",
                "Spirit Shredder",
                "Mystic Vulnerability",
                "Siphon Bullets",
                "Toxic Bullets",
            ],
        ),
        (Tag.SLOW, ["Slowing Bullets", "Mystic Slow", "Cold Front"]),
        (Tag.REVEAL, ["Stalker"]),
    ],
)
def test_draft_counters(rows, tag, names):
    tagged = {
        r["name"]
        for r in rows
        if tag in {reason.tag for reason in item_reasons(r["id"], item_effects(r))}
    }
    assert set(names) <= tagged
    assert tagged.isdisjoint(
        {"Shadow Weave", "Cheat Death", "Enduring Speed", "Healing Booster"}
    )


def test_self_penalties_are_not_hostile_slows_or_shred():
    effect = ItemEffect(
        "active",
        "Apply a movement slow to yourself.",
        {"SlowPercent": "30", "BulletResistReduction": "-10"},
    )
    assert item_reasons(1, (effect,)) == ()


def test_shadow_strike_has_one_activation_for_all_three_effects(rows):
    row = next(r for r in rows if r["name"] == "Shadow Strike")
    reasons = item_reasons(row["id"], item_effects(row))
    assert {r.tag for r in reasons} == {
        Tag.ANTI_TANK,
        Tag.BULLET_DEFENSE,
        Tag.SPIRIT_RESIST,
    }
    assert {r.mode for r in reasons} == {"passive"}


def test_patch_audit_checks_each_use_and_disabled_rows(rows, audit):
    assert not audit.answer_warnings(rows)
    by_name = {r["name"]: r for r in rows}
    by_name["Decay"]["properties"]["DotHealthPercent"]["value"] = "0.1"
    by_name["Slowing Hex"]["tooltip_sections"] = []
    by_name["Rebuttal"]["disabled"] = True
    by_name["Reactive Barrier"]["item_tier"] = 5
    del by_name["Stalker"]
    current = audit.recording(list(by_name.values()))
    assert all(r["name"] != "Rebuttal" for r in current)
    messages = audit.answer_warnings(current)
    assert len(messages) == 5
    assert any(
        "Tank" in m and "Decay" in m and "DotHealthPercent" in m for m in messages
    )
    assert any("Mobile" in m and "Slowing Hex" in m for m in messages)
    assert any("Control" in m and "tier" in m for m in messages)
    assert any("Melee" in m and "unavailable" in m for m in messages)
    assert any("Stealth" in m and "missing" in m for m in messages)
    assert all(message in audit.report(current) for message in messages)
