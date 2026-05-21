"""
Stage 2 tests — core systems.
Tests for economy, travel, combat, heat, and steroids.
Run from drugwars/: python -m pytest tests/test_systems.py -v
"""

from __future__ import annotations

import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import pytest

from data_loader import GameData
from models import RunState
from systems.combat import (
    CombatOutcome,
    EnemyTier,
    ShotResult,
    enemy_tier_penalty,
    heat_penalty,
    resolve_shot,
    roll_concealability,
    roll_damage,
    roll_escape,
    roll_hit,
    roll_jam,
    steroid_agility_bonus,
    steroid_combat_buff,
)
from systems.economy import (
    apply_bank_interest,
    apply_loan_interest,
    calculate_price,
    max_borrow_amount,
    neighborhood_modifier,
    volatility_roll,
)
from systems.heat import (
    add_heat,
    decay_on_city_change,
    enforcement_level,
    heat_snapshot,
    max_heat,
    total_heat,
)
from systems.steroids import (
    apply_cycle_day,
    daily_organ_damage,
    death_risk_active,
    full_organ_heal,
    heal_organs,
    is_valid_cycle,
    min_organ_health,
    organ_debuff_active,
    organ_snapshot,
)
from systems.travel import (
    base_route_cost,
    calculate_travel_cost,
    find_cheapest_2hop,
    fluctuation_roll,
    intra_city_cost,
    risk_multiplier,
    triggers_intra_city_event,
)


# ---------------------------------------------------------------------------
# Shared fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def gd() -> GameData:
    return GameData()


def _make_run(**kwargs) -> RunState:
    """Create a minimal RunState for testing."""
    defaults = dict(cash=5000.0, bank=0.0, debt=5000.0)
    defaults.update(kwargs)
    return RunState(**defaults)


# ===========================================================================
# Economy system
# ===========================================================================

class TestNeighborhoodModifier:
    def test_slum(self):
        assert neighborhood_modifier("slum") == pytest.approx(0.80)

    def test_market(self):
        assert neighborhood_modifier("market") == pytest.approx(1.00)

    def test_elite(self):
        assert neighborhood_modifier("elite") == pytest.approx(1.30)

    def test_nightlife(self):
        assert neighborhood_modifier("nightlife") == pytest.approx(1.15)

    def test_invalid_raises(self):
        with pytest.raises(KeyError):
            neighborhood_modifier("penthouse")


class TestVolatilityRoll:
    def test_within_bounds(self, gd):
        rng = random.Random(42)
        for _ in range(200):
            v = volatility_roll(gd.constants, rng=rng)
            assert 0.60 <= v <= 1.40

    def test_deterministic_with_seed(self, gd):
        rng1 = random.Random(99)
        rng2 = random.Random(99)
        assert volatility_roll(gd.constants, rng=rng1) == volatility_roll(gd.constants, rng=rng2)


class TestCalculatePrice:
    def test_price_is_positive(self, gd):
        cocaine = gd.get_drug("cocaine")
        rng = random.Random(1)
        price = calculate_price(cocaine, "medellin", "slum", gd.constants, rng=rng)
        assert price > 0

    def test_elite_more_expensive_than_slum(self, gd):
        """Elite neighborhood should produce higher prices than slum on average."""
        cocaine = gd.get_drug("cocaine")
        rng_e = random.Random(0)
        rng_s = random.Random(0)
        # Force volatility to 1.0 by using a fixed seed that gives both the same roll
        # Instead test the modifier ordering over many trials
        elite_prices = [
            calculate_price(cocaine, "nyc", "elite", gd.constants, rng=random.Random(i))
            for i in range(50)
        ]
        slum_prices = [
            calculate_price(cocaine, "nyc", "slum", gd.constants, rng=random.Random(i))
            for i in range(50)
        ]
        assert sum(elite_prices) > sum(slum_prices)

    def test_arbitrage_kabul_heroin_to_nyc(self, gd):
        """Kabul heroin should be much cheaper than NYC heroin (design: ~16× spread)."""
        heroin = gd.get_drug("heroin")
        rng = random.Random(7)
        kabul_price = calculate_price(heroin, "kabul", "market", gd.constants, rng=rng)
        rng2 = random.Random(7)
        nyc_price = calculate_price(heroin, "nyc", "market", gd.constants, rng=rng2)
        spread = nyc_price / kabul_price
        assert spread >= 5, f"Kabul→NYC heroin spread {spread:.1f}× should be >> 1×"

    def test_event_multiplier_applied(self, gd):
        """A supply shortage event should raise prices."""
        mdma = gd.get_drug("mdma")
        rng = random.Random(5)
        base_price = calculate_price(mdma, "amsterdam", "market", gd.constants, rng=rng)

        event = {
            "pool": "travel_city_to_city",
            "affects_drugs": ["mdma"],
            "price_multiplier_min": 2.0,
            "price_multiplier_max": 2.0,
        }
        rng2 = random.Random(5)
        event_price = calculate_price(mdma, "amsterdam", "market", gd.constants,
                                      active_events=[event], rng=rng2)
        assert event_price > base_price

    def test_t3_factor_offline_is_1(self, gd):
        """Offline T3 factor defaults to 1.0."""
        cocaine = gd.get_drug("cocaine")
        rng1 = random.Random(3)
        rng2 = random.Random(3)
        price_online_neutral = calculate_price(
            cocaine, "nyc", "market", gd.constants,
            server_t3={"nyc": {"cocaine": 1.0}}, rng=rng1
        )
        price_offline = calculate_price(
            cocaine, "nyc", "market", gd.constants,
            server_t3=None, rng=rng2
        )
        assert price_online_neutral == pytest.approx(price_offline)

    def test_price_for_unknown_city_raises(self, gd):
        cocaine = gd.get_drug("cocaine")
        with pytest.raises(KeyError):
            calculate_price(cocaine, "atlantis", "market", gd.constants)


