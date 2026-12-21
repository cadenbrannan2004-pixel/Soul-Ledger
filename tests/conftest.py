import json
from pathlib import Path

import pytest

FIXTURES = Path(__file__).with_name("fixtures")


@pytest.fixture
def audit(monkeypatch):
    monkeypatch.syspath_prepend(str(FIXTURES.parents[1] / "scripts"))
    import audit_item_tags

    return audit_item_tags


@pytest.fixture
def recorded_draft(audit):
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
    return {
        "heroes": heroes,
        "items": items,
        "build-tags": [],
        "item-stats": json.loads((FIXTURES / "item-stats.json").read_text()),
    }


@pytest.fixture
def match_rows():
    return [
        {
            "match_id": 7,
            "start_time": 1797531405,
            "player_slot": slot,
            "team": "Team0" if slot <= 6 else "Team1",
            "hero_id": 20 + slot,
            "items.game_time_s": [0, 25, 90, 120] if slot == 1 else [],
            "items.item_id": [999, 101, 102, 101] if slot == 1 else [],
            "items.sold_time_s": [0, 80, 0, 0] if slot == 1 else [],
            "death_details.game_time_s": [50, 130] if slot == 7 else [],
            "death_details.killer_player_slot": [1, 2] if slot == 7 else [],
            "stats.time_stamp_s": [40, 100, 150],
            "stats.net_worth": [100 + slot, 500, 900],
            "stats.creep_kills": [2, 9, 15],
            "stats.denies": [1, 3, 4],
            "stats.neutral_kills": [0, 2, 6],
            "stats.level": [2, 4, 5],
            "stats.assists": [0, 1, 2],
            "stats.kills": [99, 99, 99],
            "stats.deaths": [99, 99, 99],
            "objectives.destroyed_time_s": [140, 60, 0],
            "objectives.team_objective": ["Core", "Tier1Lane3", "Tier2Lane1"],
            "objectives.team": ["Team0", "Team1", "Team1"],
            "mid_boss.destroyed_time_s": [110],
            "mid_boss.team_killed": ["Team0"],
            "mid_boss.team_claimed": ["Team1"],
            "winning_team": "Team1",
        }
        for slot in range(1, 13)
    ]
