"""
Drug Wars Global — data loader.
Reads the 5 canonical JSON files and returns typed dataclass instances.
Pure Python. Zero pygame imports.
"""

from __future__ import annotations

import json
import os
from typing import Any

from models import (
    City,
    Drug,
    GameConstants,
    Neighborhood,
    SteroidCompound,
    Weapon,
)

_DATA_DIR = os.path.join(os.path.dirname(__file__), "data")

# Canonical steroid compound definitions (not in a separate JSON per v1 design)
_STEROID_COMPOUNDS: list[dict[str, str]] = [
    {"id": "test",    "name": "Testosterone", "gameplay_role": "Baseline strength buff",              "visual_form": "Vial/syringe",   "market_tier": "Common"},
    {"id": "deca",    "name": "Deca",         "gameplay_role": "Tank/health buff",                    "visual_form": "Vial/syringe",   "market_tier": "Mid"},
    {"id": "tren",    "name": "Tren",         "gameplay_role": "Aggression/damage buff, severe sides","visual_form": "Vial/syringe",   "market_tier": "High"},
    {"id": "anavar",  "name": "Anavar",       "gameplay_role": "Agility/escape buff",                 "visual_form": "Tablets/blister","market_tier": "Premium"},
    {"id": "winstrol","name": "Winstrol",     "gameplay_role": "Crit/evasion buff",                   "visual_form": "Tablets/blister","market_tier": "Niche"},
    {"id": "hgh",     "name": "HGH",          "gameplay_role": "Regeneration/healing",                "visual_form": "Peptide pen",    "market_tier": "Elite"},
]


def _load_json(filename: str) -> Any:
    """Load a JSON file from the data directory."""
    path = os.path.join(_DATA_DIR, filename)
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def load_constants() -> GameConstants:
    """
    Load all tunable balance values from constants.json.

    Returns:
        GameConstants instance with all balance sub-dicts populated.
    """
    raw = _load_json("constants.json")
    return GameConstants(
        travel=raw["travel"],
        combat=raw["combat"],
        customs=raw["customs"],
        economy=raw["economy"],
        starting_state=raw["starting_state"],
        buyback_insurance=raw["buyback_insurance"],
        steroids=raw["steroids"],
        heat=raw["heat"],
        corpse_loot=raw["corpse_loot"],
        intra_city_events=raw["intra_city_events"],
        server=raw["server"],
        concealability=raw["concealability"],
        healing=raw["healing"],
    )


def load_cities() -> dict[str, City]:
    """
    Load all 13 cities from cities.json.

    Returns:
        Dict mapping city_id -> City dataclass instance.
    """
    raw = _load_json("cities.json")
    cities: dict[str, City] = {}

    for city_id, data in raw["cities"].items():
        neighborhoods: dict[str, Neighborhood] = {}
        for archetype, nb_data in data["neighborhoods"].items():
            neighborhoods[archetype] = Neighborhood(
                archetype=archetype,
                name=nb_data["name"],
                price_modifier=nb_data["price_modifier"],
            )

        cities[city_id] = City(
            id=city_id,
            name=data["name"],
            region=data["region"],
            country=data["country"],
            lab_specialty=data.get("lab_specialty"),
            heat_multiplier=data["heat_multiplier"],
            is_starter_city=data["is_starter_city"],
            has_bank=data["has_bank"],
            healing=data["healing"],
            special_rules=data.get("special_rules"),
            neighborhoods=neighborhoods,
            us_military_encounter_chance=data.get("us_military_encounter_chance"),
            hospital_quality_min=data.get("hospital_quality_min"),
            hospital_quality_max=data.get("hospital_quality_max"),
            consumption_hub_drugs=data.get("consumption_hub_drugs"),
        )

    return cities


def load_weapons() -> dict[str, Weapon]:
    """
    Load all 30 weapons from weapons.json.

    Returns:
        Dict mapping weapon_id -> Weapon dataclass instance.
    """
    raw = _load_json("weapons.json")
    weapons: dict[str, Weapon] = {}

    for weapon_id, data in raw["weapons"].items():
        weapons[weapon_id] = Weapon(
            id=weapon_id,
            name=data["name"],
            street_name=data.get("street_name"),
            tier=data["tier"],
            damage_min=data["damage_min"],
            damage_max=data["damage_max"],
            cost=data["cost"],
            concealability=data["concealability"],
            jam_chance=data["jam_chance"],
            heat_local=data["heat_local"],
            heat_fbi=data["heat_fbi"],
            heat_military=data["heat_military"],
            heat_international=data["heat_international"],
            regional_bonus=data.get("regional_bonus", {}),
            ammo_type=data.get("ammo_type"),
            wipe_behavior=data.get("wipe_behavior"),
        )

    return weapons


