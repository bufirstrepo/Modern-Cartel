"""
CharacterSelectScene — Three-step flow:
  1. Portrait grid (4 cols × 6 rows, portraits 1-24)
  2. Starting city  (starter cities from constants.json)
  3. Starter weapon (tier-1 melee options from constants.json)
"""

from __future__ import annotations

import pygame

import asset_loader
from scenes.base import Scene

C_BG     = (10,  10,  20)
C_PANEL  = (15,  15,  28)
C_TITLE  = (220, 60,  60)
C_GOLD   = (255, 210, 50)
C_GREEN  = (80,  200, 80)
C_GREY   = (140, 140, 140)
C_DIM    = (60,  60,  70)
C_WHITE  = (230, 230, 230)
C_SELECT = (60,  60,  140)
C_BORDER = (80,  80,  140)

_STEP_PORTRAIT = 0
_STEP_CITY     = 1
_STEP_WEAPON   = 2

_PORTRAIT_COLS = 4
_PORTRAIT_ROWS = 6
_PORT_SIZE     = (120, 120)
_PORT_GAP      = 16

_WEAPON_DESCS = {
    "bat":      "Tier 1. Wide arc, starter pick.",
    "knife":    "Tier 1. Silent, slight crit bonus.",
    "knuckles": "Tier 1. Fast, high concealability.",
}
_CITY_DESCS = {
    "nyc":   "New York City — North America — Balanced start, high traffic.",
    "la":    "Los Angeles — North America — Steroids/HGH lab access.",
    "miami": "Miami — North America — Port city, smuggling routes.",
}


def _font(size: int, bold: bool = False) -> pygame.font.Font:
    return pygame.font.SysFont("monospace", size, bold=bold)


