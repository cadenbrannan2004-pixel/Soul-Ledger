"""Compare current shop evidence with the offline review, or refresh both files."""

import argparse
import json
from collections import Counter
from pathlib import Path

from soulledger.api import DeadlockAPIClient
from soulledger.assets import item_effects, tooltip_text
from soulledger.recommender import OVERRIDES, Tag, item_reasons

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests/fixtures/shop-items.json"
REPORT = ROOT / "docs/ITEM_TAGS.md"


def recording(rows: list[dict]) -> list[dict]:
    """Keep tooltip references and numeric values, dropping icons and inline SVG."""
    result = []
    for row in rows:
        if row.get("type") != "upgrade" or row.get("shopable") is not True:
            continue
        item = {
            key: row[key]
            for key in (
                "id",
                "name",
                "shopable",
                "type",
                "item_slot_type",
                "item_tier",
                "cost",
                "activation",
            )
        }
        item["properties"] = {
            key: {"value": prop["value"]}
            for key, prop in sorted(row["properties"].items())
            if prop.get("value") is not None
        }
        sections = []
        for section in row["tooltip_sections"]:
            blocks = []
            for block in section["section_attributes"]:
                fields = {
                    key: block[key]
                    for key in (
                        "properties",
                        "important_properties",
                        "elevated_properties",
                    )
                    if block.get(key)
                }
                if text := tooltip_text(block.get("loc_string")):
                    fields["loc_string"] = text
                blocks.append(fields)
            sections.append(
                {
                    "section_type": section.get("section_type"),
                    "section_attributes": blocks,
                }
            )
        item["tooltip_sections"] = sections
        result.append(item)
    if not result or len({r["id"] for r in result}) != len(result):
        raise ValueError("Expected a nonempty shop with distinct item IDs")
    return sorted(result, key=lambda r: r["name"].casefold())


def changes(old: list[dict], new: list[dict]) -> list[str]:
    before = {r["id"]: r for r in old}
    after = {r["id"]: r for r in new}
    differences = []
    for key in sorted(before.keys() | after.keys()):
        if key not in before:
            differences.append(f"Added {after[key]['name']} ({key})")
        elif key not in after:
            differences.append(f"Removed {before[key]['name']} ({key})")
        elif before[key] != after[key]:
            differences.append(f"Changed {after[key]['name']} ({key})")
    return differences


def report(rows: list[dict]) -> str:
    counts = Counter()
    manual = 0
    tagged = 0
    table = ["| Item | Tier | Counter tags |", "|---|---:|---|"]
    for row in rows:
        reasons = item_reasons(row["id"], item_effects(row))
        tagged += bool(reasons)
        labels = []
        for reason in reasons:
            counts[reason.tag] += 1
            manual += reason.is_override
            labels.append(
                f"{reason.tag} ({reason.mode})" + ("*" if reason.is_override else "")
            )
        tags = ", ".join(labels) or "Untagged"
        table.append(f"| {row['name']} | {row['item_tier']} | {tags} |")
    lines = [
        "# Shop item counter tags",
        "",
        f"Of {len(rows)} shop upgrades, {tagged} have a counter tag and {len(rows) - tagged} are untagged. "
        f"Rules supply {counts.total() - manual} item–tag pairs and overrides supply {manual}.",
        "",
        "Innate bonuses come with the item. Passive effects may need a trigger.",
        "Active effects require using the item. Each item counts once per tag,",
        "even when a triggered bonus adds to a permanent stat. An asterisk marks",
        "an override. Tier 5 prices are placeholders. Untagged items may still",
        "be useful outside these [counter rules](ARCHITECTURE.md#item-reason-tags-m3-1).",
        "",
        "| Tag | Items |",
        "|---|---:|",
        *(f"| {tag} | {counts[tag]} |" for tag in sorted(Tag)),
        "",
        "## Overrides",
        "",
        *(f"- **{o.name}** ({key}) — {o.reason}" for key, o in OVERRIDES.items()),
        "",
        "## All shop items",
        "",
        *table,
        "",
        "Generated from the [recorded shop](../tests/fixtures/shop-items.json) by",
        "[the item audit](../scripts/audit_item_tags.py).",
        "",
    ]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--refresh", action="store_true", help="replace the fixture and review table"
    )
    args = parser.parse_args()
    with DeadlockAPIClient() as client:
        rows = recording(client.get_json("/v1/assets/items", use_cache=False))
    previous = json.loads(FIXTURE.read_text()) if FIXTURE.exists() else []
    for change in changes(previous, rows):
        print(change)
    print(f"Checked {len(rows)} shop upgrades.")
    if args.refresh:
        # One line per item keeps patch diffs local.
        FIXTURE.write_text(
            "[\n"
            + ",\n".join(json.dumps(row, ensure_ascii=False) for row in rows)
            + "\n]\n"
        )
        REPORT.write_text(report(rows))


if __name__ == "__main__":
    main()
