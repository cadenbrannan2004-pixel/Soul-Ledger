"""Kelvin's builds from December 5-18, 2026, trimmed to nine with authors removed."""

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
from soulledger.assets import load_assets
from soulledger.build_ranking import rank_builds, score
from soulledger.recommender import Tag

FIXTURES = Path(__file__).with_name("fixtures")
KELVIN, SEVEN, ABRAMS, HAZE = 12, 2, 6, 13
WINDOW = Filters(1796428800, 1797638399)
EDIT, ORIGINAL, OUTSIDER = 986185, 958868, 229306


@pytest.fixture
def data():
    recorded = json.loads((FIXTURES / "kelvin-builds.json").read_text())
    return copy.deepcopy(recorded) | {"big-days": [], "patches": [], "requests": []}


@pytest.fixture
def client(tmp_path, data):
    def respond(request):
        data["requests"].append(request)
        name = request.url.path.split("/")[-1]
        rows = {
            "heroes": [
                dict(id=i, name=n, player_selectable=True)
                for i, n in (
                    (KELVIN, "Kelvin"),
                    (SEVEN, "Seven"),
                    (ABRAMS, "Abrams"),
                    (HAZE, "Haze"),
                )
            ],
            "items": json.loads((FIXTURES / "shop-items.json").read_text())
            + [
                dict(id=int(k), name=v, type="ability")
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
    assert best.pick_share == pytest.approx(16055 / 99171)
    assert best.proven and not best.fit
    assert (
        "54.4% of 16,055 games across 6,882 players" in best.reason
        and "Kelvin" in best.reason
    )
    assert "who plays it" in ranking.caveat
    assert ranking.window_start == WINDOW.min_unix_timestamp
    source = ast.parse(Path(build_ranking.__file__).read_text())
    imported = {n.module for n in ast.walk(source) if isinstance(n, ast.ImportFrom)}
    assert "soulledger.buy_plan" not in imported


def test_lucky_records_stay_below_proven_builds():
    def value(wins, matches, players, average=0.5):
        row = analytics.HeroBuildStats(
            KELVIN, 1, wins, matches - wins, matches, players
        )
        return score(row, average)

    proven = value(5300, 10000, 4000)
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
    assert {s.name for s in best.ability_order} <= set(data["abilities"].values())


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
    monkeypatch.setattr(build_ranking, "hero_traits", lambda _, key: traits.get(key))
    plain = rank(client, assets)
    fitted = rank(client, assets, enemies=(SEVEN, ABRAMS, HAZE, SEVEN))
    assert ids(fitted) == ids(plain)
    assert "No reviewed traits for Haze." in fitted.warnings
    for build in fitted.builds:
        assert [n.tag for n in build.fit] == [
            Tag.ANTI_HEAL,
            Tag.SPIRIT_RESIST,
            Tag.CC_IMMUNITY,
        ]
        path = {i.item_id for s in build.item_path for i in s.items}
        for note in build.fit:
            assert len(note.item_ids) == len(set(note.item_ids))
            assert set(note.item_ids) <= path
            assert all(assets.items.by_id[i].name in note.text for i in note.item_ids)
            assert note.item_ids or "nothing in this build" in note.text
        assert build.fit[0].enemy_ids == (ABRAMS,) and "Abrams" in build.fit[0].text
        assert "Seven" in build.fit[1].text


def test_item_tags_count_once_and_skip_token_resistance(assets):
    def tags(name):
        return build_ranking._item_tags(assets.items.by_name(name).id, assets)

    assert Tag.SPIRIT_RESIST not in tags("Echo Shard")
    # Innate and passive resistance on one item still make a single tag.
    assert Tag.SPIRIT_RESIST in tags("Spirit Resilience")
    assert Tag.BULLET_DEFENSE in tags("Metal Skin")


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


def test_major_patch_uses_change_count_and_flags_mixed_windows(client, assets, data):
    def post(day, changes, source="steam"):
        content = '<p class="bb_paragraph">- Seven: Cooldown reduced</p>' * changes
        return dict(pub_date=f"2026-12-{day}T18:00:00Z", source=source, content=content)

    assert latest_major_patch(client) == KNOWN_MAJOR_PATCH
    data["patches"] = [post(18, 40), post(17, 300, "forum"), post(10, 279)]
    client.cache_dir /= "patched"
    ranking = rank(client, assets)
    assert analytics.DAY * (ranking.major_patch // analytics.DAY) == 1796860800
    assert any("before the major patch on 2026-12-10" in w for w in ranking.warnings)
    data["big-days"] = ["2026-12-19T01:00:00Z"]
    client.cache_dir /= "curated"
    assert rank(client, assets).major_patch == 1797642000
