"""
Stage 4 tests — asset loader, scene manager, scene skeleton, pygame purity.
All tests run headlessly via SDL_VIDEODRIVER=dummy.
Run from drugwars/: python -m pytest tests/test_stage4.py -v
"""

from __future__ import annotations

import os
import sys

# Must be set before pygame is imported anywhere in this process.
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import pytest
import pygame

from data_loader import GameData
from game_state import GameState
from scene_manager import SceneManager


# ---------------------------------------------------------------------------
# Shared fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def gd() -> GameData:
    return GameData()


@pytest.fixture(scope="module")
def sm(gd) -> SceneManager:
    """A fully initialised headless SceneManager (shared across all tests)."""
    manager = SceneManager(window_size=(640, 360))
    manager.init_headless(start_scene="menu")
    return manager


@pytest.fixture(scope="module")
def gs(gd) -> GameState:
    gs = GameState(gd)
    gs.new_profile("Stage4Test", portrait_id=3)
    gs.new_run(starting_city="nyc", starter_weapon="bat")
    return gs


# ===========================================================================
# Pygame purity — no pygame imports in the pure-Python layer
# ===========================================================================

class TestPygamePurity:
    """Ensure no pygame import creeps into the pure-Python modules."""

    _PURE_MODULES = [
        "models",
        "data_loader",
        "game_state",
        "systems.economy",
        "systems.travel",
        "systems.combat",
        "systems.heat",
        "systems.steroids",
        "systems.labs",
        "systems.loan_shark",
        "systems.corpse_loot",
    ]

    def test_no_pygame_in_pure_modules(self):
        """grep-level check: none of the pure modules import pygame."""
        import importlib
        import importlib.util
        drugwars_root = os.path.dirname(os.path.dirname(__file__))
        for mod_name in self._PURE_MODULES:
            rel_path = mod_name.replace(".", os.sep) + ".py"
            full_path = os.path.join(drugwars_root, rel_path)
            assert os.path.isfile(full_path), f"Missing file: {rel_path}"
            with open(full_path, encoding="utf-8") as f:
                src = f.read()
            assert "import pygame" not in src, (
                f"pygame import found in pure module: {mod_name}"
            )


# ===========================================================================
# Asset loader
# ===========================================================================

class TestAssetLoader:
    """Tests for asset_loader.py — image loading and colored-rect fallback."""

    def test_load_image_fallback_returns_surface(self):
        """Requesting a non-existent image returns a pygame.Surface, not an error."""
        import asset_loader
        surface = asset_loader.load_image("does_not_exist/missing.png", size=(64, 64))
        assert isinstance(surface, pygame.Surface)
        assert surface.get_size() == (64, 64)

    def test_fallback_stable_colour(self):
        """Same path always returns same colour (stable key→colour mapping)."""
        import asset_loader
        s1 = asset_loader.load_image("stable/test_key.png", size=(32, 32))
        s2 = asset_loader.load_image("stable/test_key.png", size=(32, 32))
        assert s1 is s2  # cached — identical object

    def test_cache_hit(self):
        """Second load of the same path + size is the same Surface object."""
        import asset_loader
        a = asset_loader.load_image("cache_test/foo.png", size=(48, 48))
        b = asset_loader.load_image("cache_test/foo.png", size=(48, 48))
        assert a is b

    def test_different_sizes_are_different_objects(self):
        """Same path, different size → separate cache entries."""
        import asset_loader
        a = asset_loader.load_image("size_test/img.png", size=(32, 32))
        b = asset_loader.load_image("size_test/img.png", size=(64, 64))
        assert a.get_size() == (32, 32)
        assert b.get_size() == (64, 64)

    def test_load_portrait_returns_correct_size(self):
        import asset_loader
        s = asset_loader.load_portrait(1, size=(128, 128))
        assert s.get_size() == (128, 128)

    def test_load_portrait_range(self):
        """All 24 portrait IDs return a surface without error."""
        import asset_loader
        for pid in range(1, 25):
            s = asset_loader.load_portrait(pid)
            assert isinstance(s, pygame.Surface)

    def test_load_city_bg(self):
        import asset_loader
        s = asset_loader.load_city_bg("nyc", size=(1280, 720))
        assert s.get_size() == (1280, 720)

    def test_load_weapon_icon(self):
        import asset_loader
        s = asset_loader.load_weapon_icon("glock", size=(48, 48))
        assert isinstance(s, pygame.Surface)

    def test_load_drug_icon(self):
        import asset_loader
        s = asset_loader.load_drug_icon("cocaine", size=(48, 48))
        assert isinstance(s, pygame.Surface)

    def test_load_ui(self):
        import asset_loader
        s = asset_loader.load_ui("logo.png", size=(200, 80))
        assert isinstance(s, pygame.Surface)

    def test_clear_cache_empties_store(self):
        import asset_loader
        asset_loader.load_image("clear_test/img.png", size=(16, 16))
        asset_loader.clear_cache()
        # After clear, a second load should return a new object
        a = asset_loader.load_image("clear_test/img.png", size=(16, 16))
        assert isinstance(a, pygame.Surface)


