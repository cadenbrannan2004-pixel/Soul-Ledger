"""Audit shop items and hero kits against the offline review."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from soulledger.analytics import KNOWN_MAJOR_PATCH, latest_major_patch
from soulledger.api import DeadlockAPIClient, DeadlockAPIError
from soulledger.assets import (
    Ability,
    AssetTable,
    GameAssets,
    Hero,
    item_effects,
    kit_version,
    signatures,
    tooltip_text,
)
from soulledger.buy_plan import ANSWERS, effect_strength
from soulledger.recommender import OVERRIDES, Tag, item_reasons
from soulledger.traits import REVIEWS, evidence, hero_traits, mechanics_version

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests/fixtures/shop-items.json"
REPORT = ROOT / "docs/ITEM_TAGS.md"
HERO_FIXTURE = ROOT / "tests/fixtures/hero-kits.json"
HERO_REPORT = ROOT / "docs/HERO_TRAITS.md"


def _objects(value):
    if isinstance(value, list):
        yield from (entry for entry in value if isinstance(entry, dict))


def recording(rows: list[dict]) -> list[dict]:
    """Keep tooltip references and numeric values, dropping icons and inline SVG."""
    result = []
    for row in rows:
        if (
            row.get("type") != "upgrade"
            or row.get("shopable") is not True
            or row.get("disabled") is True
        ):
            continue
        if type(row.get("id")) is not int or not isinstance(row.get("name"), str):
            raise ValueError("Expected shop item ID and name")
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
                "class_name",
                "component_items",
            )
            if key in row
        }
        properties = row.get("properties")
        if not isinstance(properties, dict):
            properties = {}
        item["properties"] = {
            key: {"value": prop["value"]}
            for key, prop in sorted(properties.items())
            if isinstance(prop, dict) and prop.get("value") is not None
        }
        sections = []
        for section in _objects(row.get("tooltip_sections")):
            blocks = []
            for block in _objects(section.get("section_attributes")):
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


def inactive_overrides(rows: list[dict]) -> dict[int, str]:
    """Flag retired items and overrides that no longer match the displayed mechanic."""
    by_id = {row["id"]: row for row in rows}
    warnings = {}
    for key, override in OVERRIDES.items():
        row = by_id.get(key)
        if row is None:
            issue = "item missing from the shop"
        else:
            applied = {
                r.tag for r in item_reasons(key, item_effects(row)) if r.is_override
            }
            if applied == set(override.tags):
                continue
            issue = "tooltip cue no longer matches"
        warnings[key] = f"Inactive override for {override.name} ({key}) — {issue}."
    return warnings


def answer_warnings(rows: list[dict]) -> list[str]:
    """Check each plan use, including separate effects on the same item."""
    by_id = {r["id"]: r for r in rows}
    warnings = []
    for need, answers in ANSWERS.items():
        for answer in answers:
            row = by_id.get(answer.item_id)
            if not row or not row.get("shopable") or row.get("disabled"):
                issue = "missing or unavailable"
            elif (
                row.get("item_tier") not in (1, 2, 3, 4)
                or not isinstance(row.get("cost"), int)
                or row["cost"] <= 0
            ):
                issue = "invalid tier or price"
            elif not effect_strength(item_effects(row), answer):
                issue = f"check {answer.mode} {answer.tag} and {answer.stat} floor {answer.minimum:g}"
            else:
                continue
            label = row["name"] if row else "item"
            warnings.append(
                f"Inactive {need} answer for {label} ({answer.item_id}) — {issue}."
            )
    return warnings


def report(rows: list[dict]) -> str:
    counts = Counter()
    manual = 0
    tagged = 0
    inactive = inactive_overrides(rows)
    table = ["| Item | Tier | Counter tags |", "|---|---:|---|"]
    for row in rows:
        reasons = item_reasons(row["id"], item_effects(row))
        tagged += bool(reasons)
        modes = defaultdict(list)
        overridden = set()
        for reason in reasons:
            modes[reason.tag].append(reason.mode)
            if reason.is_override:
                overridden.add(reason.tag)
        counts.update(modes.keys())
        manual += len(overridden)
        labels = [
            f"{tag} ({' + '.join(values)})" + ("*" if tag in overridden else "")
            for tag, values in modes.items()
        ]
        tags = ", ".join(labels) or "Untagged"
        table.append(f"| {row['name']} | {row.get('item_tier', '?')} | {tags} |")
    lines = [
        "# Shop item counter tags",
        "",
        f"Of {len(rows)} shop upgrades, {tagged} have a counter tag and {len(rows) - tagged} are untagged. "
        f"Rules supply {counts.total() - manual} item–tag pairs and overrides supply {manual}.",
        "",
        "Innate bonuses come with the item. Passive effects may need a trigger.",
        "Active effects require using the item. Each item counts once per tag,",
        "even when several modes appear together. Metal Skin, for example, has",
        "innate bullet resistance and active bullet immunity. An asterisk marks",
        "an override. Tier 5 prices are placeholders. Untagged items may still",
        "be useful outside these [counter rules](ARCHITECTURE.md#item-reason-tags-m3-1).",
        "",
        "| Tag | Items |",
        "|---|---:|",
        *(f"| {tag} | {counts[tag]} |" for tag in sorted(Tag)),
        "",
        "CC immunity protects against crowd control. Ability defense includes",
        "parries, invulnerability and Spellbreaker's large-hit mitigation. Bullet",
        "defense includes evasion, deflection and return fire. Enemy damage",
        "reduction can affect fire rate, Spirit Power or outgoing damage.",
        "",
        "## Overrides",
        "",
        *(
            f"- **{o.name}** ({key}) — {o.reason}"
            for key, o in OVERRIDES.items()
            if key not in inactive
        ),
        *(f"- **Warning** — {warning}" for warning in inactive.values()),
        "",
        *(f"- **Warning** — {warning}" for warning in answer_warnings(rows)),
        "## All shop items",
        "",
        *table,
        "",
        "Generated from the [recorded shop](../tests/fixtures/shop-items.json) by",
        "[the item audit](../scripts/audit_item_tags.py).",
        "",
    ]
    return "\n".join(lines)


def trait_report(assets: GameAssets) -> str:
    table = []
    counts = Counter()
    for hero in assets.heroes.values():
        if not hero.selectable:
            continue
        kit = assets.kits.get(hero.id, ())
        if (traits := hero_traits(assets, hero.id)) is None:
            table.append(f"| {hero.name} | Unreviewed | — | — | — |")
            continue
        review = REVIEWS[hero.id]
        counts.update(traits)
        mix = "/".join(map(str, review.mix))
        rules = ", ".join(f"{t} ({a})" for t, a in sorted(evidence(kit).items())) or "—"
        calls = ", ".join((review.damage, *review.additions))
        table.append(
            f"| {hero.name} | {rules} | {calls} | {mix} ({review.games}) | {review.judgment} |"
        )
    return "\n".join(
        [
            "# Hero-select traits",
            "",
            "Rules use [signature ability text and properties](https://api.deadlock-api.com/v1/assets/items).",
            "Each judgment describes a draft tendency. Mixed heroes do not vote for either damage defense.",
            "B/A/M shows median percentages from bullet, ability and melee sources, with player games in parentheses.",
            "Ability sources can deal weapon damage. Shares are separate medians and omit other sources.",
            "See [sampling and limitations](ARCHITECTURE.md#draft-buy-plan-m3-3).",
            "",
            ", ".join(f"{tag} {counts[tag]}" for tag in sorted(counts)) + ".",
            "",
            "| Hero | Rule evidence | Judgment | B/A/M | Why |",
            "|---|---|---|---|---|",
            *table,
            "",
            "Generated by the [patch audit](../scripts/audit_item_tags.py).",
            "",
        ]
    )


def hero_recording(heroes: list[dict], items: list[dict]) -> list[dict]:
    abilities = {
        r["class_name"]: Ability.parse(r)
        for r in items
        if r.get("type") == "ability" and isinstance(r.get("class_name"), str)
    }
    rows = []
    for hero in heroes:
        if not hero.get("player_selectable") or hero.get("disabled"):
            continue
        kit = [vars(abilities[k]) for k in signatures(hero) if k in abilities]
        rows.append({"id": hero["id"], "name": hero["name"], "kit": kit})
    if not rows or len({h["id"] for h in rows}) != len(rows):
        raise ValueError("Expected selectable heroes with distinct IDs")
    return sorted(rows, key=lambda row: row["id"])


def recorded_heroes(rows: list[dict]) -> GameAssets:
    heroes = AssetTable(Hero(r["id"], r["name"], None, None, True) for r in rows)
    kits = {r["id"]: tuple(Ability(**a) for a in r["kit"]) for r in rows}
    return GameAssets(heroes, AssetTable([]), AssetTable([]), kits=kits)


def hero_warnings(assets: GameAssets) -> list[str]:
    warnings = []
    for hero in assets.heroes.values():
        if not hero.selectable:
            continue
        kit = assets.kits.get(hero.id, ())
        version = kit_version(kit)
        mechanics = mechanics_version(kit)
        review = REVIEWS.get(hero.id)
        if (
            review
            and review.name == hero.name
            and version == review.version
            and mechanics == review.mechanics
        ):
            continue
        change = (
            "Numbers changed"
            if review
            and version != review.version
            and hero_traits(assets, hero.id) is not None
            else "Unreviewed kit"
        )
        warnings.append(
            f"{change} for {hero.name} ({hero.id}) — {version}, {mechanics}"
        )
    for key in sorted(REVIEWS.keys() - assets.heroes.by_id.keys()):
        warnings.append(f"Missing or disabled hero {REVIEWS[key].name} ({key})")
    return warnings


def patch_warnings(client: DeadlockAPIClient) -> list[str]:
    try:
        latest = latest_major_patch(client)
    except (DeadlockAPIError, ValueError):
        return ["Patch notes are unavailable, so KNOWN_MAJOR_PATCH is unchecked."]
    if latest > KNOWN_MAJOR_PATCH:
        return [f"Newer major patch. Raise KNOWN_MAJOR_PATCH to {latest}."]
    return []


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--refresh", action="store_true", help="replace the fixture and review table"
    )
    args = parser.parse_args()
    with DeadlockAPIClient() as client:
        items = client.get_json("/v1/assets/items", use_cache=False)
        rows = recording(items)
        kits = hero_recording(
            client.get_json("/v1/assets/heroes", use_cache=False), items
        )
        for warning in patch_warnings(client):
            print(warning)
    heroes = recorded_heroes(kits)
    old = json.loads(HERO_FIXTURE.read_text()) if HERO_FIXTURE.exists() else []
    for change in changes(old, kits):
        print("Hero", change)
    for warning in hero_warnings(heroes):
        print(warning)
    print(f"Checked {len(kits)} selectable heroes.")
    previous = json.loads(FIXTURE.read_text()) if FIXTURE.exists() else []
    for change in changes(previous, rows):
        print(change)
    for warning in [*inactive_overrides(rows).values(), *answer_warnings(rows)]:
        print(warning)
    print(f"Checked {len(rows)} shop upgrades.")
    if args.refresh:
        # One line per item keeps patch diffs local.
        FIXTURE.write_text(
            "[\n"
            + ",\n".join(json.dumps(row, ensure_ascii=False) for row in rows)
            + "\n]\n"
        )
        REPORT.write_text(report(rows))
        HERO_FIXTURE.write_text(
            "[\n"
            + ",\n".join(json.dumps(r, ensure_ascii=False) for r in kits)
            + "\n]\n"
        )
        HERO_REPORT.write_text(trait_report(heroes))


if __name__ == "__main__":
    main()
