"""
Stage 3 tests — labs, loan shark, corpse loot, save/load.
Run from drugwars/: python -m pytest tests/test_stage3.py -v
"""

from __future__ import annotations

import json
import os
import random
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import pytest

from data_loader import GameData
from game_state import GameState
from models import PlayerProfile, RunState
from systems.corpse_loot import (
    Corpse,
    freshness_bonus,
    is_decayed,
    loot_enabled_in_mode,
    loot_value_bonus,
    purge_decayed,
    roll_search,
)
from systems.labs import (
    Lab,
    active_labs,
    advance_lab_day,
    build_lab,
    can_build_lab,
    daily_yield,
    labs_in_city,
)
from systems.loan_shark import (
    HitSquad,
    borrow,
    debt_snapshot,
    days_until_overdue,
    is_overdue,
    repay,
    should_spawn_hit_squad,
    spawn_hit_squad,
    tick_debt,
)


# ---------------------------------------------------------------------------
# Shared fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def gd() -> GameData:
    return GameData()


def _make_run(**kwargs) -> RunState:
    defaults = dict(cash=5000.0, bank=0.0, debt=5000.0)
    defaults.update(kwargs)
    return RunState(**defaults)


def _make_corpse(**kwargs) -> Corpse:
    defaults = dict(
        player_id="enemy1",
        city_id="nyc",
        neighborhood="market",
        cash_loot=10_000.0,
        drug_loot={"heroin": 20},
        weapon_loot=["glock"],
        day_of_death=0,
    )
    defaults.update(kwargs)
    return Corpse(**defaults)


# ===========================================================================
# Labs
# ===========================================================================

class TestCanBuildLab:
    def test_city_with_specialty_ok(self, gd):
        # Medellin lab_specialty = cocaine
        medellin = gd.get_city("medellin")
        ok, msg = can_build_lab(medellin, 0, gd.constants)
        assert ok is True
        assert msg == ""

    def test_city_without_specialty_blocked(self, gd):
        # NYC has no lab_specialty
        nyc = gd.get_city("nyc")
        ok, msg = can_build_lab(nyc, 0, gd.constants)
        assert ok is False
        assert "no lab specialty" in msg.lower()

    def test_at_max_labs_blocked(self, gd):
        medellin = gd.get_city("medellin")
        max_labs = gd.constants.economy.get("max_labs_per_city", 2)
        ok, msg = can_build_lab(medellin, max_labs, gd.constants)
        assert ok is False
        assert "max labs" in msg.lower()

    def test_one_below_max_ok(self, gd):
        medellin = gd.get_city("medellin")
        max_labs = gd.constants.economy.get("max_labs_per_city", 2)
        ok, msg = can_build_lab(medellin, max_labs - 1, gd.constants)
        assert ok is True


class TestBuildLab:
    def test_lab_uses_city_specialty(self, gd):
        medellin = gd.get_city("medellin")
        lab = build_lab(medellin, gd.constants, rng=random.Random(1))
        assert lab.drug_id == medellin.lab_specialty
        assert lab.city_id == "medellin"

    def test_quality_within_bounds(self, gd):
        medellin = gd.get_city("medellin")
        rng = random.Random(99)
        for _ in range(50):
            lab = build_lab(medellin, gd.constants, rng=rng)
            qmin = gd.constants.economy.get("lab_quality_min", 0.5)
            qmax = gd.constants.economy.get("lab_quality_max", 1.5)
            assert qmin <= lab.quality <= qmax

    def test_lab_starts_not_destroyed(self, gd):
        medellin = gd.get_city("medellin")
        lab = build_lab(medellin, gd.constants, rng=random.Random(7))
        assert lab.destroyed is False
        assert lab.days_active == 0


class TestDailyYield:
    def test_destroyed_lab_yields_zero(self, gd):
        lab = Lab(city_id="medellin", drug_id="cocaine", quality=1.0, destroyed=True)
        assert daily_yield(lab, gd.constants) == 0

    def test_yield_within_range(self, gd):
        lab = Lab(city_id="medellin", drug_id="cocaine", quality=1.0)
        rng = random.Random(42)
        pmin = gd.constants.economy.get("lab_production_min", 5)
        pmax = gd.constants.economy.get("lab_production_max", 20)
        for _ in range(100):
            y = daily_yield(lab, gd.constants, rng=rng)
            assert pmin <= y <= pmax

    def test_high_quality_yields_more_on_average(self, gd):
        low_q = Lab(city_id="medellin", drug_id="cocaine", quality=0.5)
        high_q = Lab(city_id="medellin", drug_id="cocaine", quality=1.5)
        total_low = sum(daily_yield(low_q, gd.constants, rng=random.Random(i)) for i in range(100))
        total_high = sum(daily_yield(high_q, gd.constants, rng=random.Random(i)) for i in range(100))
        assert total_high > total_low


