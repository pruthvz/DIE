"""Windows UI Automation extraction engine.

Turns a point on screen into a structured description of the UI element
underneath it: control type, name, automation id, bounding box, the
ancestor chain, and the set of actions the element supports.

This is the heart of the data-collection layer. Everything else (overlay,
panel, storage) is presentation on top of what this module produces.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field, asdict
from typing import Any, Optional

import uiautomation as auto

try:
    import psutil
except Exception:  # pragma: no cover - psutil is optional at runtime
    psutil = None

from .. import config


_SELF_PID = os.getpid()


def get_self_pid() -> int:
    return _SELF_PID


@dataclass
class Rect:
    left: int = 0
    top: int = 0
    right: int = 0
    bottom: int = 0

    @property
    def width(self) -> int:
        return max(0, self.right - self.left)

    @property
    def height(self) -> int:
        return max(0, self.bottom - self.top)

    def is_valid(self) -> bool:
        return self.width > 0 and self.height > 0


@dataclass
class Ancestor:
    control_type: str = ""
    name: str = ""


@dataclass
class ElementInfo:
    """A normalized snapshot of one UI element."""

    app_name: str = ""
    process_name: str = ""
    process_id: int = 0
    window_title: str = ""

    control_type: str = ""
    name: str = ""
    automation_id: str = ""
    class_name: str = ""
    framework_id: str = ""

    value: str = ""
    rect: Rect = field(default_factory=Rect)

    actions: list[str] = field(default_factory=list)
    ancestors: list[Ancestor] = field(default_factory=list)
    children_count: int = 0

    runtime_id: str = ""

    # Filled in by the semantic layer.
    intent: str = ""
    confidence: float = 0.0

    def signature(self) -> str:
        """Stable-ish identity used to de-duplicate collected elements."""
        if self.runtime_id:
            return f"{self.process_name}:{self.runtime_id}"
        return f"{self.process_name}:{self.control_type}:{self.automation_id}:{self.name}"

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["rect"] = {
            "left": self.rect.left,
            "top": self.rect.top,
            "right": self.rect.right,
            "bottom": self.rect.bottom,
            "width": self.rect.width,
            "height": self.rect.height,
        }
        return d


def _safe(getter, default=None):
    try:
        return getter()
    except Exception:
        return default


def _normalize_type(control_type_name: str) -> str:
    """``"ButtonControl"`` -> ``"Button"``."""
    name = control_type_name or ""
    if name.endswith("Control"):
        name = name[: -len("Control")]
    return name


def _process_name(pid: int) -> str:
    if not pid or psutil is None:
        return ""
    try:
        return psutil.Process(pid).name()
    except Exception:
        return ""


def _get_rect(control) -> Rect:
    r = _safe(lambda: control.BoundingRectangle)
    if r is None:
        return Rect()
    try:
        return Rect(int(r.left), int(r.top), int(r.right), int(r.bottom))
    except Exception:
        return Rect()


def _runtime_id(control) -> str:
    rid = _safe(lambda: control.GetRuntimeId())
    if not rid:
        return ""
    try:
        return "-".join(str(x) for x in rid)
    except Exception:
        return ""


def _detect_actions(control) -> list[str]:
    """Map available UIA patterns to human-readable actions."""
    actions: list[str] = []

    if _safe(lambda: control.GetInvokePattern()):
        actions.append("click")

    tp = _safe(lambda: control.GetTogglePattern())
    if tp:
        actions.append("toggle")

    vp = _safe(lambda: control.GetValuePattern())
    if vp is not None:
        read_only = _safe(lambda: bool(vp.IsReadOnly), False)
        if not read_only:
            actions.append("type")

    if _safe(lambda: control.GetSelectionItemPattern()):
        actions.append("select")

    ecp = _safe(lambda: control.GetExpandCollapsePattern())
    if ecp:
        actions.append("expand_collapse")

    if _safe(lambda: control.GetScrollPattern()):
        actions.append("scroll")

    focusable = _safe(
        lambda: bool(
            control.GetPropertyValue(auto.PropertyId.IsKeyboardFocusablePropertyId)
        ),
        False,
    )
    if focusable:
        actions.append("focus")

    # Preserve order but drop duplicates.
    seen: set[str] = set()
    ordered: list[str] = []
    for a in actions:
        if a not in seen:
            seen.add(a)
            ordered.append(a)
    return ordered


def _current_value(control) -> str:
    vp = _safe(lambda: control.GetValuePattern())
    if vp is not None:
        val = _safe(lambda: vp.Value, "")
        if val:
            return str(val)[:200]
    return ""


def _ancestors(control) -> list[Ancestor]:
    chain: list[Ancestor] = []
    node = _safe(lambda: control.GetParentControl())
    depth = 0
    while node is not None and depth < config.MAX_ANCESTOR_DEPTH:
        ctype = _safe(lambda: node.ControlTypeName, "") or ""
        name = _safe(lambda: node.Name, "") or ""
        chain.append(Ancestor(control_type=_normalize_type(ctype), name=name))
        # Stop once we reach the desktop/root.
        if ctype in ("PaneControl",) and not name:
            pass
        parent = _safe(lambda: node.GetParentControl())
        if parent is None or _safe(lambda: parent.ControlTypeName) is None:
            break
        node = parent
        depth += 1
    return chain


def inspect_point(x: int, y: int) -> Optional[ElementInfo]:
    """Return an :class:`ElementInfo` for the element at screen point (x, y).

    Returns ``None`` if nothing usable is found, or if the element belongs to
    our own process (so we never inspect our own overlay/panel).
    """
    control = _safe(lambda: auto.ControlFromPoint(x, y))
    if control is None:
        return None

    pid = _safe(lambda: control.ProcessId, 0) or 0
    if pid == _SELF_PID:
        return None

    info = ElementInfo()
    info.process_id = pid
    info.process_name = _process_name(pid)

    ctype = _safe(lambda: control.ControlTypeName, "") or ""
    info.control_type = _normalize_type(ctype)
    info.name = (_safe(lambda: control.Name, "") or "")[:300]
    info.automation_id = _safe(lambda: control.AutomationId, "") or ""
    info.class_name = _safe(lambda: control.ClassName, "") or ""
    info.framework_id = _safe(lambda: control.FrameworkId, "") or ""

    info.rect = _get_rect(control)
    info.value = _current_value(control)
    info.runtime_id = _runtime_id(control)
    info.actions = _detect_actions(control)

    children = _safe(lambda: control.GetChildren(), []) or []
    info.children_count = len(children)

    info.ancestors = _ancestors(control)

    top = _safe(lambda: control.GetTopLevelControl())
    if top is not None:
        info.window_title = (_safe(lambda: top.Name, "") or "")[:300]

    info.app_name = (
        info.window_title
        or info.process_name.replace(".exe", "").title()
        or "Unknown"
    )

    return info
