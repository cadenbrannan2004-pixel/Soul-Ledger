"""Kelvin's builds from December 5-18, 2026, trimmed to ten with authors removed."""

import ast
import copy
import json
from dataclasses import replace
from pathlib import Path

import httpx
import pytest

from soulledger import analytics, build_ranking
from soulledger.analytics import KNOWN_MAJOR_PATCH, Filters, latest_major_patch
from soulledger.api import DeadlockAPIClient
from soulledger.assets import Hero, load_assets
from soulledger.build_ranking import rank_builds, score
from soulledger.recommender import Tag, shop_reasons
from soulledger.traits import REVIEWS

FIXTURES = Path(__file__).with_name("fixtures")
KELVIN, SEVEN, ABRAMS, HAZE = 12, 2, 6, 13
WINDOW = Filters(1796428800, 1797638399)
EDIT, ORIGINAL, OUTSIDER = 986185, 958868, 229306
# Both run past a full ability order, and the second adds other heroes' abilities.
RESTARTS, MIXED = 632805, 981504
KIT = ("Frost Grenade", "Ice Path", "Arctic Beam", "Frozen Shelter")


@pytest.fixture
def data():
    recorded = json.loads((FIXTURES / "kelvin-builds.json").read_text())
    quiet = dict(pub_date="2026-12-18T18:00:00Z", source="steam", content="- Fixes")
    return copy.deepcopy(recorded) | {
        "big-days": [],
        "patches": [quiet],
        "requests": [],
        "down": set(),
    }


@pytest.fixture
def client(tmp_path, data):
    def respond(request):
        data["requests"].append(request)
        name = request.url.path.split("/")[-1]
        rows = {
            "heroes": [
                dict(
                    id=i,
                    name=n,
                    player_selectable=True,
                    items={f"signature{k}": a for k, a in enumerate(KIT, 1)}
                    if i == KELVIN
                    else {},
                )
                for i, n in (
                    (KELVIN, "Kelvin"),
                    (SEVEN, "Seven"),
                    (ABRAMS, "Abrams"),
                    (HAZE, "Haze"),
                )
            ],
            "items": json.loads((FIXTURES / "shop-items.json").read_text())
            + [
                dict(id=int(k), name=v, type="ability", class_name=v)
                for k, v in data["abilities"].items()
            ],
            "build-tags": [],
            "hero-build-stats": data["stats"],
            "big-days": data["big-days"],
            "patches": data["patches"],
        }.get(name)
        if name == "builds":
            # An ID alone can match another hero's build, so both are required.
            assert request.url.params["hero_id"] == str(KELVIN)
            wanted = int(request.url.params["build_id"])
            if wanted in data["down"]:
                return httpx.Response(500)
            rows = [
                r for r in data["builds"] if r["hero_build"]["hero_build_id"] == wanted
            ]
        return httpx.Response(500 if rows is None else 200, json=rows)

    with DeadlockAPIClient(
        cache_dir=tmp_path, transport=httpx.MockTransport(respond), max_retries=0
    ) as client:
        yield client


@pytest.fixture
def assets(client):
    return load_assets(client)


def rank(client, assets, **options):
    return rank_builds(client, KELVIN, assets, filters=WINDOW, **options)


def ids(ranking):
    return [b.build_id for b in ranking.builds]


def test_ranks_recorded_builds_without_a_roster_or_buy_plan(client, assets):
    ranking = rank(client, assets)
    assert ids(ranking) == [EDIT, 722326, 648201, 844685, OUTSIDER]
    best = ranking.builds[0]
    assert (best.matches, best.players, best.name) == (16055, 6882, "kelvin tyy edit")
    assert best.win_rate == pytest.approx(8730 / 16055)
    assert best.pick_share == pytest.approx(16055 / 99749)
    assert best.proven and not best.fit
    assert (
        "54.4% of 16,055 games across 6,882 players" in best.reason
        and "average for Kelvin among players using a community build" in best.reason
    )
    assert "who plays it" in ranking.caveat
    assert ranking.window_start == WINDOW.min_unix_timestamp
    source = ast.parse(Path(build_ranking.__file__).read_text())
    imported = {n.module for n in ast.walk(source) if isinstance(n, ast.ImportFrom)}
    assert "soulledger.buy_plan" not in imported


