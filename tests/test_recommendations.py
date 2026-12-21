"""Hero-select routes with recorded kits, item counts, matchups and Kelvin builds."""

import asyncio
import json
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path
from threading import Event, Lock
from time import monotonic, sleep
from unittest.mock import Mock

import httpx
import pytest
from fastapi.testclient import TestClient

from soulledger import analytics, api
from soulledger.analytics import DAY
from soulledger.api import DeadlockAPIClient
from soulledger.service import app as service

FIXTURES = Path(__file__).with_name("fixtures")
START = 1797485444
DRAFT = dict(
    your_team=[13, 67, 79, 64, 19, 72], enemy_team=[63, 66, 4, 18, 6, 11], hero_id=13
)
KELVIN = DRAFT | {"hero_id": 12, "your_team": [12, 67, 79, 64, 19, 72]}
BUILDS = {"hero_id": 12, "enemy_team": DRAFT["enemy_team"]}


@pytest.fixture
def data(recorded_draft):
    recorded = json.loads((FIXTURES / "kelvin-builds.json").read_text())
    ids = {v: int(k) for k, v in recorded["abilities"].items()}
    for row in recorded_draft["items"]:
        if row["type"] == "ability" and row["name"] in ids:
            row["id"] = ids[row["name"]]
    for name in ("hero-counter-stats", "hero-synergy-stats"):
        recorded_draft[name] = json.loads((FIXTURES / f"{name}.json").read_text())
    return recorded_draft | {
        "big-days": [],
        "patches": [{"source": "steam", "content": "Minor fixes"}],
        "hero-build-stats": recorded["stats"],
        "builds": recorded["builds"],
    }


@pytest.fixture
def upstream(data, monkeypatch, tmp_path):
    calls = []

    def respond(request):
        name = request.url.path.split("/")[-1]
        calls.append(name)
        rows = data[name]
        if isinstance(rows, Exception):
            raise rows
        if rows is None:
            raise httpx.ConnectError("private upstream details")
        if callable(rows):
            return rows()
        if name == "builds":
            wanted = int(request.url.params["build_id"])
            rows = [r for r in rows if r["hero_build"]["hero_build_id"] == wanted]
        return httpx.Response(200, json=rows)

    monkeypatch.setattr(service, "time", lambda: START)
    monkeypatch.setattr(
        service,
        "DeadlockAPIClient",
        partial(
            DeadlockAPIClient,
            base_url="https://example.org",
            api_key="",
            cache_dir=tmp_path,
            transport=httpx.MockTransport(respond),
        ),
    )
    return calls


def test_plan_alone_explains_both_effects_and_skipped_control(upstream):
    with TestClient(service.app) as client:
        plan = client.post("/api/buy-plan", json=DRAFT).json()
    assert plan["status"] == "ready" and not plan["warnings"]
    first = plan["purchases"][0]
    assert first["item"]["name"] == "Toxic Bullets"
    assert first["timing"] == "Midgame" and not first["buy_separately"]
    assert first["item"]["slot"] == "Weapon" and first["item"]["tier"] == 3
    assert first["item"]["cost"] == 3200
    assert first["needs"] == ["Healing", "Tank"]
    assert [(e["tag"], e["mode"]) for e in first["effects"]] == [
        ("Anti-heal", "passive"),
        ("Anti-tank", "passive"),
    ]
    assert "Abrams" in first["reason"] and 6 in first["enemy_ids"]
    control = next(n for n in plan["skipped"] if n["need"] == "Control")
    assert control["reason"] == "below_threshold"
    assert control["score"] < control["threshold"] == 5.25
    assert "hero-build-stats" not in upstream and "builds" not in upstream


