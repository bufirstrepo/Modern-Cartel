"""
Drug Wars Global — Scene base class.
All scenes implement this contract (DESIGN.md §2.3).
Pure pygame — no game-logic imports required here.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Optional

import pygame

if TYPE_CHECKING:
    from game_state import GameState


class Scene:
    """
    Abstract base for all game scenes.

    Contract (DESIGN.md §2.3):
      - __init__(game_state)    — receive shared state reference
      - handle_event(event)     — process one pygame event
      - update(dt)              — advance logic by dt seconds
      - draw(surface)           — render to the given surface
      - next_scene()            — return scene name to transition to, or None
    """

    def __init__(self, game_state: "GameState") -> None:
        self.gs = game_state
        self._next: Optional[str] = None

    def handle_event(self, event: pygame.event.Event) -> None:  # noqa: U100
        """Override in subclass to process pygame events."""

    def update(self, dt: float) -> None:  # noqa: U100
        """Override in subclass to advance game logic. dt is seconds since last frame."""

    def draw(self, surface: pygame.Surface) -> None:  # noqa: U100
        """Override in subclass to render the scene."""

    def next_scene(self) -> Optional[str]:
        """Return the name of the scene to transition to, or None to stay."""
        return self._next

    def _goto(self, scene_name: str) -> None:
        """Helper — schedule a transition to the named scene."""
        self._next = scene_name
