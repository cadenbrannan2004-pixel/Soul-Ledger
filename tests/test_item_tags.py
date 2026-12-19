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
    assert all(len(tags) == len({r.tag for r in tags}) for tags in reasons.values())
    assert {r.tag for tags in reasons.values() for r in tags} == set(Tag)
    assert audit.recording(rows) == rows
    assert audit.report(rows) == audit.REPORT.read_text()
    for row in rows:
        assert reasons[row["id"]] == item_reasons(row["id"], item_effects(row))
        if not reasons[row["id"]]:
            assert (
                f"| {row['name']} | {row['item_tier']} | Untagged |"
                in audit.REPORT.read_text()
            )


@pytest.mark.parametrize(
    "name, expected",
    [
        ("Healbane", {Tag.ANTI_HEAL: "passive"}),
        ("Decay", {Tag.ANTI_HEAL: "active"}),
        ("Crippling Headshot", {Tag.ANTI_HEAL: "passive"}),
        ("Cheat Death", {Tag.BULLET_RESIST: "innate", Tag.CLEANSE: "passive"}),
        ("Cursed Relic", {Tag.SILENCE: "active", Tag.DISARM: "active"}),
        ("Silencer", {Tag.SPIRIT_RESIST: "innate", Tag.SILENCE: "passive"}),
        ("Fury Trance", {Tag.SPIRIT_RESIST: "active"}),
        ("Slowing Hex", {Tag.MOBILITY_LOCK: "active"}),
        ("Colossus", {Tag.BULLET_RESIST: "active", Tag.SPIRIT_RESIST: "active"}),
        ("Bullet Resist Shredder", {Tag.BULLET_RESIST: "innate"}),
        ("Divine Barrier", {Tag.BARRIER: "active", Tag.CLEANSE: "active"}),
        ("Spirit Shielding", {Tag.BARRIER: "passive", Tag.SPIRIT_RESIST: "passive"}),
        ("Juggernaut", {Tag.MELEE_RESIST: "innate", Tag.SLOW_RESIST: "innate"}),
        (
            "Nullification Burst",
            {
                Tag.DEBUFF_RESIST: "innate",
                Tag.MOBILITY_LOCK: "active",
                Tag.ANTI_HEAL: "active",
            },
        ),
        ("Spirit Shredder", {}),
        ("Weakening Headshot", {}),
        ("Refresher", {}),  # Positive old stats missing from the tooltip.
        ("Monster Rounds", {}),  # NPC armor only.
        ("Healing Booster", {}),
        ("Healing Nova", {}),
        ("Celestial Blessing", {}),
        ("Heroic Aura", {}),
        ("Rapid Rounds", {}),
    ],
)
def test_counter_direction_and_activation(rows, name, expected):
    row = next(row for row in rows if row["name"] == name)
    reasons = item_reasons(row["id"], item_effects(row))
    assert {r.tag: r.mode for r in reasons} == expected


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