def test_hero_alone_and_opponents_have_same_ranking(data, upstream):
    # Preserve a legacy item in the author's path even though the shop lost it.
    path = data["builds"][0]["hero_build"]["details"]["mod_categories"]
    legacy = path[0]["mods"][0]["ability_id"]
    next(i for i in data["items"] if i.get("id") == legacy)["shopable"] = False
    with TestClient(service.app) as client:
        plain = client.post("/api/builds", json={"hero_id": 12}).json()
        fitted = client.post("/api/builds", json=BUILDS).json()
    assert plain["status"] == "ready" and "who plays it" in plain["caveat"]
    assert "earlier versions" in plain["caveat"]
    assert [b["build_id"] for b in plain["builds"]] == [
        986185,
        722326,
        648201,
        844685,
        229306,
    ]
    for left, right in zip(plain["builds"], fitted["builds"], strict=True):
        assert not left["fit"] and right["fit"]
        assert left == right | {"fit": []}
    best = fitted["builds"][0]
    assert best["proven"] and best["players"] == 6882 and best["matches"] == 16055
    assert (
        "Kelvin" in best["reason"] and "before the major patch" in best["outdated"][0]
    )
    assert best["ability_order"][0]["name"] == "Frost Grenade"
    assert any("Abrams" in note["text"] for note in best["fit"])
    missing = best["item_path"][0]["items"][0]
    assert (
        missing["item_id"] == legacy
        and not missing["available"]
        and not missing["effects"]
    )
    assert any(i["effects"] for s in best["item_path"] for i in s["items"])
    assert not {"item-stats", "hero-counter-stats", "hero-synergy-stats"}.intersection(
        upstream
    )


def test_stalled_purchases_do_not_block_predictions_or_builds(upstream, monkeypatch):
    started, release = Event(), Event()
    load = service.purchase_history

    def stall(client, cutoff):
        started.set()
        assert release.wait(10)
        return load(client, cutoff)

    monkeypatch.setattr(service, "purchase_history", stall)
    with TestClient(service.app) as client, ThreadPoolExecutor(3) as pool:
        plan = pool.submit(client.post, "/api/buy-plan", json=KELVIN)
        try:
            assert started.wait(5)
            prediction = pool.submit(client.post, "/api/matchup", json=KELVIN)
            builds = pool.submit(client.post, "/api/builds", json=BUILDS)
            assert "win_probability" in prediction.result(5).json()
            assert builds.result(5).json()["builds"]
        finally:
            release.set()
        assert plan.result(5).json()["purchases"]
    assert (
        upstream.count("hero-counter-stats")
        == upstream.count("hero-synergy-stats")
        == 1
    )


def test_plan_and_prediction_share_the_day_and_refresh_at_midnight(
    upstream, monkeypatch
):
    clock = Mock(return_value=START)
    history = Mock(wraps=service.purchase_history)
    monkeypatch.setattr(service, "time", clock)
    monkeypatch.setattr(service, "purchase_history", history)
    with TestClient(service.app) as client:
        for day in range(2):
            clock.return_value = START + day * DAY
            assert client.post("/api/matchup", json=DRAFT).is_success
            plan = client.post("/api/buy-plan", json=DRAFT).json()
            clock.return_value += 1
            assert (
                client.post("/api/buy-plan", json=DRAFT | {"side": "Team1"}).json()
                == plan
            )
            assert history.call_count == day + 1
            for name in ("hero-counter-stats", "hero-synergy-stats", "item-stats"):
                assert upstream.count(name) == day + 1


@pytest.mark.parametrize(
    "failed,expected",
    [
        ("item-stats", (200, 503, 200)),
        ("hero-build-stats", (200, 200, 503)),
        ("hero-counter-stats", (503, 503, 200)),
        ("model", (503, 200, 200)),
    ],
)
def test_failures_are_local_and_retryable(
    data, upstream, monkeypatch, failed, expected
):
    if failed == "model":
        monkeypatch.setattr(
            service.WinModel, "load", Mock(side_effect=FileNotFoundError())
        )
    else:
        good = data[failed]
        data[failed] = None
    with TestClient(service.app) as client:
        for path, body, code in zip(
            ("matchup", "buy-plan", "builds"),
            (KELVIN, KELVIN, BUILDS),
            expected,
            strict=True,
        ):
            r = client.post("/api/" + path, json=body)
            assert r.status_code == code and "private upstream" not in r.text
            if code == 503:
                assert r.json()["detail"]
            elif path != "matchup":
                assert r.json()["status"] == "ready"
        if failed != "model":
            data[failed] = good
            assert client.post("/api/buy-plan", json=KELVIN).json()["status"] == "ready"
            assert client.post("/api/builds", json=BUILDS).json()["status"] == "ready"


