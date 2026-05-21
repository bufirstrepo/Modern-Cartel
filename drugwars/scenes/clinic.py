"""ClinicScene — Peptide clinic and hospital organ/health healing."""

from __future__ import annotations

import pygame
from scenes.base import Scene

_MENU = ["Peptide Clinic (full heal)", "Hospital (partial heal)", "Back"]


class ClinicScene(Scene):
    """Healing interface. Cost + availability vary by city. Full logic in Stage 5."""

    def __init__(self, game_state) -> None:
        super().__init__(game_state)
        self._selected = 0
        self._msg = ""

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
        surface.fill((10, 10, 25))
        if not pygame.font.get_init():
            return
        run = self.gs.run
        W, _ = surface.get_size()
        hdr  = pygame.font.SysFont("monospace", 28, bold=True)
        body = pygame.font.SysFont("monospace", 20)
        surface.blit(hdr.render("CLINIC", True, (80, 160, 220)), (W // 4, 40))
        if run:
            surface.blit(body.render(
                f"Liver: {run.liver_health}  Kidney: {run.kidney_health}  "
                f"Cardio: {run.cardio_health}  HP: {run.health}",
                True, (200, 200, 200)), (W // 4, 90))
        for i, item in enumerate(_MENU):
            col = (255, 220, 50) if i == self._selected else (160, 160, 160)
            surface.blit(body.render(f"{'>' if i == self._selected else ' '} {item}",
                                     True, col), (W // 4, 160 + i * 40))
