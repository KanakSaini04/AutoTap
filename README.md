# AutoTap

Desktop auto-clicker for Windows with **Hybrid Detection**: exact **PNG template matching first**, followed by a **persistent offline Windows AI OCR worker** when no PNG matches.

## Quick Start (No Python Needed)

1. Double-click **`AutoTap.exe`** (or **`run.bat`**).
2. No Python install required and **no terminal window** opens.
3. AutoTap opens in **`ACTIVE`** mode (changeable via **Start active** in Settings).
4. Default hotkeys (customizable in the GUI):
   - **`F8`** — Pause / Resume
   - **`ESC`** — Stop
   - **Move mouse to top-left corner** — Emergency fail-safe stop

## How Hybrid Mode Works

1. **Priority 1 — PNG Match (`[PNG]`)**: Captures one screenshot (primary or all monitors) and checks enabled images in `templates/` in priority order (`▲` / `▼`) using OpenCV (`cv2.matchTemplate`). Supports per-target confidence overrides.
2. **Priority 2 — Persistent Offline AI OCR (`[OCR]`)**: Runs only when **no PNG matched**. Uses one persistent hidden Windows `OcrEngine` worker (`ocr_helper.ps1 -Server`) — **~16 ms warm scans** with zero downloads.
3. **Self-Window Protection**: AutoTap ignores clicks inside its own window rectangle.

## Project Structure

```
C:\AutoTap\
├── AutoTap.exe          # Standalone app (gitignored; distribute via Releases)
├── run.bat              # Launches AutoTap.exe directly
├── config.json          # Settings, OCR keywords, hotkeys & target order/overrides
├── templates/           # Saved button PNG images (6 targets)
├── assets/
│   └── autotap.ico      # Custom app & system tray icon
├── src/                 # Source code (only needed to edit or rebuild)
│   ├── autotap.py       # Dark-theme Tkinter GUI, click ripple, tray & hotkey editor
│   ├── engine.py        # Hybrid OpenCV PNG + persistent OCR worker engine
│   ├── ocr_helper.ps1   # Windows Media OCR helper (one-shot & -Server mode)
│   └── requirements.txt # Source build dependencies
├── README.md            # Documentation
├── LICENSE              # CC BY-NC 4.0 (Non-Commercial)
└── .gitignore           # Excludes build/, dist/, *.spec, and AutoTap.exe
```

## Key Features

- **Priority Reordering**: `▲` / `▼` buttons beside each target control scan order.
- **Per-Target Confidence**: Leave blank to use the global slider, or enter e.g. `0.94` for an icon / `0.82` for text.
- **Live Test Match**: `Test` button checks match `%` and `(x, y)` coordinates **without clicking**.
- **Click Ripple Overlay**: Brief translucent circle shows exactly where AutoTap clicked.
- **Multi-Monitor Support**: Toggle **Multi-monitor** to scan all connected screens (with virtual desktop offset support).
- **Custom Hotkeys**: Edit **Pause key** and **Stop key** right in the Settings panel and click **Apply**.
- **System Tray & Custom Icon**: Click **Tray** to minimize to the Windows tray (menu: Show AutoTap, Pause / Resume, Stop, Exit).

## Rebuild `AutoTap.exe` (Optional)

```powershell
& "C:\Users\kanak\AppData\Local\Programs\Python\Python312\python.exe" -m PyInstaller --noconfirm --clean --onefile --windowed --name AutoTap --icon assets/autotap.ico --paths src --add-data "src/ocr_helper.ps1;." --add-data "assets/autotap.ico;assets" --hidden-import=keyboard --hidden-import=pystray --hidden-import=PIL._tkinter_finder src/autotap.py
```

Move `dist\AutoTap.exe` to `C:\AutoTap\AutoTap.exe` and delete `build/`, `dist/`, and `AutoTap.spec`.

## Verification Test Results (2026-12-27)

- **Path Resolution Fix**: PASS — `BASE_DIR=C:\AutoTap` from both source (`src/autotap.py`) and frozen `AutoTap.exe`.
- **PNG Match (Priority 1)**: PASS — `proceed.png` score **`1.0000`** in **`34.5 ms`**.
- **Persistent AI OCR Worker (Priority 2)**: PASS — cold start **`1115 ms`**, warm persistent scan **`16 ms`** (~70× faster).
- **Reorder + Self-Window Guard**: PASS — priority reordering persisted and self-window clicks blocked.
- **Standalone EXE**: PASS — rebuilt cleanly, launched with no terminal window (`AutoTap.exe` gitignored for GitHub).

## License

Non-Commercial License (CC BY-NC 4.0) — free to copy and use, **no selling** and **no copyright/ownership claims**. See [`LICENSE`](LICENSE).
