"""MenuScene — Title screen: new game, continue, settings, quit."""

from __future__ import annotations

import pygame
from scenes.base import Scene


class MenuScene(Scene):
    """
    Title screen.
    Options: New Game → character_select | Continue → game | Quit
    """

    TITLE   = "DRUG WARS GLOBAL"
    OPTIONS = ["New Game", "Continue", "Quit"]

    def __init__(self, game_state) -> None:
        super().__init__(game_state)
        self._selected = 0
        self._can_continue = game_state.run is not None

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_UP:
                self._selected = (self._selected - 1) % len(self.OPTIONS)
            elif event.key == pygame.K_DOWN:
                self._selected = (self._selected + 1) % len(self.OPTIONS)
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                self._activate()

    def _activate(self) -> None:
        choice = self.OPTIONS[self._selected]
        if choice == "New Game":
            self._goto("character_select")
        elif choice == "Continue":
            if self._can_continue:
                self._goto("game")
        elif choice == "Quit":
            self._goto("quit")

    def update(self, dt: float) -> None:
        pass

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill((10, 10, 20))
        if not pygame.font.get_init():
            return
        W, H = surface.get_size()

        title_font = pygame.font.SysFont("monospace", 52, bold=True)
        title_surf = title_font.render(self.TITLE, True, (220, 60, 60))
        surface.blit(title_surf, ((W - title_surf.get_width()) // 2, H // 4))

        item_font = pygame.font.SysFont("monospace", 28)
        for i, opt in enumerate(self.OPTIONS):
            colour = (255, 220, 50) if i == self._selected else (160, 160, 160)
            if opt == "Continue" and not self._can_continue:
                colour = (60, 60, 60)
            text = f"> {opt}" if i == self._selected else f"  {opt}"
            surf = item_font.render(text, True, colour)
            y = H // 2 + i * 44
            surface.blit(surf, ((W - surf.get_width()) // 2, y))
