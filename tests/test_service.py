"""Exercise the local API with a real asset loader and an offline upstream."""

import json
from functools import partial
from unittest.mock import Mock

import httpx
import numpy as np
import pytest
from fastapi.testclient import TestClient

from soulledger.api import DeadlockAPIClient
from soulledger.service import app as service
from soulledger.train_win_model import WinModel, feature_names

# Keep the file parser available for corrupt fixtures while blocking default loads.
read_model_file = WinModel.load


@pytest.fixture(autouse=True)
def load_model(monkeypatch):
    # Match the real feature contract with a deterministic, asymmetric booster.
    heroes = list(range(1, 14))
    names = feature_names(heroes)

    def predict(row, *, pred_contrib, num_threads):
        assert pred_contrib and num_threads == 1
        assert row.shape == (1, len(names))
        pick = row[0, names.index("hero_1")]
        values = {"hero_1": 0.8 * pick, "counter_rate": 0.2, "time_s": 0.1}
        return np.array([[*(values.get(name, 0) for name in names), 0.3]])

    booster = Mock()
    booster.feature_name.return_value = names
    booster.predict.side_effect = predict
    load = Mock(return_value=WinModel(booster, heroes, 0.7, 1.6))
    monkeypatch.setattr(WinModel, "load", load)
    return load


@pytest.fixture
def catalog():
    upgrade = {
        "type": "upgrade",
        "name": "Silencer",
        "item_slot_type": "weapon",
        "cost": 6400,
        "item_tier": 4,
    }
    return {
        "/v1/assets/heroes": [
            {"id": 2, "name": "Hidden", "disabled": True},
            {
                "id": 6,
                "name": "Abrams",
                "player_selectable": True,
                "images": {
                    "icon_image_small": "icon.png",
                    "icon_hero_card": "card.png",
                },
            },
        ],
        "/v1/assets/items": [
            {**upgrade, "id": 1, "shopable": True, "shop_image": "shop.png"},
            {**upgrade, "id": 4_000_000_000, "shopable": False},
            {"type": "ability"},
        ],
        "/v1/assets/build-tags": [],
    }


@pytest.fixture
def clock():
    return Mock(return_value=0)


@pytest.fixture
def upstream(tmp_path, monkeypatch, catalog, clock):
    monkeypatch.delenv("SOULLEDGER_REFRESH_ASSETS", raising=False)
    monkeypatch.delenv("DLWIN_REFRESH_ASSETS", raising=False)

    def respond(request):
        return httpx.Response(200, content=json.dumps(catalog[request.url.path]))

    handler = Mock(side_effect=respond)
    monkeypatch.setattr(
        service,
        "DeadlockAPIClient",
        partial(
            DeadlockAPIClient,
            base_url="https://example.org",
            api_key="",
            cache_dir=tmp_path,
            clock=clock,
            transport=httpx.MockTransport(handler),
        ),
    )
    return handler


def test_catalog_loaded_once(upstream, monkeypatch):
    load = Mock(wraps=service.load_assets)
    monkeypatch.setattr(service, "load_assets", load)
    with TestClient(service.app) as client:
        assert client.get("/api/health").json() == {
            "status": "ok",
            "assets_loaded": True,
            "model_loaded": True,
        }
        assert client.get("/api/heroes").json() == [
            {
                "id": 6,
                "name": "Abrams",
                "selectable": True,
                "icon_url": "icon.png",
                "image_url": "card.png",
            },
            {
                "id": 2,
                "name": "Hidden",
                "selectable": False,
                "icon_url": None,
                "image_url": None,
            },
        ]
        item = {"name": "Silencer", "slot": "Weapon", "tier": 4, "cost": 6400}
        assert client.get("/api/items").json() == [
            {**item, "id": 1, "shopable": True, "image_url": "shop.png"},
            {**item, "id": 4_000_000_000, "shopable": False, "image_url": None},
        ]
        assert client.get("/api/heroes").status_code == 200
        load.assert_called_once()


