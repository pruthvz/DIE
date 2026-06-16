"""Phase-0 spike / smoke test.

Run this, then move your mouse over different apps. Every second it prints the
structured data the extraction engine sees for the element under the cursor.
Use it to validate which apps expose good UI Automation data before relying on
the full GUI.

    python scripts/probe.py
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from die.extraction import inspect_point  # noqa: E402
from die.semantic import infer_intent  # noqa: E402

try:
    import ctypes

    ctypes.windll.user32.SetProcessDpiAwarenessContext(-4)
except Exception:
    pass


def cursor_pos() -> tuple[int, int]:
    import ctypes

    class POINT(ctypes.Structure):
        _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

    pt = POINT()
    ctypes.windll.user32.GetCursorPos(ctypes.byref(pt))
    return pt.x, pt.y


def main() -> int:
    print("Probing element under cursor every 1s. Ctrl+C to stop.\n")
    last_sig = None
    try:
        while True:
            x, y = cursor_pos()
            info = inspect_point(x, y)
            if info is not None:
                info.intent, info.confidence = infer_intent(info)
                sig = info.signature()
                if sig != last_sig:
                    last_sig = sig
                    print(json.dumps(info.to_dict(), indent=2, ensure_ascii=False))
                    print("-" * 60)
            time.sleep(1.0)
    except KeyboardInterrupt:
        print("\nstopped.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
