"""TravelScene — Choose travel destination with real route costs."""

from __future__ import annotations

import pygame

from scenes.base import Scene
from systems.travel import calculate_travel_cost

C_BG     = (10,  10,  20)
C_PANEL  = (14,  16,  28)
C_BORDER = (40,  40,  80)
C_TITLE  = (220, 60,  60)
C_GOLD   = (255, 210, 50)
C_GREEN  = (80,  200, 80)
C_RED    = (220, 60,  60)
C_GREY   = (140, 140, 140)
C_DIM    = (60,  60,  60)
C_SELECT = (30,  40,  80)
C_WHITE  = (230, 230, 230)
_ROW_H   = 34
_MARGIN  = 20


def _font(size: int, bold: bool = False) -> pygame.font.Font:
    return pygame.font.SysFont("monospace", size, bold=bold)


class TravelScene(Scene):
    """Shows all reachable cities with travel cost; executes travel on confirm."""

    def __init__(self, game_state) -> None:
        super().__init__(game_state)
        self._selected   = 0
        self._scroll_off = 0
        self._msg        = ""
        self._msg_timer  = 0.0
        self._destinations = self._build_destinations()

    def _build_destinations(self) -> list[dict]:
        """Build a sorted list of destination info dicts."""
        run = self.gs.run
        if run is None:
            return []
        origin = run.current_city
        result = []
        for city_id, city in self.gs.data.cities.items():
            if city_id == origin:
                continue
            cost = calculate_travel_cost(origin, city_id, self.gs.data)
            result.append({
                "id":     city_id,
                "name":   city.name,
                "region": city.region,
                "cost":   cost,
                "reachable": cost is not None,
            })
        result.sort(key=lambda d: (not d["reachable"], d["cost"] or 999_999))
        return result

    def _visible_rows(self, H: int) -> int:
        return max(1, (H - 120) // _ROW_H)

    def _flash(self, msg: str) -> None:
        self._msg       = msg
        self._msg_timer = 2.5

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type != pygame.KEYDOWN:
            return
        key = event.key
        H   = pygame.display.get_surface().get_height() if pygame.display.get_surface() else 720
        vis = self._visible_rows(H)
        n   = len(self._destinations)

        if key == pygame.K_ESCAPE:
            self._goto("game")
        elif key == pygame.K_UP:
            self._selected = (self._selected - 1) % n
            if self._selected < self._scroll_off:
                self._scroll_off = self._selected
        elif key == pygame.K_DOWN:
            self._selected = (self._selected + 1) % n
            if self._selected >= self._scroll_off + vis:
                self._scroll_off = self._selected - vis + 1
        elif key in (pygame.K_RETURN, pygame.K_SPACE):
            self._confirm_travel()

    def _confirm_travel(self) -> None:
        run = self.gs.run
        if run is None:
            return
        if not self._destinations:
            return
        dest = self._destinations[self._selected]
        if not dest["reachable"]:
            self._flash("No route available.")
            return
        cost = dest["cost"]
        if run.cash < cost:
            self._flash(f"Need ${cost:,} — only have ${run.cash:,.0f}")
            return
        self.gs.spend_cash(cost)
        self.gs.travel_to(dest["id"])
        self._goto("game")

    def update(self, dt: float) -> None:
        if self._msg_timer > 0:
            self._msg_timer -= dt

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill(C_BG)
        W, H = surface.get_size()
        vis  = self._visible_rows(H)
        tf   = _font(24, bold=True)
        sf   = _font(17)
        hf   = _font(15)

        run = self.gs.run
        if run:
            origin_city = self.gs.data.cities.get(run.current_city)
            origin_name = origin_city.name if origin_city else run.current_city.upper()
            surface.blit(tf.render(f"TRAVEL  from  {origin_name}", True, C_TITLE),
                         (_MARGIN, 16))
            surface.blit(sf.render(f"Cash: ${run.cash:,.0f}", True, C_GOLD), (_MARGIN, 50))

        # Column headers
        surface.blit(hf.render(f"{'DESTINATION':<24}  {'REGION':<18}  COST",
                               True, C_DIM), (_MARGIN, 82))
        pygame.draw.line(surface, C_BORDER, (_MARGIN, 100), (W - _MARGIN, 100), 1)

        y0 = 106
        for i, dest in enumerate(self._destinations):
            if i < self._scroll_off:
                continue
            if i >= self._scroll_off + vis:
                break
            row_y    = y0 + (i - self._scroll_off) * _ROW_H
            selected = i == self._selected
            if selected:
                pygame.draw.rect(surface, C_SELECT, (_MARGIN - 4, row_y - 2,
                                                     W - _MARGIN * 2 + 8, _ROW_H - 2))
            col  = C_WHITE if selected else C_GREY
            if not dest["reachable"]:
                col = C_DIM
            name   = dest["name"]
            region = dest["region"]
            cost   = dest["cost"]
            cost_s = f"${cost:>10,}" if cost is not None else "   no route"
            cost_c = C_GREEN if selected and dest["reachable"] else (
                     C_RED if not dest["reachable"] else col)
            arrow  = "►" if selected else " "
            surface.blit(sf.render(f"{arrow} {name:<24}  {region:<18}", True, col),
                         (_MARGIN, row_y + 4))
            cost_surf = sf.render(cost_s, True, cost_c)
            surface.blit(cost_surf, (W - _MARGIN - cost_surf.get_width(), row_y + 4))

        # Bottom hint / message
        if self._msg and self._msg_timer > 0:
            ms = hf.render(self._msg, True, C_GOLD)
            surface.blit(ms, (W // 2 - ms.get_width() // 2, H - 44))
        hint = hf.render("↑↓ select   Enter: travel   Esc: back", True, C_DIM)
        surface.blit(hint, (W // 2 - hint.get_width() // 2, H - 24))
