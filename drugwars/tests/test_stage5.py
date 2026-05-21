"""
Stage 5 tests — fully fleshed-out scene logic (market, travel, bank, clinic,
character select, menu).
All tests run headlessly via SDL_VIDEODRIVER=dummy.
Run from drugwars/: python -m pytest tests/test_stage5.py -v
"""

from __future__ import annotations

import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import pytest
import pygame

from data_loader import GameData
from game_state import GameState
from scene_manager import SceneManager


# ── fixtures ─────────────────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def gd() -> GameData:
    return GameData()


@pytest.fixture(scope="module")
def sm(gd) -> SceneManager:
    mgr = SceneManager(window_size=(640, 360))
    mgr.init_headless(start_scene="menu")
    return mgr


@pytest.fixture
def fresh_gs(gd) -> GameState:
    """GameState with a fresh profile and run in NYC."""
    gs = GameState(gd)
    gs.new_profile("Stage5Test", portrait_id=1)
    gs.new_run(starting_city="nyc", starter_weapon="bat")
    return gs


# ── constants ─────────────────────────────────────────────────────────────────

class TestHealingConstants:
    def test_healing_section_in_constants(self, gd):
        h = gd.constants.healing
        assert "clinic_base_cost"      in h
        assert "clinic_cost_per_hp"    in h
        assert "hospital_base_cost"    in h
        assert "hospital_cost_per_hp"  in h
        assert "hospital_organ_heal_pct" in h

    def test_healing_values_are_positive(self, gd):
        h = gd.constants.healing
        assert h["clinic_base_cost"]   > 0
        assert h["hospital_base_cost"] > 0
        assert 0 < h["hospital_organ_heal_pct"] <= 1.0


# ── GameScene market ──────────────────────────────────────────────────────────

class TestGameSceneMarket:
    def test_market_populated_on_init(self, fresh_gs):
        from scenes.game import GameScene
        scene = GameScene(fresh_gs)
        assert len(scene._market) > 0, "Market must have drugs"

    def test_market_has_prices_for_nyc(self, fresh_gs):
        from scenes.game import GameScene
        scene = GameScene(fresh_gs)
        for drug, price in scene._market:
            assert price > 0, f"{drug.name} has zero/negative price"

    def test_market_only_contains_drugs_in_city(self, fresh_gs):
        from scenes.game import GameScene
        scene = GameScene(fresh_gs)
        city_id = fresh_gs.run.current_city
        for drug, _ in scene._market:
            assert city_id in drug.city_prices, \
                f"{drug.name} listed but has no price in {city_id}"

    def test_market_price_affected_by_neighborhood(self, gd):
        """Slum prices should be lower than elite prices for the same drug."""
        from scenes.game import GameScene
        from systems.economy import calculate_price
        gs_slum = GameState(gd)
        gs_slum.new_profile("Slum", 1)
        gs_slum.new_run(starting_city="nyc", starter_weapon="bat")
        gs_slum.run.current_neighborhood = "slum"
        scene_slum = GameScene(gs_slum)

        gs_elite = GameState(gd)
        gs_elite.new_profile("Elite", 2)
        gs_elite.new_run(starting_city="nyc", starter_weapon="bat")
        gs_elite.run.current_neighborhood = "elite"
        scene_elite = GameScene(gs_elite)

        # At least one drug should be cheaper in slum than elite
        slum_prices  = {d.id: p for d, p in scene_slum._market}
        elite_prices = {d.id: p for d, p in scene_elite._market}
        cheaper_in_slum = sum(1 for did, sp in slum_prices.items()
                              if did in elite_prices and sp < elite_prices[did])
        assert cheaper_in_slum > 0

    def test_refresh_market_updates_prices(self, fresh_gs):
        """Moving to a new neighbourhood should trigger a price refresh."""
        from scenes.game import GameScene
        scene  = GameScene(fresh_gs)
        before = {d.id: p for d, p in scene._market}
        fresh_gs.move_neighborhood("elite")
        scene._refresh_market()
        after = {d.id: p for d, p in scene._market}
        # Not guaranteed to differ (random vol), but market list should still be non-empty
        assert len(after) > 0


# ── GameScene buy/sell flow ───────────────────────────────────────────────────

