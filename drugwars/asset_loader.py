"""
Drug Wars Global — Asset loader.
Loads images from the assets/ directory with a colored-rect fallback.
pygame must be initialised before calling any function here.

Design rule (DESIGN.md §2.1):
  The asset loader has a colored-rect fallback for any missing image —
  the game never crashes on missing assets. Images drop into assets/ and
  replace fallback rectangles automatically.
"""

from __future__ import annotations

import os
from typing import Optional

import pygame

_ASSETS_DIR = os.path.join(os.path.dirname(__file__), "assets")

# In-memory cache: relative path → Surface
_cache: dict[str, pygame.Surface] = {}

# Fallback colour palette — each unique key gets a stable hue
_FALLBACK_COLOURS: list[tuple[int, int, int]] = [
    (180,  60,  60),   # red
    ( 60, 120, 180),   # blue
    ( 60, 160,  60),   # green
    (160, 100,  40),   # brown
    (120,  60, 180),   # purple
    ( 40, 160, 160),   # teal
    (200, 140,  40),   # gold
    ( 80,  80,  80),   # grey
]
_colour_index = 0
_key_colour_map: dict[str, tuple[int, int, int]] = {}


def _fallback_colour(key: str) -> tuple[int, int, int]:
    """Return a stable colour for a given asset key."""
    global _colour_index
    if key not in _key_colour_map:
        _key_colour_map[key] = _FALLBACK_COLOURS[_colour_index % len(_FALLBACK_COLOURS)]
        _colour_index += 1
    return _key_colour_map[key]


def load_image(
    relative_path: str,
    size: Optional[tuple[int, int]] = None,
    fallback_label: Optional[str] = None,
) -> pygame.Surface:
    """
    Load an image from assets/<relative_path>, with a colored-rect fallback.

    Results are cached by (relative_path, size) so repeated calls are free.

    Args:
        relative_path: Path relative to the assets/ directory, e.g.
                       "portraits/portrait_01.png" or "ui/logo.png".
        size: Optional (width, height) to scale the image to after loading.
              Also used for the fallback rect size. Defaults to (64, 64).
        fallback_label: Short text drawn on the fallback rect for debugging.
                        Defaults to the filename without extension.

    Returns:
        pygame.Surface — real image if found, colored rect with label otherwise.
    """
    cache_key = f"{relative_path}:{size}"
    if cache_key in _cache:
        return _cache[cache_key]

    w, h = size or (64, 64)
    full_path = os.path.join(_ASSETS_DIR, relative_path)

    surface: pygame.Surface
    if os.path.isfile(full_path):
        try:
            loaded = pygame.image.load(full_path).convert_alpha()
            if size:
                surface = pygame.transform.smoothscale(loaded, (w, h))
            else:
                surface = loaded
        except pygame.error:
            surface = _make_fallback(relative_path, w, h, fallback_label)
    else:
        surface = _make_fallback(relative_path, w, h, fallback_label)

    _cache[cache_key] = surface
    return surface


def _make_fallback(
    key: str,
    width: int,
    height: int,
    label: Optional[str] = None,
) -> pygame.Surface:
    """
    Create a solid-colour rectangle with a centred debug label.

    Args:
        key: Cache key used to pick a stable colour.
        width: Width of the rect.
        height: Height of the rect.
        label: Text to draw on the rect.

    Returns:
        pygame.Surface.
    """
    surface = pygame.Surface((width, height), pygame.SRCALPHA)
    colour = _fallback_colour(key)
    surface.fill(colour)

    # Draw a 1-pixel border
    border = tuple(max(0, c - 40) for c in colour)
    pygame.draw.rect(surface, border, surface.get_rect(), 1)

    # Draw label text (small font)
    if pygame.font.get_init():
        text = label or os.path.splitext(os.path.basename(key))[0]
        try:
            font = pygame.font.SysFont("monospace", max(8, min(14, height // 5)))
            rendered = font.render(text[:16], True, (240, 240, 240))
            rx = (width  - rendered.get_width())  // 2
            ry = (height - rendered.get_height()) // 2
            surface.blit(rendered, (rx, ry))
        except Exception:
            pass

    return surface


def load_portrait(portrait_id: int, size: tuple[int, int] = (128, 128)) -> pygame.Surface:
    """
    Load a character portrait by numeric ID (1-24).

    Args:
        portrait_id: Integer 1-24.
        size: Desired surface size.

    Returns:
        pygame.Surface — real portrait or fallback rect.
    """
    path = f"portraits/portrait_{portrait_id:02d}.png"
    return load_image(path, size=size, fallback_label=f"P{portrait_id}")


def load_city_bg(city_id: str, size: tuple[int, int] = (1280, 720)) -> pygame.Surface:
    """
    Load a city background image.

    Args:
        city_id: City identifier (e.g. "nyc", "kabul").
        size: Desired surface size.

    Returns:
        pygame.Surface — real background or fallback rect.
    """
    path = f"backgrounds/{city_id}.png"
    return load_image(path, size=size, fallback_label=city_id.upper())


def load_weapon_icon(weapon_id: str, size: tuple[int, int] = (48, 48)) -> pygame.Surface:
    """
    Load a weapon icon.

    Args:
        weapon_id: Weapon identifier (e.g. "glock", "ak47").
        size: Desired surface size.

    Returns:
        pygame.Surface.
    """
    path = f"weapons/{weapon_id}.png"
    return load_image(path, size=size, fallback_label=weapon_id[:6])


def load_drug_icon(drug_id: str, size: tuple[int, int] = (48, 48)) -> pygame.Surface:
    """
    Load a drug icon.

    Args:
        drug_id: Drug identifier (e.g. "cocaine", "heroin").
        size: Desired surface size.

    Returns:
        pygame.Surface.
    """
    path = f"drugs/{drug_id}.png"
    return load_image(path, size=size, fallback_label=drug_id[:6])


def load_ui(name: str, size: Optional[tuple[int, int]] = None) -> pygame.Surface:
    """
    Load a UI element image.

    Args:
        name: Filename under assets/ui/ (e.g. "logo.png", "button_bg.png").
        size: Optional resize.

    Returns:
        pygame.Surface.
    """
    path = f"ui/{name}"
    return load_image(path, size=size, fallback_label=name.split(".")[0])


def clear_cache() -> None:
    """Purge the image cache. Call on scene transition if memory is tight."""
    _cache.clear()
