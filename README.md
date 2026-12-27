# AutoTap

Desktop auto-clicker for Windows with **Hybrid Detection**: exact **PNG template matching first**, followed by **offline Windows AI OCR text fallback** when no PNG matches.

## Quick Start (No Python Needed)

1. Double-click **`AutoTap.exe`** (or **`run.bat`**).
2. No Python install required and **no terminal window** opens.
3. AutoTap opens in **`ACTIVE`** mode (changeable via **Start active** in Settings).
4. Use **Hotkeys** anytime:
   - **`F8`** — Pause / Resume
   - **`ESC`** — Stop
   - **Move mouse to top-left corner** — Emergency fail-safe stop

## How Hybrid Mode Works

On every scan tick:

1. **Priority 1 — PNG Match (`[PNG]`)**: Captures one screenshot and checks all enabled images in `templates/` with OpenCV (`cv2.matchTemplate`). If matched at or above **Confidence**, it clicks immediately and skips OCR.
2. **Priority 2 — Offline AI OCR (`[OCR]`)**: Runs only when **no PNG matched** and **AI OCR fallback** is enabled. Uses Windows' built-in `Windows.Media.Ocr.OcrEngine` (100% offline, zero downloads) via `ocr_helper.ps1` to find configured keywords.
3. **Self-Window Protection**: AutoTap ignores clicks inside its own window rectangle so it never clicks its own labels or log text.

## Project Structure

```
C:\AutoTap\
├── AutoTap.exe          # Standalone app (no Python, no terminal window)
├── run.bat              # Launches AutoTap.exe directly
├── config.json          # Saved settings, OCR keywords, and per-target toggles
├── templates/           # Saved button PNG images (6 targets)
├── src/                 # Source code (only needed to edit or rebuild)
│   ├── autotap.py       # Dark-theme Tkinter GUI & hotkey controller
│   ├── engine.py        # Hybrid OpenCV PNG + Windows OCR engine
│   ├── ocr_helper.ps1   # Offline Windows Media OCR helper (bundled inside EXE)
│   └── requirements.txt # Source build dependencies
├── README.md            # Documentation
├── LICENSE              # MIT License
└── .gitignore           # Git ignore rules
```

## Requirements

- **To run `AutoTap.exe`**: Windows 10/11 (English `en-US` OCR built-in). **No Python required.**
- **To rebuild from source**: Python 3.12 + `pip install -r src/requirements.txt` + `pyinstaller`.

## Controls & Settings

### Targets Panel (Left)
- **Checkbox**: Turn any button on or off live.
- **Number Badge**: Click count per target for the current session.
- **`+ Capture`**: Fullscreen drag-to-select tool to grab a new button directly from screen.
- **`+ Import PNG`**: Add an existing `.png` file as a target.
- **`Folder`**: Opens `templates/`.
- **`✕`**: Removes a target PNG from `templates/` and `config.json`.

### Settings Panel (Right)
- **Confidence (`0.60–0.99`, default `0.88`)**: Lower if buttons are missed; raise if wrong areas are clicked.
- **Scan (`s`, default `1.0`)**: Time between scans when nothing matches.
- **Cooldown (`s`, default `3.0`)**: Wait after each click to avoid double-clicking.
- **Inset (`px`, default `5`)**: Pixels trimmed from each template edge to ignore rounded corners/borders.
- **Restore cursor**: Returns your mouse pointer to where it was after clicking.
- **Grayscale**: Matches brightness/shapes instead of colors (helpful across light/dark themes).
- **Start active**: Begins scanning immediately on launch.
- **AI OCR fallback**: Enables Priority 2 offline text recognition when no PNG matches.
- **AI OCR keywords**: Comma-separated button words/phrases (longer phrases are checked first, e.g., `Allow once` before `Allow`). Default:
  `Proceed, Allow, Allow once, Keep, Continue, Accept, Always allow`

## Default Templates

| File | Label | Notes |
| --- | --- | --- |
| `proceed.png` | Proceed | 97×40 px |
| `allow.png` | Allow | 86×37 px |
| `keep.png` | Keep | 102×38 px |
| `scroll.png` | Scroll | 160×37 px |
| `show.png` | Show | 165×22 px |
| `a.png` | A | 47×43 px (icon) |

## Rebuild `AutoTap.exe` (Optional)

If you edit files inside `src/`:

```powershell
& "C:\Users\kanak\AppData\Local\Programs\Python\Python312\python.exe" -m PyInstaller --noconfirm --clean --onefile --windowed --name AutoTap --paths src --add-data "src/ocr_helper.ps1;." --hidden-import=keyboard --hidden-import=PIL._tkinter_finder src/autotap.py
```

Move `dist\AutoTap.exe` to `C:\AutoTap\AutoTap.exe` and delete `build/`, `dist/`, and `AutoTap.spec`. Note: `config.json` and `templates/` always save beside `AutoTap.exe`.

## Verification Test Results (2026-12-27)

- **Standalone EXE**: PASS — `AutoTap.exe` (**72.2 MB**), running cleanly with no terminal window.
- **Config & Templates**: PASS — loaded all 6 templates (`proceed.png`, `allow.png`, `keep.png`, `scroll.png`, `show.png`, `a.png`), `BASE_DIR=C:\AutoTap`, `OCR_HELPER=True`.
- **PNG Match (Priority 1)**: PASS — `proceed.png` matched at exact center `(228, 140)` with score **`1.0000`** in **`71.8 ms`**.
- **AI OCR Fallback (Priority 2)**: PASS — `proceed.png` matched **`Proceed`** at `(88, 60)` in **`1166 ms`** (earlier full-set check also read `Keep All`, `Scroll to bottom v`, `Show Conversation`; `allow.png` and `a.png` rely on PNG Priority 1).
- **Self-Window Ignore Guard**: PASS — blocked click inside ignore bounds `(0, 0, 200, 200)`.

## Troubleshooting

- **Button not clicked**: Lower **Confidence** (e.g., `0.80`), enable **Grayscale**, or re-capture the button with **`+ Capture`**.
- **Wrong clicks**: Raise **Confidence** (`0.92+`) or disable the matching target checkbox.
- **OCR clicks unwanted text**: Remove broad words from **AI OCR keywords** or use more specific phrases (e.g., `Keep All`, `Allow once`).
- **GUI doesn't launch**: Run `C:\Users\kanak\AppData\Local\Programs\Python\Python312\python.exe src\autotap.py` in a terminal to see errors.

## License

MIT License — see [`LICENSE`](LICENSE).