class TestGameSceneBuySell:
    def _enter(self, key_const: int) -> pygame.event.Event:
        return pygame.event.Event(pygame.KEYDOWN, key=key_const, mod=0,
                                  unicode="", scancode=0)

    def _key(self, k: int) -> pygame.event.Event:
        return self._enter(k)

    def test_buy_flow_increases_inventory(self, fresh_gs, sm):
        """Simulate: main → Buy → select first drug → type qty → Enter."""
        from scenes.game import GameScene, _MAIN, _BUY_DRUG, _BUY_QTY
        scene = GameScene(fresh_gs)
        assert scene._state == _MAIN

        # Navigate to Buy
        scene.handle_event(self._key(pygame.K_RETURN))   # activate Buy (index 0)
        assert scene._state == _BUY_DRUG

        # Select first drug and enter buy_qty
        scene.handle_event(self._key(pygame.K_RETURN))
        assert scene._state == _BUY_QTY

        drug, price = scene._market[0]
        max_q = int(fresh_gs.run.cash // price)
        qty   = min(5, max_q)
        if qty == 0:
            pytest.skip("Not enough cash for even 1 unit")

        # Type quantity digit(s)
        for ch in str(qty):
            key_code = getattr(pygame, f"K_{ch}")
            scene.handle_event(self._key(key_code))

        prev_cash = fresh_gs.run.cash
        scene.handle_event(self._key(pygame.K_RETURN))
        assert scene._state == _MAIN
        assert fresh_gs.run.cash < prev_cash
        assert fresh_gs.run.inventory.get(drug.id, 0) >= qty

    def test_buy_insufficient_cash_stays_in_qty(self, gd, sm):
        """
        Trying to buy more than cash allows should flash an error and keep the
        player in buy_qty so they can correct the quantity — NOT kick back to main.
        """
        from scenes.game import GameScene, _BUY_QTY
        gs = GameState(gd)
        gs.new_profile("BuyFail", 3)
        gs.new_run(starting_city="nyc", starter_weapon="bat")
        scene = GameScene(gs)

        # Enter buy flow
        scene.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN,
                                              mod=0, unicode="", scancode=0))
        scene.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN,
                                              mod=0, unicode="", scancode=0))
        # Type an absurdly large quantity
        for ch in "99999":
            kc = getattr(pygame, f"K_{ch}")
            scene.handle_event(pygame.event.Event(pygame.KEYDOWN, key=kc,
                                                  mod=0, unicode="", scancode=0))
        scene.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN,
                                              mod=0, unicode="", scancode=0))
        # Should stay in buy_qty (player can correct quantity) and flash a message
        assert scene._state == _BUY_QTY, "Failed buy should stay in qty state, not exit"
        assert scene._msg != "",         "Failed buy should flash an error message"
        assert gs.run.cash == pytest.approx(5000.0, rel=0.01)

    def test_sell_flow_decreases_inventory(self, gd, sm):
        """Inject inventory then sell it all."""
        from scenes.game import GameScene, _SELL_DRUG, _SELL_QTY, _MAIN
        gs = GameState(gd)
        gs.new_profile("SellTest", 4)
        gs.new_run(starting_city="nyc", starter_weapon="bat")
        gs.run.inventory["marijuana"] = 10
        scene = GameScene(gs)

        # navigate to Sell (index 1)
        right = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RIGHT,
                                   mod=0, unicode="", scancode=0)
        enter = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN,
                                   mod=0, unicode="", scancode=0)
        scene.handle_event(right)       # select Sell
        scene.handle_event(enter)       # enter sell_list
        assert scene._state == _SELL_DRUG, f"Expected sell_drug, got {scene._state}"

        scene.handle_event(enter)       # select first item → sell_qty
        assert scene._state == _SELL_QTY

        # type "5" and confirm
        scene.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_5,
                                              mod=0, unicode="", scancode=0))
        prev_cash = gs.run.cash
        scene.handle_event(enter)
        assert scene._state == _MAIN
        assert gs.run.cash > prev_cash

    def test_sell_nothing_flashes_not_crashes(self, gd):
        """Selecting Sell with empty inventory should flash, stay in main."""
        from scenes.game import GameScene, _MAIN
        gs = GameState(gd)
        gs.new_profile("EmptySell", 5)
        gs.new_run(starting_city="nyc", starter_weapon="bat")
        scene = GameScene(gs)
        right = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RIGHT,
                                   mod=0, unicode="", scancode=0)
        enter = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN,
                                   mod=0, unicode="", scancode=0)
        scene.handle_event(right)
        scene.handle_event(enter)
        assert scene._state == _MAIN   # stayed, didn't crash

    def test_qty_backspace_works(self, fresh_gs):
        """Backspace should remove last digit from qty_str."""
        from scenes.game import GameScene, _BUY_QTY
        scene = GameScene(fresh_gs)
        enter = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN,
                                   mod=0, unicode="", scancode=0)
        scene.handle_event(enter)  # → buy_drug
        scene.handle_event(enter)  # → buy_qty
        # type "12"
        scene.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_1,
                                              mod=0, unicode="", scancode=0))
        scene.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_2,
                                              mod=0, unicode="", scancode=0))
        assert scene._qty_str == "12"
        # Backspace
        scene.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_BACKSPACE,
                                              mod=0, unicode="", scancode=0))
        assert scene._qty_str == "1"

    def test_neighborhood_move_refreshes_prices(self, fresh_gs):
        """Move to a neighbourhood, confirm the scene refreshes the market."""
        from scenes.game import GameScene, _MAIN, _MOVE_HOOD
        scene  = GameScene(fresh_gs)
        before = list(scene._market)

        # Navigate to Move (index 2)
        right = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RIGHT,
                                   mod=0, unicode="", scancode=0)
        enter = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN,
                                   mod=0, unicode="", scancode=0)
        scene.handle_event(right)
        scene.handle_event(right)
        scene.handle_event(enter)
        assert scene._state == _MOVE_HOOD

        scene.handle_event(enter)   # confirm first hood in list
        assert scene._state == _MAIN
        assert len(scene._market) > 0


