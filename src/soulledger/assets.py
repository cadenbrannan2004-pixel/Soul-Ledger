"""Typed game assets backed by the REST client's disk cache."""

import hashlib
import json
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from enum import StrEnum
from html import unescape
from math import isfinite
from typing import Any, Generic, TypeVar

from soulledger.api import DeadlockAPIClient


@dataclass(frozen=True)
class Hero:
    id: int
    name: str
    image_url: str | None
    icon_url: str | None
    selectable: bool


class Slot(StrEnum):
    WEAPON = "Weapon"
    VITALITY = "Vitality"
    SPIRIT = "Spirit"


@dataclass(frozen=True)
class Item:
    id: int
    name: str
    slot: Slot
    cost: int
    tier: int
    image_url: str | None
    shopable: bool


@dataclass(frozen=True)
class BuildTag:
    id: int
    name: str
    icon_url: str | None


T = TypeVar("T", Hero, Item, BuildTag)


class AssetTable(Generic[T]):
    def __init__(self, rows: Iterable[T]):
        self.by_id: dict[int, T] = {}
        self._names: dict[str, T] = {}
        for row in rows:
            self.by_id[row.id] = row
            key = row.name.casefold()
            # Silencer has both a shop and a non-shop id. Keep both by id.
            if key not in self._names or (isinstance(row, Item) and row.shopable):
                self._names[key] = row

    def values(self) -> list[T]:
        """Return all rows sorted by display name, ignoring case."""
        return sorted(self.by_id.values(), key=lambda row: row.name.casefold())

    def by_name(self, name: str) -> T:
        """Look up a display name, raising KeyError for unknown names."""
        return self._names[name.casefold()]


@dataclass(frozen=True)
class ItemEffect:
    """One displayed tooltip block. Omitted section types are passive procs."""

    mode: str
    text: str
    properties: dict[str, str | None]


def property_number(value: str | None) -> float:
    try:
        number = float(value or 0)
    except ValueError:
        return 0
    return number if isfinite(number) else 0


def tooltip_text(value: object) -> str:
    if not isinstance(value, str):
        return ""
    return " ".join(unescape(re.sub(r"<[^>]*>", " ", value)).split())


def _list(value: object) -> list:
    return value if isinstance(value, list) else []


def item_effects(row: dict) -> tuple[ItemEffect, ...]:
    """Ignore missing or unfamiliar tooltip data without losing the catalog."""
    properties = row.get("properties")
    if not isinstance(properties, dict):
        properties = {}
    effects = []
    for section in _list(row.get("tooltip_sections")):
        if not isinstance(section, dict):
            continue
        mode = section.get("section_type") or "passive"
        if mode not in ("innate", "passive", "active"):
            continue
        for block in _list(section.get("section_attributes")):
            if not isinstance(block, dict):
                continue
            displayed = {}
            for group in ("properties", "important_properties", "elevated_properties"):
                for key in _list(block.get(group)):
                    if not isinstance(key, str):
                        continue
                    # Status icons can be listed without a numeric property.
                    prop = properties.get(key)
                    value = prop.get("value") if isinstance(prop, dict) else None
                    displayed[key] = (
                        str(value) if type(value) in (str, float, int) else None
                    )
            effects.append(
                ItemEffect(mode, tooltip_text(block.get("loc_string")), displayed)
            )
    return tuple(effects)


@dataclass(frozen=True)
class Ability:
    key: str
    name: str
    text: str
    properties: dict[str, str]

    @classmethod
    def parse(cls, row: dict) -> "Ability":
        description = row.get("description") or {}
        stats = row.get("properties") or {}
        return cls(
            str(row["class_name"]),
            str(row.get("name", "")),
            " ".join(
                tooltip_text(description[k]) for k in sorted(description) if k != "quip"
            )
            if isinstance(description, dict)
            else "",
            {
                k: str(v["value"])
                for k, v in stats.items()
                if isinstance(v, dict) and "value" in v
            }
            if isinstance(stats, dict)
            else {},
        )


def kit_version(kit: tuple[Ability, ...]) -> str:
    """Identify every signature, wording or value change for the patch audit."""
    data = [(a.key, a.name, a.text, a.properties) for a in kit]
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()[:16]


def signatures(row: dict) -> tuple[str, ...]:
    items = row.get("items")
    if not isinstance(items, dict):
        return ()
    # An extra signature changes the kit even if the item catalog lacks its ID.
    if any(
        k.startswith("signature")
        and k not in {"signature1", "signature2", "signature3", "signature4"}
        for k in items
    ):
        return ()
    keys = [items.get(f"signature{i}") for i in range(1, 5)]
    return tuple(k for k in keys if isinstance(k, str))