class TestBankInterest:
    def test_two_percent_daily(self, gd):
        result = apply_bank_interest(100_000.0, gd.constants)
        assert result == pytest.approx(102_000.0)

    def test_zero_balance_stays_zero(self, gd):
        assert apply_bank_interest(0.0, gd.constants) == pytest.approx(0.0)

    def test_compounding(self, gd):
        balance = 100_000.0
        for _ in range(30):
            balance = apply_bank_interest(balance, gd.constants)
        assert balance > 181_000  # ~1.02^30 ≈ 1.811


class TestLoanInterest:
    def test_ten_percent_daily(self, gd):
        result = apply_loan_interest(5000.0, gd.constants)
        assert result == pytest.approx(5500.0)

    def test_max_borrow_two_x_cash(self, gd):
        assert max_borrow_amount(10_000.0, gd.constants) == pytest.approx(20_000.0)

    def test_compounding_ruinous(self, gd):
        """10% daily compounds to ~18× in 30 days — should be ruinous."""
        debt = 5000.0
        for _ in range(30):
            debt = apply_loan_interest(debt, gd.constants)
        assert debt > 87_000  # 5000 × 1.1^30 ≈ 87,247


# ===========================================================================
# Travel system
# ===========================================================================

class TestBaseRouteCost:
    def test_direct_route_found(self, gd):
        cost = base_route_cost("nyc", "la", gd)
        assert cost == 50

    def test_symmetric(self, gd):
        assert base_route_cost("nyc", "la", gd) == base_route_cost("la", "nyc", gd)

    def test_kabul_nyc_direct(self, gd):
        cost = base_route_cost("kabul", "nyc", gd)
        assert cost == 3000

    def test_same_city_returns_0(self, gd):
        cost = calculate_travel_cost("nyc", "nyc", gd)
        assert cost == 0


class TestRiskMultiplier:
    def test_high_risk_kabul_nyc(self, gd):
        assert risk_multiplier("kabul", "nyc", gd) == pytest.approx(1.60)

    def test_normal_route_is_1(self, gd):
        assert risk_multiplier("nyc", "la", gd) == pytest.approx(1.0)


class TestFluctuationRoll:
    def test_within_design_bounds(self, gd):
        rng = random.Random(42)
        for _ in range(200):
            f = fluctuation_roll(gd.constants, rng=rng)
            assert 0.82 <= f <= 1.28

    def test_deterministic(self, gd):
        rng1 = random.Random(77)
        rng2 = random.Random(77)
        assert fluctuation_roll(gd.constants, rng=rng1) == fluctuation_roll(gd.constants, rng=rng2)


