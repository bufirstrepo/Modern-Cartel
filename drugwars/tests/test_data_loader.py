"""
Stage 1 checkpoint tests — data loading.
Verifies that all canonical data files load correctly and match design specs.
Run from drugwars/ directory: python -m pytest tests/ -v
"""

import os
import sys

# Ensure drugwars/ is on the path when running tests from repo root
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import pytest

from data_loader import (
    GameData,
    load_cities,
    load_constants,
    load_drugs,
    load_events,
    load_steroids,
    load_weapons,
)
from models import City, Drug, GameConstants, Neighborhood, Weapon


# ===========================================================================
# Constants
# ===========================================================================

class TestLoadConstants:
    def test_returns_game_constants_instance(self):
        c = load_constants()
        assert isinstance(c, GameConstants)

    def test_starting_cash(self):
        c = load_constants()
        assert c.starting_state["cash"] == 5000

    def test_starting_debt(self):
        c = load_constants()
        assert c.starting_state["debt"] == 5000

    def test_inventory_capacity(self):
        c = load_constants()
        assert c.starting_state["inventory_capacity"] == 100

    def test_bank_daily_interest(self):
        c = load_constants()
        assert c.economy["bank_daily_interest"] == 0.02

    def test_loan_shark_daily_interest(self):
        c = load_constants()
        assert c.economy["loan_shark_daily_interest"] == 0.10

    def test_heat_tier_max(self):
        c = load_constants()
        assert c.heat["tier_max"] == 100

    def test_combat_hit_roll_target(self):
        c = load_constants()
        assert c.combat["hit_roll_target"] == 50

    def test_intra_city_event_probability(self):
        c = load_constants()
        assert c.intra_city_events["probability"] == 0.20


# ===========================================================================
# Cities
# ===========================================================================

class TestLoadCities:
    def test_loads_13_cities(self):
        cities = load_cities()
        assert len(cities) == 13, f"Expected 13 cities, got {len(cities)}: {sorted(cities)}"

    def test_all_locked_city_ids_present(self):
        cities = load_cities()
        expected = {
            "nyc", "la", "miami", "mexico_city", "tijuana", "medellin",
            "london", "amsterdam", "lagos", "kabul", "manila", "bangkok", "hong_kong",
        }
        assert set(cities.keys()) == expected

    def test_each_city_has_6_neighborhoods(self):
        cities = load_cities()
        archetypes = {"slum", "market", "docks", "nightlife", "industrial", "elite"}
        for city_id, city in cities.items():
            assert set(city.neighborhoods.keys()) == archetypes, (
                f"{city_id} has wrong neighborhoods: {set(city.neighborhoods.keys())}"
            )

    def test_neighborhood_price_modifiers(self):
        cities = load_cities()
        nyc = cities["nyc"]
        assert nyc.neighborhoods["slum"].price_modifier == pytest.approx(0.80)
        assert nyc.neighborhoods["market"].price_modifier == pytest.approx(1.00)
        assert nyc.neighborhoods["elite"].price_modifier == pytest.approx(1.30)

    def test_starter_cities(self):
        cities = load_cities()
        starters = [c for c in cities.values() if c.is_starter_city]
        assert len(starters) == 3
        starter_ids = {c.id for c in starters}
        assert starter_ids == {"nyc", "la", "miami"}

    def test_kabul_death_zone(self):
        cities = load_cities()
        kabul = cities["kabul"]
        assert kabul.special_rules == "death_zone"
        assert kabul.has_bank is False
        assert kabul.healing == []

    def test_lagos_steroid_trap(self):
        cities = load_cities()
        lagos = cities["lagos"]
        assert lagos.special_rules == "steroid_trap"
        assert "clinic" not in lagos.healing

    def test_london_consumption_hub(self):
        cities = load_cities()
        london = cities["london"]
        assert london.special_rules == "consumption_hub"
        assert london.consumption_hub_drugs is not None
        assert "cocaine" in london.consumption_hub_drugs
        assert "mdma" in london.consumption_hub_drugs

    def test_city_returns_city_dataclass(self):
        cities = load_cities()
        for city in cities.values():
            assert isinstance(city, City)
            for nb in city.neighborhoods.values():
                assert isinstance(nb, Neighborhood)


