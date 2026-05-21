"""BankScene — Deposit, withdraw, repay loan, buy-back insurance."""

from __future__ import annotations

import pygame

from scenes.base import Scene

C_BG    = (8,  16,  8)
C_PANEL = (12, 22, 12)
C_TITLE = (80, 200, 80)
C_GOLD  = (255, 210, 50)
C_RED   = (220, 60,  60)
C_GREY  = (140, 140, 140)
C_DIM   = (60,  70,  60)
C_WHITE = (230, 230, 230)
C_SELECT= (25, 55,  25)
_MARGIN = 20
_DIGITS = set("0123456789")

_MENU_LABELS = [
    "Deposit",
    "Withdraw",
    "Repay Loan",
    "Buy-Back Insurance  ($1,000,000)",
    "Back",
]

_ST_MENU    = "menu"
_ST_DEPOSIT = "deposit"
_ST_WITHDRAW= "withdraw"
_ST_REPAY   = "repay"


def _font(size: int, bold: bool = False) -> pygame.font.Font:
    return pygame.font.SysFont("monospace", size, bold=bold)


class BankScene(Scene):
    """Banking and loan shark interface with numeric amount entry."""

    def __init__(self, game_state) -> None:
        super().__init__(game_state)
        self._state   = _ST_MENU
        self._sel     = 0
        self._amt_str = ""
        self._msg     = ""
        self._msg_timer = 0.0

    def _flash(self, msg: str) -> None:
        self._msg       = msg
        self._msg_timer = 2.5

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type != pygame.KEYDOWN:
            return
        key = event.key
        if self._state == _ST_MENU:
            self._ev_menu(key)
        else:
            self._ev_amount(key)

    def _ev_menu(self, key: int) -> None:
        n = len(_MENU_LABELS)
        if key == pygame.K_ESCAPE:
            self._goto("game")
        elif key == pygame.K_UP:
            self._sel = (self._sel - 1) % n
        elif key == pygame.K_DOWN:
            self._sel = (self._sel + 1) % n
        elif key in (pygame.K_RETURN, pygame.K_SPACE):
            lbl = _MENU_LABELS[self._sel]
            if lbl == "Back":
                self._goto("game")
            elif lbl == "Deposit":
                self._amt_str = ""
                self._state   = _ST_DEPOSIT
            elif lbl == "Withdraw":
                self._amt_str = ""
                self._state   = _ST_WITHDRAW
            elif lbl == "Repay Loan":
                self._amt_str = ""
                self._state   = _ST_REPAY
            elif lbl.startswith("Buy-Back Insurance"):
                run  = self.gs.run
                prof = self.gs.profile
                if run is None or prof is None:
                    return
                if prof.has_buyback_insurance:
                    self._flash("You already have insurance.")
                    return
                ok = self.gs.purchase_buyback_insurance()
                if ok:
                    self._flash("Insurance purchased. Survives one death.")
                else:
                    self._flash("Need $1,000,000 cash.")

    def _ev_amount(self, key: int) -> None:
        if key == pygame.K_ESCAPE:
            self._state   = _ST_MENU
            self._amt_str = ""
        elif key == pygame.K_BACKSPACE:
            self._amt_str = self._amt_str[:-1]
        elif key == pygame.K_RETURN:
            self._commit()
        else:
            ch = pygame.key.name(key)
            if ch in _DIGITS and len(self._amt_str) < 12:
                self._amt_str += ch

    def _commit(self) -> None:
        if not self._amt_str:
            self._flash("Enter an amount.")
            return
        amount = float(self._amt_str)
        if amount <= 0:
            self._flash("Amount must be > 0.")
            return
        if self._state == _ST_DEPOSIT:
            ok = self.gs.deposit(amount)
            self._flash(f"Deposited ${amount:,.0f}" if ok else "Not enough cash.")
        elif self._state == _ST_WITHDRAW:
            ok = self.gs.withdraw(amount)
            self._flash(f"Withdrew ${amount:,.0f}" if ok else "Not enough in bank.")
        elif self._state == _ST_REPAY:
            run = self.gs.run
            if run and amount > run.debt:
                amount = run.debt
            ok = self.gs.repay_debt(amount)
            self._flash(f"Repaid ${amount:,.0f}" if ok else "Can't repay that amount.")
        self._amt_str = ""
        self._state   = _ST_MENU

    def update(self, dt: float) -> None:
        if self._msg_timer > 0:
            self._msg_timer -= dt

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill(C_BG)
        W, H = surface.get_size()
        run  = self.gs.run
        prof = self.gs.profile
        tf   = _font(24, bold=True)
        sf   = _font(18)
        mf   = _font(16)

        surface.blit(tf.render("BANK", True, C_TITLE), (_MARGIN, 20))

        if run:
            y = 60
            surface.blit(sf.render(f"Cash:  ${run.cash:>14,.0f}", True, C_GOLD),    (_MARGIN, y)); y += 28
            surface.blit(sf.render(f"Bank:  ${run.bank:>14,.0f}", True, C_WHITE),   (_MARGIN, y)); y += 28
            surface.blit(sf.render(f"Debt:  ${run.debt:>14,.0f}", True, C_RED),     (_MARGIN, y)); y += 28
            if prof and prof.has_buyback_insurance:
                surface.blit(mf.render("☑ Buy-Back Insurance active", True, C_TITLE), (_MARGIN, y))
            y += 34

        if self._state == _ST_MENU:
            y0 = 200
            for i, lbl in enumerate(_MENU_LABELS):
                selected = i == self._sel
                col = C_GOLD if selected else C_GREY
                if selected:
                    pygame.draw.rect(surface, C_SELECT, (_MARGIN - 4, y0 + i * 44 - 4,
                                                         W // 2, 36))
                surface.blit(mf.render(f"{'>' if selected else ' '} {lbl}", True, col),
                             (_MARGIN, y0 + i * 44))
        else:
            prompts = {
                _ST_DEPOSIT:  "DEPOSIT amount:",
                _ST_WITHDRAW: "WITHDRAW amount:",
                _ST_REPAY:    "REPAY amount:",
            }
            surface.blit(sf.render(prompts[self._state], True, C_WHITE), (_MARGIN, 210))
            amt_display = self._amt_str if self._amt_str else "0"
            surface.blit(sf.render(f"$  {amt_display}_", True, C_GOLD), (_MARGIN, 244))
            surface.blit(mf.render("0-9: type   Backspace   Enter: confirm   Esc: back",
                                   True, C_DIM), (_MARGIN, 290))

        if self._msg and self._msg_timer > 0:
            ms = mf.render(self._msg, True, C_GOLD)
            surface.blit(ms, (W // 2 - ms.get_width() // 2, H - 40))

        hint = mf.render("Esc: back", True, C_DIM)
        surface.blit(hint, (W - hint.get_width() - _MARGIN, H - 28))
