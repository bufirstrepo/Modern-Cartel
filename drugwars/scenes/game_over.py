"""GameOverScene — Death, arrest, or server wipe outcome screen."""

from __future__ import annotations

import pygame
from scenes.base import Scene

REASON_DEATH   = "death"
REASON_ARREST  = "arrest"
REASON_WIPE    = "server_wipe"


class GameOverScene(Scene):
    """Displays run summary after death/arrest/wipe. Offers restart or quit."""

    def __init__(self, game_state) -> None:
        super().__init__(game_state)
        self.reason = REASON_DEATH
        self._selected = 0
        self._options = ["Play Again", "Quit"]

    def set_reason(self, reason: str) -> None:
        """Called by SceneManager with the reason for game over."""
        self.reason = reason

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type != pygame.KEYDOWN:
            return
        if event.key == pygame.K_LEFT:
            self._selected = (self._selected - 1) % len(self._options)
        elif event.key == pygame.K_RIGHT:
            self._selected = (self._selected + 1) % len(self._options)
        elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
            if self._options[self._selected] == "Play Again":
                self._goto("character_select")
            else:
                self._goto("quit")

    def update(self, dt: float) -> None:
        pass

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill((5, 0, 0))
        if not pygame.font.get_init():
            return
        W, H = surface.get_size()
        big  = pygame.font.SysFont("monospace", 56, bold=True)
        body = pygame.font.SysFont("monospace", 24)

        titles = {
            REASON_DEATH:  "YOU DIED",
            REASON_ARREST: "ARRESTED",
            REASON_WIPE:   "WAR ZONE WIPED",
        }
        title = big.render(titles.get(self.reason, "GAME OVER"), True, (220, 40, 40))
        surface.blit(title, ((W - title.get_width()) // 2, H // 4))

        run = self.gs.run
        if run is None and self.gs.profile:
            summary = f"Runs: {self.gs.profile.runs_completed}"
            surface.blit(body.render(summary, True, (160, 160, 160)),
                         ((W - body.size(summary)[0]) // 2, H // 2))

        for i, opt in enumerate(self._options):
            col = (255, 220, 50) if i == self._selected else (160, 160, 160)
            surf = body.render(opt, True, col)
            surface.blit(surf, (W // 4 + i * W // 3 - surf.get_width() // 2, H * 3 // 4))