# ===========================================================================
# Weapons
# ===========================================================================

class TestLoadWeapons:
    def test_loads_30_weapons(self):
        weapons = load_weapons()
        assert len(weapons) == 30, f"Expected 30 weapons, got {len(weapons)}"

    def test_six_tiers_present(self):
        weapons = load_weapons()
        tiers = {w.tier for w in weapons.values()}
        assert tiers == {1, 2, 3, 4, 5, 6}

    def test_tier_1_has_6_weapons(self):
        weapons = load_weapons()
        t1 = [w for w in weapons.values() if w.tier == 1]
        assert len(t1) == 6

    def test_tier_2_has_6_weapons(self):
        weapons = load_weapons()
        t2 = [w for w in weapons.values() if w.tier == 2]
        assert len(t2) == 6

    def test_tier_6_weapons_present(self):
        weapons = load_weapons()
        t6_ids = {w.id for w in weapons.values() if w.tier == 6}
        assert t6_ids == {"dirty_bomb", "tactical_nuke", "strategic_nuke"}

    def test_starter_weapons_present(self):
        weapons = load_weapons()
        assert "bat" in weapons
        assert "knife" in weapons
        assert "knuckles" in weapons

    def test_weapon_damage_range_valid(self):
        weapons = load_weapons()
        for w in weapons.values():
            assert w.damage_min > 0, f"{w.id}: damage_min must be > 0"
            assert w.damage_max >= w.damage_min, f"{w.id}: damage_max < damage_min"

    def test_weapon_concealability_range(self):
        weapons = load_weapons()
        for w in weapons.values():
            assert 0 <= w.concealability <= 100, f"{w.id}: concealability out of range"

    def test_weapon_jam_chance_range(self):
        weapons = load_weapons()
        for w in weapons.values():
            assert 0.0 <= w.jam_chance <= 1.0, f"{w.id}: jam_chance out of range"

    def test_strategic_nuke_cost(self):
        weapons = load_weapons()
        assert weapons["strategic_nuke"].cost == 500_000_000

    def test_weapons_return_weapon_dataclass(self):
        weapons = load_weapons()
        for w in weapons.values():
            assert isinstance(w, Weapon)


# ===========================================================================
# Drugs
# ===========================================================================

class TestLoadDrugs:
    def test_loads_20_drugs(self):
        drugs = load_drugs()
        assert len(drugs) == 20, f"Expected 20 drugs, got {len(drugs)}"

    def test_all_20_drug_ids_present(self):
        drugs = load_drugs()
        expected = {
            "marijuana", "hashish", "spice", "cocaine", "crack", "meth",
            "yaba", "flakka", "heroin", "opium", "fentanyl", "carfentanil",
            "u47700", "krokodil", "lsd", "mushrooms", "pcp", "ketamine",
            "dmt", "mdma",
        }
        assert set(drugs.keys()) == expected

    def test_each_drug_has_13_city_prices(self):
        drugs = load_drugs()
        for drug_id, drug in drugs.items():
            assert len(drug.city_prices) == 13, (
                f"{drug_id} has {len(drug.city_prices)} city prices, expected 13"
            )

    def test_total_price_cells(self):
        """260 = 20 drugs × 13 cities."""
        drugs = load_drugs()
        total = sum(len(d.city_prices) for d in drugs.values())
        assert total == 260, f"Expected 260 price cells, got {total}"

    def test_arbitrage_spread_amsterdam_mdma_to_london(self):
        """Amsterdam MDMA base should be much cheaper than London MDMA base."""
        drugs = load_drugs()
        mdma = drugs["mdma"]
        assert mdma.city_prices["amsterdam"] < mdma.city_prices["london"]
        spread = mdma.city_prices["london"] / mdma.city_prices["amsterdam"]
        assert spread >= 20, f"MDMA Amsterdam→London spread {spread:.1f}× should be >= 20×"

    def test_kabul_heroin_cheaper_than_nyc(self):
        drugs = load_drugs()
        heroin = drugs["heroin"]
        assert heroin.city_prices["kabul"] < heroin.city_prices["nyc"]

    def test_drugs_return_drug_dataclass(self):
        drugs = load_drugs()
        for d in drugs.values():
            assert isinstance(d, Drug)

    def test_drug_global_averages_positive(self):
        drugs = load_drugs()
        for d in drugs.values():
            assert d.global_average > 0, f"{d.id}: global_average must be > 0"