def test_offline_restart_uses_disk_cache(upstream):
    with TestClient(service.app) as client:
        heroes = client.get("/api/heroes").json()
        items = client.get("/api/items").json()
    upstream.reset_mock()
    upstream.side_effect = httpx.ConnectError("offline")
    with TestClient(service.app) as client:
        assert client.get("/api/health").json()["assets_loaded"]
        assert client.get("/api/heroes").json() == heroes
        assert client.get("/api/items").json() == items
        upstream.assert_not_called()


def test_offline_without_cache(upstream):
    upstream.side_effect = httpx.ConnectError("private upstream details")
    with TestClient(service.app) as client:
        health = client.get("/api/health")
        assert health.status_code == 200
        assert health.json() == {
            "status": "degraded",
            "assets_loaded": False,
            "model_loaded": True,
        }
        for path in ("/api/heroes", "/api/items"):
            response = client.get(path)
            assert response.status_code == 503
            assert "restart" in response.json()["detail"]
            assert "private upstream details" not in response.text
        upstream.assert_called_once()


@pytest.mark.parametrize(
    "path,bad",
    [
        ("heroes", None),
        ("heroes", []),
        ("heroes", {"error": "maintenance"}),
        ("heroes", [{"id": 1}]),
        ("heroes", [{"id": True, "name": "Abrams"}]),
        ("heroes", [{"id": 1, "name": "Abrams", "images": {"icon_hero_card": 42}}]),
        ("items", [None]),
        ("items", [{"type": "ability"}]),
        ("build-tags", [{"id": 1}]),
    ],
)
def test_bad_first_response_recovers_on_restart(
    upstream, catalog, path, bad, caplog, tmp_path
):
    key = f"/v1/assets/{path}"
    good = catalog[key]
    catalog[key] = bad
    with TestClient(service.app) as client:
        assert client.get("/api/health").json()["status"] == "degraded"
        assert client.get("/api/heroes").status_code == 503
        assert client.get("/api/items").status_code == 503
    assert "Could not load game assets" in caplog.text
    assert all(json.loads(f.read_text())["url"] != key for f in tmp_path.glob("*.json"))
    catalog[key] = good
    with TestClient(service.app) as client:
        assert client.get("/api/health").json()["status"] == "ok"


@pytest.mark.parametrize(
    "change",
    [
        {"item_slot_type": "unknown"},
        {"item_slot_type": None},
        {"cost": None},
        {"cost": "6400"},
        {"item_tier": False},
        {"shopable": "false"},
    ],
)
def test_wrong_item_fields_degrade_service(upstream, catalog, change):
    catalog["/v1/assets/items"][0].update(change)
    with TestClient(service.app) as client:
        assert not client.get("/api/health").json()["assets_loaded"]
        assert client.get("/api/items").status_code == 503


def test_bad_legacy_cache_is_replaced_even_when_fresh(upstream, catalog):
    path = "/v1/assets/heroes"
    good = catalog[path]
    catalog[path] = None
    # Simulate the previous version, which cached any valid JSON.
    with service.DeadlockAPIClient() as api:
        assert api.get_json(path) is None
    catalog[path] = good
    with TestClient(service.app) as client:
        assert client.get("/api/heroes").status_code == 200
    upstream.reset_mock()
    with TestClient(service.app) as client:
        assert client.get("/api/health").json()["assets_loaded"]
        upstream.assert_not_called()