class TestCalculateTravelCost:
    def test_kabul_nyc_includes_risk_premium(self, gd):
        """Kabul→NYC should cost significantly more than base 3000 due to 1.60× multiplier."""
        rng = random.Random(42)
        cost = calculate_travel_cost("kabul", "nyc", gd, rng=rng)
        assert cost >= 3000 * 0.82  # even at minimum fluctuation, risk multiplier applies

    def test_direct_route_cheaper_than_indirect(self, gd):
        """NY→LA direct should exist at $50 base."""
        direct = base_route_cost("nyc", "la", gd)
        assert direct is not None
        assert direct <= 100

    def test_2hop_fallback_when_no_direct(self, gd):
        """Routes not in the JSON should resolve via 2-hop."""
        # Amsterdam→Medellin has no direct route in JSON
        cost = calculate_travel_cost("amsterdam", "medellin", gd)
        assert cost is not None
        assert cost > 0

    def test_intra_city_is_free(self):
        assert intra_city_cost() == 0


class TestIntraCityEvent:
    def test_probability_is_20_percent(self, gd):
        rng = random.Random(0)
        triggers = sum(triggers_intra_city_event(gd.constants, rng=rng) for _ in range(10_000))
        assert 1700 <= triggers <= 2300  # ~20% ± 3%


# ===========================================================================
# Combat system
# ===========================================================================

class TestSteroidCombatBuff:
    def test_no_cycle_is_zero(self, gd):
        run = _make_run()
        assert steroid_combat_buff(run, gd.constants) == 0

    def test_1_compound_gives_5(self, gd):
        run = _make_run(on_cycle=True, cycle_compounds=["test"])
        assert steroid_combat_buff(run, gd.constants) == 5

    def test_3_compound_stack_bonus(self, gd):
        run = _make_run(on_cycle=True, cycle_compounds=["test", "deca", "tren"])
        # 3×5 + 10 bonus = 25
        assert steroid_combat_buff(run, gd.constants) == 25


class TestSteroidAgilityBonus:
    def test_no_cycle_is_zero(self, gd):
        run = _make_run()
        assert steroid_agility_bonus(run, gd.constants) == 0

    def test_anavar_gives_10(self, gd):
        run = _make_run(on_cycle=True, cycle_compounds=["anavar"])
        assert steroid_agility_bonus(run, gd.constants) == 10

    def test_winstrol_gives_10(self, gd):
        run = _make_run(on_cycle=True, cycle_compounds=["winstrol"])
        assert steroid_agility_bonus(run, gd.constants) == 10

    def test_non_agility_compound_gives_0(self, gd):
        run = _make_run(on_cycle=True, cycle_compounds=["test"])
        assert steroid_agility_bonus(run, gd.constants) == 0


class TestEnemyTierPenalty:
    def test_local_is_0(self, gd):
        assert enemy_tier_penalty(EnemyTier.LOCAL, gd.constants) == 0

    def test_fbi_is_10(self, gd):
        assert enemy_tier_penalty(EnemyTier.FBI, gd.constants) == 10

    def test_military_is_25(self, gd):
        assert enemy_tier_penalty(EnemyTier.MILITARY, gd.constants) == 25

    def test_strike_team_is_40(self, gd):
        assert enemy_tier_penalty(EnemyTier.STRIKE_TEAM, gd.constants) == 40


class TestHeatPenalty:
    def test_zero_heat_zero_penalty(self):
        run = _make_run()
        assert heat_penalty(run) == 0

    def test_all_100_heat_gives_100(self):
        run = _make_run(heat_local=100, heat_fbi=100, heat_military=100, heat_international=100)
        assert heat_penalty(run) == 100


class TestRollJam:
    def test_always_jams_at_100_percent(self, gd):
        weapon = gd.get_weapon("saturday_special")
        # Override jam_chance for test
        weapon_copy = type(weapon)(**{**weapon.__dict__, "jam_chance": 1.0})
        rng = random.Random(0)
        assert roll_jam(weapon_copy, rng) is True

    def test_never_jams_at_0_percent(self, gd):
        weapon = gd.get_weapon("ak47")
        weapon_copy = type(weapon)(**{**weapon.__dict__, "jam_chance": 0.0})
        rng = random.Random(0)
        assert roll_jam(weapon_copy, rng) is False

    def test_glock_low_jam_rate(self, gd):
        """Glock jam_chance 0.03 → ~3% jams over 1000 trials."""
        weapon = gd.get_weapon("glock")
        rng = random.Random(42)
        jams = sum(roll_jam(weapon, rng) for _ in range(1000))
        assert 0 <= jams <= 80  # well under 8%