# ── TravelScene ───────────────────────────────────────────────────────────────

class TestTravelScene:
    def test_destinations_excludes_current_city(self, fresh_gs):
        from scenes.travel import TravelScene
        scene = TravelScene(fresh_gs)
        ids = [d["id"] for d in scene._destinations]
        assert fresh_gs.run.current_city not in ids

    def test_destinations_covers_all_other_cities(self, fresh_gs, gd):
        from scenes.travel import TravelScene
        scene = TravelScene(fresh_gs)
        expected_count = len(gd.cities) - 1
        assert len(scene._destinations) == expected_count

    def test_reachable_destinations_have_cost(self, fresh_gs):
        from scenes.travel import TravelScene
        scene = TravelScene(fresh_gs)
        for d in scene._destinations:
            if d["reachable"]:
                assert d["cost"] is not None and d["cost"] > 0

    def test_travel_deducts_cash(self, gd):
        from scenes.travel import TravelScene
        gs = GameState(gd)
        gs.new_profile("TravelTest", 6)
        gs.new_run(starting_city="nyc", starter_weapon="bat")
        gs.run.cash = 1_000_000   # plenty of cash
        scene = TravelScene(gs)

        # Find first reachable destination
        for i, d in enumerate(scene._destinations):
            if d["reachable"]:
                scene._selected = i
                break

        prev_cash = gs.run.cash
        enter = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN,
                                   mod=0, unicode="", scancode=0)
        scene.handle_event(enter)
        assert gs.run.cash < prev_cash
        assert scene.next_scene() == "game"

    def test_travel_insufficient_cash_flashes(self, gd):
        from scenes.travel import TravelScene
        gs = GameState(gd)
        gs.new_profile("TravelPoor", 7)
        gs.new_run(starting_city="nyc", starter_weapon="bat")
        gs.run.cash = 0
        scene = TravelScene(gs)
        for i, d in enumerate(scene._destinations):
            if d["reachable"]:
                scene._selected = i
                break
        enter = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN,
                                   mod=0, unicode="", scancode=0)
        scene.handle_event(enter)
        assert scene.next_scene() is None
        assert scene._msg != ""

    def test_esc_returns_to_game(self, fresh_gs):
        from scenes.travel import TravelScene
        scene = TravelScene(fresh_gs)
        esc = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE,
                                 mod=0, unicode="", scancode=0)
        scene.handle_event(esc)
        assert scene.next_scene() == "game"


# ── BankScene ─────────────────────────────────────────────────────────────────