def load_drugs() -> dict[str, Drug]:
    """
    Load all 20 drugs with per-city base prices from drugs.json.

    Returns:
        Dict mapping drug_id -> Drug dataclass instance.
    """
    raw = _load_json("drugs.json")
    drugs: dict[str, Drug] = {}

    for drug_id, data in raw["drugs"].items():
        drugs[drug_id] = Drug(
            id=drug_id,
            name=data["name"],
            drug_class=data["class"],
            tier=data["tier"],
            global_average=data["global_average"],
            city_prices=data["city_prices"],
        )

    return drugs


def load_events() -> dict[str, dict]:
    """
    Load all event definitions from events.json.

    Events are heterogeneous (many subtypes, optional fields) so we return
    raw dicts. Systems that consume events parse the fields they need.
    Pool-metadata entries (keys starting with '_') are excluded.

    Returns:
        Dict mapping event_id -> raw event dict.
    """
    raw = _load_json("events.json")
    return {
        key: value
        for key, value in raw["events"].items()
        if not key.startswith("_")
    }


def load_steroids() -> dict[str, SteroidCompound]:
    """
    Return the 6 steroid compounds (hardcoded per DESIGN.md §6.1 — no separate JSON).

    Returns:
        Dict mapping compound_id -> SteroidCompound dataclass instance.
    """
    return {
        s["id"]: SteroidCompound(
            id=s["id"],
            name=s["name"],
            gameplay_role=s["gameplay_role"],
            visual_form=s["visual_form"],
            market_tier=s["market_tier"],
        )
        for s in _STEROID_COMPOUNDS
    }


def load_travel_routes() -> dict[str, int]:
    """
    Load all travel route costs from cities.json.

    Returns:
        Flat dict mapping 'city_a_city_b' -> base cost in USD.
        Routes are already symmetric in the JSON groups.
    """
    raw = _load_json("cities.json")
    routes: dict[str, int] = {}

    for _group_name, group in raw["travel_routes"].items():
        if _group_name.startswith("_"):
            continue
        for route_key, cost in group.items():
            if not route_key.startswith("_"):
                routes[route_key] = cost

    return routes


def load_high_risk_routes() -> list[tuple[str, str]]:
    """
    Load city pairs that trigger a 1.60× risk multiplier on direct travel.

    Returns:
        List of (city_a, city_b) tuples (unordered pairs).
    """
    raw = _load_json("cities.json")
    return [tuple(pair) for pair in raw.get("high_risk_direct_routes", {}).get("pairs", [])]


class GameData:
    """
    Convenience container: load everything once and hold references.
    Pass this into GameState and systems instead of reloading per call.
    """

    def __init__(self) -> None:
        self.constants: GameConstants = load_constants()
        self.cities: dict[str, City] = load_cities()
        self.weapons: dict[str, Weapon] = load_weapons()
        self.drugs: dict[str, Drug] = load_drugs()
        self.events: dict[str, dict] = load_events()
        self.steroids: dict[str, SteroidCompound] = load_steroids()
        self.travel_routes: dict[str, int] = load_travel_routes()
        self.high_risk_routes: list[tuple[str, str]] = load_high_risk_routes()

    # -----------------------------------------------------------------------
    # Convenience helpers
    # -----------------------------------------------------------------------

    def get_city(self, city_id: str) -> City:
        """Return city by ID, raising KeyError with a helpful message on miss."""
        if city_id not in self.cities:
            raise KeyError(f"Unknown city_id: '{city_id}'. Valid: {sorted(self.cities)}")
        return self.cities[city_id]

    def get_weapon(self, weapon_id: str) -> Weapon:
        """Return weapon by ID."""
        if weapon_id not in self.weapons:
            raise KeyError(f"Unknown weapon_id: '{weapon_id}'")
        return self.weapons[weapon_id]

    def get_drug(self, drug_id: str) -> Drug:
        """Return drug by ID."""
        if drug_id not in self.drugs:
            raise KeyError(f"Unknown drug_id: '{drug_id}'")
        return self.drugs[drug_id]

    def drug_price_count(self) -> int:
        """Return total number of (drug, city) price cells loaded."""
        return sum(len(d.city_prices) for d in self.drugs.values())

    def route_key(self, city_a: str, city_b: str) -> str:
        """
        Return the canonical route key for a city pair.
        Tries both orderings to handle alphabetical sorting in the JSON.
        """
        key1 = f"{city_a}_{city_b}"
        key2 = f"{city_b}_{city_a}"
        if key1 in self.travel_routes:
            return key1
        if key2 in self.travel_routes:
            return key2
        return key1  # caller handles missing routes

    def is_high_risk_route(self, city_a: str, city_b: str) -> bool:
        """Return True if the direct route between these two cities is high-risk."""
        pair_set = {city_a, city_b}
        return any(set(pair) == pair_set for pair in self.high_risk_routes)
