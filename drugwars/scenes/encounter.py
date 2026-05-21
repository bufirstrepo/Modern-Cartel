"""EncounterScene — Random events, combat resolution, search-area action."""

from __future__ import annotations

import pygame
from scenes.base import Scene


class EncounterScene(Scene):
    """
    Handles random encounter resolution (muggings, undercover cops, tips, etc.).
    Full combat loop in Stage 5.
    """

    def __init__(self, game_state) -> None:
        super().__init__(game_state)
        self._message = "An encounter is triggered..."
        self._done = False

    def set_encounter(self, message: str) -> None:
        """Called by SceneManager to inject the encounter description."""
        self._message = message
        self._done = False

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN and self._done:
            self._goto("game")
        elif event.type == pygame.KEYDOWN and event.key in (pygame.K_RETURN, pygame.K_SPACE):
            self._done = True

    def update(self, dt: float) -> None:
        pass

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill((20, 5, 5))
        if not pygame.font.get_init():
            return
        W, H = surface.get_size()
        body = pygame.font.SysFont("monospace", 22)
        surface.blit(body.render(self._message, True, (220, 160, 60)),
                     ((W - body.size(self._message)[0]) // 2, H // 3))
        if self._done:
            hint = body.render("Press any key to continue...", True, (120, 120, 120))
            surface.blit(hint, ((W - hint.get_width()) // 2, H * 2 // 3))
