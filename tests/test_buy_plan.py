"""Recorded signature abilities, shop and hero-bucketed purchase counts."""

import json
from dataclasses import replace
from pathlib import Path

import httpx
import pytest

from soulledger.analytics import PurchaseHistory, purchase_history
from soulledger.api import DeadlockAPIClient
from soulledger.assets import Hero, load_assets
from soulledger.buy_plan import (
    ANSWERS,
    THRESHOLDS,
    _answers,
    buy_plan,
    effect_strength,
)
from soulledger.features import Priors
from soulledger.recommender import Tag
from soulledger.service.matchup import MatchupRequest
from soulledger.traits import REVIEWS, hero_traits

FIXTURES = Path(__file__).with_name("fixtures")
START = 1797485444
EMPTY = Priors(START - 1, {}, {}, {}, ())
HEALERS = [63, 66, 4, 18, 6, 11]
MIXED = [84, 87, 52, 2, 15, 81]


@pytest.fixture
def audit(monkeypatch):
    monkeypatch.syspath_prepend(str(FIXTURES.parents[1] / "scripts"))
    import audit_item_tags

    return audit_item_tags


@pytest.fixture
def catalog(tmp_path, audit):
    # Reconstruct only fields consumed by the live loader from the trimmed audit.
    heroes = []
    items = json.loads(audit.FIXTURE.read_text())
    rows = json.loads(audit.HERO_FIXTURE.read_text())
    for row in rows:
        slots = {}
        for n, a in enumerate(row["kit"], 1):
            slots[f"signature{n}"] = a["key"]
            items.append(
                dict(
                    type="ability",
                    class_name=a["key"],
                    name=a["name"],
                    description={"desc": a["text"]},
                    properties={k: {"value": v} for k, v in a["properties"].items()},
                )
            )
        heroes.append(
            dict(id=row["id"], name=row["name"], player_selectable=True, items=slots)
        )
    assert audit.hero_recording(heroes, items) == rows
    paths = {
        "heroes": heroes,
        "items": items,
        "build-tags": [],
        "item-stats": json.loads((FIXTURES / "item-stats.json").read_text()),
    }

    def respond(request):
        return httpx.Response(200, json=paths[request.url.path.split("/")[-1]])

    with DeadlockAPIClient(
        cache_dir=tmp_path, transport=httpx.MockTransport(respond)
    ) as client:
        return load_assets(client), purchase_history(client, START)


def draft(buyer, enemies):
    team = [buyer] + [i for i in REVIEWS if i not in enemies and i != buyer][:5]
    return MatchupRequest(your_team=team, enemy_team=enemies, hero_id=buyer).draft(
        START, "Team0"
    )


def test_full_review_and_all_counter_floors(catalog, audit):
    assets, _ = catalog
    assert set(assets.heroes.by_id) == set(REVIEWS)
    assert not audit.hero_warnings(assets)
    assert audit.trait_report(assets) == audit.HERO_REPORT.read_text()
    assert {i for i in REVIEWS if "Healing" in hero_traits(assets, i)} == {
        4,
        6,
        8,
        11,
        12,
        18,
        25,
        66,
        79,
        87,
    }
    assert {i for i in REVIEWS if "Flight" in hero_traits(assets, i)} == {3, 17, 20, 78}
    assert hero_traits(assets, 52) == {
        "Mixed",
        "Mobile",
    }  # Traveler describes incoming CC.
    assert "Stun" not in hero_traits(assets, 78)  # Jetpack self-stun.
    assert "Stealth" not in hero_traits(assets, 16)
    assert set(THRESHOLDS) == set(ANSWERS)
    for answers in ANSWERS.values():
        for option in answers:
            assert effect_strength(assets.item_effects[option.item_id], option) > 0, (
                option
            )


