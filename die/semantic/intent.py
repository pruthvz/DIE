"""Semantic intent mapping.

For the MVP this is a fast, offline, rule-based mapper: it turns an element's
label + control type into a normalized intent (e.g. "Send" button ->
``send_email`` / ``send``). This is deliberately simple and cheap so it can run
in the hover loop without network calls.

Later this gets replaced by the GPT-based classifier and, eventually, a trained
intent model (see SUOL Phase 3). The function signature is kept stable so the
backend can be swapped without touching the rest of the app.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..extraction.uia_engine import ElementInfo


# label keyword -> (intent, confidence). Order matters: first match wins.
_KEYWORD_RULES: list[tuple[str, str, float]] = [
    (r"\bsend\b", "send_message", 0.9),
    (r"\b(compose|new message|new mail|new email|draft)\b", "compose_message", 0.9),
    (r"\b(reply all)\b", "reply_all", 0.9),
    (r"\b(reply)\b", "reply", 0.88),
    (r"\b(forward)\b", "forward_message", 0.88),
    (r"\b(search|find)\b", "search", 0.85),
    (r"\b(save)\b", "save", 0.85),
    (r"\b(delete|trash|remove)\b", "delete", 0.85),
    (r"\b(close)\b", "close", 0.8),
    (r"\b(cancel)\b", "cancel", 0.8),
    (r"\b(submit|confirm|ok|apply)\b", "confirm", 0.78),
    (r"\b(next|continue)\b", "next", 0.75),
    (r"\b(back|previous)\b", "back", 0.75),
    (r"\b(open)\b", "open", 0.72),
    (r"\b(add|create|new)\b", "create", 0.72),
    (r"\b(settings|preferences|options)\b", "open_settings", 0.8),
    (r"\b(sign in|log in|login)\b", "sign_in", 0.85),
    (r"\b(sign out|log out|logout)\b", "sign_out", 0.85),
    (r"\b(attach)\b", "attach_file", 0.82),
    (r"\b(download)\b", "download", 0.82),
    (r"\b(upload)\b", "upload", 0.82),
    (r"\b(play)\b", "play", 0.75),
    (r"\b(pause)\b", "pause", 0.75),
]

# control type -> generic action verb, used when no keyword matches.
_TYPE_INTENT: dict[str, str] = {
    "Button": "activate",
    "Edit": "enter_text",
    "Document": "enter_text",
    "CheckBox": "toggle",
    "RadioButton": "select_option",
    "ComboBox": "choose_option",
    "List": "browse_list",
    "ListItem": "select_item",
    "MenuItem": "open_menu_item",
    "TabItem": "switch_tab",
    "Hyperlink": "follow_link",
    "TreeItem": "select_tree_item",
    "Slider": "adjust_value",
}


def _slug(text: str) -> str:
    text = text.strip().lower()
    text = re.sub(r"[^a-z0-9]+", "_", text)
    return text.strip("_")[:40]


def infer_intent(element: "ElementInfo") -> tuple[str, float]:
    """Return ``(intent, confidence)`` for an element."""
    label = (element.name or "").lower()

    if label:
        for pattern, intent, conf in _KEYWORD_RULES:
            if re.search(pattern, label):
                return intent, conf

    ctype = element.control_type or ""
    generic = _TYPE_INTENT.get(ctype)
    if generic:
        if label:
            slug = _slug(label)
            if slug:
                return f"{generic}:{slug}", 0.5
        return generic, 0.45

    if label:
        slug = _slug(label)
        if slug:
            return f"interact:{slug}", 0.3

    return "unknown", 0.1
