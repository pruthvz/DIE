"""Central configuration for the inspector."""

from __future__ import annotations

import os
from pathlib import Path

# Where collected data lives.
DATA_DIR = Path(os.environ.get("DIE_DATA_DIR", Path.home() / ".die"))
DB_PATH = DATA_DIR / "die.sqlite3"

# Global hotkey that toggles inspect mode.
TOGGLE_HOTKEY = "ctrl+alt+i"

# How often (ms) to sample the cursor position while inspecting.
POLL_INTERVAL_MS = 120

# How deep we walk the ancestor chain when describing an element.
MAX_ANCESTOR_DEPTH = 8

# Auto-save every distinct element we hover while inspecting.
AUTO_COLLECT = True

# Visual styling for the highlight overlay.
HIGHLIGHT_COLOR = "#2dd4bf"      # teal
HIGHLIGHT_WIDTH = 2
HIGHLIGHT_FILL_ALPHA = 40        # 0-255, subtle fill


def ensure_dirs() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