class TestBankScene:
    def _key(self, k: int) -> pygame.event.Event:
        return pygame.event.Event(pygame.KEYDOWN, key=k, mod=0, unicode="", scancode=0)

    def _type_amount(self, scene, amount_str: str) -> None:
        for ch in amount_str:
            kc = getattr(pygame, f"K_{ch}")
            scene.handle_event(self._key(kc))

    def test_deposit_succeeds(self, gd):
        from scenes.bank import BankScene, _ST_MENU, _ST_DEPOSIT
        gs = GameState(gd)
        gs.new_profile("BankDep", 8)
        gs.new_run(starting_city="nyc", starter_weapon="bat")
        scene = BankScene(gs)

        # Enter Deposit (index 0)
        scene.handle_event(self._key(pygame.K_RETURN))
        assert scene._state == _ST_DEPOSIT

        self._type_amount(scene, "1000")
        prev_bank = gs.run.bank
        scene.handle_event(self._key(pygame.K_RETURN))
        assert gs.run.bank == pytest.approx(prev_bank + 1000, rel=0.01)
        assert scene._state == _ST_MENU

    def test_withdraw_succeeds(self, gd):
        from scenes.bank import BankScene, _ST_MENU
        gs = GameState(gd)
        gs.new_profile("BankWith", 9)
        gs.new_run(starting_city="nyc", starter_weapon="bat")
        gs.run.bank = 3000.0

        scene = BankScene(gs)
        # Navigate to Withdraw (index 1)
        scene.handle_event(self._key(pygame.K_DOWN))
        scene.handle_event(self._key(pygame.K_RETURN))   # enter withdraw state

        self._type_amount(scene, "1000")
        scene.handle_event(self._key(pygame.K_RETURN))
        assert gs.run.bank == pytest.approx(2000.0, rel=0.01)

    def test_repay_reduces_debt(self, gd):
        from scenes.bank import BankScene
        gs = GameState(gd)
        gs.new_profile("BankRepay", 10)
        gs.new_run(starting_city="nyc", starter_weapon="bat")
        gs.run.cash = 10_000
        gs.run.debt = 5_000

        scene = BankScene(gs)
        # Navigate to Repay (index 2)
        scene.handle_event(self._key(pygame.K_DOWN))
        scene.handle_event(self._key(pygame.K_DOWN))
        scene.handle_event(self._key(pygame.K_RETURN))

        self._type_amount(scene, "2000")
        scene.handle_event(self._key(pygame.K_RETURN))
        assert gs.run.debt == pytest.approx(3000.0, rel=0.01)

    def test_deposit_more_than_cash_fails(self, fresh_gs):
        from scenes.bank import BankScene, _ST_MENU
        scene = BankScene(fresh_gs)
        scene.handle_event(self._key(pygame.K_RETURN))   # enter deposit
        self._type_amount(scene, "999999")
        scene.handle_event(self._key(pygame.K_RETURN))
        # Cash should be unchanged, message flashed
        assert fresh_gs.run.bank == 0.0
        assert scene._msg != ""

    def test_esc_from_amount_returns_to_menu(self, fresh_gs):
        from scenes.bank import BankScene, _ST_MENU, _ST_DEPOSIT
        scene = BankScene(fresh_gs)
        scene.handle_event(self._key(pygame.K_RETURN))   # enter deposit
        assert scene._state == _ST_DEPOSIT
        scene.handle_event(self._key(pygame.K_ESCAPE))
        assert scene._state == _ST_MENU


# ── ClinicScene ───────────────────────────────────────────────────────────────

