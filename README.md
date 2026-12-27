<div align="center">

<img src="assets/autotap.png" alt="AutoTap Logo" width="84" />

# AutoTap

**Stop clicking the same prompts. Let AutoTap handle them.**

`v1.0.0` · `CC BY-NC 4.0` · `Windows 10/11` · `Hybrid PNG + Offline OCR` · `Standalone EXE`

Desktop auto-clicker for Windows with **Hybrid Detection** — exact **PNG matching first**, backed by a **persistent offline Windows AI OCR worker**.

[Quick Start](#quick-start) · [User Manual](#how-to-use-step-by-step-manual) · [How It Works](#how-it-works) · [What's New](#whats-new) · [License](#license)

</div>

---

## Screenshot

<div align="center">
  <img src="assets/screenshot.png" alt="AutoTap Desktop App" width="100%" />
</div>

## What's New

- **v1.0.0** — Standalone `AutoTap.exe` (no Python, no terminal window), custom app icon, system tray minimize, persistent offline OCR worker (**~16 ms** warm scan), multi-monitor support, click ripple overlay, target priority reordering, per-target confidence, and live `Test` match button.

## Why AutoTap?

Repeated `Proceed`, `Allow`, and `Keep` prompts break your focus while coding or running AI tools. AutoTap watches your screen quietly in the background and clicks only the buttons you trust—with **zero cloud calls** and **zero terminal clutter**.

- 🎯 **PNG Priority First** — Checks your saved button screenshots with OpenCV (`cv2.matchTemplate`) before anything else for fast, exact clicks (`~34 ms`).
- ⚡ **Persistent Offline AI OCR** — If no PNG matches, a single hidden Windows `OcrEngine` worker scans your button keywords in **~16 ms** (warm) with zero downloads.
- 🖥️ **Works on Any Setup** — Supports multi-monitor desktops, high-DPI scaling, grayscale matching across themes, and per-target confidence overrides.
- 🛡️ **Built-In Safety** — Ignores clicks inside AutoTap's own window, restores your cursor position, enforces cooldowns, and supports instant fail-safe stop.
- 🪶 **Ready for Everyone** — Ships as a standalone **`AutoTap.exe`** with custom icon and system tray support—no Python installation needed.

## How It Works

<div align="center">
  <img src="assets/architecture.svg" alt="AutoTap Architecture Diagram" width="100%" />
</div>

## Quick Start

1. Download **`AutoTap.exe`** from your repository's **Releases** tab (or double-click `AutoTap.exe` / `run.bat` inside `C:\AutoTap\`).
2. **No Python install required** and **no terminal window** opens.
3. AutoTap opens in **`ACTIVE`** mode (toggle **Start active** in Settings if you prefer manual start).
4. Default hotkeys (editable in the GUI):
   - **`F8`** — Pause / Resume
   - **`ESC`** — Stop
   - **Move mouse to top-left corner** — Emergency fail-safe stop

## How to Use (Step-by-Step Manual)

### Step 1 — Launch & Control AutoTap

<img src="assets/controls.png" alt="AutoTap Start Pause Stop Tray Controls" width="320" />

Double-click **`AutoTap.exe`** (or **`run.bat`**). Use the top-right buttons anytime:

- **`▶ Start` (Green)** — Starts scanning your screen immediately (`ACTIVE` badge).
- **`⏸ Pause` (Amber)** — Temporarily pauses clicking without closing the app (same as **`F8`**).
- **`■ Stop` (Red)** — Stops the scanner completely (same as **`ESC`**).
- **`Tray` (Dark)** — Minimizes AutoTap into the Windows system tray while it keeps running in the background. Right-click the tray icon to **Show AutoTap**, **Pause / Resume**, **Stop**, or **Exit**.

### Step 2 — Manage Targets & Priority Order

<img src="assets/targets.png" alt="AutoTap Targets Panel" width="600" />

AutoTap checks every **enabled** target from **top to bottom**. The first button found on screen gets clicked immediately.

- **`▲` / `▼` arrows** — Move a target up or down to set click priority.
- **Checkbox** — Turn a target ON or OFF live without deleting it.
- **Thumbnail & filename** — Shows the exact image stored in `templates/`.
- **Confidence box (small dark field)** — Leave blank to use the global slider, or enter a custom score (e.g., `0.94` for an icon, `0.80` for text).
- **`Test` button** — Checks match `%` and screen coordinates in the log **without clicking** (draws a blue ripple if matched).
- **Green count badge** — Total clicks for that button in the current session.
- **`✕` button** — Deletes the target PNG from `templates/` and `config.json`.

### Step 3 — Add New Buttons

<img src="assets/add_target.png" alt="Capture and Import PNG Buttons" width="240" />

Use the buttons at the bottom-left of the **Targets** panel:

- **`+ Capture`** — Hides AutoTap briefly and opens a drag-to-select screen overlay. Drag a tight box around any button, release, and enter a label.
- **`+ Import PNG`** — Pick an existing `.png` screenshot from your PC and give it a label.
- **`Folder`** — Opens `templates/` directly in File Explorer.

### Step 4 — Tune Settings & AI OCR Fallback

<img src="assets/settings.png" alt="AutoTap Settings Panel" width="620" />

Adjust detection speed, accuracy, safety, and hotkeys on the top-right panel:

- **Global Conf (`0.88` default)** — Minimum similarity score for PNG matches. Lower if buttons are missed; raise if wrong spots are clicked.
- **Scan (`s`, default `1.0`)** — Delay between scans when no button is on screen.
- **Cooldown (`s`, default `3.0`)** — Wait after each click to prevent double-clicking.
- **Inset (`px`, default `5`)** — Pixels trimmed from every edge of a PNG so rounded corners or window borders don't break matching.
- **Checkboxes:**
  - **Restore cursor** — Moves your mouse pointer back where you left it after clicking.
  - **Grayscale** — Matches shape/brightness instead of color (useful across light/dark themes).
  - **Start active** — Starts scanning right when AutoTap opens.
  - **Multi-monitor** — Scans all connected displays instead of only the primary screen.
  - **Click ripple** — Shows a quick circle highlight where AutoTap clicked (`green` = PNG, `amber` = OCR, `blue` = Test).
  - **AI OCR fallback** — Runs offline Windows text recognition **only when no PNG matches**.
- **AI OCR keywords** — Comma-separated button words/phrases (longer phrases are checked first, e.g., `Allow once` before `Allow`).
- **Pause key / Stop key + `Apply`** — Enter new hotkey names (e.g., `f8`, `f9`, `esc`) and click **`Apply`**.

### Step 5 — Monitor Clicks in the Activity Log

<img src="assets/activity_log.png" alt="AutoTap Activity Log" width="600" />

Check the bottom-right **Activity Log** to see exactly what AutoTap is doing in real time:

- **`[PNG] Clicked ... [100%]`** (green) — Matched a saved PNG template and clicked it at `(x, y)`.
- **`[OCR] Clicked ... [AI text]`** (green) — Matched an OCR keyword when no PNG hit.
- **`Paused.` / `Resumed scanning.`** — Confirms hotkey or button toggles.
- **`Clear`** — Wipes old log lines anytime.

## Project Structure

```text
C:\AutoTap\
├── AutoTap.exe          # Standalone Windows app (gitignored; see Releases)
├── run.bat              # Launches AutoTap.exe directly
├── config.json          # Settings, OCR keywords, hotkeys & target order
├── templates/           # Saved button PNG images
├── assets/
│   ├── autotap.ico      # Custom app & system tray icon
│   ├── autotap.png      # README logo image
│   ├── architecture.svg # Visual pipeline diagram
│   ├── screenshot.png   # Full app overview screenshot
│   ├── controls.png     # Manual: Start / Pause / Stop / Tray
│   ├── targets.png      # Manual: Targets list & priority order
│   ├── add_target.png   # Manual: + Capture & + Import PNG
│   ├── settings.png     # Manual: Settings & AI OCR panel
│   └── activity_log.png # Manual: Live Activity Log
├── src/                 # Source code (only needed to edit or rebuild)
│   ├── autotap.py       # Dark-theme Tkinter GUI, click ripple, tray & hotkeys
│   ├── engine.py        # Hybrid OpenCV PNG + persistent OCR worker engine
│   ├── ocr_helper.ps1   # Windows Media OCR helper (one-shot & -Server mode)
│   └── requirements.txt # Source build dependencies
├── README.md            # Documentation & visual user manual
├── LICENSE              # CC BY-NC 4.0 (Non-Commercial)
└── .gitignore           # Excludes build/, dist/, *.spec, and AutoTap.exe
```

## Rebuild `AutoTap.exe` (Optional)

Requires Python 3.12 with `pip install -r src/requirements.txt` and `pyinstaller`:

```powershell
& "C:\Users\kanak\AppData\Local\Programs\Python\Python312\python.exe" -m PyInstaller --noconfirm --clean --onefile --windowed --name AutoTap --icon assets/autotap.ico --paths src --add-data "src/ocr_helper.ps1;." --add-data "assets/autotap.ico;assets" --hidden-import=keyboard --hidden-import=pystray --hidden-import=PIL._tkinter_finder src/autotap.py
```

Move `dist\AutoTap.exe` to `C:\AutoTap\AutoTap.exe` and remove `build/`, `dist/`, and `AutoTap.spec`.

## Verification Results (2026-12-27)

| Check | Result |
| --- | --- |
| Path resolution (`BASE_DIR`) | **PASS** — `C:\AutoTap` from both source and EXE |
| PNG match (Priority 1) | **PASS** — `proceed.png` score **`1.0000`** (`34.5 ms`) |
| Persistent AI OCR (Priority 2) | **PASS** — cold **`1115 ms`**, warm **`16 ms`** (~70× faster) |
| Reorder & self-window guard | **PASS** — priority persisted, self-clicks blocked |
| Standalone EXE | **PASS** — custom icon, tray mode, no terminal window |

## License

**Non-Commercial License (CC BY-NC 4.0)** — anyone may copy, share, use, and adapt AutoTap for non-commercial purposes with credit to `AutoTap`. **Selling, commercial use, and claiming copyright/ownership are not allowed.** See [`LICENSE`](LICENSE).