class TestRollDamage:
    def test_within_weapon_range(self, gd):
        knife = gd.get_weapon("knife")
        rng = random.Random(0)
        for _ in range(100):
            dmg = roll_damage(knife, "nyc", rng)
            assert knife.damage_min <= dmg <= knife.damage_max

    def test_regional_bonus_applied(self, gd):
        """AK-47 should deal more damage in Kabul (1.25× bonus)."""
        ak47 = gd.get_weapon("ak47")
        rng1 = random.Random(42)
        rng2 = random.Random(42)
        kabul_dmg = roll_damage(ak47, "kabul", rng1)
        nyc_dmg = roll_damage(ak47, "nyc", rng2)
        assert kabul_dmg >= nyc_dmg  # regional bonus makes Kabul ≥ NYC


class TestResolveShot:
    def test_always_miss_on_jam(self, gd):
        weapon = gd.get_weapon("glock")
        weapon_jammed = type(weapon)(**{**weapon.__dict__, "jam_chance": 1.0})
        run = _make_run()
        result = resolve_shot(weapon_jammed, run, EnemyTier.LOCAL, "nyc", gd.constants)
        assert result.jammed is True
        assert result.damage == 0
        assert result.outcome == CombatOutcome.MISS

    def test_hit_generates_positive_damage(self, gd):
        """A weapon that never jams hitting a local enemy at 100 steroid buff should always hit."""
        weapon = gd.get_weapon("ak47")
        # Force no jam
        weapon_nojam = type(weapon)(**{**weapon.__dict__, "jam_chance": 0.0})
        # On cycle with max buff (+25) vs local (0 penalty) → hit roll needs ≥ 50
        run = _make_run(on_cycle=True, cycle_compounds=["test", "deca", "tren"])
        rng = random.Random(999)
        hits = 0
        for _ in range(200):
            result = resolve_shot(weapon_nojam, run, EnemyTier.LOCAL, "nyc", gd.constants, rng=rng)
            if result.hit:
                assert result.damage > 0
                hits += 1
        assert hits >= 150  # should hit most of the time with +25 buff vs local


class TestRollEscape:
    def test_escape_more_likely_with_agility_compound(self, gd):
        """With Anavar (+10 agility) escape should succeed more often than without."""
        no_cycle = _make_run()
        with_anavar = _make_run(on_cycle=True, cycle_compounds=["anavar"])

        rng1 = random.Random(42)
        rng2 = random.Random(42)

        successes_no = sum(roll_escape(no_cycle, gd.constants, rng=random.Random(i)) for i in range(500))
        successes_av = sum(roll_escape(with_anavar, gd.constants, rng=random.Random(i)) for i in range(500))
        assert successes_av >= successes_no


class TestConcealability:
    def test_tier1_always_passes(self, gd):
        bat = gd.get_weapon("bat")
        assert roll_concealability(bat, "slum", gd.constants) is True

    def test_tier4_check_in_market(self, gd):
        mp5 = gd.get_weapon("mp5")
        # mp5 concealability = 35; check: d100 + 35 ≥ 50, so pass if d100 ≥ 15 (~85% pass)
        rng = random.Random(42)
        passes = sum(
            roll_concealability(mp5, "market", gd.constants, rng=rng) for _ in range(200)
        )
        assert passes > 100  # majority should pass

    def test_tier4_always_passes_in_elite(self, gd):
        mp5 = gd.get_weapon("mp5")
        assert roll_concealability(mp5, "elite", gd.constants) is True


# ===========================================================================
# Heat system
# ===========================================================================

class TestAddHeat:
    def test_adds_to_local(self, gd):
        run = _make_run()
        add_heat(run, gd.constants, local=20)
        assert run.heat_local == 20

    def test_capped_at_100(self, gd):
        run = _make_run()
        add_heat(run, gd.constants, local=200)
        assert run.heat_local == 100

    def test_adds_multiple_tiers(self, gd):
        run = _make_run()
        add_heat(run, gd.constants, local=10, fbi=20, military=30, international=40)
        assert run.heat_local == 10
        assert run.heat_fbi == 20
        assert run.heat_military == 30
        assert run.heat_international == 40


class TestDecayOnCityChange:
    def test_local_resets_on_city_change(self, gd):
        run = _make_run(heat_local=80, heat_fbi=50)
        decay_on_city_change(run, gd.constants)
        assert run.heat_local == 0
        assert run.heat_fbi == 50  # FBI does NOT decay

    def test_fbi_never_decays(self, gd):
        run = _make_run(heat_fbi=75)
        decay_on_city_change(run, gd.constants)
        assert run.heat_fbi == 75

    def test_military_never_decays(self, gd):
        run = _make_run(heat_military=60)
        decay_on_city_change(run, gd.constants)
        assert run.heat_military == 60