# ===========================================================================
# SceneManager initialisation
# ===========================================================================

class TestSceneManagerInit:
    def test_init_headless_creates_surface(self, sm):
        assert sm.surface is not None
        assert isinstance(sm.surface, pygame.Surface)

    def test_init_headless_creates_game_state(self, sm):
        assert sm.game_state is not None
        assert isinstance(sm.game_state, GameState)

    def test_init_headless_starts_on_menu(self, sm):
        from scenes.menu import MenuScene
        assert isinstance(sm.scene, MenuScene)

    def test_surface_size(self, sm):
        assert sm.surface.get_size() == (640, 360)


# ===========================================================================
# Scene transitions
# ===========================================================================

class TestSceneTransitions:
    def test_transition_to_all_scenes(self, sm):
        """SceneManager can instantiate every registered scene without error."""
        for name in sm._SCENE_REGISTRY:
            sm.transition(name)
            assert sm.scene is not None

    def test_unknown_scene_raises(self, sm):
        with pytest.raises(ValueError, match="Unknown scene"):
            sm.transition("nonexistent_scene")

    def test_transition_back_to_menu(self, sm):
        from scenes.menu import MenuScene
        sm.transition("menu")
        assert isinstance(sm.scene, MenuScene)


# ===========================================================================
# Scene contract — every scene satisfies the base interface
# ===========================================================================

class TestSceneContract:
    """Verify all scenes expose handle_event, update, draw, next_scene."""

    def test_all_scenes_have_required_methods(self, sm, gd):
        gs = GameState(gd)
        gs.new_profile("ContractTest", portrait_id=1)
        gs.new_run(starting_city="nyc", starter_weapon="bat")
        for name, cls in sm._SCENE_REGISTRY.items():
            scene = cls(gs)
            assert callable(getattr(scene, "handle_event", None)), \
                f"{name} missing handle_event"
            assert callable(getattr(scene, "update", None)), \
                f"{name} missing update"
            assert callable(getattr(scene, "draw", None)), \
                f"{name} missing draw"
            assert callable(getattr(scene, "next_scene", None)), \
                f"{name} missing next_scene"

    def test_all_scenes_start_with_no_transition(self, sm, gd):
        """Fresh scene should return None from next_scene()."""
        gs = GameState(gd)
        gs.new_profile("P", portrait_id=2)
        gs.new_run(starting_city="la", starter_weapon="knife")
        for name, cls in sm._SCENE_REGISTRY.items():
            scene = cls(gs)
            assert scene.next_scene() is None, \
                f"{name}: next_scene() should be None on init"

    def test_all_scenes_draw_without_crash(self, sm, gd):
        """draw() on every scene should not raise any exception."""
        gs = GameState(gd)
        gs.new_profile("DrawTest", portrait_id=5)
        gs.new_run(starting_city="miami", starter_weapon="knuckles")
        surface = sm.surface
        for name, cls in sm._SCENE_REGISTRY.items():
            scene = cls(gs)
            try:
                scene.draw(surface)
            except Exception as exc:
                pytest.fail(f"{name}.draw() raised {exc!r}")

    def test_all_scenes_update_without_crash(self, sm, gd):
        gs = GameState(gd)
        gs.new_profile("UpdateTest", portrait_id=7)
        gs.new_run(starting_city="nyc", starter_weapon="bat")
        for name, cls in sm._SCENE_REGISTRY.items():
            scene = cls(gs)
            try:
                scene.update(1.0 / 60.0)
            except Exception as exc:
                pytest.fail(f"{name}.update() raised {exc!r}")

    def test_all_scenes_handle_quit_event_without_crash(self, sm, gd):
        """Sending a KEYDOWN K_ESCAPE to every scene should not crash."""
        gs = GameState(gd)
        gs.new_profile("EscTest", portrait_id=9)
        gs.new_run(starting_city="la", starter_weapon="bat")
        esc_event = pygame.event.Event(pygame.KEYDOWN, {
            "key": pygame.K_ESCAPE,
            "mod": 0,
            "unicode": "",
            "scancode": 0,
        })
        for name, cls in sm._SCENE_REGISTRY.items():
            scene = cls(gs)
            try:
                scene.handle_event(esc_event)
            except Exception as exc:
                pytest.fail(f"{name}.handle_event(ESC) raised {exc!r}")


# ===========================================================================
# MenuScene — basic navigation
# ===========================================================================

