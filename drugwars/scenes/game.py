"""GameScene — Main city/neighborhood view: buy, sell, inventory, navigation."""

from __future__ import annotations

import pygame
from scenes.base import Scene


class GameScene(Scene):
    """
    Primary gameplay screen.
    Shows city, neighborhood, inventory, cash, heat, and action menu.
    Full implementation in Stage 5.
    """

    _MENU = ["Buy", "Sell", "Travel", "Bank", "Stash Lab", "Clinic", "Quit Run"]

    def __init__(self, game_state) -> None:
        super().__init__(game_state)
        self._selected = 0

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type != pygame.KEYDOWN:
            return
        if event.key == pygame.K_UP:
            self._selected = (self._selected - 1) % len(self._MENU)
        elif event.key == pygame.K_DOWN:
            self._selected = (self._selected + 1) % len(self._MENU)
        elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
            self._activate()

    def _activate(self) -> None:
        choice = self._MENU[self._selected]
        destinations = {
            "Travel":   "travel",
            "Bank":     "bank",
            "Clinic":   "clinic",
            "Stash Lab": "lab",
            "Quit Run": "game_over",
        }
        if choice in destinations:
            self._goto(destinations[choice])

    def update(self, dt: float) -> None:
        pass

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill((8, 12, 8))
        if not pygame.font.get_init():
            return
        run = self.gs.run
        if run is None:
            return
        W, H = surface.get_size()

        hdr  = pygame.font.SysFont("monospace", 22, bold=True)
        body = pygame.font.SysFont("monospace", 18)

        # Status bar
        city = run.current_city.upper()
        hood = run.current_neighborhood.upper()
        surface.blit(hdr.render(f"{city} / {hood}", True, (220, 60, 60)), (20, 16))
        surface.blit(body.render(f"Cash: ${run.cash:,.0f}   Bank: ${run.bank:,.0f}   "
                                 f"Debt: ${run.debt:,.0f}", True, (200, 200, 100)), (20, 46))
        surface.blit(body.render(f"HP: {run.health}   "
                                 f"Heat L:{run.heat_local} F:{run.heat_fbi} "
                                 f"M:{run.heat_military} I:{run.heat_international}",
                                 True, (160, 160, 160)), (20, 70))

        # Menu
        for i, item in enumerate(self._MENU):
            col = (255, 220, 50) if i == self._selected else (160, 160, 160)
            text = f"> {item}" if i == self._selected else f"  {item}"
            surface.blit(body.render(text, True, col), (40, 140 + i * 34))

        # Inventory panel
        inv_x = W // 2
        surface.blit(hdr.render("INVENTORY", True, (160, 200, 160)), (inv_x, 140))
        if run.inventory:
            for j, (drug, qty) in enumerate(run.inventory.items()):
                surface.blit(body.render(f"{drug}: {qty}", True, (200, 200, 200)),
                             (inv_x, 170 + j * 24))
        else:
            surface.blit(body.render("(empty)", True, (80, 80, 80)), (inv_x, 170))