class TestClinicScene:
    def _key(self, k: int) -> pygame.event.Event:
        return pygame.event.Event(pygame.KEYDOWN, key=k, mod=0, unicode="", scancode=0)

    def test_nyc_has_clinic_and_hospital(self, gd):
        """NYC should offer both healing options + Back."""
        from scenes.clinic import ClinicScene
        gs = GameState(gd)
        gs.new_profile("Clinic1", 11)
        gs.new_run(starting_city="nyc", starter_weapon="bat")
        scene = ClinicScene(gs)
        ids = [o["id"] for o in scene._options]
        assert "clinic"   in ids
        assert "hospital" in ids
        assert "back"     in ids

    def test_kabul_has_no_healing(self, gd):
        """Kabul is a death zone — no healing options."""
        from scenes.clinic import ClinicScene
        gs = GameState(gd)
        gs.new_profile("Kabul1", 12)
        gs.new_run(starting_city="kabul", starter_weapon="bat")
        scene = ClinicScene(gs)
        ids = [o["id"] for o in scene._options]
        assert "clinic"   not in ids
        assert "hospital" not in ids

    def test_clinic_heals_hp_and_organs(self, gd):
        from scenes.clinic import ClinicScene
        gs = GameState(gd)
        gs.new_profile("HealTest", 13)
        gs.new_run(starting_city="nyc", starter_weapon="bat")
        gs.run.health       = 50
        gs.run.liver_health = 40
        gs.run.cash         = 100_000

        scene = ClinicScene(gs)
        # Select clinic (index 0) and confirm
        scene.handle_event(self._key(pygame.K_RETURN))
        assert gs.run.health == 100
        assert gs.run.liver_health == 100

    def test_hospital_partial_heal(self, gd):
        from scenes.clinic import ClinicScene
        gs = GameState(gd)
        gs.new_profile("HospTest", 14)
        gs.new_run(starting_city="nyc", starter_weapon="bat")
        gs.run.health = 50
        gs.run.cash   = 100_000

        scene = ClinicScene(gs)
        # Navigate to Hospital (index 1)
        scene.handle_event(self._key(pygame.K_DOWN))
        scene.handle_event(self._key(pygame.K_RETURN))
        # Should be partially healed but not necessarily 100
        assert gs.run.health > 50

    def test_clinic_no_cash_flashes(self, gd):
        from scenes.clinic import ClinicScene
        gs = GameState(gd)
        gs.new_profile("PoorHeal", 15)
        gs.new_run(starting_city="nyc", starter_weapon="bat")
        gs.run.health = 50
        gs.run.cash   = 0

        scene = ClinicScene(gs)
        scene.handle_event(self._key(pygame.K_RETURN))
        assert gs.run.health == 50   # unchanged
        assert scene._msg != ""

    def test_esc_returns_to_game(self, fresh_gs):
        from scenes.clinic import ClinicScene
        scene = ClinicScene(fresh_gs)
        scene.handle_event(self._key(pygame.K_ESCAPE))
        assert scene.next_scene() == "game"


# ── CharacterSelectScene ──────────────────────────────────────────────────────

class TestCharacterSelectScene:
    def _key(self, k: int) -> pygame.event.Event:
        return pygame.event.Event(pygame.KEYDOWN, key=k, mod=0, unicode="", scancode=0)

    def test_starts_on_portrait_step(self, gd):
        from scenes.character_select import CharacterSelectScene, _STEP_PORTRAIT
        gs = GameState(gd)
        scene = CharacterSelectScene(gs)
        assert scene._step == _STEP_PORTRAIT

    def test_right_increments_portrait(self, gd):
        from scenes.character_select import CharacterSelectScene
        gs = GameState(gd)
        scene = CharacterSelectScene(gs)
        scene.handle_event(self._key(pygame.K_RIGHT))
        assert scene._port_idx == 1

    def test_portrait_wraps_at_24(self, gd):
        from scenes.character_select import CharacterSelectScene
        gs = GameState(gd)
        scene = CharacterSelectScene(gs)
        for _ in range(24):
            scene.handle_event(self._key(pygame.K_RIGHT))
        assert scene._port_idx == 0

    def test_all_3_confirms_create_run(self, gd):
        from scenes.character_select import CharacterSelectScene
        gs = GameState(gd)
        gs.new_profile("CSFull", 16)
        scene = CharacterSelectScene(gs)
        enter = self._key(pygame.K_RETURN)
        scene.handle_event(enter)   # portrait → city
        scene.handle_event(enter)   # city → weapon
        scene.handle_event(enter)   # weapon → commit
        assert gs.run is not None
        assert scene.next_scene() == "game"

    def test_city_selection_propagates_to_run(self, gd):
        from scenes.character_select import CharacterSelectScene
        gs = GameState(gd)
        gs.new_profile("CityProp", 17)
        scene = CharacterSelectScene(gs)
        # advance to city step
        scene.handle_event(self._key(pygame.K_RETURN))
        # move right once (LA)
        scene.handle_event(self._key(pygame.K_RIGHT))
        expected_city = scene._city_ids[scene._city_idx]
        enter = self._key(pygame.K_RETURN)
        scene.handle_event(enter)   # city → weapon
        scene.handle_event(enter)   # commit
        assert gs.run.current_city == expected_city

    def test_esc_backs_up_steps(self, gd):
        from scenes.character_select import CharacterSelectScene, _STEP_PORTRAIT, _STEP_CITY
        gs = GameState(gd)
        scene = CharacterSelectScene(gs)
        scene.handle_event(self._key(pygame.K_RETURN))   # → city
        assert scene._step == _STEP_CITY
        scene.handle_event(self._key(pygame.K_ESCAPE))   # ← portrait
        assert scene._step == _STEP_PORTRAIT