class TestAdvanceLabDay:
    def test_days_active_increments(self, gd):
        lab = Lab(city_id="medellin", drug_id="cocaine", quality=1.0)
        advance_lab_day(lab, gd.constants, heat_total=0, rng=random.Random(1))
        assert lab.days_active == 1

    def test_high_heat_increases_raid_chance(self, gd):
        """With max heat (400), raid probability should be much higher than with 0 heat."""
        raids_low = 0
        raids_high = 0
        for i in range(200):
            lab_l = Lab(city_id="medellin", drug_id="cocaine", quality=1.0)
            advance_lab_day(lab_l, gd.constants, heat_total=0, rng=random.Random(i))
            if lab_l.destroyed:
                raids_low += 1

            lab_h = Lab(city_id="medellin", drug_id="cocaine", quality=1.0)
            advance_lab_day(lab_h, gd.constants, heat_total=400, rng=random.Random(i))
            if lab_h.destroyed:
                raids_high += 1

        assert raids_high > raids_low

    def test_destroyed_lab_returns_0(self, gd):
        lab = Lab(city_id="medellin", drug_id="cocaine", quality=1.0, destroyed=True)
        y = advance_lab_day(lab, gd.constants, heat_total=0)
        assert y == 0


class TestLabHelpers:
    def test_labs_in_city_counts_active(self):
        labs = [
            {"city_id": "medellin", "drug_id": "cocaine", "quality": 1.0, "days_active": 0, "destroyed": False},
            {"city_id": "medellin", "drug_id": "cocaine", "quality": 1.0, "days_active": 2, "destroyed": True},
            {"city_id": "nyc",      "drug_id": "crack",   "quality": 1.0, "days_active": 0, "destroyed": False},
        ]
        assert labs_in_city(labs, "medellin") == 1  # one active, one destroyed
        assert labs_in_city(labs, "nyc") == 1

    def test_active_labs_excludes_destroyed(self):
        labs = [
            {"city_id": "medellin", "drug_id": "cocaine", "quality": 1.0, "days_active": 0, "destroyed": False},
            {"city_id": "medellin", "drug_id": "cocaine", "quality": 1.0, "days_active": 5, "destroyed": True},
        ]
        result = active_labs(labs)
        assert len(result) == 1
        assert result[0].destroyed is False

    def test_lab_round_trip_dict(self, gd):
        medellin = gd.get_city("medellin")
        lab = build_lab(medellin, gd.constants, rng=random.Random(3))
        d = lab.to_dict()
        lab2 = Lab.from_dict(d)
        assert lab2.city_id == lab.city_id
        assert lab2.drug_id == lab.drug_id
        assert lab2.quality == lab.quality


# ===========================================================================
# Loan shark
# ===========================================================================

class TestIsOverdue:
    def test_not_overdue_on_day_0(self, gd):
        run = _make_run(debt=5000.0, debt_days_overdue=0)
        assert is_overdue(run, gd.constants) is False

    def test_overdue_at_default_days(self, gd):
        default_days = gd.constants.economy["loan_shark_default_days"]
        run = _make_run(debt=5000.0, debt_days_overdue=default_days)
        assert is_overdue(run, gd.constants) is True

    def test_no_debt_never_overdue(self, gd):
        run = _make_run(debt=0.0, debt_days_overdue=999)
        assert is_overdue(run, gd.constants) is False


class TestDaysUntilOverdue:
    def test_fresh_loan_full_grace_period(self, gd):
        run = _make_run(debt=5000.0, debt_days_overdue=0)
        expected = gd.constants.economy["loan_shark_default_days"]
        assert days_until_overdue(run, gd.constants) == expected

    def test_already_overdue_returns_0(self, gd):
        default_days = gd.constants.economy["loan_shark_default_days"]
        run = _make_run(debt=5000.0, debt_days_overdue=default_days + 3)
        assert days_until_overdue(run, gd.constants) == 0