def test_quiet_draft_and_missing_evidence_are_distinct(data, upstream):
    mixed = dict(
        your_team=[10, 7, 6, 18, 3, 13], enemy_team=[84, 87, 52, 2, 15, 81], hero_id=10
    )
    with TestClient(service.app) as client:
        quiet = client.post("/api/buy-plan", json=mixed).json()
        sparse = client.post("/api/buy-plan", json=mixed | {"hero_id": 7}).json()
    assert not quiet["purchases"] and quiet["status"] == "no_special_purchases"
    assert not sparse["purchases"] and sparse["status"] == "insufficient_evidence"


def test_build_lookup_outage_and_missing_traits_are_visible(data, upstream):
    data["builds"] = None
    next(h for h in data["heroes"] if h["id"] == 6)["items"] = {}
    with TestClient(service.app) as client:
        builds = client.post("/api/builds", json=BUILDS).json()
        plan = client.post("/api/buy-plan", json=KELVIN).json()
    assert not builds["builds"] and builds["status"] == "unavailable"
    assert "Build 986185 could not be read." in builds["warnings"]
    assert "No reviewed traits for Abrams." in builds["warnings"]
    assert plan["missing_traits"] == [6] and "Abrams" in plan["warnings"][0]


def test_bad_build_data_can_be_retried_without_losing_other_builds(data, upstream):
    leader = data["hero-build-stats"][0]
    players = leader["players"]
    leader["players"] = -200
    section = data["builds"][0]["hero_build"]["details"]["mod_categories"][0]
    with TestClient(service.app) as client:
        assert client.post("/api/builds", json=BUILDS).status_code == 503
        leader["players"] = players
        section["name"] = None
        partial = client.post("/api/builds", json=BUILDS).json()
        assert partial["status"] == "ready" and len(partial["builds"]) == 5
        assert "Build 986185 could not be read." in partial["warnings"]
        section["name"] = "Lane"
        repaired = client.post("/api/builds", json=BUILDS).json()
        assert repaired["builds"][0]["build_id"] == 986185


@pytest.mark.parametrize(
    "path,body,code",
    [
        ("buy-plan", {"hero_id": 12}, 422),
        ("buy-plan", KELVIN | {"hero_id": 6}, 400),
        ("builds", {"hero_id": True}, 422),
        ("builds", {"hero_id": 999}, 400),
        ("builds", BUILDS | {"enemy_team": [1, 2]}, 422),
        ("builds", BUILDS | {"enemy_team": [1, 2, 3, 4, 6, 6]}, 400),
        ("builds", BUILDS | {"enemy_team": [1, 2, 3, 4, 6, 12]}, 400),
        ("builds", BUILDS | {"enemy_team": [1, 2, 3, 4, 6, 999]}, 400),
        ("builds", KELVIN, 422),
    ],
)
def test_invalid_picks_skip_all_analytics(upstream, path, body, code):
    with TestClient(service.app) as client:
        assert client.post("/api/" + path, json=body).status_code == code
    assert upstream == ["heroes", "items", "build-tags"]


@pytest.mark.parametrize("latency,count", [(1, 5), (2, 4), (3, 2), (4.5, 1)])
def test_slow_successful_calls_share_one_budget(upstream, monkeypatch, latency, count):
    clock = Mock(return_value=0)
    monkeypatch.setattr(service, "monotonic", clock)
    monkeypatch.setattr(api, "monotonic", clock)
    fetch = DeadlockAPIClient._fetch_json

    def slow(client, path, query):
        assert clock.return_value < 9
        clock.return_value += latency
        return fetch(client, path, query)

    with TestClient(service.app) as client:
        monkeypatch.setattr(DeadlockAPIClient, "_fetch_json", slow)
        ranking = client.post("/api/builds", json=BUILDS).json()
    assert clock.return_value < 15
    assert len(ranking["builds"]) == count
    assert any("cut short" in w for w in ranking["warnings"]) == (count < 5)
    assert ("patches" in upstream) == (count == 5)


