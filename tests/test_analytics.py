"""Replay trimmed Deadlock API responses recorded 2026-12-17, entirely offline."""

import json
from pathlib import Path
from unittest.mock import Mock

import httpx
import pytest

from soulledger import analytics as api
from soulledger.api import DeadlockAPIClient, DeadlockAPIError

FIXTURES = Path(__file__).with_name("fixtures")


@pytest.fixture
def recorded(tmp_path, monkeypatch):
    requests = []
    clock = Mock(return_value=1797531405)
    monkeypatch.setattr(api, "time", Mock(time=clock))

    def replay(request):
        requests.append(request)
        endpoint = request.url.path.rsplit("/", 1)[1]
        return httpx.Response(
            200, json=json.loads((FIXTURES / f"{endpoint}.json").read_text())
        )

    with DeadlockAPIClient(
        cache_dir=tmp_path, transport=httpx.MockTransport(replay), clock=clock
    ) as client:
        yield client, requests, clock


@pytest.mark.parametrize(
    ("fetch", "endpoint", "expected"),
    [
        (
            api.hero_counter_stats,
            "hero-counter-stats",
            api.HeroCounterStats(20, 66, 43479, 89681),
        ),
        (
            api.hero_synergy_stats,
            "hero-synergy-stats",
            api.HeroSynergyStats(1, 2, 100279, 180492),
        ),
    ],
)
def test_pairs_and_default_window(recorded, fetch, endpoint, expected):
    client, requests, clock = recorded
    assert fetch(client, ttl_s=60)[0] == expected
    assert requests[0].url.path == f"/v1/analytics/{endpoint}"
    assert dict(requests[0].url.params) == {
        "game_mode": "normal",
        "min_matches": "20",
        "min_unix_timestamp": "1796256000",
        "same_lane_filter": "false",
    }
    clock.return_value += 59
    assert fetch(client, ttl_s=60)[0] == expected
    assert len(requests) == 1
    clock.return_value += 2
    fetch(client, ttl_s=60)
    assert len(requests) == 2


def test_custom_filters_and_historical_anchor(recorded):
    client, requests, _ = recorded
    filters = api.Filters(
        max_unix_timestamp=1797465600, min_average_badge=61, max_average_badge=95
    )
    api.hero_counter_stats(
        client,
        filters=filters,
        game_mode="street_brawl",
        same_lane_filter=True,
        min_matches=80,
    )
    assert dict(requests[0].url.params) == {
        "game_mode": "street_brawl",
        "min_matches": "80",
        "same_lane_filter": "true",
        "min_unix_timestamp": "1796256000",
        "max_unix_timestamp": "1797465600",
        "min_average_badge": "61",
        "max_average_badge": "95",
    }


def test_build_popularity_order_and_item_groups(recorded):
    client, requests, _ = recorded
    first, second = api.builds(client, hero_id=1, start=0, limit=2)
    assert requests[0].url.path == "/v1/builds"
    assert dict(requests[0].url.params) == {
        "hero_id": "1",
        "only_latest": "true",
        "start": "0",
        "limit": "2",
        "sort_by": "weekly_favorites",
        "sort_direction": "desc",
    }
    assert first.hero_build_id == 18824 and first.hero_id == 1
    assert first.num_favorites is None and first.num_weekly_favorites == 2824
    assert first.last_updated > 0
    assert [e.ability_id for e in first.ability_order] == [
        1593133799,
        1593133799,
        491391007,
    ]
    assert first.ability_order[0] == api.AbilityEvent(1593133799, True, 1)
    assert first.item_path[0] == api.ItemGroup(
        "Early Game 500 Souls", False, (668299740, 558396679)
    )
    assert second.item_path[1].optional
    assert second.name == "SN|P3R : Molten Fury"
    stats = api.hero_build_stats(client, [2, 1, 2])
    assert requests[1].url.path == "/v1/analytics/hero-build-stats"
    assert requests[1].url.params.get_list("hero_ids") == ["1,2"]
    assert stats[1] == api.HeroBuildStats(
        1, second.hero_build_id, 63429, 62256, 125685, 42603
    )
    assert api.hero_build_stats(client, [1, 2]) == stats
    assert len(requests) == 2
    with pytest.raises(ValueError, match="hero ID"):
        api.hero_build_stats(client, [])


def test_optional_build_fields(tmp_path):
    row = json.loads((FIXTURES / "builds.json").read_text())[0]
    row["hero_build"]["details"] = {
        "ability_order": None,
        "mod_categories": [{"name": "Optional"}],
    }
    transport = httpx.MockTransport(lambda request: httpx.Response(200, json=[row]))
    with DeadlockAPIClient(cache_dir=tmp_path, transport=transport) as client:
        (build,) = api.builds(client, build_id=18824)
    assert build.ability_order == ()
    assert build.item_path[0].item_ids == ()
    del row["hero_build"]["hero_id"]
    with DeadlockAPIClient(cache_dir=tmp_path / "bad", transport=transport) as client:
        with pytest.raises(ValueError, match="community build"):
            api.builds(client, build_id=18824)


def test_wpa_and_purchase_filter(recorded):
    client, requests, _ = recorded
    row = api.item_wpa_stats(
        client,
        hero_ids=[1, 2],
        filters=api.Filters(min_unix_timestamp=1796256000),
        min_purchases=50,
    )[0]
    assert requests[0].url.path == "/v1/analytics/item-wpa-stats"
    assert dict(requests[0].url.params) == {
        "hero_ids": "1,2",
        "min_purchases": "50",
        "min_unix_timestamp": "1796256000",
    }
    assert isinstance(row, api.ItemWpaStats)
    assert row.item_id == 2108215830 and row.purchases == 1785
    assert row.wpa_low < row.wpa < row.wpa_high
    assert row.wpa == pytest.approx(4.3521825)


