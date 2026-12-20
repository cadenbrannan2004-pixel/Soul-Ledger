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
    CONTROL,
    THRESHOLDS,
    _answers,
    _votes,
    buy_plan,
    effect_strength,
)
from soulledger.features import Priors
from soulledger.recommender import Tag
from soulledger.service.matchup import MatchupRequest
from soulledger.threats import rank_threats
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
    # Traveler describes incoming CC. Only Dust Devil counts.
    assert hero_traits(assets, 52) == {"Mixed", "Mobile", "Brief lift"}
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
    ]
    assert [p.mode for p in plan.purchases] == ["passive", "innate"]
    assert [p.item.cost for p in plan.purchases] == [3200, 3200]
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
    # The buyer's own traits never shape the plan, so a patch only adds a warning.
    assets.kits[13] = ()
    changed = buy_plan(state, 13, EMPTY, assets, history)
    assert changed.purchases == plan.purchases
    assert changed.missing_traits == plan.missing_traits
    assert [w for w in changed.warnings if w not in plan.warnings] == [
        "No current review for Haze. The plan relies on past purchases."
    ]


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


@pytest.mark.parametrize(
    "reference,knockdown,phantom,expected",
    [
        (1000, 69, 69, None),  # Both pass their ordinary floors.
        (1000, 70, 69, "Knockdown"),
        (1000, 69, 70, "Phantom Strike"),
        (299, 100, 100, None),  # Even high ratios need enough history.
        (300, 21, 20, "Knockdown"),
    ],
)
def test_one_flyer_requires_support_for_each_item(
    catalog, reference, knockdown, phantom, expected
):
    assets, _ = catalog
    counts = {
        assets.items.by_name("Echo Shard").id: reference,
        assets.items.by_name("Knockdown").id: knockdown,
        assets.items.by_name("Phantom Strike").id: phantom,
    }
    history = PurchaseHistory(START - 1, {14: counts})
    state = draft(14, [3, 8, 12, 19, 16, 84])
    # A leading counter can score above two points but remains one flyer.
    pair = (3, 14)
    priors = replace(
        EMPTY,
        counters={pair: 0.56},
        counter_matches={pair: 10000},
        other_win_rates={pair: 0.5},
        hero_win_rates={14: 0.5},
    )
    assert rank_threats(state, 14, priors)[0].counters_you
    plan = buy_plan(state, 14, priors, assets, history)
    assert [p.item.name for p in plan.purchases] == ([expected] if expected else [])


@pytest.mark.parametrize("item,count", [("Knockdown", 20), ("Phantom Strike", 50)])
def test_two_flyers_keep_ordinary_purchase_floors(catalog, item, count):
    assets, _ = catalog
    counts = {
        assets.items.by_name("Echo Shard").id: 1000,
        assets.items.by_name(item).id: count,
    }
    history = PurchaseHistory(START - 1, {14: counts})
    state = draft(14, [3, 17, 12, 19, 16, 84])
    (purchase,) = buy_plan(state, 14, EMPTY, assets, history).purchases
    assert purchase.item.name == item
    assert set(purchase.enemy_ids) == {3, 17}


def test_overlapping_answers_and_upgrade_components_only_used_once(catalog):
    assets, _ = catalog
    state = draft(13, [63, 1, 4, 18, 6, 11])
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
        ("Debuff Reducer", {7, 58, 60, 72, 87}),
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


# Heroes without one ability on either the Reactive Barrier or Indomitable trigger list.
NO_CONTROL = {8, 12, 16, 19, 27, 50, 84}


@pytest.mark.parametrize(
    "tag,gaps",
    [
        (Tag.DEBUFF_RESIST, {"Apollo", "Bebop", "Dynamo"}),
        (Tag.BARRIER, {"Nurse Harrow"}),
        (Tag.CC_IMMUNITY, set()),
    ],
)
def test_control_matches_the_wiki_trigger_lists(catalog, tag, gaps):
    """Recorded by hand in docs/INTERACTIONS.md. A new hero must be checked too."""
    assets, _ = catalog
    control = {i for i in REVIEWS if hero_traits(assets, i) & CONTROL}
    assert control == set(REVIEWS) - NO_CONTROL
    assert {REVIEWS[i].name for i in control if not _answers(tag, i)} == gaps


@pytest.mark.parametrize(
    "name,labeled",
    [("Reactive Barrier", False), ("Unstoppable", False), ("Debuff Reducer", True)],
)
def test_paradox_swap_needs_no_upgrade_but_debuff_resist_misses_it(
    catalog, name, labeled
):
    assets, _ = catalog
    pairs = {(10, 13): 0.6}  # Rank Paradox first so the reason names them.
    priors = replace(
        EMPTY,
        counters=pairs,
        counter_matches=dict.fromkeys(pairs, 10000),
        other_win_rates=dict.fromkeys(pairs, 0.5),
        hero_win_rates={13: 0.5},
    )
    plan = buy_plan(
        draft(13, [7, 58, 60, 72, 11, 10]),
        13,
        priors,
        assets,
        history_for(assets, 13, name),
    )
    assert "Paradox" in plan.purchases[0].reason
    assert ("Paradox (after upgrade)" in plan.purchases[0].reason) == labeled