def test_heavy_healing_draft_has_actionable_sorted_buys(catalog):
    assets, history = catalog
    state = MatchupRequest(
        your_team=[13, 67, 79, 64, 19, 72], enemy_team=HEALERS, hero_id=13
    ).draft(START, "Team1")
    plan = buy_plan(state, 13, EMPTY, assets, history)
    assert not plan.warnings
    assert [p.item.name for p in plan.purchases] == [
        "Toxic Bullets",
        "Spirit Resilience",
        "Unstoppable",
    ]
    assert [p.mode for p in plan.purchases] == ["passive", "innate", "active"]
    assert [p.item.cost for p in plan.purchases] == [3200, 3200, 6400]
    assert [c.name for c in plan.purchases[-1].components] == ["Debuff Reducer"]
    for p in plan.purchases:
        assert p.item.slot and p.item.tier <= 4 and p.when and p.item.shopable
        assert set(p.enemy_ids) <= set(HEALERS)
        assert assets.heroes.by_id[p.enemy_ids[0]].name in p.reason
        assert "\n" not in p.reason and "Win%" not in p.reason


def test_no_padding_and_no_silent_missing_data(catalog):
    assets, history = catalog
    state = draft(10, MIXED)
    result = buy_plan(state, 10, EMPTY, assets, history)
    assert not result.purchases and "No special" in result.summary
    assert "Cannot verify" in buy_plan(state, 10, EMPTY, assets, None).summary
    with pytest.raises(ValueError, match="history"):
        buy_plan(state, 10, EMPTY, assets, replace(history, window_end=START))
    with pytest.raises(ValueError, match="draft"):
        buy_plan(replace(state, time_s=30), 10, EMPTY, assets, history)


def test_changed_and_new_kits_are_flagged_others_still_work(catalog, audit):
    assets, history = catalog
    assets.heroes.by_id[1000] = Hero(1000, "New hero", None, None, True)
    kit = assets.kits[66]
    assets.kits[66] = (replace(kit[0], properties={}), *kit[1:])
    state = draft(13, [1000, *HEALERS[1:]])
    plan = buy_plan(state, 13, EMPTY, assets, history)
    assert set(plan.missing_traits) == {1000, 66}
    assert "Victor" in " ".join(plan.warnings) and "New hero" in " ".join(plan.warnings)
    assert plan.purchases and all(
        not set(p.enemy_ids) & {1000, 66} for p in plan.purchases
    )
    del assets.heroes.by_id[3]
    warnings = " ".join(audit.hero_warnings(assets))
    assert all(n in warnings for n in ("Victor", "New hero", "Vindicta"))
    assets.kits[13] = ()
    assert 13 in buy_plan(state, 13, EMPTY, assets, history).missing_traits


def test_top_rank_and_counter_flag_can_promote_a_single_need(catalog):
    assets, history = catalog
    state = draft(10, MIXED)
    # A single tank can cross two points with both the first-rank and counter bonuses.
    pair = (84, 10)
    history = PurchaseHistory(
        START - 1, {10: {assets.items.by_name("Tankbuster").id: 500}}
    )
    priors = replace(
        EMPTY,
        counters={pair: 0.55},
        counter_matches={pair: 10000},
        other_win_rates={pair: 0.5},
        hero_win_rates={10: 0.5},
    )
    plan = buy_plan(state, 10, priors, assets, history)
    assert [p.enemy_ids for p in plan.purchases] == [(84,)]
    assert "Rat King" in plan.purchases[0].reason
    assert not buy_plan(
        state, 10, replace(priors, counters={pair: 0.503}), assets, history
    ).purchases


@pytest.mark.parametrize(
    "change", ["weak", "tier5", "absent", "unsold", "rare", "wrong_hero"]
)
def test_skip_invalid_or_poor_fit_items(catalog, change):
    assets, _ = catalog
    state = draft(13, [1, 50, 66, 31, 77, 85])
    item = assets.items.by_name("Spirit Resilience")
    counts = {assets.items.by_name(n).id: 10000 for n in ("Fury Trance", "Echo Shard")}
    counts[item.id] = 1000
    history = PurchaseHistory(START - 1, {13: counts})
    assert [p.item for p in buy_plan(state, 13, EMPTY, assets, history).purchases] == [
        item
    ]
    if change == "weak":
        effect = assets.item_effects[item.id][0]
        assets.item_effects[item.id] = (
            replace(effect, properties={"TechResist": "5"}),
        )
    elif change == "tier5":
        assets.items.by_id[item.id] = replace(item, tier=5)
    elif change == "absent":
        del assets.items.by_id[item.id]
    elif change == "unsold":
        assets.items.by_id[item.id] = replace(item, shopable=False)
    elif change == "rare":
        counts[item.id] = 25
    else:
        history = PurchaseHistory(START - 1, {6: counts, 13: {}})
    assert not buy_plan(state, 13, EMPTY, assets, history).purchases