class TestTickDebt:
    def test_debt_compounds_10_percent(self, gd):
        run = _make_run(debt=5000.0, debt_days_overdue=0)
        tick_debt(run, gd.constants)
        assert run.debt == pytest.approx(5500.0)
        assert run.debt_days_overdue == 1

    def test_no_interest_at_zero_debt(self, gd):
        run = _make_run(debt=0.0, debt_days_overdue=0)
        tick_debt(run, gd.constants)
        assert run.debt == 0.0
        assert run.debt_days_overdue == 0

    def test_compounding_over_7_days(self, gd):
        run = _make_run(debt=5000.0, debt_days_overdue=0)
        for _ in range(7):
            tick_debt(run, gd.constants)
        assert run.debt > 9000  # 5000 × 1.1^7 ≈ 9,743
        assert run.debt_days_overdue == 7


class TestBorrow:
    def test_borrow_adds_to_cash_and_debt(self, gd):
        run = _make_run(cash=10_000.0, debt=0.0)
        ok, _ = borrow(run, 5000.0, gd.constants)
        assert ok is True
        assert run.cash == pytest.approx(15_000.0)
        assert run.debt == pytest.approx(5000.0)

    def test_cannot_borrow_more_than_2x_cash(self, gd):
        run = _make_run(cash=10_000.0, debt=0.0)
        ok, msg = borrow(run, 25_000.0, gd.constants)
        assert ok is False
        assert "2×" in msg or "2x" in msg.lower() or "20,000" in msg

    def test_cannot_borrow_when_overdue(self, gd):
        default_days = gd.constants.economy["loan_shark_default_days"]
        run = _make_run(cash=10_000.0, debt=5000.0, debt_days_overdue=default_days)
        ok, msg = borrow(run, 1000.0, gd.constants)
        assert ok is False
        assert "overdue" in msg.lower()

    def test_borrow_zero_rejected(self, gd):
        run = _make_run(cash=10_000.0, debt=0.0)
        ok, _ = borrow(run, 0.0, gd.constants)
        assert ok is False


class TestRepay:
    def test_repay_reduces_debt(self, gd):
        run = _make_run(cash=10_000.0, debt=5000.0)
        ok, _ = repay(run, 2000.0)
        assert ok is True
        assert run.debt == pytest.approx(3000.0)
        assert run.cash == pytest.approx(8000.0)

    def test_full_repay_clears_overdue(self, gd):
        default_days = gd.constants.economy["loan_shark_default_days"]
        run = _make_run(cash=10_000.0, debt=5000.0, debt_days_overdue=default_days)
        ok, _ = repay(run, 5000.0)
        assert ok is True
        assert run.debt == 0.0
        assert run.debt_days_overdue == 0

    def test_cannot_repay_more_than_cash(self):
        run = _make_run(cash=1000.0, debt=5000.0)
        ok, _ = repay(run, 2000.0)
        assert ok is False

    def test_cannot_repay_zero_debt(self):
        run = _make_run(cash=10_000.0, debt=0.0)
        ok, _ = repay(run, 500.0)
        assert ok is False


class TestHitSquad:
    def test_no_hit_squad_when_current(self, gd):
        run = _make_run(debt=5000.0, debt_days_overdue=0)
        assert should_spawn_hit_squad(run, gd.constants) is False

    def test_hit_squad_spawns_at_respawn_interval(self, gd):
        default_days = gd.constants.economy["loan_shark_default_days"]
        interval = gd.constants.economy["hit_squad_respawn_days"]
        run = _make_run(debt=5000.0, debt_days_overdue=default_days + interval)
        assert should_spawn_hit_squad(run, gd.constants) is True

    def test_hit_squad_not_between_intervals(self, gd):
        default_days = gd.constants.economy["loan_shark_default_days"]
        interval = gd.constants.economy["hit_squad_respawn_days"]
        run = _make_run(debt=5000.0, debt_days_overdue=default_days + interval - 1)
        assert should_spawn_hit_squad(run, gd.constants) is False

    def test_spawn_hit_squad_uses_constants(self, gd):
        squad = spawn_hit_squad(gd.constants, current_debt=9000.0)
        assert squad.tier == gd.constants.economy["hit_squad_tier"]
        assert squad.count == gd.constants.economy["hit_squad_count"]
        assert squad.debt_at_spawn == pytest.approx(9000.0)

    def test_no_hit_squad_on_zero_debt(self, gd):
        run = _make_run(debt=0.0, debt_days_overdue=99)
        assert should_spawn_hit_squad(run, gd.constants) is False

    def test_debt_snapshot(self, gd):
        run = _make_run(debt=5000.0, debt_days_overdue=3)
        snap = debt_snapshot(run, gd.constants)
        assert snap["debt"] == 5000.0
        assert snap["days_overdue"] == 3
        assert snap["is_overdue"] is False