@dataclass(frozen=True)
class GameAssets:
    heroes: AssetTable[Hero]
    items: AssetTable[Item]
    build_tags: AssetTable[BuildTag]
    item_effects: dict[int, tuple[ItemEffect, ...]] = field(default_factory=dict)
    kits: dict[int, tuple[Ability, ...]] = field(default_factory=dict)
    components: dict[int, tuple[int, ...]] = field(default_factory=dict)
    ability_names: dict[int, str] = field(default_factory=dict)


def _field(row: dict, key: str, kind: type, default=None) -> Any:
    value = row.get(key, default)
    # JSON booleans are also instances of int in Python.
    if type(value) is not kind:
        raise ValueError(f"Expected {kind.__name__} for {key}")
    return value


def _image(row: dict, *keys: str) -> str | None:
    for key in keys:
        url = row.get(key)
        if url is not None and not isinstance(url, str):
            raise ValueError(f"Expected a URL or null for {key}")
        if url:
            return url
    return None


def _hero(row: dict[str, Any]) -> Hero:
    images = row.get("images")
    if images is not None and not isinstance(images, dict):
        raise ValueError("Expected an object or null for images")
    return Hero(
        _field(row, "id", int),
        _field(row, "name", str),
        _image(images or {}, "icon_hero_card_webp", "icon_hero_card"),
        _image(images or {}, "icon_image_small_webp", "icon_image_small"),
        selectable=_field(row, "player_selectable", bool, False)
        and not _field(row, "disabled", bool, False),
    )


def _item(row: dict[str, Any]) -> Item | None:
    if row.get("type") != "upgrade":
        return None
    return Item(
        id=_field(row, "id", int),
        name=_field(row, "name", str),
        slot=Slot(_field(row, "item_slot_type", str).title()),
        cost=_field(row, "cost", int),
        tier=_field(row, "item_tier", int),
        image_url=_image(row, "shop_image_webp", "shop_image", "image_webp", "image"),
        shopable=_field(row, "shopable", bool, False)
        and row.get("disabled") is not True,
    )


def _tag(row: dict[str, Any]) -> BuildTag:
    return BuildTag(
        _field(row, "id", int), _field(row, "label", str), _image(row, "icon")
    )


def load_assets(
    client: DeadlockAPIClient,
    *,
    ttl_s: float | None = None,
    force_refresh: bool = False,
    stale_if_error: bool = False,
    require_catalog: bool = False,
) -> GameAssets:
    """Reuse valid cached responses indefinitely by default.

    require_catalog rejects empty hero or upgrade lists before caching them.
    """

    def table(
        rows: Any, name: str, parse_row: Callable[[dict], T | None]
    ) -> AssetTable[T]:
        if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
            raise ValueError(f"Expected a list of objects for {name}")
        result = AssetTable(
            asset for row in rows if (asset := parse_row(row)) is not None
        )
        if require_catalog and name != "build-tags" and not result.by_id:
            raise ValueError(f"Empty {name} catalog")
        return result

    def parse_heroes(rows: Any):
        heroes = table(rows, "heroes", _hero)
        return heroes, {r["id"]: signatures(r) for r in rows}

    def parse_items(rows: Any):
        # Cache fallback can invoke this parser twice. Keep each attempt isolated.
        effects = {}

        def shop_item(row: dict) -> Item | None:
            item = _item(row)
            if item and item.shopable:
                effects[item.id] = item_effects(row)
            return item

        items = table(rows, "items", shop_item)
        abilities = {
            r["class_name"]: Ability.parse(r)
            for r in rows
            if r.get("type") == "ability" and isinstance(r.get("class_name"), str)
        }
        ids = {
            r["class_name"]: r["id"]
            for r in rows
            if r.get("type") == "upgrade"
            and isinstance(r.get("class_name"), str)
            and r["id"] in effects
        }
        components = {
            r["id"]: tuple(
                ids[k]
                for k in _list(r.get("component_items"))
                if isinstance(k, str) and k in ids
            )
            for r in rows
            if r.get("type") == "upgrade"
            and r["id"] in effects
            and r.get("component_items")
        }
        ability_names = {
            r["id"]: r["name"]
            for r in rows
            if r.get("type") == "ability" and r.get("id") and r.get("name")
        }
        return items, effects, abilities, components, ability_names

    options = dict(
        ttl_s=ttl_s, force_refresh=force_refresh, stale_if_error=stale_if_error
    )
    heroes, keys = client.get_json("/v1/assets/heroes", parse=parse_heroes, **options)
    items, effects, abilities, components, ability_names = client.get_json(
        "/v1/assets/items", parse=parse_items, **options
    )
    tags = client.get_json(
        "/v1/assets/build-tags",
        parse=lambda rows: table(rows, "build-tags", _tag),
        **options,
    )
    kits = {
        hero: tuple(abilities[k] for k in names if k in abilities)
        for hero, names in keys.items()
        if names
    }
    return GameAssets(heroes, items, tags, effects, kits, components, ability_names)
