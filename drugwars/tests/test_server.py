"""
Stage Final tests — server_sync.py, server_client.py offline behaviour,
T3 wiring into GameState and GameScene.

No live network required — all server calls are mocked or use offline paths.
Run from drugwars/: python -m pytest tests/test_server.py -v
"""

from __future__ import annotations

import json
import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import pytest

from data_loader import GameData
from game_state import GameState
from systems.server_sync import (
    decay_t3,
    get_factor,
    load_server_cache,
    merge_server_response,
    save_server_cache,
    update_t3,
)


# ── fixtures ─────────────────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def gd() -> GameData:
    return GameData()


@pytest.fixture
def gs(gd) -> GameState:
    state = GameState(gd)
    state.new_profile("ServerTest", 1)
    state.new_run(starting_city="nyc", starter_weapon="bat")
    state.run.cash = 100_000
    return state


@pytest.fixture
def t3_map() -> dict:
    """A small pre-built T3 map for testing."""
    return {
        "nyc": {
            "marijuana": 1.3,
            "cocaine":   0.8,
        },
        "la": {
            "heroin": 1.1,
        },
    }


# ── server_sync: update_t3 ────────────────────────────────────────────────────

class TestUpdateT3:
    def test_buy_raises_factor(self, t3_map):
        result = update_t3("nyc", "marijuana", qty=100, is_buy=True, current_map=t3_map)
        assert result["nyc"]["marijuana"] > t3_map["nyc"]["marijuana"]

    def test_sell_lowers_factor(self, t3_map):
        result = update_t3("nyc", "cocaine", qty=100, is_buy=False, current_map=t3_map)
        assert result["nyc"]["cocaine"] < t3_map["nyc"]["cocaine"]

    def test_factor_capped_at_max(self):
        high_map = {"nyc": {"marijuana": 1.49}}
        result   = update_t3("nyc", "marijuana", qty=10_000, is_buy=True, current_map=high_map)
        assert result["nyc"]["marijuana"] <= 1.5

    def test_factor_floored_at_min(self):
        low_map = {"nyc": {"cocaine": 0.71}}
        result  = update_t3("nyc", "cocaine", qty=10_000, is_buy=False, current_map=low_map)
        assert result["nyc"]["cocaine"] >= 0.7

    def test_new_city_drug_pair_created(self, t3_map):
        result = update_t3("miami", "hashish", qty=50, is_buy=True, current_map=t3_map)
        assert "miami" in result
        assert "hashish" in result["miami"]
        assert result["miami"]["hashish"] > 1.0

    def test_input_map_not_mutated(self, t3_map):
        original = t3_map["nyc"]["marijuana"]
        update_t3("nyc", "marijuana", qty=500, is_buy=True, current_map=t3_map)
        assert t3_map["nyc"]["marijuana"] == original  # original unchanged

    def test_zero_qty_no_change(self, t3_map):
        result = update_t3("nyc", "marijuana", qty=0, is_buy=True, current_map=t3_map)
        assert result["nyc"]["marijuana"] == pytest.approx(t3_map["nyc"]["marijuana"])

    def test_constants_bounds_respected(self):
        constants = {"t3_factor_min": 0.8, "t3_factor_max": 1.2}
        low_map   = {"nyc": {"lsd": 0.85}}
        result    = update_t3("nyc", "lsd", qty=50_000, is_buy=False, current_map=low_map,
                              constants=constants)
        assert result["nyc"]["lsd"] >= 0.8


# ── server_sync: decay_t3 ─────────────────────────────────────────────────────

class TestDecayT3:
    def test_above_1_decays_toward_1(self, t3_map):
        result = decay_t3(t3_map)
        assert result["nyc"]["marijuana"] < t3_map["nyc"]["marijuana"]
        assert result["nyc"]["marijuana"] > 1.0

    def test_below_1_decays_toward_1(self, t3_map):
        result = decay_t3(t3_map)
        assert result["nyc"]["cocaine"] > t3_map["nyc"]["cocaine"]
        assert result["nyc"]["cocaine"] < 1.0

    def test_exactly_1_unchanged(self):
        neutral = {"nyc": {"marijuana": 1.0}}
        result  = decay_t3(neutral)
        assert result["nyc"]["marijuana"] == pytest.approx(1.0)

    def test_input_not_mutated(self, t3_map):
        original = t3_map["nyc"]["marijuana"]
        decay_t3(t3_map)
        assert t3_map["nyc"]["marijuana"] == original

    def test_all_cities_decayed(self, t3_map):
        result = decay_t3(t3_map)
        for city_id in t3_map:
            assert city_id in result