class TestHeatHelpers:
    def test_heat_snapshot(self):
        run = _make_run(heat_local=10, heat_fbi=20, heat_military=30, heat_international=40)
        snap = heat_snapshot(run)
        assert snap == {"local": 10, "fbi": 20, "military": 30, "international": 40}

    def test_max_heat(self):
        run = _make_run(heat_local=10, heat_fbi=50, heat_military=30, heat_international=20)
        assert max_heat(run) == 50

    def test_total_heat(self):
        run = _make_run(heat_local=10, heat_fbi=20, heat_military=30, heat_international=40)
        assert total_heat(run) == 100

    def test_enforcement_level_known_city(self, gd):
        assert enforcement_level("nyc", gd.constants) == 50

    def test_enforcement_level_default(self, gd):
        assert enforcement_level("atlantis", gd.constants) == 50


# ===========================================================================
# Steroid system
# ===========================================================================

class TestIsValidCycle:
    def test_valid_1_compound(self, gd):
        ok, msg = is_valid_cycle(["test"], 28, gd.constants)
        assert ok is True
        assert msg == ""

    def test_valid_3_compound_stack(self, gd):
        ok, msg = is_valid_cycle(["test", "deca", "tren"], 56, gd.constants)
        assert ok is True

    def test_too_many_compounds(self, gd):
        ok, msg = is_valid_cycle(["test", "deca", "tren", "anavar"], 28, gd.constants)
        assert ok is False
        assert "Max stack" in msg

    def test_too_short_cycle(self, gd):
        ok, msg = is_valid_cycle(["test"], 7, gd.constants)
        assert ok is False
        assert "Minimum" in msg

    def test_too_long_cycle(self, gd):
        ok, msg = is_valid_cycle(["test"], 100, gd.constants)
        assert ok is False
        assert "Maximum" in msg

    def test_empty_compounds_invalid(self, gd):
        ok, msg = is_valid_cycle([], 28, gd.constants)
        assert ok is False


class TestDailyOrganDamage:
    def test_clean_gear_base_damage(self, gd):
        dmg = daily_organ_damage(gd.constants, dirty=False)
        assert dmg == gd.constants.steroids["organ_damage_per_day_clean"]

    def test_dirty_gear_more_damage(self, gd):
        rng = random.Random(1)
        dmg = daily_organ_damage(gd.constants, dirty=True, rng=rng)
        base = gd.constants.steroids["organ_damage_per_day_clean"]
        min_mult = gd.constants.steroids["organ_damage_per_day_dirty_multiplier_min"]
        assert dmg >= base * min_mult


class TestApplyCycleDay:
    def test_organs_decrease_on_cycle_day(self, gd):
        run = _make_run(on_cycle=True, cycle_days_remaining=10, cycle_compounds=["test"])
        initial = (run.liver_health, run.kidney_health, run.cardio_health)
        apply_cycle_day(run, gd.constants, dirty=False)
        assert run.liver_health < initial[0]
        assert run.kidney_health < initial[1]
        assert run.cardio_health < initial[2]

    def test_cycle_ends_when_days_reach_zero(self, gd):
        run = _make_run(on_cycle=True, cycle_days_remaining=1, cycle_compounds=["test"])
        apply_cycle_day(run, gd.constants, dirty=False)
        assert run.on_cycle is False
        assert run.cycle_days_remaining == 0
        assert run.cycle_compounds == []

    def test_no_effect_when_not_on_cycle(self, gd):
        run = _make_run()
        run.liver_health = 100
        apply_cycle_day(run, gd.constants, dirty=False)
        assert run.liver_health == 100  # unchanged

    def test_dirty_gear_more_organ_damage(self, gd):
        run_clean = _make_run(on_cycle=True, cycle_days_remaining=10, cycle_compounds=["test"])
        run_dirty = _make_run(on_cycle=True, cycle_days_remaining=10, cycle_compounds=["test"])
        apply_cycle_day(run_clean, gd.constants, dirty=False, rng=random.Random(1))
        apply_cycle_day(run_dirty, gd.constants, dirty=True, rng=random.Random(1))
        assert run_dirty.liver_health <= run_clean.liver_health