def test_unresponsive_build_worker_has_a_hard_timeout(upstream, monkeypatch):
    release = Event()

    def stalled(*args, **kwargs):
        assert release.wait(5)

    monkeypatch.setattr(service, "rank_builds", stalled)
    # The worst wait a player sees: the budget plus one call's timeout.
    assert service.BUILD_RESPONSE_TIMEOUT_S == service.BUILD_LOOKUP_BUDGET_S + 5 == 14
    monkeypatch.setattr(service, "BUILD_RESPONSE_TIMEOUT_S", 0.1)
    with TestClient(service.app) as client:
        try:
            assert client.post("/api/builds", json=BUILDS).status_code == 503
        finally:
            release.set()


def test_builds_can_overlap_and_only_priors_share_the_matchup_client(
    upstream, monkeypatch
):
    started, release = Event(), Event()
    builds = []
    rank = service.rank_builds
    load = Mock(wraps=service.purchase_history)
    monkeypatch.setattr(service, "purchase_history", load)

    def blocked_first(client, *args, **kwargs):
        builds.append(client)
        if len(builds) == 1:
            started.set()
            assert release.wait(10)
        return rank(client, *args, **kwargs)

    monkeypatch.setattr(service, "rank_builds", blocked_first)
    with TestClient(service.app) as client, ThreadPoolExecutor(2) as pool:
        state = client.app_state
        priors = service.build_priors

        def locked(main, *args, **kwargs):
            assert main is state["client"]
            assert state["matchup_lock"].locked()
            return priors(main, *args, **kwargs)

        monkeypatch.setattr(service, "build_priors", locked)
        first = pool.submit(client.post, "/api/builds", json=BUILDS)
        try:
            assert started.wait(5)
            second = pool.submit(client.post, "/api/builds", json=BUILDS)
            assert second.result(5).json()["builds"]
            assert client.post("/api/buy-plan", json=DRAFT).json()["purchases"]
            assert len({*builds, load.call_args.args[0], state["client"]}) == 4
        finally:
            release.set()
        assert first.result(5).json()["builds"]


def test_failed_purchase_query_is_shared_then_retryable(data, upstream, monkeypatch):
    good, data["item-stats"] = data["item-stats"], None
    release, waiting = Event(), Event()
    load = service.purchase_history

    def stall(client, midnight):
        assert release.wait(10)
        return load(client, midnight)

    attempt = Mock(side_effect=stall)
    monkeypatch.setattr(service, "purchase_history", attempt)
    with TestClient(service.app) as client, ThreadPoolExecutor(4) as pool:
        history = client.app_state["history"]
        seen = []
        lock = Lock()

        def track(start):
            future = history(start)
            with lock:
                seen.append(future)
                if len(seen) == 4:
                    waiting.set()
            return future

        client.app_state["history"] = track
        requests = [
            pool.submit(client.post, "/api/buy-plan", json=DRAFT) for _ in range(4)
        ]
        try:
            assert waiting.wait(5)
            assert len(set(seen)) == 1
        finally:
            release.set()
        assert all(r.result(5).status_code == 503 for r in requests)
        assert upstream.count("item-stats") == attempt.call_count == 1
        data["item-stats"] = good
        assert client.post("/api/buy-plan", json=DRAFT).json()["purchases"]
        assert upstream.count("item-stats") == 2


@pytest.mark.parametrize("fault", [[], OSError("private storage error")])
def test_malformed_purchase_data_and_disk_failures(data, upstream, fault):
    good, data["item-stats"] = data["item-stats"], fault
    with TestClient(service.app) as client:
        failure = client.post("/api/buy-plan", json=DRAFT)
        assert failure.status_code == 503 and "private" not in failure.text
        assert client.post("/api/matchup", json=DRAFT).is_success
        data["item-stats"] = good
        assert client.post("/api/buy-plan", json=DRAFT).is_success


def test_empty_build_responses_do_not_stick(data, upstream):
    stats, rows = data["hero-build-stats"], data["builds"]
    data["hero-build-stats"] = []
    with TestClient(service.app) as client:
        assert client.post("/api/builds", json=BUILDS).status_code == 503
        data["hero-build-stats"] = stats
        data["builds"] = []
        assert client.post("/api/builds", json=BUILDS).json()["status"] == "unavailable"
        data["builds"] = rows
        assert len(client.post("/api/builds", json=BUILDS).json()["builds"]) == 5


