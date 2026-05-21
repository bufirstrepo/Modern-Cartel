"""
GameScene — Main city/neighbourhood view.
States: main → buy_drug → buy_qty → sell_drug → sell_qty → move_hood
"""

from __future__ import annotations

from typing import Optional

import pygame

from scenes.base import Scene
from systems.economy import calculate_price
from models import Drug

# ── colours ────────────────────────────────────────────────────────────────
C_BG        = (10,  12,  10)
C_PANEL     = (18,  22,  18)
C_BORDER    = (40,  60,  40)
C_TITLE     = (220, 60,  60)
C_GOLD      = (255, 210, 50)
C_GREEN     = (80,  200, 80)
C_RED       = (220, 60,  60)
C_GREY      = (140, 140, 140)
C_DIM       = (70,  70,  70)
C_SELECT    = (40,  80,  40)
C_WHITE     = (230, 230, 230)
C_HEAT      = (220, 130, 30)

# ── states ──────────────────────────────────────────────────────────────────
_MAIN      = "main"
_BUY_DRUG  = "buy_drug"
_BUY_QTY   = "buy_qty"
_SELL_DRUG = "sell_drug"
_SELL_QTY  = "sell_qty"
_MOVE_HOOD = "move_hood"

# ── layout ──────────────────────────────────────────────────────────────────
_STATUS_H  = 80
_BOTTOM_H  = 70
_LEFT_W    = 640
_ROW_H     = 22
_MARGIN    = 14

# Action routing — Bank/Clinic presence depends on the city (built per-instance)
_ACTION_TARGETS = {
    "Travel": "travel",
    "Bank":   "bank",
    "Clinic": "clinic",
    "Lab":    "lab",
    "Quit Run": "game_over",
}

def _build_action_labels(game_state) -> list[str]:
    """Return the action list filtered by the current city's capabilities."""
    run    = game_state.run
    city   = game_state.data.cities.get(run.current_city) if run else None
    labels = ["Buy", "Sell", "Move", "Travel"]
    if city is None or city.has_bank:
        labels.append("Bank")
    if city is None or city.healing:
        labels.append("Clinic")
    labels.extend(["Lab", "Quit Run"])
    return labels

_DIGITS = set("0123456789")


def _font(size: int, bold: bool = False) -> pygame.font.Font:
    return pygame.font.SysFont("monospace", size, bold=bold)