def test_air_and_stealth_require_specific_triggers(catalog):
    assets, history = catalog
    flyer = buy_plan(draft(12, [1, 6, 17, 65, 20, 3]), 12, EMPTY, assets, history)
    air = next(p for p in flyer.purchases if p.tag == Tag.ANTI_AIR)
    assert air.mode == "active" and set(air.enemy_ids) == {17, 20, 3}
    stealth = buy_plan(draft(6, [19, 20, 13, 80, 31, 10]), 6, EMPTY, assets, history)
    reveal = next(p for p in stealth.purchases if p.tag == Tag.REVEAL)
    assert "Haze" in reveal.reason and "close" in reveal.reason
    assert len(stealth.purchases) <= 5


def test_overlapping_answers_and_upgrade_components_only_used_once(catalog):
    assets, _ = catalog
    state = draft(13, HEALERS)
    # Five control heroes, four spirit heroes and several tanks and healers.
    counts = {
        assets.items.by_name(n).id: 1000
        for n in (
            "Spirit Shielding",
            "Reactive Barrier",
            "Toxic Bullets",
            "Decay",
        )
    }
    plan = buy_plan(state, 13, EMPTY, assets, PurchaseHistory(START - 1, {13: counts}))
    assert len(plan.purchases) == 3
    assert sum("full price" in p.when for p in plan.purchases) == 1
    assert sum(c.name == "Grit" for p in plan.purchases for c in p.components) == 1
    assert sum(p.item.name in {"Toxic Bullets", "Decay"} for p in plan.purchases) == 1


def test_metal_skin_requires_the_active_not_the_innate_stat(catalog):
    assets, _ = catalog
    state = draft(13, [7, 14, 65, 80, 84, 58])
    skin = assets.items.by_name("Metal Skin")
    history = PurchaseHistory(START - 1, {13: {skin.id: 100}})
    first = buy_plan(state, 13, EMPTY, assets, history).purchases
    assert len(first) == 1 and first[0].mode == "active"
    assets.item_effects[skin.id] = tuple(
        e for e in assets.item_effects[skin.id] if e.mode == "innate"
    )
    assert not buy_plan(state, 13, EMPTY, assets, history).purchases


def history_for(assets, buyer, *names):
    return PurchaseHistory(
        START - 1, {buyer: {assets.items.by_name(n).id: 500 for n in names}}
    )


def test_hero_audit_ignores_nonselectable_entries(catalog, audit):
    assets, _ = catalog
    assets.heroes.by_id[12345] = Hero(12345, "Internal", None, None, False)
    assert audit.hero_warnings(assets) == []


@pytest.mark.parametrize(
    "name,expected",
    [
        ("Debuff Reducer", {7, 58, 60, 87}),
        ("Reactive Barrier", {7, 58, 60, 72, 11}),
        ("Unstoppable", {7, 58, 60, 72, 11, 87}),
    ],
)
def test_control_uses_supported_effects_only(catalog, name, expected):
    assets, _ = catalog
    enemies = [7, 58, 60, 72, 11, 87]
    assert all(
        tag in hero_traits(assets, key)
        for key, tag in zip(
            enemies, ("Lift", "Petrify", "Hex", "Chain", "Stun", "Fear"), strict=True
        )
    )
    plan = buy_plan(
        draft(10, enemies), 10, EMPTY, assets, history_for(assets, 10, name)
    )
    (purchase,) = plan.purchases
    assert set(purchase.enemy_ids) == expected
    assert "stun" not in purchase.reason.lower()
    assert not any(
        assets.heroes.by_id[i].name in purchase.reason for i in set(enemies) - expected
    )


