"""SQLite storage for collected UI elements.

This is the local data-collection sink described in the spec: every distinct
element a user inspects is recorded with its semantic mapping. Later this feeds
the shared Semantic Registry / SUOL dataset.
"""

from __future__ import annotations

import json
import sqlite3
import threading
import time
from pathlib import Path
from typing import TYPE_CHECKING, Optional

from .. import config

if TYPE_CHECKING:
    from ..extraction.uia_engine import ElementInfo


_SCHEMA = """
CREATE TABLE IF NOT EXISTS elements (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    signature       TEXT UNIQUE,
    app_name        TEXT,
    process_name    TEXT,
    window_title    TEXT,
    control_type    TEXT,
    name            TEXT,
    automation_id   TEXT,
    class_name      TEXT,
    framework_id    TEXT,
    value           TEXT,
    rect_left       INTEGER,
    rect_top        INTEGER,
    rect_right      INTEGER,
    rect_bottom     INTEGER,
    actions         TEXT,
    ancestors       TEXT,
    children_count  INTEGER,
    runtime_id      TEXT,
    intent          TEXT,
    confidence      REAL,
    first_seen      REAL,
    last_seen       REAL,
    seen_count      INTEGER DEFAULT 1
);

CREATE INDEX IF NOT EXISTS idx_elements_intent ON elements(intent);
CREATE INDEX IF NOT EXISTS idx_elements_app    ON elements(process_name);
"""


class ElementStore:
    """Thread-safe-enough SQLite wrapper for the inspector."""

    def __init__(self, db_path: Optional[Path] = None) -> None:
        config.ensure_dirs()
        self.db_path = Path(db_path or config.DB_PATH)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._conn.executescript(_SCHEMA)
        self._conn.commit()

    def save_element(self, element: "ElementInfo") -> None:
        """Insert a new element or bump its counters if already seen."""
        sig = element.signature()
        now = time.time()
        actions = json.dumps(element.actions)
        ancestors = json.dumps(
            [{"control_type": a.control_type, "name": a.name} for a in element.ancestors]
        )
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO elements (
                    signature, app_name, process_name, window_title,
                    control_type, name, automation_id, class_name, framework_id,
                    value, rect_left, rect_top, rect_right, rect_bottom,
                    actions, ancestors, children_count, runtime_id,
                    intent, confidence, first_seen, last_seen, seen_count
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,1)
                ON CONFLICT(signature) DO UPDATE SET
                    last_seen = excluded.last_seen,
                    seen_count = seen_count + 1,
                    intent = excluded.intent,
                    confidence = excluded.confidence,
                    value = excluded.value
                """,
                (
                    sig,
                    element.app_name,
                    element.process_name,
                    element.window_title,
                    element.control_type,
                    element.name,
                    element.automation_id,
                    element.class_name,
                    element.framework_id,
                    element.value,
                    element.rect.left,
                    element.rect.top,
                    element.rect.right,
                    element.rect.bottom,
                    actions,
                    ancestors,
                    element.children_count,
                    element.runtime_id,
                    element.intent,
                    element.confidence,
                    now,
                    now,
                ),
            )
            self._conn.commit()

    def count(self) -> int:
        with self._lock:
            cur = self._conn.execute("SELECT COUNT(*) FROM elements")
            return int(cur.fetchone()[0])

    def distinct_intents(self) -> int:
        with self._lock:
            cur = self._conn.execute(
                "SELECT COUNT(DISTINCT intent) FROM elements WHERE intent != ''"
            )
            return int(cur.fetchone()[0])

    def close(self) -> None:
        with self._lock:
            self._conn.close()