def votes_for(assets, enemies, buyer):
    """Total weight per need with no threat bonuses."""
    ranked = rank_threats(draft(buyer, enemies), buyer, EMPTY)
    reviewed = {i: hero_traits(assets, i) for i in enemies}
    return {k: sum(v.values()) for k, v in _votes(ranked, reviewed).items()}


# Fillers without the trait under test: McGinnis, Kelvin, Shiv, Calico, Rat King.
@pytest.mark.parametrize(
    "need,item,enemies,weight,advised",
    [
        ("Flight", "Knockdown", [3, 8, 12, 19, 16, 84], 1, True),
        ("Flight", "Knockdown", [13, 8, 12, 19, 16, 84], 0, False),
        ("Mobile", "Mystic Slow", [1, 7, 16, 8, 12, 84], 3, True),
        ("Mobile", "Mystic Slow", [1, 7, 11, 8, 12, 84], 2, False),
        # Full votes. Five always qualify and four never do without a bonus.
        ("Control", "Reactive Barrier", [7, 58, 60, 72, 11, 8], 5, True),
        ("Control", "Reactive Barrier", [7, 58, 60, 72, 8, 12], 4, False),
        # Half votes: four full and two half make five points but not five heroes.
        ("Control", "Reactive Barrier", [7, 58, 60, 72, 15, 78], 5, False),
        ("Control", "Reactive Barrier", [7, 58, 60, 72, 35, 66], 5, False),
        ("Control", "Reactive Barrier", [7, 58, 60, 11, 52, 80], 5, False),
        ("Control", "Reactive Barrier", [7, 58, 60, 11, 4, 64], 5, False),
        ("Control", "Reactive Barrier", [7, 58, 60, 11, 10, 15], 5, False),
    ],
)
def test_thresholds_and_half_votes(catalog, need, item, enemies, weight, advised):
    assets, _ = catalog
    assert votes_for(assets, enemies, 14)[need] == weight
    plan = buy_plan(
        draft(14, enemies), 14, EMPTY, assets, history_for(assets, 14, item)
    )
    assert bool(plan.purchases) == advised


def test_a_leading_threat_tips_five_control_points_over_the_threshold(catalog):
    assets, _ = catalog
    priors = replace(
        EMPTY,
        counters={(7, 10): 0.505},
        counter_matches={(7, 10): 10000},
        other_win_rates={(7, 10): 0.5},
        hero_win_rates={10: 0.5},
    )
    state = draft(10, [7, 58, 60, 72, 15, 78])
    assert not rank_threats(state, 10, priors)[0].counters_you
    history = history_for(assets, 10, "Reactive Barrier")
    assert buy_plan(state, 10, priors, assets, history).purchases


def test_shared_items_fill_a_single_need_only_as_a_last_resort(catalog):
    assets, _ = catalog
    # Four tanks come first and two healers second, as in match 155949894.
    state = draft(13, [6, 87, 19, 84, 80, 10])
    names = ["Bullet Resist Shredder", "Toxic Bullets"]
    history = history_for(assets, 13, *names)
    history.by_hero[13][assets.items.by_name("Toxic Bullets").id] = 30
    plan = buy_plan(state, 13, EMPTY, assets, history)
    assert {p.item.name for p in plan.purchases} == set(names)
    healing = next(p for p in plan.purchases if p.item.name == "Toxic Bullets")
    assert healing.tag == Tag.ANTI_HEAL and "max-health" not in healing.reason
    # Healbane answers healing alone, so nobody pays for the reduction twice.
    history = history_for(assets, 13, *names, "Healbane")
    history.by_hero[13][assets.items.by_name("Toxic Bullets").id] = 150
    history.by_hero[13][assets.items.by_name("Healbane").id] = 20
    plan = buy_plan(state, 13, EMPTY, assets, history)
    assert {p.item.name for p in plan.purchases} == {names[0], "Healbane"}


def test_reasons_stay_true_for_every_named_hero(catalog):
    assets, _ = catalog
    # Drifter, Yamato and Apollo start fights with these casts.
    (lock,) = buy_plan(
        draft(10, [64, 27, 77, 8, 12, 84]),
        10,
        EMPTY,
        assets,
        history_for(assets, 10, "Slowing Hex"),
    ).purchases
    assert "escape" not in lock.reason and "by casting first" in lock.reason
    (immune,) = buy_plan(
        draft(10, [7, 58, 60, 72, 11, 80]),
        10,
        EMPTY,
        assets,
        history_for(assets, 10, "Unstoppable"),
    ).purchases
    assert immune.reason.startswith("Activate before control from ")
    assert [c.name for c in immune.components] == ["Debuff Reducer"]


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


def test_purchases_run_from_cheapest_to_dearest(catalog):
    assets, history = catalog
    plan = buy_plan(draft(13, [11, 80, 6, 20, 78, 72]), 13, EMPTY, assets, history)
    # Bullet Resist Shredder answers the strongest need here, but Rebuttal is cheaper.
    assert [(p.item.name, p.item.cost) for p in plan.purchases] == [
        ("Rebuttal", 800),
        ("Bullet Resist Shredder", 1600),
        ("Knockdown", 3200),
        ("Toxic Bullets", 3200),
    ]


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