# ===========================================================================
# Events
# ===========================================================================

class TestLoadEvents:
    def test_loads_events_dict(self):
        events = load_events()
        assert isinstance(events, dict)

    def test_pool_metadata_excluded(self):
        events = load_events()
        for key in events:
            assert not key.startswith("_"), f"Pool metadata key '{key}' leaked into events"

    def test_minimum_event_count(self):
        """Design doc specifies 48 events (excluding pool-metadata entries)."""
        events = load_events()
        assert len(events) >= 40, f"Expected >= 40 events, got {len(events)}"

    def test_key_events_present(self):
        events = load_events()
        must_exist = [
            "mugging", "informant_tip", "undercover_cop", "rare_steroid_offer",
            "cop_chase", "fbi_sting", "supply_shortage", "festival_demand",
            "lab_raid", "lab_fire", "organ_failure_warning", "corrupt_cop",
        ]
        for event_id in must_exist:
            assert event_id in events, f"Missing event: '{event_id}'"

    def test_events_have_pool_field(self):
        events = load_events()
        for event_id, event in events.items():
            if event_id == "nothing_intra" or event_id == "nothing_lab":
                continue
            assert "pool" in event, f"Event '{event_id}' missing 'pool' field"


# ===========================================================================
# Steroids
# ===========================================================================

class TestLoadSteroids:
    def test_loads_6_compounds(self):
        steroids = load_steroids()
        assert len(steroids) == 6

    def test_all_compound_ids_present(self):
        steroids = load_steroids()
        expected = {"test", "deca", "tren", "anavar", "winstrol", "hgh"}
        assert set(steroids.keys()) == expected

    def test_agility_compounds_in_steroids(self):
        """Anavar and Winstrol are the agility compounds per DESIGN.md §6.3."""
        steroids = load_steroids()
        assert "anavar" in steroids
        assert "winstrol" in steroids


# ===========================================================================
# GameData (integration load)
# ===========================================================================

class TestGameData:
    @pytest.fixture(scope="class")
    def gd(self):
        return GameData()

    def test_stage1_checkpoint(self, gd):
        """Canonical Stage 1 checkpoint: everything loads without error."""
        cities_count = len(gd.cities)
        weapons_count = len(gd.weapons)
        price_count = gd.drug_price_count()
        events_count = len(gd.events)

        print(f"\n{'='*55}")
        print(f"  STAGE 1 CHECKPOINT — Drug Wars Global data loader")
        print(f"{'='*55}")
        print(f"  Cities loaded:        {cities_count} / 13")
        print(f"  Weapons loaded:       {weapons_count} / 30")
        print(f"  Drug price cells:     {price_count} / 260")
        print(f"  Events loaded:        {events_count}")
        print(f"  Steroid compounds:    {len(gd.steroids)} / 6")
        print(f"  Travel routes:        {len(gd.travel_routes)}")
        print(f"{'='*55}")

        assert cities_count == 13
        assert weapons_count == 30
        assert price_count == 260
        assert events_count >= 40
        assert len(gd.steroids) == 6

    def test_get_city_valid(self, gd):
        city = gd.get_city("nyc")
        assert city.name == "New York"

    def test_get_city_invalid_raises(self, gd):
        with pytest.raises(KeyError, match="Unknown city_id"):
            gd.get_city("atlantis")

    def test_get_weapon_valid(self, gd):
        weapon = gd.get_weapon("ak47")
        assert weapon.tier == 3

    def test_get_drug_valid(self, gd):
        drug = gd.get_drug("cocaine")
        assert drug.drug_class == "stimulant"

    def test_route_key_symmetric(self, gd):
        """Route lookup should work regardless of argument order."""
        key1 = gd.route_key("nyc", "la")
        key2 = gd.route_key("la", "nyc")
        assert gd.travel_routes.get(key1) == gd.travel_routes.get(key2)

    def test_high_risk_route_kabul_nyc(self, gd):
        assert gd.is_high_risk_route("kabul", "nyc") is True

    def test_non_high_risk_route(self, gd):
        assert gd.is_high_risk_route("nyc", "la") is False
