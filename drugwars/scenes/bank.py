"""BankScene — Deposit, withdraw, loan shark, buy-back insurance."""

from __future__ import annotations

import pygame
from scenes.base import Scene

_MENU = ["Deposit", "Withdraw", "Repay Loan", "Buy Insurance", "Back"]


class BankScene(Scene):
    """Banking and loan shark interface. Full numeric input in Stage 5."""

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
        surface.fill((10, 20, 10))
        if not pygame.font.get_init():
            return
        run = self.gs.run
        W, H = surface.get_size()
        hdr  = pygame.font.SysFont("monospace", 28, bold=True)
        body = pygame.font.SysFont("monospace", 20)
        surface.blit(hdr.render("BANK", True, (80, 200, 80)), (W // 4, 40))
        if run:
            surface.blit(body.render(f"Cash: ${run.cash:,.0f}", True, (200, 200, 100)),
                         (W // 4, 90))
            surface.blit(body.render(f"Bank: ${run.bank:,.0f}", True, (100, 200, 100)),
                         (W // 4, 116))
            surface.blit(body.render(f"Debt: ${run.debt:,.0f}", True, (200, 80, 80)),
                         (W // 4, 142))
        for i, item in enumerate(_MENU):
            col = (255, 220, 50) if i == self._selected else (160, 160, 160)
            surface.blit(body.render(f"{'>' if i == self._selected else ' '} {item}",
                                     True, col), (W // 4, 200 + i * 36))
        if self._msg:
            surface.blit(body.render(self._msg, True, (220, 100, 100)),
                         (W // 4, H - 60))