# ── server_sync: get_factor ───────────────────────────────────────────────────

class TestGetFactor:
    def test_present_factor_returned(self, t3_map):
        assert get_factor(t3_map, "nyc", "marijuana") == pytest.approx(1.3)

    def test_missing_city_returns_1(self, t3_map):
        assert get_factor(t3_map, "kabul", "heroin") == pytest.approx(1.0)

    def test_missing_drug_returns_1(self, t3_map):
        assert get_factor(t3_map, "nyc", "heroin") == pytest.approx(1.0)

    def test_empty_map_returns_1(self):
        assert get_factor({}, "nyc", "marijuana") == pytest.approx(1.0)


# ── server_sync: cache round-trip ─────────────────────────────────────────────

class TestServerCache:
    def test_save_and_load_round_trip(self, tmp_path, t3_map):
        save_server_cache(t3_map, str(tmp_path))
        loaded = load_server_cache(str(tmp_path))
        assert loaded == t3_map

    def test_load_missing_file_returns_empty(self, tmp_path):
        result = load_server_cache(str(tmp_path / "nonexistent_dir"))
        assert result == {}

    def test_load_corrupt_file_returns_empty(self, tmp_path):
        path = tmp_path / "server_state.json"
        path.write_text("not valid json {{{{")
        result = load_server_cache(str(tmp_path))
        assert result == {}

    def test_save_silently_handles_unwritable_path(self):
        """Saving to /dev/null/impossible should not raise."""
        save_server_cache({"nyc": {"marijuana": 1.0}}, "/dev/null/impossible")

    def test_cache_wraps_t3_key(self, tmp_path):
        """server_state.json must contain top-level 't3' key."""
        save_server_cache({"nyc": {"cocaine": 1.2}}, str(tmp_path))
        raw = json.loads((tmp_path / "server_state.json").read_text())
        assert "t3" in raw
        assert raw["t3"]["nyc"]["cocaine"] == pytest.approx(1.2)


# ── server_sync: merge_server_response ────────────────────────────────────────

class TestMergeServerResponse:
    def test_valid_response_parsed(self):
        raw = {"t3": {"nyc": {"marijuana": 1.2, "cocaine": 0.9}}}
        result = merge_server_response(raw)
        assert result["nyc"]["marijuana"] == pytest.approx(1.2)
        assert result["nyc"]["cocaine"]   == pytest.approx(0.9)

    def test_values_clamped_to_bounds(self):
        raw    = {"t3": {"nyc": {"marijuana": 99.0, "cocaine": -5.0}}}
        result = merge_server_response(raw)
        assert result["nyc"]["marijuana"] == pytest.approx(1.5)
        assert result["nyc"]["cocaine"]   == pytest.approx(0.7)

    def test_missing_t3_key_returns_empty(self):
        assert merge_server_response({}) == {}
        assert merge_server_response({"other": "data"}) == {}

    def test_non_dict_response_returns_empty(self):
        assert merge_server_response([1, 2, 3]) == {}  # type: ignore

    def test_invalid_factor_becomes_1(self):
        raw    = {"t3": {"nyc": {"marijuana": "bad"}}}
        result = merge_server_response(raw)
        assert result["nyc"]["marijuana"] == pytest.approx(1.0)

    def test_non_dict_city_map_skipped(self):
        raw    = {"t3": {"nyc": "not a dict"}}
        result = merge_server_response(raw)
        assert "nyc" not in result


# ── ServerClient: offline mode ────────────────────────────────────────────────

