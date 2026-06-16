"""Transparent, click-through highlight overlay.

A frameless full-virtual-desktop window that paints a rectangle around the
element currently under the cursor. It never receives mouse input (so it does
not interfere with the apps being inspected) and is excluded from UIA hit
testing via the layered + transparent extended window styles.
"""

from __future__ import annotations

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QGuiApplication, QPainter, QPen
from PySide6.QtWidgets import QWidget

from .. import config


class HighlightOverlay(QWidget):
    def __init__(self) -> None:
        super().__init__(None)
        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool
            | Qt.WindowTransparentForInput
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)

        self._target: QRect | None = None
        self._virtual_origin = (0, 0)
        self._cover_all_screens()

    def _cover_all_screens(self) -> None:
        """Resize to span every monitor (the virtual desktop)."""
        geo = QRect()
        for screen in QGuiApplication.screens():
            geo = geo.united(screen.geometry())
        if geo.isNull():
            geo = QRect(0, 0, 1920, 1080)
        self._virtual_origin = (geo.x(), geo.y())
        self.setGeometry(geo)

    def show_rect(self, left: int, top: int, right: int, bottom: int) -> None:
        """Highlight an element given its global-screen bounding box."""
        ox, oy = self._virtual_origin
        self._target = QRect(left - ox, top - oy, right - left, bottom - top)
        if not self.isVisible():
            self.show()
        self.update()

    def clear(self) -> None:
        self._target = None
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802 (Qt naming)
        if self._target is None or self._target.width() <= 0:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, False)

        color = QColor(config.HIGHLIGHT_COLOR)

        fill = QColor(color)
        fill.setAlpha(config.HIGHLIGHT_FILL_ALPHA)
        painter.fillRect(self._target, fill)

        pen = QPen(color)
        pen.setWidth(config.HIGHLIGHT_WIDTH)
        painter.setPen(pen)
        painter.drawRect(self._target)