def test_just_short_of_proven_is_not_proven(client, assets, data):
    data["stats"][1]["wins"] += 150
    first, second = rank(client, assets).builds[:2]
    assert first.proven and not second.proven
    assert -0.005 < second.score < 0
    assert "within the range luck could explain" in second.reason


def test_lucky_records_stay_below_proven_builds():
    def value(wins, matches, players, average=0.5):
        row = analytics.HeroBuildStats(
            KELVIN, 1, wins, matches - wins, matches, players
        )
        return score(row, average)

    proven = value(5300, 10000, 4000)
    assert proven == pytest.approx(0.03 * 4000 / 4200 - 1 / 4200**0.5)
    assert value(20, 20, 20) < 0 < proven
    assert value(123, 162, 14, 0.492) < 0  # A real Vindicta build: 75.9% by 14 people.
    assert value(530, 1000, 400) < proven
    # One person's 10,000 games say more about that person than the build.
    assert value(6000, 10000, 1) < 0
    # The same record is worth less on a hero that already wins more.
    assert value(5300, 10000, 4000, 0.52) < proven


def test_copies_fold_into_the_higher_ranked_build(client, assets, data):
    assert rank(client, assets).builds[0].copies == (ORIGINAL,)
    # Same items with a different ability maxed first is a different build.
    row = next(
        r["hero_build"]
        for r in data["builds"]
        if r["hero_build"]["hero_build_id"] == ORIGINAL
    )
    changes = row["details"]["ability_order"]["currency_changes"]
    last = changes[-1]["ability_id"]
    changes[:0] = [dict(ability_id=last, currency_type=1, delta=-1)] * 3
    client.cache_dir /= "changed"
    ranking = rank(client, assets)
    assert ORIGINAL in ids(ranking) and not ranking.builds[0].copies


@pytest.mark.parametrize("build_id", [RESTARTS, MIXED])
def test_steps_left_after_a_full_ability_order_are_dropped(
    client, assets, data, build_id
):
    source = next(
        r["hero_build"]["details"]["ability_order"]["currency_changes"]
        for r in data["builds"]
        if r["hero_build"]["hero_build_id"] == build_id
    )
    assert len(source) == 32

    def steps():
        build = next(
            b for b in rank(client, assets, limit=10).builds if b.build_id == build_id
        )
        assert build_ranking._first_max(build) == 18921423
        return [(s.ability_id, s.unlock) for s in build.ability_order]

    original = [(c["ability_id"], c["currency_type"] == 2) for c in source[:16]]
    assert steps() == original
    # Deadman Danny 892135 starts over without unlocking anything again.
    source[16:] = [c for c in source[16:] if c["currency_type"] == 1]
    client.cache_dir /= "upgrades"
    assert steps() == original
    # A short first run isn't topped up from the second.
    del source[15]
    client.cache_dir /= "short"
    assert steps() == original[:15]
    # An incomplete kit can't show which abilities belong to the hero.
    assets.kits[KELVIN] = assets.kits[KELVIN][:3]
    assert steps()[:15] == original[:15]


def test_path_keeps_sections_order_and_separate_unlocks(client, assets, data):
    best = rank(client, assets).builds[0]
    source = data["builds"][0]["hero_build"]["details"]
    assert [(s.name, s.optional) for s in best.item_path] == [
        (c["name"], bool(c["optional"])) for c in source["mod_categories"]
    ]
    assert [[i.item_id for i in s.items] for s in best.item_path] == [
        [m["ability_id"] for m in c["mods"]] for c in source["mod_categories"]
    ]
    assert all(i.available for s in best.item_path for i in s.items)
    assert [s.unlock for s in best.ability_order].count(True) == 4
    assert sorted(s.cost for s in best.ability_order if not s.unlock) == (
        [1] * 4 + [2] * 4 + [5] * 4
    )
    assert {s.name for s in best.ability_order} == set(KIT)