def test_refresh_at_24_hours_and_force_after_patch(
    upstream, catalog, clock, monkeypatch
):
    with TestClient(service.app) as client:
        assert client.get("/api/items").json()[0]["cost"] == 6400
    catalog["/v1/assets/items"][0]["cost"] = 6000
    clock.return_value = 86_399
    with TestClient(service.app) as client:
        assert client.get("/api/items").json()[0]["cost"] == 6400
    clock.return_value = 86_400
    with TestClient(service.app) as client:
        assert client.get("/api/items").json()[0]["cost"] == 6000
    catalog["/v1/assets/heroes"].append({"id": 9, "name": "New hero"})
    monkeypatch.setenv("SOULLEDGER_REFRESH_ASSETS", "1")
    with TestClient(service.app) as client:
        assert len(client.get("/api/heroes").json()) == 3
    monkeypatch.delenv("SOULLEDGER_REFRESH_ASSETS")
    upstream.reset_mock()
    with TestClient(service.app) as client:
        assert len(client.get("/api/heroes").json()) == 3
        upstream.assert_not_called()


def test_failed_refresh_preserves_last_good_copy(upstream, catalog, clock, caplog):
    with TestClient(service.app) as client:
        items = client.get("/api/items").json()
    clock.return_value = 90_000
    catalog["/v1/assets/items"][0]["cost"] = None
    with TestClient(service.app) as client:
        assert client.get("/api/health").json()["status"] == "ok"
        assert client.get("/api/items").json() == items
    assert "Refresh failed for /v1/assets/items" in caplog.text
    respond = upstream.side_effect
    upstream.side_effect = httpx.ConnectError("offline")
    with TestClient(service.app) as client:
        assert client.get("/api/items").json() == items
    upstream.side_effect = respond
    catalog["/v1/assets/items"][0]["cost"] = 6000
    with TestClient(service.app) as client:
        assert client.get("/api/items").json()[0]["cost"] == 6000


def test_openapi_response_models(upstream):
    with TestClient(service.app) as client:
        spec = client.get("/openapi.json").json()

    def schema(path, status):
        response = spec["paths"][path]["get"]["responses"][status]
        return response["content"]["application/json"]["schema"]

    assert schema("/api/health", "200")["$ref"] == "#/components/schemas/Health"
    for path, model in (("/api/heroes", "Hero"), ("/api/items", "Item")):
        success = schema(path, "200")
        assert success["type"] == "array"
        assert success["items"]["$ref"] == f"#/components/schemas/{model}"
        assert schema(path, "503")["$ref"] == "#/components/schemas/ErrorResponse"
        fields = spec["components"]["schemas"][model]["properties"]
        for key in ("image_url", "icon_url") if model == "Hero" else ("image_url",):
            assert {option["type"] for option in fields[key]["anyOf"]} == {
                "string",
                "null",
            }
    assert spec["components"]["schemas"]["Slot"]["enum"] == [
        "Weapon",
        "Vitality",
        "Spirit",
    ]
    post = spec["paths"]["/api/matchup"]["post"]
    assert post["operationId"] == "predictMatchup"
    for status, model in (
        ("200", "MatchupResponse"),
        ("400", "ErrorResponse"),
        ("503", "ErrorResponse"),
    ):
        schema = post["responses"][status]["content"]["application/json"]["schema"]
        assert schema["$ref"] == f"#/components/schemas/{model}"
    fields = spec["components"]["schemas"]["MatchupResponse"]["properties"]
    for key, model in (
        ("factors", "Factor"),
        ("threats", "Threat"),
        ("warnings", "PickWarning"),
    ):
        assert fields[key]["items"]["$ref"] == f"#/components/schemas/{model}"
    assert all(path.startswith("/api/") for path in spec["paths"])


@pytest.fixture
def roster(catalog):
    catalog["/v1/assets/heroes"] = [
        {"id": h, "name": f"Hero {h}", "player_selectable": True} for h in range(1, 14)
    ]
    catalog["/v1/analytics/hero-counter-stats"] = [
        {"hero_id": a, "enemy_hero_id": b, "wins": wins, "matches_played": 1000}
        for a, b, wins in [
            (1, 7, 400),
            (7, 1, 600),
            (1, 8, 500),
            (7, 2, 500),
            (14, 1, 650),
            (14, 2, 500),
        ]
    ]
    catalog["/v1/analytics/hero-synergy-stats"] = [
        {"hero_id1": a, "hero_id2": b, "wins": wins, "matches_played": 1000}
        for a, b, wins in [(1, 2, 540), (7, 8, 480)]
    ]
    return {
        "your_team": list(range(1, 7)),
        "enemy_team": list(range(7, 13)),
        "hero_id": 1,
    }


