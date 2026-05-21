"""TravelScene — Choose travel destination (intra-city or city-to-city)."""

from __future__ import annotations

import pygame
from scenes.base import Scene
from systems.travel import calculate_travel_cost

_CITIES = ["nyc", "la", "miami", "mexico_city", "tijuana", "medellin",
           "london", "amsterdam", "lagos", "kabul", "manila", "bangkok", "hong_kong"]


class TravelScene(Scene):
    """Shows available travel destinations and their costs."""

    def __init__(self, game_state) -> None:
        super().__init__(game_state)
        self._selected = 0
        self._destinations = [c for c in _CITIES
                              if c != (game_state.run.current_city if game_state.run else "")]

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type != pygame.KEYDOWN:
            return
        if event.key == pygame.K_ESCAPE:
            self._goto("game")
        elif event.key == pygame.K_UP:
            self._selected = (self._selected - 1) % len(self._destinations)
        elif event.key == pygame.K_DOWN:
            self._selected = (self._selected + 1) % len(self._destinations)
        elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
            self._travel()

    def _travel(self) -> None:
        dest = self._destinations[self._selected]
        cost = calculate_travel_cost(
            self.gs.run.current_city, dest, self.gs.data
        ) or 0
        if self.gs.run.cash >= cost:
            self.gs.run.cash -= cost
            self.gs.travel_to(dest)
            self._goto("game")

    def update(self, dt: float) -> None:
        pass

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill((10, 10, 20))
        if not pygame.font.get_init():
            return
        W, _ = surface.get_size()
        hdr  = pygame.font.SysFont("monospace", 30, bold=True)
        body = pygame.font.SysFont("monospace", 20)
        surface.blit(hdr.render("TRAVEL", True, (220, 60, 60)), (W // 4, 40))
        for i, dest in enumerate(self._destinations):
            cost = calculate_travel_cost(
                self.gs.run.current_city, dest, self.gs.data
            ) if self.gs.run else None
            cost_str = f"${cost:,}" if cost is not None else "no route"
            col = (255, 220, 50) if i == self._selected else (160, 160, 160)
            surface.blit(body.render(f"{'>' if i == self._selected else ' '} "
                                     f"{dest.upper():<16} {cost_str}", True, col),
                         (W // 4, 100 + i * 32))
