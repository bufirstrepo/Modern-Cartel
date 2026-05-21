"""CharacterSelectScene — Pick portrait, starting city, starter melee weapon."""

from __future__ import annotations

import pygame
from scenes.base import Scene

_CITIES  = ["nyc", "la", "miami"]
_WEAPONS = ["bat", "knife", "knuckles"]
_STEP_PORTRAIT = 0
_STEP_CITY     = 1
_STEP_WEAPON   = 2


class CharacterSelectScene(Scene):
    """Three-step selection: portrait → starting city → starter weapon."""

    def __init__(self, game_state) -> None:
        super().__init__(game_state)
        self._step        = _STEP_PORTRAIT
        self._portrait    = 1        # 1-24
        self._city_idx    = 0
        self._weapon_idx  = 0

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type != pygame.KEYDOWN:
            return
        if event.key == pygame.K_ESCAPE:
            self._goto("menu")
            return
        if event.key == pygame.K_LEFT:
            self._decrement()
        elif event.key == pygame.K_RIGHT:
            self._increment()
        elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
            self._advance()

    def _increment(self) -> None:
        if self._step == _STEP_PORTRAIT:
            self._portrait = (self._portrait % 24) + 1
        elif self._step == _STEP_CITY:
            self._city_idx = (self._city_idx + 1) % len(_CITIES)
        else:
            self._weapon_idx = (self._weapon_idx + 1) % len(_WEAPONS)

    def _decrement(self) -> None:
        if self._step == _STEP_PORTRAIT:
            self._portrait = ((self._portrait - 2) % 24) + 1
        elif self._step == _STEP_CITY:
            self._city_idx = (self._city_idx - 1) % len(_CITIES)
        else:
            self._weapon_idx = (self._weapon_idx - 1) % len(_WEAPONS)

    def _advance(self) -> None:
        if self._step < _STEP_WEAPON:
            self._step += 1
        else:
            # Commit choices to GameState
            if self.gs.profile is None:
                self.gs.new_profile("Player", self._portrait)
            else:
                self.gs.profile.portrait_id = self._portrait
            self.gs.new_run(
                starting_city=_CITIES[self._city_idx],
                starter_weapon=_WEAPONS[self._weapon_idx],
            )
            self._goto("game")

    def update(self, dt: float) -> None:
        pass

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill((10, 10, 20))
        if not pygame.font.get_init():
            return
        W, H = surface.get_size()
        hdr  = pygame.font.SysFont("monospace", 32, bold=True)
        body = pygame.font.SysFont("monospace", 24)

        labels = ["PORTRAIT", "STARTING CITY", "STARTER WEAPON"]
        values = [
            f"Portrait {self._portrait}/24",
            _CITIES[self._city_idx].upper(),
            _WEAPONS[self._weapon_idx].upper(),
        ]
        for i, (lbl, val) in enumerate(zip(labels, values)):
            y = 120 + i * 120
            col = (255, 220, 50) if i == self._step else (80, 80, 80)
            surface.blit(hdr.render(lbl, True, col), (W // 4, y))
            surface.blit(body.render(val, True, (200, 200, 200)), (W // 4, y + 40))

        hint = body.render("← → to change   ENTER to confirm", True, (80, 80, 80))
        surface.blit(hint, ((W - hint.get_width()) // 2, H - 60))
