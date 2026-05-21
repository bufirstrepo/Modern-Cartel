"""ClinicScene — Peptide clinic and hospital healing."""

from __future__ import annotations

import pygame

from scenes.base import Scene

C_BG    = (8,   10,  22)
C_PANEL = (12,  14,  30)
C_TITLE = (80,  160, 220)
C_GOLD  = (255, 210, 50)
C_GREEN = (80,  200, 80)
C_RED   = (220, 60,  60)
C_GREY  = (140, 140, 140)
C_DIM   = (60,  65,  80)
C_WHITE = (230, 230, 230)
C_SELECT= (20,  35,  80)
_MARGIN = 20


def _font(size: int, bold: bool = False) -> pygame.font.Font:
    return pygame.font.SysFont("monospace", size, bold=bold)


def _organ_bar(surface: pygame.Surface, label: str, value: int,
               x: int, y: int, bar_w: int = 200) -> None:
    """Draw a labelled organ-health bar."""
    bf = _font(15)
    surface.blit(bf.render(f"{label:<10} {value:>3}", True, C_WHITE), (x, y))
    bar_x = x + 140
    colour = C_GREEN if value > 50 else (C_GOLD if value > 25 else C_RED)
    pygame.draw.rect(surface, (40, 40, 40), (bar_x, y + 3, bar_w, 12))
    pygame.draw.rect(surface, colour,       (bar_x, y + 3, int(bar_w * value / 100), 12))


class ClinicScene(Scene):
    """Healing interface — available facilities depend on the current city."""

    def __init__(self, game_state) -> None:
        super().__init__(game_state)
        self._sel     = 0
        self._msg     = ""
        self._msg_timer = 0.0
        self._options = self._build_options()

    def _build_options(self) -> list[dict]:
        """Build menu based on city.healing list."""
        run = self.gs.run
        opts = []
        if run:
            city = self.gs.data.cities.get(run.current_city)
            healing = city.healing if city else []
            constants = self.gs.data.constants.healing if hasattr(
                self.gs.data.constants, "healing") else {}
            clinic_base  = constants.get("clinic_base_cost",  3000)
            clinic_per   = constants.get("clinic_cost_per_hp", 100)
            hosp_base    = constants.get("hospital_base_cost", 1500)
            hosp_per     = constants.get("hospital_cost_per_hp", 50)
            hp_missing   = 100 - run.health
            if "clinic" in healing:
                cost = clinic_base + hp_missing * clinic_per
                opts.append({
                    "id":    "clinic",
                    "label": "Peptide Clinic  (full heal + organs)",
                    "cost":  cost,
                    "heal_hp": hp_missing,
                    "heal_organs": True,
                    "organ_pct":  1.0,
                })
            if "hospital" in healing:
                cost = hosp_base + hp_missing * hosp_per
                opts.append({
                    "id":    "hospital",
                    "label": "Hospital  (partial heal)",
                    "cost":  cost,
                    "heal_hp": max(0, round(hp_missing * 0.70)),
                    "heal_organs": True,
                    "organ_pct":  0.60,
                })
        opts.append({"id": "back", "label": "Back", "cost": 0})
        return opts

    def _flash(self, msg: str) -> None:
        self._msg       = msg
        self._msg_timer = 2.5

    def _heal(self, opt: dict) -> None:
        run = self.gs.run
        if run is None or opt["id"] == "back":
            return
        cost = opt["cost"]
        if run.cash < cost:
            self._flash(f"Need ${cost:,} — only have ${run.cash:,.0f}")
            return
        run.cash -= cost
        self.gs.heal(opt["heal_hp"])
        if opt.get("heal_organs"):
            pct = opt["organ_pct"]
            # Restore organs toward 100 by pct of deficit
            run.liver_health   = min(100, run.liver_health   + round((100 - run.liver_health)   * pct))
            run.kidney_health  = min(100, run.kidney_health  + round((100 - run.kidney_health)  * pct))
            run.cardio_health  = min(100, run.cardio_health  + round((100 - run.cardio_health)  * pct))
        loc = "Clinic" if opt["id"] == "clinic" else "Hospital"
        self._flash(f"{loc}: healed {opt['heal_hp']} HP. Cost ${cost:,}")

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type != pygame.KEYDOWN:
            return
        key = event.key
        n   = len(self._options)
        if key == pygame.K_ESCAPE:
            self._goto("game")
        elif key == pygame.K_UP:
            self._sel = (self._sel - 1) % n
        elif key == pygame.K_DOWN:
            self._sel = (self._sel + 1) % n
        elif key in (pygame.K_RETURN, pygame.K_SPACE):
            opt = self._options[self._sel]
            if opt["id"] == "back":
                self._goto("game")
            else:
                self._heal(opt)

    def update(self, dt: float) -> None:
        if self._msg_timer > 0:
            self._msg_timer -= dt
        # Rebuild options each frame so cost reflects current HP
        self._options = self._build_options()
        if self._sel >= len(self._options):
            self._sel = len(self._options) - 1

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill(C_BG)
        W, H = surface.get_size()
        run   = self.gs.run
        tf    = _font(24, bold=True)
        sf    = _font(18)
        mf    = _font(16)

        surface.blit(tf.render("CLINIC / HOSPITAL", True, C_TITLE), (_MARGIN, 20))

        if run is None:
            return

        # Organ health bars
        y = 70
        surface.blit(sf.render("Vital Signs", True, C_WHITE), (_MARGIN, y)); y += 26
        _organ_bar(surface, "Health",  run.health,       _MARGIN, y); y += 22
        _organ_bar(surface, "Liver",   run.liver_health, _MARGIN, y); y += 22
        _organ_bar(surface, "Kidney",  run.kidney_health, _MARGIN, y); y += 22
        _organ_bar(surface, "Cardio",  run.cardio_health, _MARGIN, y); y += 34
        surface.blit(sf.render(f"Cash: ${run.cash:,.0f}", True, C_GOLD), (_MARGIN, y)); y += 34

        # Check if no healing available
        city = self.gs.data.cities.get(run.current_city)
        healing = city.healing if city else []
        if not healing:
            surface.blit(sf.render("No healing facilities here.", True, C_RED), (_MARGIN, y)); y += 28
            if city and city.special_rules == "death_zone":
                surface.blit(mf.render("KABUL — DEATH ZONE. Seek healing elsewhere.", True, C_RED),
                             (_MARGIN, y))
            return

        # Menu
        y0 = y
        for i, opt in enumerate(self._options):
            selected = i == self._sel
            col = C_GOLD if selected else C_GREY
            if selected:
                pygame.draw.rect(surface, C_SELECT, (_MARGIN - 4, y0 + i * 50 - 4,
                                                     W - _MARGIN * 2, 42))
            prefix = "► " if selected else "  "
            surface.blit(mf.render(f"{prefix}{opt['label']}", True, col),
                         (_MARGIN, y0 + i * 50))
            if opt["id"] != "back":
                hp_s   = f"+{opt['heal_hp']} HP" if opt["heal_hp"] else "Already full"
                cost_s = f"${opt['cost']:,}"
                surface.blit(mf.render(f"   Cost: {cost_s:<14}  {hp_s}", True,
                                       C_GREEN if selected else C_DIM),
                             (_MARGIN, y0 + i * 50 + 22))

        if self._msg and self._msg_timer > 0:
            ms = mf.render(self._msg, True, C_GOLD)
            surface.blit(ms, (W // 2 - ms.get_width() // 2, H - 40))
        hint = mf.render("↑↓ select   Enter: heal   Esc: back", True, C_DIM)
        surface.blit(hint, (W // 2 - hint.get_width() // 2, H - 22))