def test_default_section_names_are_readable(client, assets):
    by_id = {b.build_id: b for b in rank(client, assets, limit=10).builds}
    names = [s.name for s in by_id[RESTARTS].item_path]
    assert names == ["Early Game", "Sustain", "Mid Game", "Sustain", "Optional"]
    assert by_id[648201].item_path[0].name == "Lane"
    assert build_ranking._section_name("#1 MY_BUILD") == "#1 MY_BUILD"


def test_flags_old_builds_and_keeps_missing_items_visible(client, assets):
    ranking = rank(client, assets)
    assert "2026-11-26" in ranking.builds[0].outdated[0]
    assert not ranking.builds[1].outdated  # Updated December 19.
    item = assets.items.by_id[ranking.builds[1].item_path[0].items[0].item_id]

    def entry():
        build = rank(client, assets).builds[1]
        return build.outdated, build.item_path[0].items[0]

    assets.items.by_id[item.id] = replace(item, shopable=False)
    notes, shown = entry()
    assert notes == (f"No longer in the shop: {item.name}.",)
    assert shown.name == item.name and not shown.available
    del assets.items.by_id[item.id]
    notes, shown = entry()
    assert shown.name == f"Unknown item {item.id}" and not shown.available
    assert shown.name in notes[0]


def test_fit_names_enemies_and_items_without_changing_the_order(
    client, assets, monkeypatch
):
    traits = {SEVEN: frozenset({"Spirit", "Stun"}), ABRAMS: frozenset({"Healing"})}
    monkeypatch.setattr(
        build_ranking, "hero_traits", lambda _, key, warnings: traits.get(key)
    )
    plain = rank(client, assets)
    fitted = rank(client, assets, enemies=(SEVEN, ABRAMS, HAZE, SEVEN))
    assert ids(fitted) == ids(plain)
    assert "No reviewed traits for Haze." in fitted.warnings
    for build in fitted.builds:
        assert [(n.need, n.enemy_ids) for n in build.fit] == [
            ("Healing", (ABRAMS,)),
            ("Spirit damage", (SEVEN,)),
            ("Crowd control", (SEVEN,)),
        ]
        path = {i.item_id for s in build.item_path for i in s.items}
        for note in build.fit:
            found = [a.item_id for a in note.answers]
            assert len(found) == len(set(found)) and set(found) <= path
            assert all(assets.items.by_id[i].name in note.text for i in found)
            assert bool(found) != bool(note.unanswered)


WRAITH, DYNAMO, SILVER, HARROW, APOLLO, BILLY, PARADOX = 7, 11, 80, 87, 77, 72, 10
BEBOP, MIRAGE, DRIFTER = 15, 52, 64
CONTROLLERS = {
    SEVEN: {"Stun"},
    WRAITH: {"Lift"},
    DYNAMO: {"Stun"},
    SILVER: {"Movement lock"},
    HARROW: {"Fear"},
    APOLLO: {"Time stop"},
    BILLY: {"Chain"},
    PARADOX: {"Upgraded silence", "Swap"},
    BEBOP: {"Hook"},
    MIRAGE: {"Brief lift"},
    DRIFTER: {"Upgraded silence"},
}


def fit(assets, enemies, *names, optional=()):
    """Notes by need for a build holding the named items."""
    for key in enemies:
        assets.heroes.by_id.setdefault(key, Hero(key, f"H{key}", None, None, True))

    def section(flag, names):
        items = [assets.items.by_name(n) for n in names]
        return build_ranking.PathSection(
            "All",
            flag,
            tuple(build_ranking.PathItem(i.id, i.name, i.shopable) for i in items),
        )

    path = (section(True, optional), section(False, names))
    enemies = {key: frozenset(traits) for key, traits in enemies.items()}
    return {n.need: n for n in build_ranking._fit(path, enemies, assets)}


