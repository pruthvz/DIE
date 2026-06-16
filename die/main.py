"""Application entry point for Desktop Inspect Element.

Wires the global hotkey to the inspect controller, adds a system-tray icon,
and runs the Qt event loop.
"""

from __future__ import annotations

import os
import sys


def _configure_dpi() -> None:
    """Make Qt coordinates line up 1:1 with the physical pixels that Windows
    UI Automation reports. We disable Qt's own DPI scaling and mark the process
    per-monitor DPI aware so ``QCursor.pos()`` matches ``ControlFromPoint``.
    """
    os.environ.setdefault("QT_ENABLE_HIGHDPI_SCALING", "0")
    os.environ.setdefault("QT_SCALE_FACTOR", "1")
    if sys.platform == "win32":
        try:
            import ctypes

            # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2 == -4
            ctypes.windll.user32.SetProcessDpiAwarenessContext(-4)
        except Exception:
            try:
                ctypes.windll.shcore.SetProcessDpiAwareness(2)
            except Exception:
                pass


_configure_dpi()

from PySide6.QtGui import QAction, QColor, QIcon, QPainter, QPixmap  # noqa: E402
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon  # noqa: E402

from . import config  # noqa: E402
from .storage import ElementStore  # noqa: E402
from .ui.controller import InspectController  # noqa: E402


def _make_icon() -> QIcon:
    pix = QPixmap(64, 64)
    pix.fill(QColor("#0f172a"))
    painter = QPainter(pix)
    painter.setPen(QColor("#2dd4bf"))
    painter.setBrush(QColor("#2dd4bf"))
    painter.drawRoundedRect(14, 14, 36, 36, 8, 8)
    painter.setBrush(QColor("#0f172a"))
    painter.drawRoundedRect(24, 24, 16, 16, 4, 4)
    painter.end()
    return QIcon(pix)


def _install_hotkeys(controller: InspectController) -> bool:
    """Register global hotkeys. Returns False if the keyboard backend fails
    (e.g. insufficient privileges)."""
    try:
        import keyboard
    except Exception as exc:  # pragma: no cover
        print(f"[die] keyboard module unavailable: {exc}", file=sys.stderr)
        return False

    try:
        keyboard.add_hotkey(
            config.TOGGLE_HOTKEY, lambda: controller.toggleRequested.emit()
        )
        # Non-suppressing: Esc still works normally in other apps.
        keyboard.add_hotkey(
            "esc",
            lambda: controller.stopRequested.emit() if controller.active else None,
            suppress=False,
        )
        return True
    except Exception as exc:  # pragma: no cover
        print(f"[die] failed to register hotkey: {exc}", file=sys.stderr)
        return False


def main() -> int:
    config.ensure_dirs()

    app = QApplication(sys.argv)
    app.setApplicationName("Desktop Inspect Element")
    app.setQuitOnLastWindowClosed(False)

    store = ElementStore()
    controller = InspectController(store)

    icon = _make_icon()
    tray = QSystemTrayIcon(icon)
    tray.setToolTip("Desktop Inspect Element")

    menu = QMenu()
    toggle_action = QAction(f"Toggle Inspect ({config.TOGGLE_HOTKEY})")
    toggle_action.triggered.connect(controller.toggle)
    quit_action = QAction("Quit")
    quit_action.triggered.connect(app.quit)
    menu.addAction(toggle_action)
    menu.addSeparator()
    menu.addAction(quit_action)
    tray.setContextMenu(menu)
    tray.show()

    hotkeys_ok = _install_hotkeys(controller)
    if hotkeys_ok:
        tray.showMessage(
            "Desktop Inspect Element",
            f"Ready. Press {config.TOGGLE_HOTKEY} to inspect.",
            icon,
            3000,
        )
    else:
        tray.showMessage(
            "Desktop Inspect Element",
            "Global hotkey unavailable. Use the tray menu to toggle "
            "(try running as administrator).",
            icon,
            6000,
        )

    def cleanup() -> None:
        try:
            controller.stop()
        finally:
            store.close()

    app.aboutToQuit.connect(cleanup)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