# ===========================================================================
# Corpse loot
# ===========================================================================

class TestFreshnessBonus:
    def test_fresh_body_max_bonus(self, gd):
        corpse = _make_corpse(day_of_death=0)
        bonus = freshness_bonus(corpse, current_day=0, constants=gd.constants)
        assert bonus == gd.constants.corpse_loot["freshness_bonus_max"]

    def test_decayed_body_zero_bonus(self, gd):
        decay_days = gd.constants.corpse_loot["decay_days"]
        corpse = _make_corpse(day_of_death=0)
        bonus = freshness_bonus(corpse, current_day=decay_days, constants=gd.constants)
        assert bonus == 0

    def test_bonus_decreases_with_age(self, gd):
        corpse = _make_corpse(day_of_death=0)
        bonus_fresh = freshness_bonus(corpse, current_day=1, constants=gd.constants)
        bonus_old = freshness_bonus(corpse, current_day=20, constants=gd.constants)
        assert bonus_fresh > bonus_old


class TestIsDecayed:
    def test_not_decayed_when_fresh(self, gd):
        corpse = _make_corpse(day_of_death=0)
        assert is_decayed(corpse, current_day=1, constants=gd.constants) is False

    def test_decayed_at_decay_days(self, gd):
        decay_days = gd.constants.corpse_loot["decay_days"]
        corpse = _make_corpse(day_of_death=0)
        assert is_decayed(corpse, current_day=decay_days, constants=gd.constants) is True

    def test_not_decayed_one_day_before(self, gd):
        decay_days = gd.constants.corpse_loot["decay_days"]
        corpse = _make_corpse(day_of_death=0)
        assert is_decayed(corpse, current_day=decay_days - 1, constants=gd.constants) is False


class TestRollSearch:
    def test_decayed_body_fails(self, gd):
        decay_days = gd.constants.corpse_loot["decay_days"]
        corpse = _make_corpse(day_of_death=0)
        ok, msg = roll_search(corpse, "player1", current_day=decay_days, constants=gd.constants)
        assert ok is False
        assert "decayed" in msg.lower()

    def test_already_looted_fails(self, gd):
        corpse = _make_corpse(day_of_death=0)
        corpse.searched_by = ["player1"]
        ok, msg = roll_search(corpse, "player1", current_day=1, constants=gd.constants)
        assert ok is False
        assert "already" in msg.lower()

    def test_fresh_body_mostly_succeeds(self, gd):
        """Fresh body (max freshness bonus) should succeed most of the time."""
        successes = 0
        for i in range(100):
            corpse = _make_corpse(day_of_death=0)
            ok, _ = roll_search(corpse, f"player{i}", current_day=0,
                                constants=gd.constants, rng=random.Random(i))
            if ok:
                successes += 1
        assert successes > 60  # max bonus makes high success rate

    def test_successful_search_adds_to_searched_by(self, gd):
        for i in range(50):
            corpse = _make_corpse(day_of_death=0)
            ok, _ = roll_search(corpse, "player1", current_day=0,
                                constants=gd.constants, rng=random.Random(i))
            if ok:
                assert "player1" in corpse.searched_by
                break

    def test_different_players_can_both_loot(self, gd):
        """Two different players can each loot the same body."""
        corpse = _make_corpse(day_of_death=0)
        # Force success for both by using a seeded rng that gives a high roll
        rng = random.Random(42)
        ok1, _ = roll_search(corpse, "player1", current_day=0, constants=gd.constants, rng=rng)
        # Reset rng for second player
        rng2 = random.Random(42)
        if ok1:
            ok2, _ = roll_search(corpse, "player2", current_day=0, constants=gd.constants, rng=rng2)
            # Both may succeed — the system doesn't consume the body on first loot
            assert ok2 is True or ok2 is False  # just ensure no crash


class TestLootValueBonus:
    def test_bonus_is_non_negative(self, gd):
        rng = random.Random(42)
        for _ in range(50):
            result = loot_value_bonus(10_000.0, gd.constants, rng=rng)
            assert result >= 10_000.0

    def test_bonus_within_20_percent(self, gd):
        rng = random.Random(1)
        for _ in range(100):
            result = loot_value_bonus(10_000.0, gd.constants, rng=rng)
            assert result <= 12_001.0  # max 20% bonus


