"""ServerLobbyScene — Choose game mode: Trade Hall, War Zone, Friend Room, Offline."""

from __future__ import annotations

import pygame
from scenes.base import Scene

_MODES = [
    ("offline",      "Offline",      "Single-player. No sync."),
    ("trade_hall",   "Trade Hall",   "Shared market. No PvP."),
    ("war_zone",     "War Zone",     "Full PvP. Corpse loot. Nukes."),
    ("friend_room",  "Friend Room",  "Private lobby. 4-16 players."),
]


class ServerLobbyScene(Scene):
    """Lets the player pick an online/offline game mode before character select."""

    def __init__(self, game_state) -> None:
        super().__init__(game_state)
        self._selected = 0

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_UP:
                self._selected = (self._selected - 1) % len(_MODES)
            elif event.key == pygame.K_DOWN:
                self._selected = (self._selected + 1) % len(_MODES)
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                mode_id = _MODES[self._selected][0]
                # Store the mode for CharacterSelectScene._commit() to consume;
                # no active run exists yet so we can't call set_server_mode().
                self.gs.pending_server_mode = mode_id
                self._goto("character_select")
            elif event.key == pygame.K_ESCAPE:
                self._goto("menu")

    def update(self, dt: float) -> None:
        pass

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill((10, 10, 20))
        if not pygame.font.get_init():
            return
        W, H = surface.get_size()
        hdr = pygame.font.SysFont("monospace", 36, bold=True)
        surface.blit(hdr.render("SELECT MODE", True, (220, 60, 60)),
                     (W // 2 - 110, 80))
        item_font  = pygame.font.SysFont("monospace", 24)
        desc_font  = pygame.font.SysFont("monospace", 16)
        for i, (_, label, desc) in enumerate(_MODES):
            colour = (255, 220, 50) if i == self._selected else (160, 160, 160)
            y = 180 + i * 80
            surface.blit(item_font.render(label, True, colour), (W // 4, y))
            surface.blit(desc_font.render(desc,  True, (100, 100, 100)), (W // 4, y + 28))
