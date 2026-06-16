"""Inspect-mode controller.

Owns the lifecycle of an inspection session: toggling inspect mode, polling the
cursor, running the extraction engine, applying semantic intent, driving the
overlay + panel, and persisting collected elements.
"""

from __future__ import annotations

from PySide6.QtCore import QObject, QTimer, Signal, Slot
from PySide6.QtGui import QCursor

from .. import config
from ..extraction import inspect_point
from ..semantic import infer_intent
from ..storage import ElementStore
from .overlay import HighlightOverlay
from .panel import InspectorPanel


class InspectController(QObject):
    """Coordinates extraction + UI. Lives on the main (GUI) thread."""

    # Emitted from the keyboard hook thread; connect with a queued connection.
    toggleRequested = Signal()
    stopRequested = Signal()

    def __init__(self, store: ElementStore) -> None:
        super().__init__()
        self.store = store
        self.overlay = HighlightOverlay()
        self.panel = InspectorPanel()

        self._active = False
        self._last_point: tuple[int, int] | None = None
        self._last_signature: str | None = None

        self._timer = QTimer(self)
        self._timer.setInterval(config.POLL_INTERVAL_MS)
        self._timer.timeout.connect(self._tick)

        # Queued so they hop from the hotkey thread onto the GUI thread.
        self.toggleRequested.connect(self.toggle)
        self.stopRequested.connect(self.stop)

    # -- session control ---------------------------------------------------

    @Slot()
    def toggle(self) -> None:
        if self._active:
            self.stop()
        else:
            self.start()

    @Slot()
    def start(self) -> None:
        if self._active:
            return
        self._active = True
        self._last_point = None
        self._last_signature = None
        self.panel.set_idle()
        self.panel.show()
        self._update_stat()
        self._timer.start()

    @Slot()
    def stop(self) -> None:
        if not self._active:
            return
        self._active = False
        self._timer.stop()
        self.overlay.clear()
        self.overlay.hide()
        self.panel.hide()

    @property
    def active(self) -> bool:
        return self._active

    # -- polling loop ------------------------------------------------------

    def _tick(self) -> None:
        pos = QCursor.pos()
        point = (pos.x(), pos.y())
        if point == self._last_point:
            return
        self._last_point = point

        info = inspect_point(point[0], point[1])
        if info is None:
            return

        info.intent, info.confidence = infer_intent(info)

        if info.rect.is_valid():
            self.overlay.show_rect(
                info.rect.left, info.rect.top, info.rect.right, info.rect.bottom
            )

        self.panel.update_element(info)

        sig = info.signature()
        if sig != self._last_signature:
            self._last_signature = sig
            if config.AUTO_COLLECT:
                try:
                    self.store.save_element(info)
                except Exception:
                    pass
            self._update_stat()

    def _update_stat(self) -> None:
        try:
            self.panel.set_stat(
                f"collected: {self.store.count()} elements · "
                f"{self.store.distinct_intents()} intents"
            )
        except Exception:
            pass