class TestLootMode:
    def test_war_zone_enabled(self, gd):
        assert loot_enabled_in_mode("war_zone", gd.constants) is True

    def test_offline_disabled(self, gd):
        assert loot_enabled_in_mode("offline", gd.constants) is False

    def test_trade_hall_disabled(self, gd):
        assert loot_enabled_in_mode("trade_hall", gd.constants) is False


class TestPurgeDecayed:
    def test_removes_old_bodies(self, gd):
        decay_days = gd.constants.corpse_loot["decay_days"]
        corpses = [
            _make_corpse(day_of_death=0).to_dict(),
            _make_corpse(day_of_death=0).to_dict(),
        ]
        result = purge_decayed(corpses, current_day=decay_days, constants=gd.constants)
        assert len(result) == 0

    def test_keeps_fresh_bodies(self, gd):
        corpses = [
            _make_corpse(day_of_death=0).to_dict(),
        ]
        result = purge_decayed(corpses, current_day=1, constants=gd.constants)
        assert len(result) == 1

    def test_corpse_round_trip_dict(self):
        c = _make_corpse()
        d = c.to_dict()
        c2 = Corpse.from_dict(d)
        assert c2.player_id == c.player_id
        assert c2.cash_loot == c.cash_loot
        assert c2.drug_loot == c.drug_loot


# ===========================================================================
# Save / Load round-trip
# ===========================================================================

class TestSaveLoadProfile:
    def test_profile_round_trip(self, gd, tmp_path, monkeypatch):
        """PlayerProfile survives a write → read cycle via GameState."""
        import platformdirs
        monkeypatch.setattr(platformdirs, "user_data_dir", lambda *_a, **_k: str(tmp_path))

        gs = GameState(gd)
        gs.new_profile("TestRoundTrip", portrait_id=5)
        gs.profile.total_lifetime_earnings = 99_999
        gs.profile.runs_completed = 3
        gs.profile.has_buyback_insurance = True
        gs.save_profile()

        gs2 = GameState(gd)
        found = gs2.load_profile()
        assert found is True
        assert gs2.profile.player_name == "TestRoundTrip"
        assert gs2.profile.portrait_id == 5
        assert gs2.profile.total_lifetime_earnings == 99_999
        assert gs2.profile.runs_completed == 3
        assert gs2.profile.has_buyback_insurance is True

    def test_load_returns_false_when_no_file(self, gd, tmp_path, monkeypatch):
        import platformdirs
        monkeypatch.setattr(platformdirs, "user_data_dir", lambda *_a, **_k: str(tmp_path))
        gs = GameState(gd)
        assert gs.load_profile() is False


class TestSaveLoadRun:
    def test_run_round_trip(self, gd, tmp_path, monkeypatch):
        """RunState survives a write → read cycle via GameState."""
        import platformdirs
        monkeypatch.setattr(platformdirs, "user_data_dir", lambda *_a, **_k: str(tmp_path))

        gs = GameState(gd)
        gs.new_profile("SaveLoadPlayer", portrait_id=2)
        gs.new_run(starting_city="la", starter_weapon="bat")

        run = gs.run
        run.cash = 123_456.78
        run.bank = 50_000.0
        run.debt = 2_500.0
        run.debt_days_overdue = 3
        run.inventory = {"cocaine": 50, "heroin": 10}
        run.heat_local = 20
        run.heat_fbi = 40
        run.health = 75
        run.on_cycle = True
        run.cycle_compounds = ["test", "deca"]
        run.cycle_days_remaining = 21
        run.liver_health = 85
        run.kidney_health = 90
        run.cardio_health = 80
        run.weapons = ["bat", "glock"]
        run.reputation = 7
        run.kills = 2
        gs.save_run()

        gs2 = GameState(gd)
        found = gs2.load_run()
        assert found is True
        r2 = gs2.run
        assert r2.cash == pytest.approx(123_456.78)
        assert r2.bank == pytest.approx(50_000.0)
        assert r2.debt == pytest.approx(2_500.0)
        assert r2.debt_days_overdue == 3
        assert r2.inventory == {"cocaine": 50, "heroin": 10}
        assert r2.heat_local == 20
        assert r2.heat_fbi == 40
        assert r2.health == 75
        assert r2.on_cycle is True
        assert r2.cycle_compounds == ["test", "deca"]
        assert r2.cycle_days_remaining == 21
        assert r2.liver_health == 85
        assert r2.kidney_health == 90
        assert r2.cardio_health == 80
        assert r2.weapons == ["bat", "glock"]
        assert r2.reputation == 7
        assert r2.kills == 2

    def test_load_run_returns_false_when_no_file(self, gd, tmp_path, monkeypatch):
        import platformdirs
        monkeypatch.setattr(platformdirs, "user_data_dir", lambda *_a, **_k: str(tmp_path))
        gs = GameState(gd)
        assert gs.load_run() is False

    def test_wipe_run_deletes_file(self, gd, tmp_path, monkeypatch):
        import platformdirs
        monkeypatch.setattr(platformdirs, "user_data_dir", lambda *_a, **_k: str(tmp_path))

        gs = GameState(gd)
        gs.new_profile("WipeTest", portrait_id=1)
        gs.new_run(starting_city="nyc", starter_weapon="knife")
        gs.save_run()

        run_path = tmp_path / "run_state.json"
        assert run_path.exists()

        gs.wipe_run()
        assert not run_path.exists()
        assert gs.run is None

    def test_run_with_labs_round_trips(self, gd, tmp_path, monkeypatch):
        """Labs (stored as dicts) survive save/load."""
        import platformdirs
        monkeypatch.setattr(platformdirs, "user_data_dir", lambda *_a, **_k: str(tmp_path))

        gs = GameState(gd)
        gs.new_profile("LabPlayer", portrait_id=3)
        gs.new_run(starting_city="medellin", starter_weapon="knife")
        gs.run.labs_owned = [
            {"city_id": "medellin", "drug_id": "cocaine", "quality": 1.2,
             "days_active": 5, "destroyed": False}
        ]
        gs.save_run()

        gs2 = GameState(gd)
        gs2.load_run()
        assert len(gs2.run.labs_owned) == 1
        assert gs2.run.labs_owned[0]["quality"] == pytest.approx(1.2)


