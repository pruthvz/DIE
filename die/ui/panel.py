"""The inspector panel: a small always-on-top window that shows the structured
data for the element under the cursor (the "DevTools" panel)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

if TYPE_CHECKING:
    from ..extraction.uia_engine import ElementInfo


_STYLE = """
#panelRoot {
    background-color: #0f172a;
    border: 1px solid #1e293b;
    border-radius: 10px;
}
QLabel { color: #e2e8f0; font-family: 'Segoe UI', sans-serif; }
#title { font-size: 15px; font-weight: 700; color: #2dd4bf; }
#subtitle { font-size: 11px; color: #94a3b8; }
#fieldKey { font-size: 11px; color: #64748b; font-weight: 600; }
#fieldVal { font-size: 12px; color: #f1f5f9; }
#chip {
    background-color: #134e4a; color: #5eead4;
    border-radius: 8px; padding: 2px 8px; font-size: 11px;
}
#intentChip {
    background-color: #1e293b; color: #fbbf24;
    border-radius: 8px; padding: 3px 10px; font-size: 12px; font-weight: 700;
}
#hint { font-size: 10px; color: #475569; }
#stat { font-size: 10px; color: #38bdf8; }
"""


class InspectorPanel(QWidget):
    def __init__(self) -> None:
        super().__init__(None)
        self.setWindowFlags(
            Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
        )
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setStyleSheet(_STYLE)
        self.setFixedWidth(340)

        root = QFrame(self)
        root.setObjectName("panelRoot")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(root)

        self._layout = QVBoxLayout(root)
        self._layout.setContentsMargins(14, 12, 14, 12)
        self._layout.setSpacing(6)

        self._title = QLabel("Desktop Inspect Element")
        self._title.setObjectName("title")
        self._subtitle = QLabel("Press Ctrl+Alt+I, then hover an element")
        self._subtitle.setObjectName("subtitle")
        self._layout.addWidget(self._title)
        self._layout.addWidget(self._subtitle)

        self._intent = QLabel("")
        self._intent.setObjectName("intentChip")
        self._intent.setVisible(False)
        self._layout.addWidget(self._intent)

        self._fields_container = QVBoxLayout()
        self._fields_container.setSpacing(4)
        self._layout.addLayout(self._fields_container)

        self._actions_row = QHBoxLayout()
        self._actions_row.setSpacing(6)
        self._layout.addLayout(self._actions_row)

        self._stat = QLabel("")
        self._stat.setObjectName("stat")
        self._layout.addWidget(self._stat)

        self._hint = QLabel("Esc or Ctrl+Alt+I to stop")
        self._hint.setObjectName("hint")
        self._layout.addWidget(self._hint)

        self.adjustSize()
        self._move_to_corner()

    def _move_to_corner(self) -> None:
        screen = QGuiApplication.primaryScreen().availableGeometry()
        self.move(screen.right() - self.width() - 24, screen.top() + 24)

    # -- field helpers -----------------------------------------------------

    def _clear_layout(self, layout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()
            elif item.layout() is not None:
                self._clear_layout(item.layout())

    def _add_field(self, key: str, value: str) -> None:
        if not value:
            return
        row = QHBoxLayout()
        row.setSpacing(8)
        k = QLabel(key)
        k.setObjectName("fieldKey")
        k.setFixedWidth(96)
        k.setAlignment(Qt.AlignTop)
        v = QLabel(value)
        v.setObjectName("fieldVal")
        v.setWordWrap(True)
        row.addWidget(k)
        row.addWidget(v, 1)
        self._fields_container.addLayout(row)

    # -- public API --------------------------------------------------------

    def update_element(self, el: "ElementInfo") -> None:
        self._subtitle.setText(el.app_name or "Unknown application")

        if el.intent and el.intent != "unknown":
            conf = int(round(el.confidence * 100))
            self._intent.setText(f"intent: {el.intent}   ({conf}%)")
            self._intent.setVisible(True)
        else:
            self._intent.setVisible(False)

        self._clear_layout(self._fields_container)
        self._add_field("Element", el.control_type)
        self._add_field("Name", el.name)
        self._add_field("Value", el.value)
        self._add_field("Automation ID", el.automation_id)
        self._add_field("Class", el.class_name)
        self._add_field("Framework", el.framework_id)
        self._add_field("Process", el.process_name)
        if el.rect.is_valid():
            self._add_field(
                "Bounds",
                f"{el.rect.width}x{el.rect.height} @ ({el.rect.left}, {el.rect.top})",
            )
        if el.ancestors:
            chain = " > ".join(
                a.control_type for a in reversed(el.ancestors) if a.control_type
            )
            self._add_field("Hierarchy", chain)
        self._add_field("Children", str(el.children_count) if el.children_count else "")

        self._clear_layout(self._actions_row)
        for action in el.actions:
            chip = QLabel(action)
            chip.setObjectName("chip")
            self._actions_row.addWidget(chip)
        self._actions_row.addStretch(1)

        self.adjustSize()
        self.setFixedWidth(340)
        self._move_to_corner()

    def set_stat(self, text: str) -> None:
        self._stat.setText(text)

    def set_idle(self) -> None:
        self._subtitle.setText("Press Ctrl+Alt+I, then hover an element")
        self._intent.setVisible(False)
        self._clear_layout(self._fields_container)
        self._clear_layout(self._actions_row)
        self.adjustSize()
        self.setFixedWidth(340)
        self._move_to_corner()