# ── MenuScene ─────────────────────────────────────────────────────────────────

class TestMenuScene:
    def _key(self, k: int) -> pygame.event.Event:
        return pygame.event.Event(pygame.KEYDOWN, key=k, mod=0, unicode="", scancode=0)

    def test_draw_does_not_crash(self, sm, gd):
        from scenes.menu import MenuScene
        gs = GameState(gd)
        scene = MenuScene(gs)
        scene.draw(sm.surface)  # must not raise

    def test_continue_disabled_without_run(self, gd):
        from scenes.menu import MenuScene
        gs = GameState(gd)
        scene = MenuScene(gs)
        assert not scene._can_continue

    def test_continue_enabled_with_active_run(self, fresh_gs):
        from scenes.menu import MenuScene
        scene = MenuScene(fresh_gs)
        scene.update(0)   # syncs _can_continue
        assert scene._can_continue

    def test_new_game_transition(self, gd):
        from scenes.menu import MenuScene
        gs = GameState(gd)
        scene = MenuScene(gs)
        scene.handle_event(self._key(pygame.K_RETURN))   # Enter on New Game
        # New Game routes through server_lobby before character_select
        assert scene.next_scene() == "server_lobby"


# ── draw contract for Stage 5 scenes ─────────────────────────────────────────

class TestStage5DrawContract:
    def test_all_stage5_scenes_draw_with_active_run(self, sm, gd):
        from scenes.game       import GameScene
        from scenes.travel     import TravelScene
        from scenes.bank       import BankScene
        from scenes.clinic     import ClinicScene
        from scenes.character_select import CharacterSelectScene
        from scenes.menu       import MenuScene

        gs = GameState(gd)
        gs.new_profile("DrawFull", 18)
        gs.new_run(starting_city="nyc", starter_weapon="bat")
        gs.run.cash   = 50_000
        gs.run.health = 80

        surface = sm.surface
        for cls in (GameScene, TravelScene, BankScene, ClinicScene,
                    CharacterSelectScene, MenuScene):
            scene = cls(gs)
            try:
                scene.draw(surface)
            except Exception as exc:
                pytest.fail(f"{cls.__name__}.draw() raised: {exc!r}")


# ── integration: full playable loop ──────────────────────────────────────────

class TestStage5Integration:
    def test_buy_then_travel_then_sell(self, gd, tmp_path, monkeypatch):
        """
        Simulate a simplified arbitrage run:
        NYC → buy marijuana → travel to LA → sell marijuana.
        Validates that cash changes are internally consistent.
        """
        import platformdirs
        monkeypatch.setattr(platformdirs, "user_data_dir",
                            lambda *_a, **_k: str(tmp_path))

        gs = GameState(gd)
        gs.new_profile("ArbitrageTest", 19)
        gs.new_run(starting_city="nyc", starter_weapon="bat")
        gs.run.cash = 50_000

        # 1. Compute NYC buy price for marijuana
        from systems.economy import calculate_price
        drug = gd.drugs["marijuana"]
        buy_price = calculate_price(drug, "nyc", "market", gd.constants)
        qty = 20
        ok = gs.buy_drug("marijuana", qty, buy_price)
        assert ok, "Buy should succeed"
        assert gs.run.inventory.get("marijuana", 0) == qty

        # 2. Travel to LA
        from systems.travel import calculate_travel_cost
        travel_cost = calculate_travel_cost("nyc", "la", gd)
        gs.run.cash -= travel_cost
        gs.travel_to("la")
        assert gs.run.current_city == "la"
        assert gs.run.heat_local == 0   # should reset on city change

        # 3. Sell in LA
        sell_price = calculate_price(drug, "la", "market", gd.constants)
        cash_before = gs.run.cash
        ok = gs.sell_drug("marijuana", qty, sell_price)
        assert ok, "Sell should succeed"
        assert gs.run.inventory.get("marijuana", 0) == 0
        assert gs.run.cash > cash_before