@pytest.mark.parametrize("delay", [7200, DAY])
def test_saved_data_has_an_age_and_refreshes_after_recovery(
    data, upstream, monkeypatch, delay
):
    clock = Mock(return_value=START)
    monkeypatch.setattr(service, "time", clock)
    monkeypatch.setattr(analytics, "time", Mock(time=clock))
    monkeypatch.setattr(
        service, "DeadlockAPIClient", partial(service.DeadlockAPIClient, clock=clock)
    )
    with TestClient(service.app) as client:
        plan = client.post("/api/buy-plan", json=DRAFT).json()
        ranking = client.post("/api/builds", json=BUILDS).json()
    clock.return_value += delay
    saved = data.copy()
    data.update({"hero-build-stats": None, "builds": None, "item-stats": None})
    with TestClient(service.app) as client:
        older = client.post("/api/builds", json=BUILDS).json()
        assert older["builds"] == ranking["builds"]
        assert older["window_start"] == ranking["window_start"]
        age = "1 day" if delay == DAY else "2 hours"
        assert f"{age} old" in older["warnings"][-1]
        fallback = client.post("/api/buy-plan", json=DRAFT).json()
        assert fallback["purchases"] == plan["purchases"]
        if delay == DAY:
            assert "1 day ago" in fallback["warnings"][-1]
            assert upstream.count("item-stats") == 2
        data.update(saved)
        assert not client.post("/api/buy-plan", json=DRAFT).json()["warnings"]
        assert not client.post("/api/builds", json=BUILDS).json()["warnings"]


def test_disabled_hero_with_no_games_has_insufficient_evidence(data, upstream):
    next(h for h in data["heroes"] if h["id"] == 12)["disabled"] = True
    data["hero-build-stats"] = []
    with TestClient(service.app) as client:
        ranking = client.post("/api/builds", json=BUILDS).json()
    assert ranking["status"] == "insufficient_evidence" and not ranking["builds"]


def test_numeric_patch_warnings_reach_both_panels_for_buyer_and_enemy(data, upstream):
    for key in ("ability_ice_grenade", "citadel_ability_bull_leap"):
        ability = next(i for i in data["items"] if i.get("class_name") == key)
        ability["properties"]["Damage"]["value"] = "95"
    with TestClient(service.app) as client:
        plan = client.post("/api/buy-plan", json=KELVIN).json()
        plain = client.post("/api/builds", json={"hero_id": 12}).json()
        fitted = client.post("/api/builds", json=BUILDS).json()
    buyer = "Numbers for Kelvin changed since the review. Advice may be slightly off."
    enemy = "Numbers for Abrams changed since the review. Advice may be slightly off."
    assert plain["warnings"] == [buyer]
    assert set(plan["warnings"]) == set(fitted["warnings"]) == {buyer, enemy}
    assert not plan["missing_traits"] and plan["purchases"]
    assert any("Abrams" in note["text"] for note in fitted["builds"][0]["fit"])
    assert [b["build_id"] for b in plain["builds"]] == [
        b["build_id"] for b in fitted["builds"]
    ]


def trickle():
    """One byte every 20 ms: no single read is slow, but the reply never ends."""
    for _ in range(500):
        sleep(0.02)
        yield b" "


def slow_reply():
    return httpx.Response(200, content=trickle())


def test_a_trickling_purchase_reply_ends_and_the_next_plan_starts_fresh(
    data, upstream, monkeypatch
):
    monkeypatch.setattr(service, "PURCHASE_TIMEOUT_S", 0.3)
    good, data["item-stats"] = data["item-stats"], slow_reply
    with TestClient(service.app) as client:
        began = monotonic()
        assert client.post("/api/buy-plan", json=DRAFT).status_code == 503
        assert monotonic() - began < 2
        data["item-stats"] = good
        assert client.post("/api/buy-plan", json=DRAFT).json()["purchases"]