@pytest.mark.parametrize(
    "name,fails_on",
    [
        ("Unstoppable", set()),
        ("Reactive Barrier", {HARROW}),
        ("Indomitable", {DYNAMO, APOLLO}),
        ("Debuff Reducer", {DYNAMO, APOLLO, BEBOP}),
        # These barriers and cleanses don't respond to control.
        ("Grit", set(CONTROLLERS)),
        ("Spirit Shielding", set(CONTROLLERS)),
        ("Cheat Death", set(CONTROLLERS)),
        # Too little debuff resist, and only sold in Street Brawl.
        ("Cloak of Opportunity", set(CONTROLLERS)),
    ],
)
def test_control_credits_only_items_that_work_on_each_hero(assets, name, fails_on):
    note = fit(assets, CONTROLLERS, name)["Crowd control"]
    works = set(CONTROLLERS) - fails_on
    assert note.enemy_ids == tuple(CONTROLLERS)
    assert {k for a in note.answers for k in a.enemy_ids} == works
    assert set(note.unanswered) == fails_on
    assert (name in note.text) == bool(works)
    assert ("not H" in note.text) == bool(works and fails_on)
    assert ("No confirmed answer" in note.text) == bool(fails_on)
    # Paradox's swap needs no upgrade. Drifter's silence does.
    assert note.after_upgrade == (64,)
    assert "H64 (after an upgrade)" in note.text
    assert "H10 (after an upgrade)" not in note.text


def test_items_combine_to_cover_a_need_and_count_once(assets):
    note = fit(assets, CONTROLLERS, "Reactive Barrier", "Unstoppable")["Crowd control"]
    # Unstoppable has both immunity and debuff resist.
    assert len(note.answers) == 2 and not note.unanswered


@pytest.mark.parametrize(
    "trait,need,yes,no",
    [
        ("Gun", "Bullet damage", "Disarming Hex", "Silencer"),
        ("Gun", "Bullet damage", "Suppressor", "Enchanter's Emblem"),
        ("Gun", "Bullet damage", "Metal Skin", "Berserker"),
        ("Mixed", "Bullet damage", "Weapon Shielding", "Spirit Shielding"),
        ("Mixed", "Spirit damage", "Spirit Shielding", "Weapon Shielding"),
        ("Spirit", "Spirit damage", "Silencer", "Echo Shard"),
        ("Spirit", "Spirit damage", "Inhibitor", "Suppressor"),
        ("Melee", "Melee damage", "Inhibitor", "Suppressor"),
        ("Melee", "Melee damage", "Rebuttal", "Metal Skin"),
        ("Mobile", "Mobility", "Slowing Hex", "Grit"),
        ("Healing", "Healing", "Healbane", "Cheat Death"),
        ("Tank", "High health", "Tankbuster", "Grit"),
        ("Flight", "Flight", "Knockdown", "Majestic Leap"),
        ("Stealth", "Stealth", "Stalker", "Grit"),
    ],
)
def test_each_need_accepts_every_kind_of_answer(assets, trait, need, yes, no):
    enemies = {SEVEN: {trait}}
    note = fit(assets, enemies, yes, no)[need]
    assert [a.item_id for a in note.answers] == [assets.items.by_name(yes).id]
    assert note.text == f"{need} from Seven: {yes}."
    gap = fit(assets, enemies, no)[need]
    assert not gap.answers and gap.unanswered == (SEVEN,)
    assert "No confirmed answer to Seven (looked for" in gap.text


def test_fit_labels_items_the_author_marked_optional(assets):
    note = fit(
        assets,
        CONTROLLERS,
        "Reactive Barrier",
        optional=("Unstoppable", "Reactive Barrier", "Indomitable"),
    )["Crowd control"]
    assert [a.optional for a in note.answers] == [True, False, True]
    assert (
        "Unstoppable (optional), Reactive Barrier (not H87), "
        "Indomitable (optional, not H11, H77)." in note.text
    )


def test_paradox_needs_an_upgrade_only_for_debuff_resist(assets):
    note = fit(
        assets,
        {PARADOX: CONTROLLERS[PARADOX], SEVEN: {"Stun"}, DYNAMO: {"Stun"}},
        "Debuff Reducer",
        "Unstoppable",
        "Reactive Barrier",
    )["Crowd control"]
    assert note.text == (
        "Crowd control from H10, Seven, H11: Debuff Reducer (H10 after an upgrade, "
        "not H11), Unstoppable, Reactive Barrier."
    )
    notes = fit(assets, {PARADOX: CONTROLLERS[PARADOX] | {"Mixed"}}, "Spellbreaker")
    assert "H10 after an upgrade" in notes["Crowd control"].text
    assert notes["Spirit damage"].text == "Spirit damage from H10: Spellbreaker."