def test_matchup_both_sides_and_average(upstream, roster, load_model):
    with TestClient(service.app) as client:
        results = []
        for extra in ({"side": "Team0"}, {"side": "Team1"}, {}):
            response = client.post("/api/matchup", json=roster | extra)
            assert response.status_code == 200
            body = response.json()
            assert body["side"] == extra.get("side")
            assert body["warnings"] == []
            assert {t["hero_id"] for t in body["threats"]} == set(roster["enemy_team"])
            assert len(body["threats"]) == 6
            top = body["threats"][0]
            assert top["hero_id"] == 7 and top["counters_you"]
            assert top["reason_kind"] == "matchup"
            assert body["factors"][0]["key"] == "picks"
            assert "Hero 1 (your team)" in body["factors"][0]["text"]
            assert body["factors"][0]["favors"] == "your team"
            assert body["win_probability"] == pytest.approx(
                body["base_probability"]
                + sum(f["contribution"] for f in body["factors"])
                + body["other"]
            )
            results.append(body)
    zero, one, average = results

    def calibrated(raw):
        return 1 / (1 + np.exp(-(0.7 + 1.6 * raw)))

    assert zero["win_probability"] == pytest.approx(calibrated(1.4))
    assert one["win_probability"] == pytest.approx(1 - calibrated(-0.2))
    assert zero["base_probability"] == pytest.approx(calibrated(0.3))
    assert one["base_probability"] == pytest.approx(1 - calibrated(0.3))
    assert zero["threats"] == one["threats"] == average["threats"]
    for key in ("win_probability", "base_probability", "other"):
        assert average[key] == pytest.approx((zero[key] + one[key]) / 2)

    def amounts(body):
        return {f["key"]: f["contribution"] for f in body["factors"]}

    assert amounts(zero)["matchups"] > 0 > amounts(one)["matchups"]
    assert amounts(average) == pytest.approx(
        {key: (amounts(zero)[key] + amounts(one)[key]) / 2 for key in amounts(zero)}
    )
    assert average["factors"][1]["favors"] == "enemy team"
    load_model.assert_called_once()
    # Three asset tables and two daily analytics tables.
    assert upstream.call_count == 5


@pytest.mark.parametrize("change", ["add", "disable", "disable_picked"])
def test_model_catalog_independent_of_selectability(upstream, catalog, roster, change):
    heroes = catalog["/v1/assets/heroes"]
    if change == "add":
        heroes.append({"id": 14, "name": "New", "player_selectable": True})
    else:
        heroes[-1 if change == "disable" else 0]["disabled"] = True
    with TestClient(service.app) as client:
        response = client.post("/api/matchup", json=roster)
        assert response.status_code == 200
        assert response.json()["warnings"] == []
        assert response.json()["factors"][0]["key"] == "picks"


def test_untrained_pick_keeps_pair_history_and_threats(
    upstream, catalog, roster, load_model
):
    catalog["/v1/assets/heroes"].append(
        {"id": 14, "name": "New", "player_selectable": True}
    )
    roster["enemy_team"][0] = 14
    with TestClient(service.app) as client:
        response = client.post("/api/matchup", json=roster | {"side": "Team0"})
        assert response.status_code == 200
        body = response.json()
        assert body["warnings"] == [
            {"code": "unmodeled_pick", "hero_id": 14, "hero_name": "New"}
        ]
        assert len(body["threats"]) == 6
        assert body["threats"][0]["hero_id"] == 14
        assert body["threats"][0]["counters_you"]
        booster = load_model.return_value.booster
        row = booster.predict.call_args.args[0][0]
        picks = [
            v
            for k, v in zip(booster.feature_name(), row, strict=True)
            if k.startswith("hero_")
        ]
        assert picks.count(-1) == 5 and picks.count(1) == 6