class TestServerClientOffline:
    """Tests that verify the ServerClient degrades gracefully when offline."""

    def _make_client(self, tmp_path):
        from server_client import ServerClient
        return ServerClient(
            base_url="http://127.0.0.1:19999",  # nothing listening here
            profile_id="test-profile-uuid",
            save_dir=str(tmp_path),
            player_name="OfflinePlayer",
            portrait_id=1,
        )

    def test_connect_returns_false_when_unreachable(self, tmp_path):
        client = self._make_client(tmp_path)
        result = client.connect()
        assert result is False

    def test_is_connected_false_after_failed_connect(self, tmp_path):
        client = self._make_client(tmp_path)
        client.connect()
        assert not client.is_connected

    def test_fetch_t3_returns_empty_when_offline(self, tmp_path):
        client = self._make_client(tmp_path)
        t3     = client.fetch_t3()
        assert isinstance(t3, dict)

    def test_fetch_t3_returns_cache_when_offline(self, tmp_path, t3_map):
        """If a cache file exists, fetch_t3 should return it when offline."""
        save_server_cache(t3_map, str(tmp_path))
        client = self._make_client(tmp_path)
        client.connect()   # fails, loads cache
        result = client.fetch_t3()
        assert result.get("nyc", {}).get("marijuana") == pytest.approx(1.3)

    def test_report_trade_silent_when_offline(self, tmp_path):
        """report_trade must never raise, even when offline."""
        client = self._make_client(tmp_path)
        client.report_trade("nyc", "marijuana", qty=10, is_buy=True)  # no raise

    def test_fetch_zones_returns_empty_when_offline(self, tmp_path):
        client = self._make_client(tmp_path)
        zones  = client.fetch_zones()
        assert zones == []

    def test_save_cache_persists_t3(self, tmp_path, t3_map):
        client = self._make_client(tmp_path)
        client._t3_cache = t3_map  # simulate a previously fetched map
        client.save_cache()
        loaded = load_server_cache(str(tmp_path))
        assert loaded["nyc"]["marijuana"] == pytest.approx(1.3)

    def test_disconnect_saves_cache(self, tmp_path, t3_map):
        client = self._make_client(tmp_path)
        client._t3_cache = t3_map
        client.disconnect()
        loaded = load_server_cache(str(tmp_path))
        assert "nyc" in loaded


# ── GameState: T3 wiring ──────────────────────────────────────────────────────

class TestGameStateT3Wiring:
    def test_t3_cache_is_none_by_default(self, gs):
        assert gs.t3_cache is None

    def test_sync_t3_noop_when_no_client(self, gs):
        """sync_t3 must not raise when server_client is None."""
        gs.server_client = None
        gs.sync_t3()   # no raise

    def test_sync_t3_calls_fetch_t3(self, gs, t3_map):
        """sync_t3 updates t3_cache from the client's fetch_t3 result."""

        class FakeClient:
            def fetch_t3(self):
                return {"nyc": {"marijuana": 1.25}}

        gs.server_client = FakeClient()
        gs.sync_t3()
        assert gs.t3_cache is not None
        assert gs.t3_cache["nyc"]["marijuana"] == pytest.approx(1.25)

    def test_buy_drug_calls_report_trade(self, gd):
        """buy_drug fires report_trade on connected client."""
        gs = GameState(gd)
        gs.new_profile("ReportTest", 2)
        gs.new_run(starting_city="nyc", starter_weapon="bat")
        gs.run.cash = 100_000

        calls = []

        class SpyClient:
            is_connected = True
            def fetch_t3(self): return {}
            def report_trade(self, city_id, drug_id, qty, is_buy):
                calls.append({"city_id": city_id, "drug_id": drug_id,
                               "qty": qty, "is_buy": is_buy})

        gs.server_client = SpyClient()
        gs.buy_drug("marijuana", 10, 50.0)

        assert len(calls) == 1
        assert calls[0]["drug_id"] == "marijuana"
        assert calls[0]["qty"]     == 10
        assert calls[0]["is_buy"]  is True

    def test_sell_drug_calls_report_trade(self, gd):
        gs = GameState(gd)
        gs.new_profile("ReportTest2", 3)
        gs.new_run(starting_city="nyc", starter_weapon="bat")
        gs.run.inventory["marijuana"] = 20

        calls = []

        class SpyClient:
            is_connected = True
            def fetch_t3(self): return {}
            def report_trade(self, city_id, drug_id, qty, is_buy):
                calls.append({"is_buy": is_buy, "qty": qty})

        gs.server_client = SpyClient()
        gs.sell_drug("marijuana", 5, 80.0)

        assert len(calls) == 1
        assert calls[0]["is_buy"] is False
        assert calls[0]["qty"]    == 5

    def test_report_trade_silent_on_client_exception(self, gd):
        """A crashing client must not propagate to GameState callers."""
        gs = GameState(gd)
        gs.new_profile("CrashTest", 4)
        gs.new_run(starting_city="nyc", starter_weapon="bat")
        gs.run.cash = 100_000

        class BrokenClient:
            def report_trade(self, *a, **kw):
                raise RuntimeError("network exploded")

        gs.server_client = BrokenClient()
        # Must not raise:
        gs.buy_drug("marijuana", 5, 50.0)

    def test_sync_t3_silent_on_client_exception(self, gs):
        class BrokenClient:
            def fetch_t3(self):
                raise ConnectionResetError("dropped")

        gs.server_client = BrokenClient()
        gs.sync_t3()   # must not raise
        gs.server_client = None