def test_fit_records_accept_the_original_positional_arguments():
    answer = build_ranking.FitAnswer(123, False, (10,))
    note = build_ranking.FitNote("Healing", (10,), (answer,), (), "Healing from H10.")
    assert note.text == "Healing from H10."
    assert note.after_upgrade == answer.after_upgrade == ()


def test_upgrade_labels_do_not_repeat_the_same_target(assets):
    enemies = {PARADOX: CONTROLLERS[PARADOX], DYNAMO: CONTROLLERS[DYNAMO]}
    note = fit(assets, enemies, "Debuff Reducer")["Crowd control"]
    assert note.answers[0].after_upgrade == (10,)
    assert "Debuff Reducer (only H10 after an upgrade)." in note.text
    note = fit(assets, {DRIFTER: CONTROLLERS[DRIFTER]}, "Unstoppable")["Crowd control"]
    assert note.text == "Crowd control from H64 (after an upgrade): Unstoppable."


@pytest.mark.parametrize(
    "heroes,expected",
    [
        (
            (PARADOX, HAZE, DYNAMO, APOLLO, BEBOP),
            "Crowd control from Paradox, Haze, Dynamo, Apollo, Bebop: "
            "Debuff Reducer (Paradox after an upgrade, not Dynamo, Apollo, Bebop). "
            "No confirmed answer to Dynamo, Apollo, Bebop (looked for immunity, "
            "20% debuff resist, or a barrier or cleanse that control triggers).",
        ),
        (
            (PARADOX,),
            "Crowd control from Paradox: Debuff Reducer (Paradox after an upgrade).",
        ),
        (
            (DRIFTER,),
            "Crowd control from Drifter (after an upgrade): Debuff Reducer.",
        ),
    ],
)
def test_debuff_reducer_labels_only_the_control_that_needs_an_upgrade(
    assets, heroes, expected
):
    traits = CONTROLLERS | {HAZE: {"Sleep"}}
    for key in heroes:
        assets.heroes.by_id[key] = Hero(key, REVIEWS[key].name, None, None, True)
    enemies = {key: traits[key] for key in heroes}
    assert fit(assets, enemies, "Debuff Reducer")["Crowd control"].text == expected


@pytest.mark.parametrize(
    "item,stat,need,trait,below,minimum",
    [
        ("Debuff Reducer", "StatusResistancePercent", "Crowd control", "Stun", 19, 20),
        ("Focus Lens", "MagicResistReduction", "High health", "Tank", -7, -8),
    ],
)
def test_fit_requires_the_full_stat_minimum(
    assets, item, stat, need, trait, below, minimum
):
    key = assets.items.by_name(item).id
    effect = next(e for e in assets.item_effects[key] if stat in e.properties)
    for value, expected in ((below, False), (minimum, True)):
        assets.item_effects[key] = (
            replace(effect, properties=effect.properties | {stat: str(value)}),
        )
        note = fit(assets, {SEVEN: {trait}}, item)[need]
        assert bool(note.answers) == expected


def test_fit_skips_fury_trance_and_weak_resist_cuts(assets):
    weak = ("Alchemical Fire", "Stalker", "Spirit Strike")
    note = fit(assets, {SEVEN: {"Spirit", "Tank"}}, "Fury Trance", *weak)
    assert not note["Spirit damage"].answers and not note["High health"].answers
    # Crushing Fists cuts 5% per stack, up to six stacks.
    strong = ("Crushing Fists", "Spirit Shredder", "Armor Piercer", "Spirit Snatch")
    note = fit(assets, {SEVEN: {"Tank"}}, *strong)["High health"]
    assert len(note.answers) == len(strong)


def test_every_normal_movement_lock_also_slows(assets):
    tags = {i: {r.tag for r in reasons} for i, reasons in shop_reasons(assets).items()}
    assert [
        assets.items.by_id[i].name
        for i, found in tags.items()
        if Tag.MOBILITY_LOCK in found
        and Tag.SLOW not in found
        and assets.items.by_id[i].tier < 5
    ] == []