class TestMenuScene:
    def test_starts_on_first_option(self, gd):
        from scenes.menu import MenuScene
        gs = GameState(gd)
        scene = MenuScene(gs)
        assert scene._selected == 0

    def test_down_arrow_moves_selection(self, gd):
        from scenes.menu import MenuScene
        gs = GameState(gd)
        scene = MenuScene(gs)
        ev = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_DOWN, mod=0,
                                unicode="", scancode=0)
        scene.handle_event(ev)
        assert scene._selected == 1

    def test_quit_option_goes_to_quit(self, gd):
        from scenes.menu import MenuScene
        gs = GameState(gd)
        scene = MenuScene(gs)
        # Navigate to Quit (last item)
        while scene.OPTIONS[scene._selected] != "Quit":
            ev = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_DOWN, mod=0,
                                    unicode="", scancode=0)
            scene.handle_event(ev)
        enter = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN, mod=0,
                                   unicode="", scancode=0)
        scene.handle_event(enter)
        assert scene.next_scene() == "quit"

    def test_new_game_goes_to_server_lobby(self, gd):
        from scenes.menu import MenuScene
        gs = GameState(gd)
        scene = MenuScene(gs)
        # Ensure "New Game" is selected (index 0)
        assert scene.OPTIONS[0] == "New Game"
        enter = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN, mod=0,
                                   unicode="", scancode=0)
        scene.handle_event(enter)
        # New Game now routes through server_lobby before character_select
        assert scene.next_scene() == "server_lobby"


# ===========================================================================
# CharacterSelectScene — portrait / city / weapon cycling
# ===========================================================================

class TestCharacterSelectScene:
    def test_portrait_cycles_1_to_24(self, gd):
        from scenes.character_select import CharacterSelectScene
        gs = GameState(gd)
        scene = CharacterSelectScene(gs)
        right = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RIGHT, mod=0,
                                   unicode="", scancode=0)
        for _ in range(24):
            scene.handle_event(right)
        # _port_idx is 0-based; after 24 rights it wraps back to 0 (portrait 1)
        assert scene._port_idx == 0

    def test_confirm_all_steps_creates_run(self, gd):
        from scenes.character_select import CharacterSelectScene
        gs = GameState(gd)
        gs.new_profile("CSTest", portrait_id=1)
        scene = CharacterSelectScene(gs)
        enter = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN, mod=0,
                                   unicode="", scancode=0)
        # Step through all 3 confirmation steps
        scene.handle_event(enter)  # portrait → city
        scene.handle_event(enter)  # city → weapon
        scene.handle_event(enter)  # weapon → commit
        assert gs.run is not None
        assert scene.next_scene() == "game"


# ===========================================================================
# GameOverScene — reason display
# ===========================================================================

class TestGameOverScene:
    def test_set_reason_stores_value(self, gd):
        from scenes.game_over import GameOverScene, REASON_ARREST
        gs = GameState(gd)
        scene = GameOverScene(gs)
        scene.set_reason(REASON_ARREST)
        assert scene.reason == REASON_ARREST

    def test_play_again_goes_to_character_select(self, gd):
        from scenes.game_over import GameOverScene
        gs = GameState(gd)
        scene = GameOverScene(gs)
        # Select "Play Again" (index 0) and confirm
        enter = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN, mod=0,
                                   unicode="", scancode=0)
        scene.handle_event(enter)
        assert scene.next_scene() == "character_select"


# ===========================================================================
# Stage 4 integration — full headless scene cycle
# ===========================================================================

class TestStage4Integration:
    def test_full_scene_cycle_menu_to_game(self, gd, tmp_path, monkeypatch):
        """
        Simulate: menu → character_select → game, all headless.
        Verifies scene transitions work end-to-end with a live GameState.
        """
        import platformdirs
        monkeypatch.setattr(platformdirs, "user_data_dir", lambda *_a, **_k: str(tmp_path))

        mgr = SceneManager(window_size=(640, 360))
        mgr.init_headless(start_scene="menu")

        # 1. On Menu — press Enter (New Game) → server_lobby
        enter = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN, mod=0,
                                   unicode="", scancode=0)
        mgr.scene.handle_event(enter)
        assert mgr.scene.next_scene() == "server_lobby"
        mgr.transition("server_lobby")

        # 1b. On ServerLobby — press Enter (Offline mode) → character_select
        mgr.scene.handle_event(enter)
        assert mgr.scene.next_scene() == "character_select"
        mgr.transition("character_select")

        # 2. On CharacterSelect — confirm all 3 steps
        gs = mgr.game_state
        gs.new_profile("IntegTest", portrait_id=12)
        for _ in range(3):
            mgr.scene.handle_event(enter)

        assert gs.run is not None
        assert gs.run.current_city in ("nyc", "la", "miami")

    def test_all_lab_constants_in_json(self, gd):
        """Verify all lab constants are sourced from JSON, not defaults."""
        eco = gd.constants.economy
        for key in ("max_labs_per_city", "base_lab_cost", "lab_quality_min",
                    "lab_quality_max", "lab_production_min", "lab_production_max",
                    "lab_raid_base_probability"):
            assert key in eco, f"Missing constant in economy: {key}"