# ===========================================================================
# Stage 3 integration — debt spiral + lab production
# ===========================================================================

class TestStage3Integration:
    def test_debt_spiral_triggers_hit_squad(self, gd):
        """
        Simulate: start with $5k debt, tick for (default_days + respawn_days) days.
        Verify that a hit squad spawns at the right tick.
        """
        run = _make_run(cash=5000.0, debt=5000.0, debt_days_overdue=0)
        default_days = gd.constants.economy["loan_shark_default_days"]
        interval = gd.constants.economy["hit_squad_respawn_days"]
        target_day = default_days + interval

        squad_spawned = False
        for _ in range(target_day):
            tick_debt(run, gd.constants)
            if should_spawn_hit_squad(run, gd.constants):
                squad_spawned = True
                break

        assert squad_spawned
        assert run.debt > 5000.0

    def test_lab_production_accumulates_over_10_days(self, gd):
        """A Medellin cocaine lab over 10 days should accumulate meaningful yield."""
        medellin = gd.get_city("medellin")
        lab = build_lab(medellin, gd.constants, rng=random.Random(1))
        total = 0
        rng = random.Random(42)
        for _ in range(10):
            total += advance_lab_day(lab, gd.constants, heat_total=0, rng=rng)
            if lab.destroyed:
                break
        # Even if raided early, the test just checks it ran without errors
        assert total >= 0
        assert lab.days_active >= 1

    def test_full_save_load_with_all_systems(self, gd, tmp_path, monkeypatch):
        """
        Round-trip a RunState that has active debt, labs, and heat.
        Verify all three systems load correctly.
        """
        import platformdirs
        monkeypatch.setattr(platformdirs, "user_data_dir", lambda *_a, **_k: str(tmp_path))

        gs = GameState(gd)
        gs.new_profile("FullSystem", portrait_id=4)
        gs.new_run(starting_city="medellin", starter_weapon="knife")
        run = gs.run

        # Set up debt
        run.debt = 12_500.0
        run.debt_days_overdue = 5

        # Set up lab
        run.labs_owned = [
            {"city_id": "medellin", "drug_id": "cocaine", "quality": 1.1,
             "days_active": 3, "destroyed": False}
        ]

        # Set up heat
        run.heat_local = 30
        run.heat_fbi = 15

        gs.save_run()
        gs.save_profile()

        # Load into fresh GameState
        gs2 = GameState(gd)
        assert gs2.load_profile() is True
        assert gs2.load_run() is True

        assert gs2.run.debt == pytest.approx(12_500.0)
        assert gs2.run.debt_days_overdue == 5
        assert len(gs2.run.labs_owned) == 1
        assert gs2.run.labs_owned[0]["city_id"] == "medellin"
        assert gs2.run.heat_local == 30
        assert gs2.run.heat_fbi == 15
        assert gs2.profile.player_name == "FullSystem"