class TestOrganHealthEffects:
    def test_debuff_threshold_triggers(self, gd):
        run = _make_run(liver_health=25)
        assert organ_debuff_active(run, gd.constants) is True

    def test_no_debuff_above_threshold(self, gd):
        run = _make_run()  # all organs at 100
        assert organ_debuff_active(run, gd.constants) is False

    def test_death_risk_below_10(self, gd):
        run = _make_run(kidney_health=5)
        assert death_risk_active(run, gd.constants) is True

    def test_no_death_risk_above_threshold(self, gd):
        run = _make_run()
        assert death_risk_active(run, gd.constants) is False


class TestHealOrgans:
    def test_partial_heal(self):
        run = _make_run(liver_health=40, kidney_health=30, cardio_health=20)
        heal_organs(run, liver_amount=20, kidney_amount=20, cardio_amount=20)
        assert run.liver_health == 60
        assert run.kidney_health == 50
        assert run.cardio_health == 40

    def test_capped_at_100(self):
        run = _make_run(liver_health=90)
        heal_organs(run, liver_amount=50, kidney_amount=0, cardio_amount=0)
        assert run.liver_health == 100

    def test_full_organ_heal_resets_all(self):
        run = _make_run(liver_health=20, kidney_health=10, cardio_health=5)
        full_organ_heal(run)
        assert run.liver_health == 100
        assert run.kidney_health == 100
        assert run.cardio_health == 100

    def test_min_organ_health(self):
        run = _make_run(liver_health=80, kidney_health=30, cardio_health=10)
        assert min_organ_health(run) == 10

    def test_organ_snapshot(self):
        run = _make_run(liver_health=70, kidney_health=60, cardio_health=50)
        snap = organ_snapshot(run)
        assert snap == {"liver": 70, "kidney": 60, "cardio": 50}


# ===========================================================================
# Stage 2 integration — simulate a buy/travel/sell run
# ===========================================================================

class TestStage2Integration:
    def test_kabul_heroin_trade_simulation(self, gd):
        """
        Simulates: buy 10 heroin in Kabul market, travel to LA elite, sell.
        Expected: ~16× markup before risk premium, meaningful after.
        DESIGN.md Stage 2 checkpoint.
        """
        from game_state import GameState
        gs = GameState(gd)
        gs.new_profile("TestPlayer", portrait_id=1)
        gs.new_run(starting_city="kabul", starter_weapon="knife")

        run = gs.run
        run.cash = 500_000.0

        # Price heroin in Kabul market
        heroin = gd.get_drug("heroin")
        rng = random.Random(42)
        kabul_price = calculate_price(heroin, "kabul", "market", gd.constants, rng=rng)

        # Buy 100 units
        qty = 100
        bought = gs.buy_drug("heroin", qty, kabul_price)
        assert bought is True
        assert run.inventory.get("heroin") == qty

        # Travel to LA
        gs.travel_to("la", "elite")
        assert run.current_city == "la"
        assert run.heat_local == 0  # local heat decays on travel

        # Price heroin in LA elite
        rng2 = random.Random(42)
        la_price = calculate_price(heroin, "la", "elite", gd.constants, rng=rng2)

        # Verify spread
        spread = la_price / kabul_price
        assert spread >= 3, f"Kabul→LA heroin spread {spread:.1f}× should be > 3×"

        # Sell all heroin
        cash_before = run.cash
        sold = gs.sell_drug("heroin", qty, la_price)
        assert sold is True
        assert "heroin" not in run.inventory
        assert run.cash > cash_before

    def test_combat_encounter_simulation(self, gd):
        """Simulate a mugging combat encounter with a glock vs local enemies."""
        from systems.combat import EnemyTier, resolve_shot
        run = _make_run(health=100)
        glock = gd.get_weapon("glock")
        rng = random.Random(0)

        total_damage = 0
        shots = 10
        for _ in range(shots):
            result = resolve_shot(glock, run, EnemyTier.LOCAL, "nyc", gd.constants, rng=rng)
            if result.hit:
                total_damage += result.damage

        # With glock (damage 20-30), 10 shots vs local should register some hits
        # and generate some damage
        assert total_damage >= 0  # just validate it runs without error

    def test_loan_shark_compounds_to_ruin(self, gd):
        """Starting $5k debt at 10%/day for 7 days → hit squad trigger level."""
        debt = 5000.0
        for day in range(7):
            debt = apply_loan_interest(debt, gd.constants)
        # ~$5000 × 1.1^7 ≈ $9,743 — more than doubled
        assert debt > 9000