def test_thin_data_returns_what_exists_and_says_so(client, assets, data):
    data["stats"] = [
        dict(hero_id=KELVIN, hero_build_id=b, wins=w, losses=30 - w, matches=30)
        | {"players": 9}
        for b, w in ((EDIT, 18), (722326, 12))
    ]
    ranking = rank(client, assets)
    assert ids(ranking) == [EDIT, 722326]
    assert not any(b.proven for b in ranking.builds)
    assert "No Kelvin build has clearly beaten" in ranking.summary
    data["stats"] = []
    client.cache_dir /= "empty"
    empty = rank(client, assets)
    assert not empty.builds and empty.average_win_rate is None
    assert "enough recorded games" in empty.summary
    with pytest.raises(ValueError, match="Unknown hero"):
        rank_builds(client, 999, assets)


def test_unreadable_builds_and_patch_outage_are_reported(client, assets, data):
    data["big-days"] = None
    del data["builds"][1]["hero_build"]["last_updated_timestamp"]
    data["builds"] = [r for r in data["builds"] if r is not data["builds"][3]]
    ranking = rank(client, assets)
    assert len(ranking.builds) == 5 and ranking.major_patch == KNOWN_MAJOR_PATCH
    assert [w for w in ranking.warnings if "could not be read" in w] == [
        "Build 722326 could not be read.",
        "Build 844685 could not be read.",
    ]
    assert any("Patch notes are unavailable" in w for w in ranking.warnings)


def lookups(data):
    return [
        int(r.url.params["build_id"])
        for r in data["requests"]
        if r.url.path.endswith("/builds")
    ]


def test_failed_lookups_keep_the_rest_and_stop_after_two_in_a_row(client, assets, data):
    everyone = ids(rank(client, assets, limit=10))
    data["down"] = {everyone[1], everyone[3]}
    client.cache_dir /= "patchy"
    ranking = rank(client, assets, limit=10)
    assert ids(ranking) == [b for b in everyone if b not in data["down"]]
    assert [w for w in ranking.warnings if "could not be read" in w] == [
        f"Build {everyone[i]} could not be read." for i in (1, 3)
    ]
    data["down"] = {everyone[1], everyone[2]}
    client.cache_dir /= "outage"
    data["requests"].clear()
    ranking = rank(client, assets, limit=10)
    assert ids(ranking) == everyone[:1] and lookups(data) == everyone[:3]
    assert "cut short" in ranking.warnings[-1]
    data["down"] = set(everyone)
    client.cache_dir /= "down"
    ranking = rank(client, assets)
    assert not ranking.builds
    assert ranking.summary.startswith("None of the Kelvin builds could be read")


def test_summary_distinguishes_unreadable_proven_builds_from_weak_records(
    client, assets, data
):
    # EDIT is the only proven build in the recorded sample.
    data["down"] = {EDIT}
    ranking = rank(client, assets)
    assert len(ranking.builds) == 5 and not any(b.proven for b in ranking.builds)
    assert f"Build {EDIT} could not be read." in ranking.warnings
    assert (
        ranking.summary == "No proven Kelvin build could be read. Showing other builds."
    )

    # Give the runner-up a proven record while the leader is still unavailable.
    data["stats"][1]["wins"] += 400
    data["stats"][1]["losses"] -= 400
    client.cache_dir /= "runner-up"
    ranking = rank(client, assets)
    assert ranking.builds[0].proven and ranking.builds[0].build_id == 722326
    assert ranking.summary.startswith("1 of 5 builds shown beat the average for Kelvin")


def test_lookups_stop_at_four_per_place(client, assets, data):
    data["stats"] = [
        dict(hero_id=KELVIN, hero_build_id=i, wins=1, losses=1, matches=2, players=1)
        for i in range(1, 40)
    ]
    ranking = rank(client, assets)
    assert len(lookups(data)) == 20 and not ranking.builds


def test_a_different_build_in_the_response_is_rejected(client, assets, data):
    for row in data["builds"][:2]:
        row["hero_build"]["hero_id"] = SEVEN
    ranking = rank(client, assets)
    assert EDIT not in ids(ranking) and 722326 not in ids(ranking)
    assert f"Build {EDIT} could not be read." in ranking.warnings