@pytest.mark.parametrize(
    ("change", "status", "message"),
    [
        ({"your_team": [1, 2, 3, 4, 5]}, 422, "your_team"),
        ({"enemy_team": list(range(7, 14))}, 422, "enemy_team"),
        ({"your_team": [1, 2, 3, 4, 5, 7]}, 400, "distinct"),
        ({"enemy_team": [7, 7, 9, 10, 11, 12]}, 400, "distinct"),
        ({"enemy_team": [7, 8, 9, 10, 11, 999]}, 400, "999"),
        ({"hero_id": 13}, 400, "your_team"),
        ({"hero_id": 7}, 400, "your_team"),
        ({"hero_id": True}, 422, "hero_id"),
        ({"side": "Team2"}, 422, "side"),
    ],
)
def test_invalid_matchup_skips_analytics(upstream, roster, change, status, message):
    with TestClient(service.app) as client:
        response = client.post("/api/matchup", json=roster | change)
        assert response.status_code == status
        assert message in response.text
        assert upstream.call_count == 3


def _assert_model_unavailable(upstream, roster):
    with TestClient(service.app) as client:
        assert client.get("/api/health").json() == {
            "status": "degraded",
            "assets_loaded": True,
            "model_loaded": False,
        }
        for path in ("/api/heroes", "/api/items"):
            assert client.get(path).status_code == 200
        response = client.post("/api/matchup", json=roster)
        assert response.status_code == 503
        assert "Restore models/win_model.json from Git" in response.json()["detail"]
        assert "restart" in response.json()["detail"]
        assert upstream.call_count == 3


def test_missing_model_keeps_catalog_available(upstream, roster, load_model):
    load_model.side_effect = FileNotFoundError()
    _assert_model_unavailable(upstream, roster)


@pytest.mark.parametrize(
    "bad",
    [
        None,
        123,
        "hello",
        {"booster": 1},
        {"booster": ""},
        {"intercept": None},
        {"intercept": "0"},
        {"intercept": float("inf")},
        {"slope": None},
        {"slope": "1"},
        {"slope": True},
        {"slope": float("nan")},
        {"slope": 0},
        {"slope": -1},
        {"hero_ids": {str(i): i for i in range(1, 14)}},
        {"hero_ids": list(map(str, range(1, 14)))},
    ],
)
def test_corrupt_model_degrades_startup(
    upstream, roster, load_model, tmp_path, monkeypatch, bad
):
    # Keep the real file parser. Invalid metadata must fail before native loading.
    model = load_model.return_value
    native = Mock(return_value=model.booster)
    monkeypatch.setattr("lightgbm.Booster", native)
    data = {
        "booster": "fixture",
        "hero_ids": model.hero_ids,
        "intercept": 0,
        "slope": 1,
    }
    path = tmp_path / "win.json"
    path.write_text(json.dumps(data | bad if isinstance(bad, dict) else bad))
    load_model.side_effect = partial(read_model_file, path)
    _assert_model_unavailable(upstream, roster)
    native.assert_not_called()


@pytest.mark.parametrize(
    "bad",
    [
        None,
        [],
        [{"hero_id": 1}],
        [{"hero_id": 1, "enemy_hero_id": 2, "wins": 3, "matches_played": 2}],
    ],
)
def test_unavailable_matchup_data_recovers_on_retry(upstream, catalog, roster, bad):
    path = "/v1/analytics/hero-counter-stats"
    good = catalog[path]
    with TestClient(service.app) as client:
        respond = upstream.side_effect
        if bad is None:
            upstream.side_effect = httpx.ConnectError("private upstream details")
        else:
            catalog[path] = bad
        response = client.post("/api/matchup", json=roster)
        assert response.status_code == 503
        assert "retry" in response.json()["detail"]
        assert "private upstream details" not in response.text
        upstream.side_effect = respond
        catalog[path] = good
        assert client.post("/api/matchup", json=roster).status_code == 200


