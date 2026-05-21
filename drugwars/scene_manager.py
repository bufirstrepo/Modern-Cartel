"""
Drug Wars Global — Scene manager.
Owns the pygame window and the game loop.
Scenes live in scenes/; this module routes between them.

Usage:
    from scene_manager import SceneManager
    SceneManager().run()
"""

from __future__ import annotations

import os
import sys
from typing import Optional

import pygame

from data_loader import GameData
from game_state import GameState
from scenes.bank import BankScene
from scenes.base import Scene
from scenes.character_select import CharacterSelectScene
from scenes.clinic import ClinicScene
from scenes.encounter import EncounterScene
from scenes.game import GameScene
from scenes.game_over import GameOverScene
from scenes.lab import LabScene
from scenes.menu import MenuScene
from scenes.server_lobby import ServerLobbyScene
from scenes.travel import TravelScene

# ---------------------------------------------------------------------------
# Display constants
# ---------------------------------------------------------------------------
WINDOW_W  = 1280
WINDOW_H  = 720
WINDOW_TITLE = "Drug Wars Global"
TARGET_FPS = 60


class SceneManager:
    """
    Owns:
    - The pygame display surface
    - The GameData and GameState singletons
    - The active scene and scene registry

    Provides a `run()` method that blocks until the player quits.
    """

    _SCENE_REGISTRY: dict[str, type[Scene]] = {
        "menu":             MenuScene,
        "server_lobby":     ServerLobbyScene,
        "character_select": CharacterSelectScene,
        "game":             GameScene,
        "travel":           TravelScene,
        "encounter":        EncounterScene,
        "bank":             BankScene,
        "clinic":           ClinicScene,
        "lab":              LabScene,
        "game_over":        GameOverScene,
    }

    def __init__(
        self,
        start_scene: str = "menu",
        window_size: tuple[int, int] = (WINDOW_W, WINDOW_H),
        fps: int = TARGET_FPS,
    ) -> None:
        self._window_size = window_size
        self._fps = fps
        self._start_scene = start_scene
        self._surface: Optional[pygame.Surface] = None
        self._clock: Optional[pygame.time.Clock] = None
        self._game_data: Optional[GameData] = None
        self._game_state: Optional[GameState] = None
        self._scene: Optional[Scene] = None

    # -----------------------------------------------------------------------
    # Initialisation
    # -----------------------------------------------------------------------

    def _init_pygame(self) -> None:
        """Initialise pygame subsystems."""
        pygame.init()
        pygame.font.init()
        self._surface = pygame.display.set_mode(self._window_size)
        pygame.display.set_caption(WINDOW_TITLE)
        self._clock = pygame.time.Clock()

    def _init_game(self) -> None:
        """Load game data and set up GameState."""
        self._game_data  = GameData()
        self._game_state = GameState(self._game_data)
        # Try to resume an existing run
        self._game_state.load_profile()
        self._game_state.load_run()

    def _load_scene(self, name: str) -> Scene:
        """Instantiate the named scene."""
        cls = self._SCENE_REGISTRY.get(name)
        if cls is None:
            raise ValueError(f"Unknown scene: '{name}'")
        return cls(self._game_state)

    # -----------------------------------------------------------------------
    # Public API
    # -----------------------------------------------------------------------

    def run(self) -> None:
        """
        Full game loop. Blocks until the player quits (closes window or
        navigates to the special 'quit' sentinel).
        """
        self._init_pygame()
        self._init_game()
        self._scene = self._load_scene(self._start_scene)

        assert self._surface is not None
        assert self._clock  is not None

        running = True
        while running:
            dt = self._clock.tick(self._fps) / 1000.0

            # --- event pump ------------------------------------------------
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                    break
                self._scene.handle_event(event)

            # --- update ----------------------------------------------------
            self._scene.update(dt)

            # --- draw ------------------------------------------------------
            self._scene.draw(self._surface)
            pygame.display.flip()

            # --- scene transition ------------------------------------------
            next_name = self._scene.next_scene()
            if next_name == "quit":
                running = False
            elif next_name is not None:
                self._scene = self._load_scene(next_name)

        self._shutdown()

    def _shutdown(self) -> None:
        """Save and quit cleanly."""
        if self._game_state:
            self._game_state.save_profile()
            if self._game_state.run:
                self._game_state.save_run()
        pygame.quit()

    # -----------------------------------------------------------------------
    # Headless / testing helpers
    # -----------------------------------------------------------------------

    def init_headless(self, start_scene: str = "menu") -> None:
        """
        Initialise without opening a visible window.
        Sets SDL_VIDEODRIVER=dummy before pygame.init().
        Used by the test suite.
        """
        os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
        os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
        self._init_pygame()
        self._init_game()
        self._scene = self._load_scene(start_scene)

    @property
    def surface(self) -> Optional[pygame.Surface]:
        return self._surface

    @property
    def game_state(self) -> Optional[GameState]:
        return self._game_state

    @property
    def scene(self) -> Optional[Scene]:
        return self._scene

    def transition(self, scene_name: str) -> None:
        """Force an immediate scene transition. Used in tests."""
        self._scene = self._load_scene(scene_name)