@pytest.mark.parametrize("status", [404, 410, 200, 500])
def test_wpa_availability(tmp_path, status):
    transport = httpx.MockTransport(lambda request: httpx.Response(status, json=[]))
    with DeadlockAPIClient(
        cache_dir=tmp_path, transport=transport, max_retries=0
    ) as client:
        if status == 500:
            with pytest.raises(DeadlockAPIError):
                api.item_wpa_stats(client)
        else:
            assert api.item_wpa_stats(client) == ([] if status == 200 else None)


def test_lane_filters_have_distinct_cache_entries(recorded):
    client, requests, _ = recorded
    for same_lane in (True, False, True, False):
        api.hero_counter_stats(client, same_lane_filter=same_lane)
    assert len(requests) == 2
    assert [r.url.params["same_lane_filter"] for r in requests] == ["true", "false"]


def test_wpa_omits_unspecified_heroes_and_rejects_empty_list(recorded):
    client, requests, _ = recorded
    api.item_wpa_stats(client, hero_ids=None)
    assert "hero_ids" not in requests[0].url.params
    with pytest.raises(ValueError, match="hero ID"):
        api.item_wpa_stats(client, hero_ids=[])
    assert len(requests) == 1


def test_purchase_history_is_hero_specific_cached_and_pre_draft(recorded):
    client, requests, _ = recorded
    stats = api.purchase_history(client, 1797485444)
    assert stats.by_hero[13][98582110] == 5456
    assert stats.by_hero[6][98582110] == 808782
    assert stats.window_end == 1797465599
    assert dict(requests[0].url.params) == {
        "bucket": "hero",
        "min_matches": "20",
        "game_mode": "normal",
        "min_unix_timestamp": "1796256000",
        "max_unix_timestamp": "1797465599",
    }
    assert api.purchase_history(client, 1797486000) == stats
    assert len(requests) == 1


def test_build_stats_reject_more_wins_than_games(tmp_path):
    row = dict(hero_id=1, hero_build_id=2, wins=31, losses=0, matches=30, players=9)
    with DeadlockAPIClient(
        cache_dir=tmp_path,
        transport=httpx.MockTransport(lambda _: httpx.Response(200, json=[row])),
    ) as client:
        with pytest.raises(ValueError, match="match counts"):
            api.hero_build_stats(client, [1])


@pytest.mark.parametrize(
    "bad",
    [
        None,
        [],  # Caching this would hide every plan for the day.
        [{"bucket": 1, "item_id": 2, "matches": False}],
        [{"bucket": 1, "item_id": 2, "matches": 30}] * 2,
    ],
)
def test_purchase_history_rejects_invalid_counts(tmp_path, bad):
    with DeadlockAPIClient(
        cache_dir=tmp_path,
        transport=httpx.MockTransport(
            lambda _: httpx.Response(200, json=bad if bad is not None else {})
        ),
    ) as client:
        with pytest.raises(ValueError):
            api.purchase_history(client, 1797485444)
    assert not [p for p in tmp_path.rglob("*") if p.is_file()]


@pytest.mark.parametrize(
    "players,steps,mods",
    [
        (10, None, None),  # More players than games.
        (9, {"delta": 1}, None),  # A step that refunds points.
        (9, {"ability_id": "1593133799"}, None),
        (9, None, {"ability_id": -1}),
        (9, None, {"ability_id": 1.5}),
    ],
)
def test_build_numbers_are_whole_and_consistent(tmp_path, players, steps, mods):
    stats = dict(hero_id=1, hero_build_id=2, wins=3, losses=6, matches=9)
    row = json.loads((FIXTURES / "builds.json").read_text())[0]
    details = row["hero_build"]["details"]
    details["ability_order"]["currency_changes"][0].update(steps or {})
    details["mod_categories"][0]["mods"][0].update(mods or {})
    transport = httpx.MockTransport(
        lambda request: httpx.Response(
            200,
            json=[stats | {"players": players}]
            if request.url.path.endswith("stats")
            else [row],
        )
    )
    with DeadlockAPIClient(cache_dir=tmp_path, transport=transport) as client:
        if players > stats["matches"]:
            with pytest.raises(ValueError, match="player count"):
                api.hero_build_stats(client, [1])
        else:
            assert api.hero_build_stats(client, [1])
            with pytest.raises(ValueError):
                api.builds(client, build_id=18824)


def test_saved_windows_reach_back_exactly_two_weeks():
    tried = []

    def missing(start):
        tried.append(start)
        raise ValueError("No saved response")

    assert api.previous_window(100 * api.DAY, missing) is None
    assert tried == [(100 - days) * api.DAY for days in range(1, 15)]


def test_saved_purchases_come_only_from_yesterday_after_the_major_patch(
    recorded, monkeypatch
):
    client, requests, _ = recorded
    midnight = 1797485444 // api.DAY * api.DAY
    saved = api.purchase_history(client, midnight)
    assert api.saved_purchase_history(client, midnight + api.DAY) == saved
    assert api.saved_purchase_history(client, midnight + 2 * api.DAY) is None
    # Yesterday's window would then start before the patch.
    monkeypatch.setattr(api, "KNOWN_MAJOR_PATCH", midnight - 14 * api.DAY + 1)
    assert api.saved_purchase_history(client, midnight + api.DAY) is None
    assert len(requests) == 1
