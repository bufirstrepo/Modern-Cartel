"""MenuScene — Title screen: new game, continue, settings, quit."""

from __future__ import annotations

import pygame

import asset_loader
from scenes.base import Scene

C_BG    = (8,   8,   16)
C_TITLE = (220, 50,  50)
C_SUB   = (160, 30,  30)
C_GOLD  = (255, 210, 50)
C_GREY  = (130, 130, 130)
C_DIM   = (55,  55,  70)
C_WHITE = (230, 230, 230)
C_SELECT= (30,  30,  60)

_OPTIONS = ["New Game", "Continue", "Quit"]
_MARGIN  = 40


def _font(size: int, bold: bool = False) -> pygame.font.Font:
    return pygame.font.SysFont("monospace", size, bold=bold)


class MenuScene(Scene):
    """
    Title screen.  New Game → character_select | Continue → game | Quit
    """

    OPTIONS = _OPTIONS

    def __init__(self, game_state) -> None:
        super().__init__(game_state)
        self._selected     = 0
        self._can_continue = game_state.run is not None
        self._logo         = asset_loader.load_ui("logo.png", size=(360, 90))
        self._tick         = 0.0   # used for subtle animation

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_UP:
                self._selected = (self._selected - 1) % len(_OPTIONS)
            elif event.key == pygame.K_DOWN:
                self._selected = (self._selected + 1) % len(_OPTIONS)
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                self._activate()

    def _activate(self) -> None:
        choice = _OPTIONS[self._selected]
        if choice == "New Game":
            self._goto("character_select")
        elif choice == "Continue":
            if self._can_continue:
                self._goto("game")
        elif choice == "Quit":
            self._goto("quit")

    def update(self, dt: float) -> None:
        self._tick += dt
        self._can_continue = self.gs.run is not None

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill(C_BG)
        W, H = surface.get_size()

        # Background grid lines (subtle neo-noir texture)
        for gx in range(0, W, 80):
            pygame.draw.line(surface, (14, 14, 26), (gx, 0), (gx, H))
        for gy in range(0, H, 80):
            pygame.draw.line(surface, (14, 14, 26), (0, gy), (W, gy))

        if not pygame.font.get_init():
            return

        # Logo (asset or fallback rect)
        lx = (W - self._logo.get_width()) // 2
        surface.blit(self._logo, (lx, H // 8))

        # Game title under logo
        tf   = _font(54, bold=True)
        st   = _font(20)
        ver  = _font(14)

        title = tf.render("DRUG WARS GLOBAL", True, C_TITLE)
        surface.blit(title, ((W - title.get_width()) // 2, H // 8 + 100))

        sub = st.render("worldwide multiplayer edition", True, C_SUB)
        surface.blit(sub, ((W - sub.get_width()) // 2, H // 8 + 162))

        # Menu items
        mf = _font(30, bold=True)
        for i, opt in enumerate(self.OPTIONS):
            if opt == "Continue" and not self._can_continue:
                col = (55, 55, 55)
            else:
                col = C_GOLD if i == self._selected else C_GREY

            y = H // 2 + i * 56
            if i == self._selected:
                pygame.draw.rect(surface, C_SELECT,
                                 ((W - 300) // 2 - 10, y - 6, 320, 44))
                pygame.draw.rect(surface, C_TITLE,
                                 ((W - 300) // 2 - 10, y - 6, 320, 44), 1)

            label = f"▶ {opt}" if i == self._selected else f"  {opt}"
            s     = mf.render(label, True, col)
            surface.blit(s, ((W - 300) // 2, y))

        # Hint
        hf = _font(15)
        hint = hf.render("↑↓ select   Enter: confirm", True, C_DIM)
        surface.blit(hint, ((W - hint.get_width()) // 2, H - 30))
