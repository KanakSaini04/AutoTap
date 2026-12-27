import ctypes
import json
import re
import subprocess
import tempfile
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import cv2
import numpy as np
import pyautogui
from PIL import Image, ImageGrab

# Ensure sharp coordinates on high-DPI Windows displays
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    pass

pyautogui.FAILSAFE = True

import sys

if getattr(sys, "frozen", False):
    BASE_DIR = Path(sys.executable).resolve().parent
    BUNDLE_DIR = Path(getattr(sys, "_MEIPASS", BASE_DIR))
else:
    BASE_DIR = Path(__file__).resolve().parent
    BUNDLE_DIR = BASE_DIR

TEMPLATES_DIR = BASE_DIR / "templates"
CONFIG_PATH = BASE_DIR / "config.json"
OCR_HELPER_PATH = (
    BASE_DIR / "ocr_helper.ps1"
    if (BASE_DIR / "ocr_helper.ps1").exists()
    else BUNDLE_DIR / "ocr_helper.ps1"
)

CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

DEFAULT_CONFIG = {
    "confidence": 0.88,
    "interval": 1.0,
    "cooldown": 3.0,
    "inset": 5,
    "restore_cursor": True,
    "grayscale": False,
    "auto_start": True,
    "ocr_enabled": True,
    "ocr_interval": 2.5,
    "ocr_keywords": [
        "Proceed",
        "Allow",
        "Allow once",
        "Keep",
        "Continue",
        "Accept",
        "Always allow",
    ],
    "pause_key": "f8",
    "stop_key": "esc",
    "templates": {},
}


def load_config() -> dict:
    if CONFIG_PATH.exists():
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            merged = dict(DEFAULT_CONFIG)
            merged.update(data)
            merged["templates"] = dict(data.get("templates", {}))
            if isinstance(data.get("ocr_keywords"), list):
                merged["ocr_keywords"] = [str(k).strip() for k in data["ocr_keywords"] if str(k).strip()]
            return merged
        except Exception:
            pass
    return dict(DEFAULT_CONFIG, templates={}, ocr_keywords=list(DEFAULT_CONFIG["ocr_keywords"]))


def save_config(cfg: dict) -> None:
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)
    except Exception:
        pass


def pretty_label(filename: str) -> str:
    stem = Path(filename).stem.replace("_", " ").replace("-", " ").strip()
    return stem.title() if stem else filename