def test_shutdown_drops_a_trickling_purchase_download(data, upstream):
    data["item-stats"] = slow_reply
    with TestClient(service.app) as client:
        download = client.app_state["history"](START)
        while "item-stats" not in upstream:
            sleep(0.01)
        began = monotonic()
    assert monotonic() - began < 2 and download.exception()


def test_builds_nobody_waits_for_stop_calling_upstream(data, upstream, monkeypatch):
    data["builds"] = slow_reply
    finished = Event()
    rank = service.rank_builds

    def tracked(*args, **kwargs):
        try:
            return rank(*args, **kwargs)
        finally:
            finished.set()

    monkeypatch.setattr(service, "rank_builds", tracked)
    monkeypatch.setattr(service, "BUILD_RESPONSE_TIMEOUT_S", 0.3)
    with TestClient(service.app) as client:
        began = monotonic()
        assert client.post("/api/builds", json=BUILDS).status_code == 503
        assert finished.wait(1) and monotonic() - began < 1.5
        finished.clear()

        # Switching heroes: the browser drops the request before any reply.
        async def leave():
            body = [{"type": "http.request", "body": json.dumps(BUILDS).encode()}]

            async def receive():
                if body:
                    return body.pop()
                await asyncio.sleep(0.2)
                return {"type": "http.disconnect"}

            async def send(message):
                pass

            scope = {
                "type": "http",
                "method": "POST",
                "path": "/api/builds",
                "headers": [(b"content-type", b"application/json")],
                "query_string": b"",
                "state": dict(client.app_state),
            }
            await service.app(scope, receive, send)

        monkeypatch.setattr(service, "BUILD_RESPONSE_TIMEOUT_S", 14)
        began = monotonic()
        asyncio.run(leave())
        assert finished.wait(1) and monotonic() - began < 1.5
    assert upstream.count("builds") == 2
    assert "patches" not in upstream and "big-days" not in upstream


def test_a_plan_needs_matchup_games(data, upstream):
    data["hero-counter-stats"] = []
    with TestClient(service.app) as client:
        assert client.post("/api/buy-plan", json=DRAFT).status_code == 503


def test_an_earlier_saved_ranking_window_says_how_old_it_is(
    data, upstream, monkeypatch
):
    clock = Mock(return_value=START)
    monkeypatch.setattr(service, "time", clock)
    monkeypatch.setattr(analytics, "time", Mock(time=clock))
    monkeypatch.setattr(
        service, "DeadlockAPIClient", partial(service.DeadlockAPIClient, clock=clock)
    )
    with TestClient(service.app) as client:
        ranking = client.post("/api/builds", json=BUILDS).json()
        clock.return_value += DAY
        data["hero-build-stats"] = None
        older = client.post("/api/builds", json=BUILDS).json()
    # Only the window is saved: the builds and patch notes are fetched again.
    assert older["window_start"] == ranking["window_start"]
    assert older["warnings"] == [
        "Using saved ranking data. The oldest saved response is 1 day old."
    ]


def test_a_plan_stops_waiting_for_a_stalled_purchase_download(upstream, monkeypatch):
    release = Event()
    load = service.purchase_history

    def stalled(client, cutoff):
        # Trickled headers: no body chunk ever arrives to check the time.
        assert release.wait(10)
        return load(client, cutoff)

    monkeypatch.setattr(service, "purchase_history", stalled)
    monkeypatch.setattr(service, "PURCHASE_TIMEOUT_S", 0.2)
    with TestClient(service.app) as client:
        try:
            began = monotonic()
            assert client.post("/api/buy-plan", json=DRAFT).status_code == 503
            assert monotonic() - began < 2
        finally:
            release.set()
        assert client.post("/api/buy-plan", json=DRAFT).json()["purchases"]


def test_startup_allows_a_slow_link_for_the_large_asset_download(upstream, monkeypatch):
    limits = []
    load = service.load_assets

    def recorded(client, **options):
        limits.append(client._timeout)
        return load(client, **options)

    monkeypatch.setattr(service, "load_assets", recorded)
    with TestClient(service.app) as client:
        assert client.get("/api/health").json()["assets_loaded"]
    assert limits == [30]