def test_cancelling_contributions_at_calibrated_base(upstream, roster, load_model):
    model = load_model.return_value
    names = model.booster.feature_name()
    values = {"hero_1": 0.2, "counter_rate": -0.2}
    model.booster.predict.side_effect = None
    model.booster.predict.return_value = np.array(
        [[*(values.get(n, 0) for n in names), 0.3]]
    )
    with TestClient(service.app) as client:
        known = client.post("/api/matchup", json=roster | {"side": "Team0"}).json()
        averaged = client.post("/api/matchup", json=roster).json()
    base = known["base_probability"]
    assert known["win_probability"] == base
    amount = model.slope * base * (1 - base) * 0.2
    assert [f["contribution"] for f in known["factors"]] == pytest.approx(
        [amount, -amount]
    )
    assert averaged["win_probability"] == pytest.approx(0.5)
    assert averaged["factors"] == []
    assert averaged["other"] == pytest.approx(0)


def test_empty_synergy_table_can_be_retried(upstream, catalog, roster):
    path = "/v1/analytics/hero-synergy-stats"
    good = catalog[path]
    with TestClient(service.app) as client:
        catalog[path] = []
        assert client.post("/api/matchup", json=roster).status_code == 503
        catalog[path] = good
        assert client.post("/api/matchup", json=roster).status_code == 200
    assert upstream.call_count == 6  # Reused counters on retry.


@pytest.fixture
def contributions(load_model):
    """Supply raw Team0 contributions for each successive side assignment."""
    model = load_model.return_value
    model.intercept = 0
    model.slope = 1
    names = model.booster.feature_name()

    def set_parts(*sides):
        model.booster.predict.side_effect = [
            np.array([[*(values.get(name, 0) for name in names), 0.0]])
            for values in sides
        ]

    return set_parts


def test_small_raw_factors_survive_until_probability_filter(
    upstream, roster, contributions
):
    # The first side falls below 0.02 raw. It takes both to clear 0.005.
    contributions({"hero_1": 0.019}, {"hero_1": -0.023})
    with TestClient(service.app) as client:
        response = client.post("/api/matchup", json=roster)
    (factor,) = response.json()["factors"]
    assert factor["key"] == "picks"
    assert factor["contribution"] > 0.005


def test_combined_factors_sorted_by_absolute_change(upstream, roster, contributions):
    # The leading pick effects mostly cancel. The matchup effects reinforce.
    contributions(
        {"hero_1": 0.6, "counter_rate": -0.2}, {"hero_1": 0.4, "counter_rate": 0.4}
    )
    with TestClient(service.app) as client:
        factors = client.post("/api/matchup", json=roster).json()["factors"]
    assert [f["key"] for f in factors] == ["matchups", "picks"]
    assert -factors[0]["contribution"] > factors[1]["contribution"] > 0


def test_unknown_side_names_averaged_standouts(upstream, roster, contributions):
    # Hero 1 leads on one side and Hero 2 on the other. Both trail Hero 7 on average.
    contributions({"hero_1": 0.6, "hero_7": 0.5}, {"hero_2": -0.7, "hero_7": -0.5})
    with TestClient(service.app) as client:
        (factor,) = client.post("/api/matchup", json=roster).json()["factors"]
    assert (
        factor["text"]
        == "Hero 7 (enemy team) and Hero 2 (your team) stand out among the picks."
    )
    assert factor["favors"] == "your team"


