# Desktop Inspect Element (DIE)

The "Chrome DevTools for desktop applications." Hover any app on Windows and see
its real UI structure — control type, name, automation id, bounding box,
hierarchy, available actions, and a predicted semantic intent — pulled straight
from Windows UI Automation (no screenshots, no OCR).

This is the **data-collection front-end** for the Semantic UI Operating Layer
(SUOL). Every element you inspect is normalized and logged to a local database
so it can later feed the shared semantic registry.

This is the Python MVP. The plan is to validate here, then port the hot path to
Rust for the production SDK.

## Features (MVP)

- Global hotkey **`Ctrl+Alt+I`** toggles crosshair inspect mode
- Transparent, click-through overlay highlights the element under the cursor
- Live inspector panel: app, control type, name, automation id, class,
  framework, value, bounds, hierarchy, child count
- Action discovery from UIA patterns (`click`, `type`, `toggle`, `select`,
  `expand_collapse`, `scroll`, `focus`)
- Offline, rule-based semantic intent mapping (e.g. *Send* button → `send_message`)
- Auto-collection of every distinct element to SQLite
- System-tray controls

## Requirements

- Windows 10/11
- Python 3.11+

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Run

```powershell
.\.venv\Scripts\python.exe run.py
```

A tray icon appears. Press **`Ctrl+Alt+I`** to start inspecting, hover over apps
(Outlook, Slack, Chrome, Excel, Notion, File Explorer...), and press
**`Esc`** or `Ctrl+Alt+I` again to stop.

> Global hotkeys may require running the terminal **as administrator**. If the
> hotkey doesn't fire, use the tray menu's *Toggle Inspect* item.

## Quick test (no GUI)

Validate which apps expose good UIA data:

```powershell
.\.venv\Scripts\python.exe scripts\probe.py
```

Move the mouse over different apps; it prints the structured data for whatever is
under the cursor.

## Collected data

Stored at `%USERPROFILE%\.die\die.sqlite3` in the `elements` table. Inspect with
any SQLite browser.

## Project layout

```
die/
  config.py              # paths, hotkey, tuning
  extraction/uia_engine.py   # UIA -> structured ElementInfo (the core)
  semantic/intent.py     # rule-based intent mapping (swap for GPT/model later)
  storage/db.py          # SQLite data-collection sink
  ui/overlay.py          # click-through highlight overlay
  ui/panel.py            # inspector panel
  ui/controller.py       # inspect-mode loop wiring it all together
  main.py                # app entry, hotkeys, tray
run.py                   # launcher
scripts/probe.py         # headless extraction smoke test
```

## Known limitations (validate per app)

- Electron/Chromium apps (Slack, Notion, VS Code) may expose poor accessibility
  trees unless accessibility is enabled.
- Canvas/custom-rendered UIs (Figma, some Excel surfaces) may expose little.
- UIA tree walks can be slow on some apps; polling is throttled accordingly.
- On scaled (HiDPI) displays the app forces per-monitor DPI awareness with Qt
  scaling disabled so overlay coordinates match UIA's physical pixels.
