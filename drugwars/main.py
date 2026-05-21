"""
Drug Wars Global — entry point.
Run: python main.py
"""

from __future__ import annotations

import os
import sys

# ---------------------------------------------------------------------------
# Headless / CI guard — set SDL dummy drivers before importing pygame
# if we are running without a display (e.g. on a headless server).
# Remove these two lines when running on a machine with a real display.
# ---------------------------------------------------------------------------
if os.environ.get("DWG_HEADLESS") or not os.environ.get("DISPLAY"):
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from scene_manager import SceneManager  # noqa: E402


def main() -> None:
    SceneManager().run()


if __name__ == "__main__":
    main()
