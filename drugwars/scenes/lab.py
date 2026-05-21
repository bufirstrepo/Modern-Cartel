"""LabScene — Lab management: view production, bribe officials, hire mercs."""

from __future__ import annotations

import pygame
from scenes.base import Scene
from systems.labs import Lab, active_labs

_MENU = ["View Production", "Bribe Officials", "Hire Mercenaries", "Abandon Lab", "Back"]


class LabScene(Scene):
    """Lab management screen. Full stat display and actions in Stage 5."""

    def __init__(self, game_state) -> None:
        super().__init__(game_state)
        self._selected = 0

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type != pygame.KEYDOWN:
            return
        if event.key == pygame.K_ESCAPE:
            self._goto("game")
        elif event.key == pygame.K_UP:
            self._selected = (self._selected - 1) % len(_MENU)
        elif event.key == pygame.K_DOWN:
            self._selected = (self._selected + 1) % len(_MENU)
        elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
            if _MENU[self._selected] == "Back":
                self._goto("game")

    def update(self, dt: float) -> None:
        pass

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill((15, 15, 10))
        if not pygame.font.get_init():
            return
        run = self.gs.run
        W, _ = surface.get_size()
        hdr  = pygame.font.SysFont("monospace", 28, bold=True)
        body = pygame.font.SysFont("monospace", 18)
        surface.blit(hdr.render("LAB MANAGEMENT", True, (200, 180, 40)), (W // 4, 40))
        if run:
            labs = active_labs(run.labs_owned)
            surface.blit(body.render(f"Active labs: {len(labs)}", True, (180, 180, 100)),
                         (W // 4, 90))
            for i, lab in enumerate(labs):
                surface.blit(body.render(
                    f"  {lab.city_id.upper()} → {lab.drug_id} | "
                    f"quality {lab.quality:.2f} | day {lab.days_active}",
                    True, (160, 160, 120)), (W // 4, 120 + i * 24))
        for i, item in enumerate(_MENU):
            col = (255, 220, 50) if i == self._selected else (160, 160, 160)
            surface.blit(body.render(f"{'>' if i == self._selected else ' '} {item}",
                                     True, col), (W // 4, 240 + i * 34))