@pytest.mark.parametrize("name", ["Reactive Barrier", "Debuff Reducer", "Unstoppable"])
def test_every_control_item_answers_silver(catalog, name):
    assets, _ = catalog
    plan = buy_plan(
        draft(10, [7, 58, 60, 72, 11, 80]),
        10,
        EMPTY,
        assets,
        history_for(assets, 10, name),
    )
    assert 80 in plan.purchases[0].enemy_ids


def test_only_silvers_boot_kick_adds_a_reactive_barrier_trigger():
    lock = frozenset({"Movement lock"})
    assert _answers(Tag.BARRIER, 80, lock)
    assert not any(_answers(Tag.BARRIER, i, lock) for i in range(1, 200) if i != 80)


def test_unstoppable_needs_four_actual_control_heroes_even_with_large_score(catalog):
    assets, _ = catalog
    # Three counters including the leader score 5.25. A fourth hero clears the count gate.
    pairs = {(key, 10): rate for key, rate in [(7, 0.57), (58, 0.56), (60, 0.55)]}
    priors = replace(
        EMPTY,
        counters=pairs,
        counter_matches=dict.fromkeys(pairs, 10000),
        other_win_rates=dict.fromkeys(pairs, 0.5),
        hero_win_rates={10: 0.5},
    )
    for last, expected in [(19, "Reactive Barrier"), (72, "Unstoppable")]:
        plan = buy_plan(
            draft(10, [7, 58, 60, 8, 12, last]),
            10,
            priors,
            assets,
            history_for(assets, 10, "Unstoppable", "Reactive Barrier"),
        )
        (purchase,) = plan.purchases
        assert purchase.item.name == expected


def test_slows_and_movement_lock_have_different_targets(catalog):
    assets, _ = catalog
    state = draft(10, [58, 88, 31, 8, 12, 84])
    lock = buy_plan(state, 10, EMPTY, assets, history_for(assets, 10, "Slowing Hex"))
    assert lock.purchases[0].enemy_ids == (31,)
    assert "Lash" in lock.purchases[0].reason and "Grapple" in lock.purchases[0].reason
    slow = buy_plan(
        state, 10, EMPTY, assets, history_for(assets, 10, "Slowing Hex", "Mystic Slow")
    )
    assert slow.purchases[0].item.name == "Mystic Slow"
    assert set(slow.purchases[0].enemy_ids) == {31, 58, 88}
    assert "Flight" not in hero_traits(assets, 31)


@pytest.mark.parametrize(
    "name,mechanism", [("Toxic Bullets", "max-health"), ("Decay", "current-health")]
)
def test_combined_reasons_name_both_target_groups(catalog, name, mechanism):
    assets, _ = catalog
    state = draft(13, [8, 12, 19, 84, 10, 14])
    (buy,) = buy_plan(state, 13, EMPTY, assets, history_for(assets, 13, name)).purchases
    assert set(buy.enemy_ids) == {8, 12, 19, 84}
    assert mechanism in buy.reason and "Shiv" in buy.reason
    assert "healing" in buy.reason and "McGinnis" in buy.reason


def test_five_item_limit_compares_each_need_to_its_threshold(catalog):
    assets, _ = catalog
    # Six needs qualify. Grey Talon counters Billy and Haze has a well-supported
    # answer. Both should survive the cap ahead of a marginal tank purchase.
    state = draft(72, [79, 2, 17, 19, 18, 13])
    pair = (17, 72)
    priors = replace(
        EMPTY,
        counters={pair: 0.56},
        counter_matches={pair: 10000},
        other_win_rates={pair: 0.5},
        hero_win_rates={72: 0.5},
    )
    history = history_for(
        assets,
        72,
        "Knockdown",
        "Stalker",
        "Reactive Barrier",
        "Spirit Resilience",
        "Healbane",
    )
    history.by_hero[72][assets.items.by_name("Tankbuster").id] = 25
    plan = buy_plan(state, 72, priors, assets, history)
    assert {p.item.name for p in plan.purchases} == {
        "Knockdown",
        "Stalker",
        "Reactive Barrier",
        "Spirit Resilience",
        "Healbane",
    }