def test_unknown_side_keeps_mixed_when_strongest_pick_opposes_the_average(
    upstream, roster, contributions
):
    contributions({"hero_1": 0.6, "hero_7": -0.4}, {"hero_2": -0.6, "hero_7": 0.4})
    with TestClient(service.app) as client:
        (factor,) = client.post("/api/matchup", json=roster).json()["factors"]
    assert factor["text"] == (
        "No single pick stands out. Together, the picks favor your team."
    )
    assert factor["contribution"] > 0


def test_unknown_side_weights_heroes_even_when_pick_group_cancels(
    upstream, roster, contributions
):
    # Team0's large score compresses its Hero 1 effect after calibration.
    # Team1's picks cancel as a group but make Hero 7 the net standout.
    contributions({"hero_1": 2, "time_s": 8}, {"hero_1": 0.4, "hero_7": -0.4})
    with TestClient(service.app) as client:
        (factor,) = client.post("/api/matchup", json=roster).json()["factors"]
    assert factor["text"] == "Hero 7 (enemy team) stands out among the picks."
    assert factor["contribution"] == pytest.approx((1 / (1 + np.exp(-10)) - 0.5) / 10)


@pytest.mark.parametrize("reverse_wins", [500, 460], ids=["tied", "different"])
def test_unknown_side_warns_about_uneven_matchup_history(
    upstream, catalog, roster, contributions, reverse_wins
):
    counters = catalog["/v1/analytics/hero-counter-stats"]
    counters[0]["wins"] = 520  # Averages 51% with (1, 8).
    counters[1]["wins"] = reverse_wins  # With (7, 2), gives our team 50% or 52%.
    contributions({"counter_rate": 0.4}, {"counter_rate": -0.2})
    with TestClient(service.app) as client:
        body = client.post("/api/matchup", json=roster).json()
    (factor,) = body["factors"]
    assert factor["key"] == "matchups"
    assert factor["text"] == "Matchup history is uneven, so this is a rough estimate."
    total = body["base_probability"] + factor["contribution"] + body["other"]
    assert total == pytest.approx(body["win_probability"])


def test_reject_unexpected_matchup_field(upstream, roster):
    with TestClient(service.app) as client:
        response = client.post("/api/matchup", json=roster | {"sied": "Team1"})
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", "sied"]
    assert upstream.call_count == 3


def test_reject_boolean_in_pair_stats(upstream, catalog, roster):
    catalog["/v1/analytics/hero-counter-stats"][0]["wins"] = True
    with TestClient(service.app) as client:
        response = client.post("/api/matchup", json=roster)
    assert response.status_code == 503
    assert "Matchup data unavailable" in response.json()["detail"]


def test_unknown_side_averages_nearly_identical_matchup_rates(
    upstream, catalog, roster, contributions
):
    counters = catalog["/v1/analytics/hero-counter-stats"]
    counters[0]["wins"] = 446  # 47.3% including (1, 8).
    counters[1]["wins"] = 553  # 47.35% including (7, 2), displayed as 47.4%.
    contributions({"counter_rate": 0.4}, {"counter_rate": -0.2})
    with TestClient(service.app) as client:
        body = client.post("/api/matchup", json=roster).json()
    (factor,) = body["factors"]
    assert factor["text"] == "Your heroes average a 47.3% win rate in these matchups."


def test_rounded_matchup_tie_on_one_side_stays_in_remainder(
    upstream, catalog, roster, contributions
):
    counters = catalog["/v1/analytics/hero-counter-stats"]
    counters[0]["wins"] = 502  # 50.1% against 50.0% on the other side.
    counters[1]["wins"] = 500
    contributions({"counter_rate": 0.4}, {"counter_rate": -0.2})
    with TestClient(service.app) as client:
        body = client.post("/api/matchup", json=roster).json()
    assert body["factors"] == []
    assert body["other"] == pytest.approx(
        body["win_probability"] - body["base_probability"]
    )