def test_right_hero_with_wrong_build_id_is_rejected(client, assets, data, monkeypatch):
    data["stats"] = data["stats"][:1]
    wrong = analytics.builds(client, hero_id=KELVIN, build_id=OUTSIDER)
    assert wrong[0].hero_id == KELVIN and wrong[0].hero_build_id == OUTSIDER
    monkeypatch.setattr(build_ranking, "builds", lambda *args, **kwargs: wrong)
    ranking = rank(client, assets)
    assert not ranking.builds
    assert f"Build {EDIT} could not be read." in ranking.warnings


def test_major_patch_uses_change_count_and_flags_mixed_windows(
    client, assets, data, monkeypatch
):
    def post(day, changes, source="steam"):
        content = '<p class="bb_paragraph">- Seven: Cooldown reduced</p>' * changes
        return dict(pub_date=f"2026-12-{day}T18:00:00Z", source=source, content=content)

    assert latest_major_patch(client) == KNOWN_MAJOR_PATCH
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    import audit_item_tags

    assert audit_item_tags.patch_warnings(client) == []
    data["patches"] = [post(18, 40), post(17, 300, "forum"), post(10, 279)]
    client.cache_dir /= "patched"
    ranking = rank(client, assets)
    assert analytics.DAY * (ranking.major_patch // analytics.DAY) == 1796860800
    assert any("before the major patch on 2026-12-10" in w for w in ranking.warnings)
    assert audit_item_tags.patch_warnings(client) == [
        f"Newer major patch. Raise KNOWN_MAJOR_PATCH to {ranking.major_patch}."
    ]
    # The live feed always holds ten posts, so an empty one is a fault.
    data["patches"] = []
    client.cache_dir /= "empty"
    assert any(
        "Patch notes are unavailable" in w for w in rank(client, assets).warnings
    )
    assert "unavailable" in audit_item_tags.patch_warnings(client)[0]
    data["patches"] = [post(18, 1)]
    data["big-days"] = ["2026-12-19T01:00:00Z"]
    client.cache_dir /= "curated"
    assert rank(client, assets).major_patch == 1797642000


def test_summary_preserves_leading_article_in_hero_name(client, assets):
    assets.heroes.by_id[KELVIN] = replace(
        assets.heroes.by_id[KELVIN], name="The Doorman"
    )
    assert "beat the average for The Doorman" in rank(client, assets).summary


def test_running_out_of_time_cuts_the_list_without_blaming_patch_notes(
    client, assets, monkeypatch
):
    lookup = build_ranking.builds
    calls = []

    def lookups_then_cancel(*args, **kwargs):
        calls.append(kwargs["build_id"])
        if len(calls) == 2:
            client.cancelled = True  # As when the budget runs out or the player leaves.
        return lookup(*args, **kwargs)

    monkeypatch.setattr(build_ranking, "builds", lookups_then_cancel)
    ranking = rank(client, assets)
    assert len(ranking.builds) == 1 and len(calls) == 2
    assert ranking.warnings == (
        "Build lookups took too long, so the list is cut short.",
    )


def test_explicit_dates_never_borrow_an_earlier_saved_window(client, assets, data):
    start = WINDOW.min_unix_timestamp
    analytics.hero_build_stats(client, [KELVIN], filters=Filters(start - 86400))
    data["stats"] = None
    with pytest.raises(analytics.DeadlockAPIError):
        rank_builds(client, KELVIN, assets, filters=Filters(start))


def test_each_ranking_reports_only_its_own_saved_data(client, assets):
    client.oldest_fallback_s = 7200.0  # Left over from an earlier ranking.
    assert not any("saved" in w for w in rank(client, assets).warnings)


def test_time_running_out_after_the_last_build_still_flags_patch_notes(
    client, assets, monkeypatch
):
    notes = build_ranking.latest_major_patch

    def out_of_time(*args):
        client.cancelled = True  # Every build has loaded by now.
        return notes(*args)

    monkeypatch.setattr(build_ranking, "latest_major_patch", out_of_time)
    ranking = rank(client, assets)
    assert len(ranking.builds) == 5
    assert ranking.warnings == (
        "Patch notes are unavailable. A newer major patch may exist.",
    )