# ── T3 factor integration with economy.calculate_price ────────────────────────

class TestT3PriceIntegration:
    def test_t3_factor_raises_price(self, gd):
        import random
        from systems.economy import calculate_price
        drug      = gd.drugs["marijuana"]
        constants = gd.constants
        # Same volatility roll via fixed seed — only T3 differs
        base_price = calculate_price(drug, "nyc", "market", constants,
                                     server_t3=None,
                                     rng=random.Random(99))
        high_t3    = {"nyc": {"marijuana": 1.5}}
        high_price = calculate_price(drug, "nyc", "market", constants,
                                     server_t3=high_t3,
                                     rng=random.Random(99))
        assert high_price > base_price

    def test_t3_factor_lowers_price(self, gd):
        import random
        from systems.economy import calculate_price
        drug      = gd.drugs["marijuana"]
        constants = gd.constants
        # Same volatility roll via fixed seed — only T3 differs
        base_price = calculate_price(drug, "nyc", "market", constants,
                                     server_t3=None,
                                     rng=random.Random(99))
        low_t3     = {"nyc": {"marijuana": 0.7}}
        low_price  = calculate_price(drug, "nyc", "market", constants,
                                     server_t3=low_t3,
                                     rng=random.Random(99))
        assert low_price < base_price

    def test_offline_t3_equals_neutral(self, gd):
        from systems.economy import calculate_price
        import random
        rng  = random.Random(42)
        drug = gd.drugs["marijuana"]
        p1   = calculate_price(drug, "nyc", "market", gd.constants, server_t3=None,   rng=rng)
        rng2 = random.Random(42)
        neutral_t3 = {"nyc": {"marijuana": 1.0}}
        p2   = calculate_price(drug, "nyc", "market", gd.constants, server_t3=neutral_t3, rng=rng2)
        assert p1 == pytest.approx(p2, rel=0.001)

    def test_gamestate_t3_cache_feeds_game_scene(self, gd):
        """GameScene._refresh_market uses gs.t3_cache if set."""
        import pygame
        from scenes.game import GameScene

        gs = GameState(gd)
        gs.new_profile("T3Scene", 5)
        gs.new_run(starting_city="nyc", starter_weapon="bat")

        # Without T3
        scene_offline = GameScene(gs)
        prices_offline = {d.id: p for d, p in scene_offline._market}

        # With T3 boosting marijuana to max
        gs.t3_cache = {"nyc": {"marijuana": 1.5}}
        scene_online = GameScene(gs)
        prices_online = {d.id: p for d, p in scene_online._market}

        if "marijuana" in prices_offline and "marijuana" in prices_online:
            assert prices_online["marijuana"] >= prices_offline["marijuana"]


# ── pure-Python rule enforcement ──────────────────────────────────────────────

class TestPurePythonRule:
    def _has_pygame_import(self, filepath: str) -> bool:
        """Return True if the file contains an actual pygame import statement."""
        import ast
        with open(filepath) as f:
            src = f.read()
        try:
            tree = ast.parse(src)
        except SyntaxError:
            return False
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                if any(alias.name == "pygame" for alias in node.names):
                    return True
            if isinstance(node, ast.ImportFrom):
                if node.module == "pygame" or (node.module or "").startswith("pygame."):
                    return True
        return False

    def test_server_sync_has_no_pygame(self):
        path = os.path.join(os.path.dirname(os.path.dirname(__file__)),
                            "systems", "server_sync.py")
        assert not self._has_pygame_import(path), \
            "server_sync.py must not import pygame"

    def test_server_client_has_no_pygame(self):
        path = os.path.join(os.path.dirname(os.path.dirname(__file__)),
                            "server_client.py")
        assert not self._has_pygame_import(path), \
            "server_client.py must not import pygame"