class GameScene(Scene):
    """Core drug market — buy, sell, move between neighbourhoods."""

    def __init__(self, game_state) -> None:
        super().__init__(game_state)
        self._state   = _MAIN
        self._actions = _build_action_labels(game_state)
        self._action  = 0          # index into self._actions
        self._market: list[tuple[Drug, float]] = []
        self._market_cur  = 0
        self._market_off  = 0      # scroll offset
        self._sell_list: list[tuple[Drug, float]] = []
        self._sell_cur  = 0
        self._sel_drug: Optional[Drug]  = None
        self._sel_price: float          = 0.0
        self._qty_str   = ""
        self._msg       = ""
        self._msg_timer = 0.0
        self._hood_list: list[str] = []
        self._hood_cur  = 0
        self._refresh_market()

    # ── market helpers ───────────────────────────────────────────────────────

    def _refresh_market(self) -> None:
        run = self.gs.run
        if run is None:
            return
        city_id = run.current_city
        hood    = run.current_neighborhood
        t3      = getattr(self.gs, "t3_cache", None)  # None = offline → all 1.0
        result  = []
        for drug in self.gs.data.drugs.values():
            if city_id in drug.city_prices:
                price = calculate_price(
                    drug, city_id, hood, self.gs.data.constants,
                    server_t3=t3,
                )
                result.append((drug, price))
        result.sort(key=lambda x: (x[0].drug_class, x[0].name))
        self._market = result

    def _build_sell_list(self) -> None:
        run = self.gs.run
        if run is None:
            self._sell_list = []
            return
        city_id = run.current_city
        hood    = run.current_neighborhood
        result  = []
        for drug_id, qty in run.inventory.items():
            if qty > 0:
                drug = self.gs.data.drugs.get(drug_id)
                if drug and city_id in drug.city_prices:
                    price = calculate_price(drug, city_id, hood, self.gs.data.constants)
                    result.append((drug, price))
        result.sort(key=lambda x: x[0].name)
        self._sell_list = result
        self._sell_cur  = 0

    def _flash(self, msg: str) -> None:
        self._msg       = msg
        self._msg_timer = 2.5

    def _max_affordable(self, price: float) -> int:
        run = self.gs.run
        if run is None:
            return 0
        units_by_cash  = int(run.cash // price) if price > 0 else 0
        units_by_space = run.inventory_free
        return max(0, min(units_by_cash, units_by_space))

    # ── events ────────────────────────────────────────────────────────────────

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type != pygame.KEYDOWN:
            return
        key = event.key
        if self._state == _MAIN:
            self._ev_main(key)
        elif self._state == _BUY_DRUG:
            self._ev_buy_drug(key)
        elif self._state == _BUY_QTY:
            self._ev_qty(key, buying=True)
        elif self._state == _SELL_DRUG:
            self._ev_sell_drug(key)
        elif self._state == _SELL_QTY:
            self._ev_qty(key, buying=False)
        elif self._state == _MOVE_HOOD:
            self._ev_move_hood(key)

    def _ev_main(self, key: int) -> None:
        n = len(self._actions)
        if key == pygame.K_LEFT:
            self._action = (self._action - 1) % n
        elif key == pygame.K_RIGHT:
            self._action = (self._action + 1) % n
        elif key in (pygame.K_RETURN, pygame.K_SPACE):
            label = self._actions[self._action]
            if label == "Buy":
                self._state = _BUY_DRUG
                self._market_cur = 0
                self._market_off = 0
            elif label == "Sell":
                self._build_sell_list()
                if self._sell_list:
                    self._state = _SELL_DRUG
                else:
                    self._flash("Nothing to sell.")
            elif label == "Move":
                run = self.gs.run
                if run:
                    self._hood_list = list(
                        self.gs.data.cities[run.current_city].neighborhoods.keys()
                    )
                    cur = run.current_neighborhood
                    self._hood_cur = self._hood_list.index(cur) if cur in self._hood_list else 0
                    self._state = _MOVE_HOOD
            else:
                dest = _ACTION_TARGETS.get(label)
                if dest:
                    self._goto(dest)

    def _ev_buy_drug(self, key: int) -> None:
        n = len(self._market)
        if key == pygame.K_ESCAPE:
            self._state = _MAIN
        elif key == pygame.K_UP:
            self._market_cur = (self._market_cur - 1) % n
            self._clamp_market_scroll()
        elif key == pygame.K_DOWN:
            self._market_cur = (self._market_cur + 1) % n
            self._clamp_market_scroll()
        elif key in (pygame.K_RETURN, pygame.K_SPACE) and n:
            drug, price = self._market[self._market_cur]
            self._sel_drug  = drug
            self._sel_price = price
            self._qty_str   = ""
            self._state = _BUY_QTY

    def _ev_sell_drug(self, key: int) -> None:
        n = len(self._sell_list)
        if key == pygame.K_ESCAPE:
            self._state = _MAIN
        elif key == pygame.K_UP:
            self._sell_cur = (self._sell_cur - 1) % n
        elif key == pygame.K_DOWN:
            self._sell_cur = (self._sell_cur + 1) % n
        elif key in (pygame.K_RETURN, pygame.K_SPACE) and n:
            drug, price = self._sell_list[self._sell_cur]
            self._sel_drug  = drug
            self._sel_price = price
            self._qty_str   = ""
            self._state = _SELL_QTY

    def _ev_qty(self, key: int, buying: bool) -> None:
        if key == pygame.K_ESCAPE:
            self._state = _BUY_DRUG if buying else _SELL_DRUG
            self._qty_str = ""
        elif key == pygame.K_BACKSPACE:
            self._qty_str = self._qty_str[:-1]
        elif key == pygame.K_RETURN:
            self._commit_qty(buying)
        else:
            ch = pygame.key.name(key)
            if ch in _DIGITS and len(self._qty_str) < 6:
                self._qty_str += ch
        # Max-affordability shortcut
        if key == pygame.K_m and buying and self._sel_drug and self._sel_price:
            self._qty_str = str(self._max_affordable(self._sel_price))

    def _commit_qty(self, buying: bool) -> None:
        run = self.gs.run
        if run is None or self._sel_drug is None:
            return
        if not self._qty_str:
            self._flash("Enter a quantity.")
            return
        qty = int(self._qty_str)
        if qty <= 0:
            self._flash("Quantity must be > 0.")
            return
        if buying:
            ok = self.gs.buy_drug(self._sel_drug.id, qty, self._sel_price)
            if ok:
                self._flash(f"Bought {qty} × {self._sel_drug.name} for ${self._sel_price * qty:,.0f}")
                self._refresh_market()
                self._state = _MAIN
            else:
                self._flash("Not enough cash or space.")
        else:
            run_qty = run.inventory.get(self._sel_drug.id, 0)
            if qty > run_qty:
                self._flash(f"You only have {run_qty}.")
                return
            ok = self.gs.sell_drug(self._sel_drug.id, qty, self._sel_price)
            if ok:
                self._flash(f"Sold {qty} × {self._sel_drug.name} for ${self._sel_price * qty:,.0f}")
                self._state = _MAIN
            else:
                self._flash("Sell failed.")
        self._qty_str = ""

    def _ev_move_hood(self, key: int) -> None:
        n = len(self._hood_list)
        if key == pygame.K_ESCAPE:
            self._state = _MAIN
        elif key == pygame.K_UP:
            self._hood_cur = (self._hood_cur - 1) % n
        elif key == pygame.K_DOWN:
            self._hood_cur = (self._hood_cur + 1) % n
        elif key in (pygame.K_RETURN, pygame.K_SPACE) and n:
            hood = self._hood_list[self._hood_cur]
            self.gs.move_neighborhood(hood)
            self._refresh_market()
            self._state = _MAIN
            city = self.gs.data.cities[self.gs.run.current_city]
            nb_name = city.neighborhoods[hood].name
            self._flash(f"Moved to {nb_name}")

    def _clamp_market_scroll(self) -> None:
        visible = self._visible_rows()
        if self._market_cur < self._market_off:
            self._market_off = self._market_cur
        elif self._market_cur >= self._market_off + visible:
            self._market_off = self._market_cur - visible + 1

    def _visible_rows(self) -> int:
        area_h = 720 - _STATUS_H - _BOTTOM_H - _MARGIN * 2
        return max(1, area_h // _ROW_H)

    # ── update ─────────────────────────────────────────────────────────────

    def update(self, dt: float) -> None:
        if self._msg_timer > 0:
            self._msg_timer -= dt

    # ── draw ───────────────────────────────────────────────────────────────

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill(C_BG)
        run = self.gs.run
        if run is None:
            return
        W, H = surface.get_size()
        self._draw_status(surface, run, W)
        mid_y  = _STATUS_H
        main_h = H - _STATUS_H - _BOTTOM_H

        if self._state in (_MAIN, _BUY_DRUG, _SELL_DRUG, _MOVE_HOOD):
            self._draw_market_panel(surface, run, mid_y, main_h)
            self._draw_inventory_panel(surface, run, mid_y, main_h, W)
        elif self._state in (_BUY_QTY, _SELL_QTY):
            self._draw_qty_panel(surface, run, mid_y, main_h, W)

        self._draw_bottom(surface, run, H, W)
        if self._msg and self._msg_timer > 0:
            mf = _font(18)
            ms = mf.render(self._msg, True, C_GOLD)
            surface.blit(ms, (W // 2 - ms.get_width() // 2, H - _BOTTOM_H - 28))

    def _draw_status(self, surface: pygame.Surface, run, W: int) -> None:
        pygame.draw.rect(surface, C_PANEL, (0, 0, W, _STATUS_H))
        pygame.draw.line(surface, C_BORDER, (0, _STATUS_H), (W, _STATUS_H), 1)
        city = self.gs.data.cities.get(run.current_city)
        city_name  = city.name if city else run.current_city.upper()
        hood_info  = city.neighborhoods.get(run.current_neighborhood) if city else None
        hood_label = hood_info.name if hood_info else run.current_neighborhood
        hf = _font(20, bold=True)
        bf = _font(16)
        surface.blit(hf.render(f"{city_name}  /  {hood_label}", True, C_TITLE), (_MARGIN, 10))
        line2 = (f"Cash ${run.cash:>10,.0f}   "
                 f"Bank ${run.bank:>10,.0f}   "
                 f"Debt ${run.debt:>10,.0f}   "
                 f"HP {run.health:>3}")
        surface.blit(bf.render(line2, True, C_GOLD), (_MARGIN, 36))
        heat_str = (f"Heat  L:{run.heat_local:>3}  "
                    f"FBI:{run.heat_fbi:>3}  "
                    f"MIL:{run.heat_military:>3}  "
                    f"INT:{run.heat_international:>3}")
        surface.blit(bf.render(heat_str, True, C_HEAT), (_MARGIN, 56))

    def _draw_market_panel(self, surface: pygame.Surface, run, mid_y: int, main_h: int) -> None:
        pygame.draw.rect(surface, C_PANEL, (0, mid_y, _LEFT_W, main_h))
        pygame.draw.line(surface, C_BORDER, (_LEFT_W, mid_y), (_LEFT_W, mid_y + main_h), 1)
        tf = _font(15, bold=True)
        rf = _font(15)
        surface.blit(tf.render("MARKET", True, C_TITLE), (_MARGIN, mid_y + 6))

        if self._state == _MOVE_HOOD:
            self._draw_hood_list(surface, mid_y + 28, main_h - 28)
        elif self._state in (_MAIN, _BUY_DRUG, _SELL_DRUG):
            in_buy = self._state == _BUY_DRUG
            y = mid_y + 28
            vis = self._visible_rows()
            for i, (drug, price) in enumerate(self._market):
                if i < self._market_off:
                    continue
                if i >= self._market_off + vis:
                    break
                owned = run.inventory.get(drug.id, 0)
                selected = in_buy and i == self._market_cur
                row_y = y + (i - self._market_off) * _ROW_H
                if selected:
                    pygame.draw.rect(surface, C_SELECT, (2, row_y - 2, _LEFT_W - 4, _ROW_H))
                col = C_WHITE if selected else C_GREY
                name_s = rf.render(f"{drug.name:<18}", True, col)
                price_s = rf.render(f"${price:>9,.2f}", True, C_GREEN if selected else col)
                owned_s = rf.render(f" own:{owned:>4}", True, C_GOLD if owned else C_DIM)
                surface.blit(name_s,  (_MARGIN,                  row_y))
                surface.blit(price_s, (_MARGIN + 190,            row_y))
                surface.blit(owned_s, (_MARGIN + 190 + 110,      row_y))

    def _draw_hood_list(self, surface: pygame.Surface, y: int, h: int) -> None:
        run = self.gs.run
        if run is None:
            return
        city = self.gs.data.cities.get(run.current_city)
        if city is None:
            return
        rf = _font(17)
        for i, archetype in enumerate(self._hood_list):
            nb = city.neighborhoods.get(archetype)
            name = nb.name if nb else archetype
            mod  = nb.price_modifier if nb else 1.0
            selected = i == self._hood_cur
            current  = archetype == run.current_neighborhood
            row_y = y + i * 30
            if selected:
                pygame.draw.rect(surface, C_SELECT, (2, row_y - 2, _LEFT_W - 4, 26))
            tag  = " ◄" if current else ""
            col  = C_WHITE if selected else C_GREY
            text = f"{'>' if selected else ' '} {name:<22}  ×{mod:.2f}{tag}"
            surface.blit(rf.render(text, True, col), (_MARGIN, row_y))

    def _draw_inventory_panel(self, surface: pygame.Surface, run, mid_y: int,
                              main_h: int, W: int) -> None:
        x0 = _LEFT_W
        pygame.draw.rect(surface, C_PANEL, (x0, mid_y, W - x0, main_h))
        tf = _font(15, bold=True)
        rf = _font(15)
        used = sum(run.inventory.values())
        cap  = run.inventory_capacity
        surface.blit(tf.render(f"INVENTORY  {used}/{cap}", True, C_TITLE),
                     (x0 + _MARGIN, mid_y + 6))
        y = mid_y + 28
        in_sell = self._state == _SELL_DRUG
        sell_ids = {d.id for d, _ in self._sell_list}
        row = 0
        for drug_id, qty in sorted(run.inventory.items()):
            if qty == 0:
                continue
            selected = in_sell and drug_id in sell_ids and \
                       self._sell_list[self._sell_cur][0].id == drug_id
            row_y = y + row * _ROW_H
            if selected:
                pygame.draw.rect(surface, C_SELECT,
                                 (x0 + 2, row_y - 2, W - x0 - 4, _ROW_H))
            drug = self.gs.data.drugs.get(drug_id)
            name = drug.name if drug else drug_id
            col  = C_WHITE if selected else C_GREY
            surface.blit(rf.render(f"{name:<18}  {qty:>5}", True, col),
                         (x0 + _MARGIN, row_y))
            row += 1
        if not run.inventory:
            surface.blit(rf.render("(empty)", True, C_DIM),
                         (x0 + _MARGIN, y))
        # Weapon list
        y2 = mid_y + main_h - 110
        surface.blit(tf.render("WEAPONS", True, C_TITLE), (x0 + _MARGIN, y2))
        for j, wid in enumerate(run.weapons):
            w = self.gs.data.weapons.get(wid)
            wname = w.name if w else wid
            surface.blit(rf.render(f"  {wname}", True, C_GREY),
                         (x0 + _MARGIN, y2 + 22 + j * _ROW_H))

    def _draw_qty_panel(self, surface: pygame.Surface, run, mid_y: int, main_h: int,
                        W: int) -> None:
        buying = self._state == _BUY_QTY
        drug   = self._sel_drug
        price  = self._sel_price
        if drug is None:
            return
        owned  = run.inventory.get(drug.id, 0)
        free   = run.inventory_free
        tf = _font(20, bold=True)
        rf = _font(17)
        y = mid_y + 20
        surface.blit(tf.render(drug.name, True, C_TITLE), (_MARGIN, y));               y += 34
        surface.blit(rf.render(f"Price per unit:  ${price:>10,.2f}", True, C_WHITE), (_MARGIN, y)); y += 26
        surface.blit(rf.render(f"Cash on hand:    ${run.cash:>10,.0f}", True, C_GOLD), (_MARGIN, y)); y += 26
        if buying:
            max_q = self._max_affordable(price)
            surface.blit(rf.render(f"Max affordable:  {max_q:>11,}", True, C_GREEN),   (_MARGIN, y)); y += 26
            surface.blit(rf.render(f"Inventory free:  {free:>11,}", True, C_GREY),     (_MARGIN, y)); y += 26
        else:
            surface.blit(rf.render(f"Owned:           {owned:>11,}", True, C_GREEN),   (_MARGIN, y)); y += 26
        y += 16
        verb   = "BUY" if buying else "SELL"
        qty_display = self._qty_str if self._qty_str else "0"
        total  = int(self._qty_str) * price if self._qty_str else 0.0
        surface.blit(rf.render(f"{verb} Qty:  {qty_display:>8}", True, C_GOLD),        (_MARGIN, y)); y += 28
        surface.blit(rf.render(f"Total:   ${total:>9,.2f}", True, C_WHITE),            (_MARGIN, y))
        hint_f = _font(15)
        surface.blit(hint_f.render("0-9: type qty  |  M: max  |  Backspace  |  Enter: confirm  |  Esc: back",
                                   True, C_DIM), (_MARGIN, mid_y + main_h - 28))

    def _draw_bottom(self, surface: pygame.Surface, run, H: int, W: int) -> None:
        y = H - _BOTTOM_H
        pygame.draw.rect(surface, C_PANEL, (0, y, W, _BOTTOM_H))
        pygame.draw.line(surface, C_BORDER, (0, y), (W, y), 1)
        if self._state == _MAIN:
            bf = _font(17, bold=True)
            col_w = W // len(self._actions)
            for i, lbl in enumerate(self._actions):
                col = C_GOLD if i == self._action else C_GREY
                s   = bf.render(lbl, True, col)
                surface.blit(s, (i * col_w + (col_w - s.get_width()) // 2, y + 22))
        elif self._state == _BUY_DRUG:
            hf = _font(16)
            surface.blit(hf.render("↑↓ select drug   Enter: buy   Esc: cancel", True, C_DIM),
                         (_MARGIN, y + 22))
        elif self._state == _SELL_DRUG:
            hf = _font(16)
            surface.blit(hf.render("↑↓ select drug   Enter: sell   Esc: cancel", True, C_DIM),
                         (_MARGIN, y + 22))
        elif self._state == _MOVE_HOOD:
            hf = _font(16)
            surface.blit(hf.render("↑↓ pick neighbourhood   Enter: move   Esc: cancel", True, C_DIM),
                         (_MARGIN, y + 22))