def _norm_token(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", text.lower())


@dataclass
class TemplateEntry:
    filename: str
    path: Path
    label: str
    enabled: bool = True
    clicks: int = 0
    bgr: Optional[np.ndarray] = None
    gray: Optional[np.ndarray] = None
    width: int = 0
    height: int = 0


def load_template_arrays(path: Path, inset: int) -> Tuple[np.ndarray, np.ndarray, int, int]:
    img = Image.open(path).convert("RGB")
    w, h = img.size
    if inset > 0 and w > 2 * inset + 8 and h > 2 * inset + 8:
        img = img.crop((inset, inset, w - inset, h - inset))
    rgb = np.array(img)
    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    th, tw = gray.shape[:2]
    return bgr, gray, tw, th


class AutoTapEngine:
    """Hybrid screen click engine: PNG templates first, offline AI OCR fallback."""

    def __init__(
        self,
        on_event: Optional[Callable[[str, dict], None]] = None,
        ignore_rect_provider: Optional[Callable[[], Optional[Tuple[int, int, int, int]]]] = None,
    ):
        TEMPLATES_DIR.mkdir(parents=True, exist_ok=True)
        self.on_event = on_event or (lambda event, payload: None)
        self.ignore_rect_provider = ignore_rect_provider
        self.config = load_config()
        self.lock = threading.RLock()

        self.templates: List[TemplateEntry] = []
        self.total_clicks = 0
        self.ocr_clicks = 0
        self.running = False
        self.paused = False
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._last_ocr_ts = 0.0

        self.reload_templates()

    def _emit(self, event: str, **payload) -> None:
        try:
            self.on_event(event, payload)
        except Exception:
            pass

    def get_status(self) -> str:
        if not self.running:
            return "STOPPED"
        return "PAUSED" if self.paused else "ACTIVE"

    def update_config(self, updates: dict, reload_images: bool = False) -> None:
        with self.lock:
            self.config.update(updates)
            save_config(self.config)
        if reload_images:
            self.reload_templates()

    def reload_templates(self) -> None:
        TEMPLATES_DIR.mkdir(parents=True, exist_ok=True)
        inset = int(self.config.get("inset", 5))
        saved_meta: Dict[str, dict] = self.config.get("templates", {})

        existing_clicks = {t.filename: t.clicks for t in self.templates}
        new_list: List[TemplateEntry] = []

        png_files = sorted(
            [p for p in TEMPLATES_DIR.iterdir() if p.is_file() and p.suffix.lower() == ".png"],
            key=lambda p: p.name.lower(),
        )
        file_map = {p.name: p for p in png_files}
        ordered_names = [n for n in saved_meta.keys() if n in file_map]
        ordered_names += [p.name for p in png_files if p.name not in saved_meta]

        updated_meta: Dict[str, dict] = {}
        for name in ordered_names:
            path = file_map[name]
            meta = saved_meta.get(name, {})
            label = meta.get("label") or pretty_label(name)
            enabled = bool(meta.get("enabled", True))
            updated_meta[name] = {"label": label, "enabled": enabled}
            try:
                bgr, gray, tw, th = load_template_arrays(path, inset)
                new_list.append(
                    TemplateEntry(
                        filename=name,
                        path=path,
                        label=label,
                        enabled=enabled,
                        clicks=existing_clicks.get(name, 0),
                        bgr=bgr,
                        gray=gray,
                        width=tw,
                        height=th,
                    )
                )
            except Exception as exc:
                self._emit("log", message=f"Failed to load {name}: {exc}", level="error")

        with self.lock:
            self.templates = new_list
            self.config["templates"] = updated_meta
            save_config(self.config)

        self._emit("templates_changed")

    def set_template_enabled(self, filename: str, enabled: bool) -> None:
        with self.lock:
            for item in self.templates:
                if item.filename == filename:
                    item.enabled = enabled
                    break
            self.config.setdefault("templates", {})
            if filename in self.config["templates"]:
                self.config["templates"][filename]["enabled"] = enabled
            else:
                self.config["templates"][filename] = {
                    "label": pretty_label(filename),
                    "enabled": enabled,
                }
            save_config(self.config)
        state = "enabled" if enabled else "disabled"
        self._emit("log", message=f"Target '{filename}' {state}.")

    def delete_template(self, filename: str) -> None:
        target = TEMPLATES_DIR / filename
        try:
            if target.exists():
                target.unlink()
        except Exception as exc:
            self._emit("log", message=f"Delete failed for {filename}: {exc}", level="error")
            return
        with self.lock:
            self.config.get("templates", {}).pop(filename, None)
            save_config(self.config)
        self.reload_templates()
        self._emit("log", message=f"Removed target '{filename}'.")

    def add_template_image(self, img: Image.Image, label: str) -> str:
        safe = "".join(c if c.isalnum() or c in ("_", "-") else "_" for c in label.strip().lower()).strip("_")
        if not safe:
            safe = f"button_{int(time.time())}"
        filename = f"{safe}.png"
        counter = 2
        while (TEMPLATES_DIR / filename).exists():
            filename = f"{safe}_{counter}.png"
            counter += 1
        dest = TEMPLATES_DIR / filename
        img.convert("RGB").save(dest, "PNG")
        with self.lock:
            self.config.setdefault("templates", {})[filename] = {
                "label": label.strip() or pretty_label(filename),
                "enabled": True,
            }
            save_config(self.config)
        self.reload_templates()
        self._emit("log", message=f"Added target '{filename}'.")
        return filename

    def start(self) -> None:
        if self.running:
            if self.paused:
                self.paused = False
                self._emit("status", status=self.get_status())
                self._emit("log", message="Resumed scanning.")
            return
        self._stop_event.clear()
        self.running = True
        self.paused = False
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()
        self._emit("status", status=self.get_status())
        self._emit("log", message="AutoTap ACTIVE — PNG priority + AI OCR fallback.")

    def pause_toggle(self) -> None:
        if not self.running:
            self.start()
            return
        self.paused = not self.paused
        self._emit("status", status=self.get_status())
        self._emit("log", message="Paused." if self.paused else "Resumed scanning.")

    def stop(self) -> None:
        if not self.running:
            return
        self._stop_event.set()
        self.running = False
        self.paused = False
        self._emit("status", status=self.get_status())
        self._emit("log", message="Stopped.")

    def _capture_screen(self) -> Tuple[Image.Image, np.ndarray, np.ndarray]:
        shot = ImageGrab.grab(all_screens=False).convert("RGB")
        rgb = np.array(shot)
        bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        return shot, bgr, gray

    def _is_in_ignore_rect(self, x: int, y: int) -> bool:
        if not self.ignore_rect_provider:
            return False
        rect = self.ignore_rect_provider()
        if not rect:
            return False
        x1, y1, x2, y2 = rect
        return x1 <= x <= x2 and y1 <= y <= y2

    def _run_ocr_match(self, shot: Image.Image, keywords: List[str]) -> Optional[Tuple[str, int, int]]:
        if not OCR_HELPER_PATH.exists() or not keywords:
            return None

        tmp_path = None
        try:
            with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tf:
                tmp_path = Path(tf.name)
            shot.save(tmp_path, "PNG")

            proc = subprocess.run(
                [
                    "powershell",
                    "-NoProfile",
                    "-ExecutionPolicy",
                    "Bypass",
                    "-File",
                    str(OCR_HELPER_PATH),
                    "-ImagePath",
                    str(tmp_path),
                ],
                capture_output=True,
                text=True,
                timeout=8,
                creationflags=CREATE_NO_WINDOW,
            )
            if proc.returncode != 0 or not proc.stdout.strip():
                return None

            raw = json.loads(proc.stdout.strip())
            if isinstance(raw, dict):
                lines = [raw]
            elif isinstance(raw, list):
                lines = raw
            else:
                return None
        except Exception:
            return None
        finally:
            if tmp_path and tmp_path.exists():
                try:
                    tmp_path.unlink()
                except Exception:
                    pass

        # Sort longer phrases first so "Allow once" beats "Allow"
        kw_tokens = []
        for kw in sorted(keywords, key=lambda s: (-len(s.split()), -len(s))):
            toks = [_norm_token(t) for t in kw.split() if _norm_token(t)]
            if toks:
                kw_tokens.append((kw, toks))

        for kw, toks in kw_tokens:
            klen = len(toks)
            for line in lines:
                words = line.get("words") or []
                norm_words = [_norm_token(w.get("t", "")) for w in words]
                if len(norm_words) < klen:
                    continue
                for i in range(len(norm_words) - klen + 1):
                    if norm_words[i : i + klen] == toks:
                        span = words[i : i + klen]
                        x1 = min(w["x"] for w in span)
                        y1 = min(w["y"] for w in span)
                        x2 = max(w["x"] + w["w"] for w in span)
                        y2 = max(w["y"] + w["h"] for w in span)
                        cx = (x1 + x2) // 2
                        cy = (y1 + y2) // 2
                        if not self._is_in_ignore_rect(cx, cy):
                            return kw, cx, cy
        return None

    def _perform_click(self, x: int, y: int, restore_cursor: bool) -> bool:
        try:
            old_pos = pyautogui.position()
            pyautogui.click(x, y)
            if restore_cursor:
                pyautogui.moveTo(old_pos)
            return True
        except pyautogui.FailSafeException:
            self._emit("log", message="Fail-safe triggered (mouse in corner). Stopping.", level="error")
            self.stop()
            return False
        except Exception as exc:
            self._emit("log", message=f"Click error: {exc}", level="error")
            return False

    def _run_loop(self) -> None:
        while not self._stop_event.is_set():
            if self.paused:
                self._stop_event.wait(0.25)
                continue

            with self.lock:
                confidence = float(self.config.get("confidence", 0.88))
                interval = max(0.15, float(self.config.get("interval", 1.0)))
                cooldown = max(0.2, float(self.config.get("cooldown", 3.0)))
                restore_cursor = bool(self.config.get("restore_cursor", True))
                use_gray = bool(self.config.get("grayscale", False))
                ocr_enabled = bool(self.config.get("ocr_enabled", True))
                ocr_interval = max(1.0, float(self.config.get("ocr_interval", 2.5)))
                ocr_keywords = list(self.config.get("ocr_keywords", []))
                active_items = [t for t in self.templates if t.enabled and t.bgr is not None]

            if not active_items and not (ocr_enabled and ocr_keywords):
                self._stop_event.wait(interval)
                continue

            try:
                shot, screen_bgr, screen_gray = self._capture_screen()
            except Exception as exc:
                self._emit("log", message=f"Screen grab error: {exc}", level="error")
                self._stop_event.wait(interval)
                continue

            clicked = False
            sh, sw = screen_gray.shape[:2]

            # Priority 1: Exact PNG template matching
            for item in active_items:
                if self._stop_event.is_set() or self.paused:
                    break
                tpl = item.gray if use_gray else item.bgr
                scr = screen_gray if use_gray else screen_bgr
                if tpl is None or item.height > sh or item.width > sw:
                    continue

                try:
                    res = cv2.matchTemplate(scr, tpl, cv2.TM_CCOEFF_NORMED)
                    _, max_val, _, max_loc = cv2.minMaxLoc(res)
                except Exception as exc:
                    self._emit("log", message=f"Match error ({item.filename}): {exc}", level="error")
                    continue

                if max_val >= confidence:
                    x = max_loc[0] + item.width // 2
                    y = max_loc[1] + item.height // 2
                    if self._is_in_ignore_rect(x, y):
                        continue
                    if not self._perform_click(x, y, restore_cursor):
                        if not self.running:
                            return
                        continue

                    with self.lock:
                        item.clicks += 1
                        self.total_clicks += 1
                        count = self.total_clicks
                    self._emit(
                        "click",
                        source="PNG",
                        filename=item.filename,
                        label=item.label,
                        x=x,
                        y=y,
                        score=float(max_val),
                        total=count,
                        item_clicks=item.clicks,
                    )
                    clicked = True
                    break

            # Priority 2: Offline AI OCR fallback (only if no PNG matched)
            if not clicked and not self._stop_event.is_set() and not self.paused and ocr_enabled and ocr_keywords:
                now = time.monotonic()
                if now - self._last_ocr_ts >= ocr_interval:
                    self._last_ocr_ts = now
                    match = self._run_ocr_match(shot, ocr_keywords)
                    if match:
                        kw, cx, cy = match
                        if self._perform_click(cx, cy, restore_cursor):
                            with self.lock:
                                self.ocr_clicks += 1
                                self.total_clicks += 1
                                count = self.total_clicks
                            self._emit(
                                "click",
                                source="OCR",
                                filename=None,
                                label=kw,
                                x=cx,
                                y=cy,
                                score=1.0,
                                total=count,
                                item_clicks=self.ocr_clicks,
                            )
                            clicked = True
                        elif not self.running:
                            return

            if clicked:
                self._stop_event.wait(cooldown)
            else:
                self._stop_event.wait(interval)