class CharacterSelectScene(Scene):
    """Three-step character creation: portrait → city → weapon."""

    def __init__(self, game_state) -> None:
        super().__init__(game_state)
        self._step = _STEP_PORTRAIT

        # Portrait state: flat index 0-23, convert to id 1-24
        self._port_idx   = 0          # 0-23
        self._port_cache: dict[int, pygame.Surface] = {}

        # City state
        ss = self.gs.data.constants.starting_state
        self._city_ids  = list(ss.get("starting_cities", ["nyc", "la", "miami"]))
        self._city_idx  = 0

        # Weapon state
        self._weapon_ids = list(ss.get("starter_melee_options", ["bat", "knife", "knuckles"]))
        self._weapon_idx = 0

    # ── portrait helpers ─────────────────────────────────────────────────────

    def _portrait_id(self) -> int:
        return self._port_idx + 1

    def _get_portrait(self, pid: int) -> pygame.Surface:
        if pid not in self._port_cache:
            self._port_cache[pid] = asset_loader.load_portrait(pid, size=_PORT_SIZE)
        return self._port_cache[pid]

    # ── events ────────────────────────────────────────────────────────────────

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type != pygame.KEYDOWN:
            return
        key = event.key
        if key == pygame.K_ESCAPE:
            if self._step > 0:
                self._step -= 1
            else:
                self._goto("menu")
            return
        if self._step == _STEP_PORTRAIT:
            self._ev_portrait(key)
        elif self._step == _STEP_CITY:
            self._ev_city(key)
        elif self._step == _STEP_WEAPON:
            self._ev_weapon(key)

    def _ev_portrait(self, key: int) -> None:
        total = _PORTRAIT_COLS * _PORTRAIT_ROWS
        if key == pygame.K_LEFT:
            self._port_idx = (self._port_idx - 1) % total
        elif key == pygame.K_RIGHT:
            self._port_idx = (self._port_idx + 1) % total
        elif key == pygame.K_UP:
            self._port_idx = (self._port_idx - _PORTRAIT_COLS) % total
        elif key == pygame.K_DOWN:
            self._port_idx = (self._port_idx + _PORTRAIT_COLS) % total
        elif key in (pygame.K_RETURN, pygame.K_SPACE):
            self._step = _STEP_CITY

    def _ev_city(self, key: int) -> None:
        n = len(self._city_ids)
        if key == pygame.K_LEFT:
            self._city_idx = (self._city_idx - 1) % n
        elif key == pygame.K_RIGHT:
            self._city_idx = (self._city_idx + 1) % n
        elif key in (pygame.K_RETURN, pygame.K_SPACE):
            self._step = _STEP_WEAPON

    def _ev_weapon(self, key: int) -> None:
        n = len(self._weapon_ids)
        if key == pygame.K_LEFT:
            self._weapon_idx = (self._weapon_idx - 1) % n
        elif key == pygame.K_RIGHT:
            self._weapon_idx = (self._weapon_idx + 1) % n
        elif key in (pygame.K_RETURN, pygame.K_SPACE):
            self._commit()

    def _commit(self) -> None:
        pid     = self._portrait_id()
        city_id = self._city_ids[self._city_idx]
        weapon  = self._weapon_ids[self._weapon_idx]
        if self.gs.profile is None:
            self.gs.new_profile("Player", pid)
        else:
            self.gs.set_portrait(pid)
        mode = getattr(self.gs, "pending_server_mode", "offline")
        self.gs.new_run(starting_city=city_id, starter_weapon=weapon,
                        server_mode=mode)
        self._goto("game")

    # ── update ────────────────────────────────────────────────────────────────

    def update(self, dt: float) -> None:
        pass

    # ── draw ──────────────────────────────────────────────────────────────────

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill(C_BG)
        W, H = surface.get_size()
        tf   = _font(22, bold=True)
        sf   = _font(17)
        hf   = _font(14)

        steps = ["1. PORTRAIT", "2. CITY", "3. WEAPON"]
        for i, label in enumerate(steps):
            col = C_GOLD if i == self._step else (C_GREY if i > self._step else C_GREEN)
            surface.blit(tf.render(label, True, col), (30 + i * 320, 14))

        if self._step == _STEP_PORTRAIT:
            self._draw_portrait_grid(surface, W, H, sf, hf)
        elif self._step == _STEP_CITY:
            self._draw_city_select(surface, W, H, tf, sf, hf)
        elif self._step == _STEP_WEAPON:
            self._draw_weapon_select(surface, W, H, tf, sf, hf)

        # Bottom hint
        hints = [
            "← → ↑ ↓ navigate grid   Enter: confirm",
            "← → select city   Enter: confirm   Esc: back",
            "← → select weapon   Enter: start run   Esc: back",
        ]
        hint = hf.render(hints[self._step], True, C_DIM)
        surface.blit(hint, (W // 2 - hint.get_width() // 2, H - 22))

    def _draw_portrait_grid(self, surface, W, H, sf, hf) -> None:
        # Centre the 4×6 grid
        grid_w = _PORTRAIT_COLS * (_PORT_SIZE[0] + _PORT_GAP) - _PORT_GAP
        grid_h = _PORTRAIT_ROWS * (_PORT_SIZE[1] + _PORT_GAP) - _PORT_GAP
        ox = (W - grid_w) // 2
        oy = 55
        for idx in range(_PORTRAIT_COLS * _PORTRAIT_ROWS):
            col_i = idx % _PORTRAIT_COLS
            row_i = idx // _PORTRAIT_COLS
            x = ox + col_i * (_PORT_SIZE[0] + _PORT_GAP)
            y = oy + row_i * (_PORT_SIZE[1] + _PORT_GAP)
            pid  = idx + 1
            surf = self._get_portrait(pid)
            surface.blit(surf, (x, y))
            if idx == self._port_idx:
                pygame.draw.rect(surface, C_BORDER,
                                 (x - 3, y - 3, _PORT_SIZE[0] + 6, _PORT_SIZE[1] + 6), 3)
                surface.blit(sf.render(f"Portrait {pid}", True, C_GOLD),
                             (x, y + _PORT_SIZE[1] + 2))

    def _draw_city_select(self, surface, W, H, tf, sf, hf) -> None:
        city_id    = self._city_ids[self._city_idx]
        city_obj   = self.gs.data.cities.get(city_id)
        city_name  = city_obj.name if city_obj else city_id.upper()
        desc       = _CITY_DESCS.get(city_id, "")
        n          = len(self._city_ids)

        surface.blit(tf.render("STARTING CITY", True, C_TITLE), (40, 60))
        # Carousel
        cx = W // 2
        cy = H // 2 - 40
        for i, cid in enumerate(self._city_ids):
            offset = (i - self._city_idx) * 260
            x      = cx + offset - 100
            col    = C_WHITE if i == self._city_idx else C_DIM
            name   = self.gs.data.cities[cid].name if cid in self.gs.data.cities else cid
            city_surf = sf.render(name, True, col)
            surface.blit(city_surf, (x + 100 - city_surf.get_width() // 2, cy))
            if i == self._city_idx:
                pygame.draw.rect(surface, C_SELECT, (x - 10, cy - 8, 220, 36), 2)

        surface.blit(hf.render(desc, True, C_GREY), (40, cy + 60))
        # Portrait preview in corner
        pid   = self._portrait_id()
        psurf = self._get_portrait(pid, )
        surface.blit(psurf, (W - 160, 60))
        surface.blit(hf.render(f"Portrait {pid}", True, C_DIM), (W - 160, 188))

    def _draw_weapon_select(self, surface, W, H, tf, sf, hf) -> None:
        wid   = self._weapon_ids[self._weapon_idx]
        wobj  = self.gs.data.weapons.get(wid)
        wname = wobj.name if wobj else wid
        wdesc = _WEAPON_DESCS.get(wid, "")

        surface.blit(tf.render("STARTER WEAPON", True, C_TITLE), (40, 60))
        cx = W // 2
        cy = H // 2 - 30
        for i, w in enumerate(self._weapon_ids):
            offset = (i - self._weapon_idx) * 280
            x      = cx + offset
            col    = C_WHITE if i == self._weapon_idx else C_DIM
            wobj_i = self.gs.data.weapons.get(w)
            name   = wobj_i.name if wobj_i else w
            ws     = sf.render(name, True, col)
            surface.blit(ws, (x - ws.get_width() // 2, cy))
            if i == self._weapon_idx:
                pygame.draw.rect(surface, C_SELECT,
                                 (x - ws.get_width() // 2 - 12, cy - 8,
                                  ws.get_width() + 24, 36), 2)

        surface.blit(hf.render(wdesc, True, C_GREY), (40, cy + 56))
        # Portrait + city summary in corner
        pid   = self._portrait_id()
        psurf = self._get_portrait(pid)
        surface.blit(psurf, (W - 160, 60))
        city_id  = self._city_ids[self._city_idx]
        city_obj = self.gs.data.cities.get(city_id)
        cname    = city_obj.name if city_obj else city_id.upper()
        surface.blit(hf.render(f"Portrait {pid}", True, C_DIM), (W - 160, 188))
        surface.blit(hf.render(f"City: {cname}",  True, C_DIM), (W - 160, 208))
