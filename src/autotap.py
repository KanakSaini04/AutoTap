import os
import queue
import threading
import time
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

import keyboard
from PIL import Image, ImageGrab, ImageTk

try:
    import pystray
except ImportError:
    pystray = None

from engine import AutoTapEngine, BASE_DIR, BUNDLE_DIR, TEMPLATES_DIR, pretty_label


def _resolve_icon_path() -> Path:
    for candidate in (BASE_DIR / "assets" / "autotap.ico", BUNDLE_DIR / "assets" / "autotap.ico"):
        if candidate.exists():
            return candidate
    return BASE_DIR / "assets" / "autotap.ico"


ICON_PATH = _resolve_icon_path()

# Palette (modern dark studio theme)
BG = "#0F1117"
CARD = "#171A23"
CARD_ALT = "#1E222E"
BORDER = "#2A2F3D"
TEXT = "#F1F5F9"
MUTED = "#94A3B8"
ACCENT = "#3B82F6"
ACCENT_HOVER = "#2563EB"
GREEN = "#22C55E"
AMBER = "#F59E0B"
RED = "#EF4444"
LOG_BG = "#0B0D12"


class ClickRipple(tk.Toplevel):
    """Brief visual ripple overlay showing where AutoTap clicked."""

    def __init__(self, master, x: int, y: int, color: str = GREEN):
        super().__init__(master)
        size = 64
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        try:
            self.attributes("-transparentcolor", "#010203")
        except Exception:
            pass
        self.attributes("-alpha", 0.85)
        self.configure(bg="#010203")
        self.geometry(f"{size}x{size}+{x - size // 2}+{y - size // 2}")

        canvas = tk.Canvas(self, width=size, height=size, bg="#010203", highlightthickness=0)
        canvas.pack()
        self._canvas = canvas
        self._color = color
        self._step = 0
        self._size = size
        self._animate()

    def _animate(self):
        self._canvas.delete("all")
        r = 6 + self._step * 4
        c = self._size // 2
        width = max(1, 4 - self._step // 2)
        self._canvas.create_oval(c - r, c - r, c + r, c + r, outline=self._color, width=width)
        self._step += 1
        if self._step < 6:
            self.attributes("-alpha", max(0.15, 0.85 - self._step * 0.13))
            self.after(45, self._animate)
        else:
            self.destroy()


class ScreenSnipper(tk.Toplevel):
    """Fullscreen translucent drag-to-select overlay for capturing button images."""

    def __init__(self, master, on_captured):
        super().__init__(master)
        self.on_captured = on_captured
        self.start_x = None
        self.start_y = None
        self.rect = None

        self.attributes("-fullscreen", True)
        self.attributes("-topmost", True)
        self.attributes("-alpha", 0.28)
        self.configure(bg="#000000", cursor="cross")

        self.canvas = tk.Canvas(self, bg="#000000", highlightthickness=0, cursor="cross")
        self.canvas.pack(fill=tk.BOTH, expand=True)

        self.canvas.create_text(
            self.winfo_screenwidth() // 2,
            40,
            text="Drag around a button to capture  •  Press ESC to cancel",
            fill="#FFFFFF",
            font=("Segoe UI", 14, "bold"),
        )

        self.canvas.bind("<ButtonPress-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.bind("<Escape>", lambda e: self.destroy())

    def _on_press(self, event):
        self.start_x = event.x_root
        self.start_y = event.y_root
        if self.rect:
            self.canvas.delete(self.rect)
        self.rect = self.canvas.create_rectangle(
            event.x, event.y, event.x, event.y, outline="#38BDF8", width=2, fill="#38BDF8", stipple="gray25"
        )

    def _on_drag(self, event):
        if self.rect and self.start_x is not None:
            sx = self.start_x - self.winfo_rootx()
            sy = self.start_y - self.winfo_rooty()
            self.canvas.coords(self.rect, sx, sy, event.x, event.y)

    def _on_release(self, event):
        if self.start_x is None:
            self.destroy()
            return
        x1 = min(self.start_x, event.x_root)
        y1 = min(self.start_y, event.y_root)
        x2 = max(self.start_x, event.x_root)
        y2 = max(self.start_y, event.y_root)
        self.withdraw()
        self.update()
        time.sleep(0.15)
        self.destroy()

        if (x2 - x1) < 12 or (y2 - y1) < 12:
            return
        try:
            img = ImageGrab.grab(bbox=(x1, y1, x2, y2), all_screens=True)
            self.on_captured(img)
        except Exception as exc:
            messagebox.showerror("Capture Failed", str(exc))


class AutoTapApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("AutoTap — Smart Screen Auto-Clicker")
        self.root.geometry("980x680")
        self.root.minsize(860, 580)
        self.root.configure(bg=BG)
        if ICON_PATH.exists():
            try:
                self.root.iconbitmap(str(ICON_PATH))
            except Exception:
                pass

        self.events: "queue.Queue[tuple]" = queue.Queue()
        self._thumbs = {}
        self._item_count_labels = {}
        self._self_rect = None
        self._tray_icon = None

        self.engine = AutoTapEngine(
            on_event=self._enqueue_event,
            ignore_rect_provider=lambda: self._self_rect,
        )
        self.root.bind("<Configure>", lambda e: self._update_self_rect())

        self._build_styles()
        self._build_ui()
        self._render_templates()
        self._update_status_ui(self.engine.get_status())
        self._bind_hotkeys()
        self._start_tray()

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.after(80, self._process_events)

        if self.engine.config.get("auto_start", True):
            self.root.after(200, self.engine.start)
        else:
            self._append_log("Ready. Press Start or hotkey to begin.")

    def _enqueue_event(self, event: str, payload: dict):
        self.events.put((event, payload))

    def _build_styles(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Dark.Vertical.TScrollbar", background=CARD_ALT, troughcolor=CARD, bordercolor=CARD, arrowcolor=MUTED)

    def _make_btn(self, parent, text, cmd, bg=CARD_ALT, fg=TEXT, hover=None, pad=(12, 6), font=("Segoe UI", 9, "bold")):
        btn = tk.Button(
            parent,
            text=text,
            command=cmd,
            bg=bg,
            fg=fg,
            activebackground=hover or bg,
            activeforeground=fg,
            relief=tk.FLAT,
            bd=0,
            padx=pad[0],
            pady=pad[1],
            font=font,
            cursor="hand2",
        )
        if hover:
            btn.bind("<Enter>", lambda e: btn.configure(bg=hover))
            btn.bind("<Leave>", lambda e: btn.configure(bg=bg))
        return btn

    def _build_ui(self):
        # Header bar
        header = tk.Frame(self.root, bg=CARD, height=64, highlightbackground=BORDER, highlightthickness=1)
        header.pack(fill=tk.X, padx=14, pady=(14, 10))
        header.pack_propagate(False)

        left_hdr = tk.Frame(header, bg=CARD)
        left_hdr.pack(side=tk.LEFT, padx=16)
        tk.Label(left_hdr, text="AutoTap", bg=CARD, fg=TEXT, font=("Segoe UI", 16, "bold")).pack(side=tk.LEFT)
        self.status_badge = tk.Label(left_hdr, text="STOPPED", bg=BORDER, fg=TEXT, font=("Segoe UI", 8, "bold"), padx=10, pady=3)
        self.status_badge.pack(side=tk.LEFT, padx=(12, 0))
        self.total_label = tk.Label(left_hdr, text="Clicks: 0", bg=CARD, fg=MUTED, font=("Segoe UI", 10))
        self.total_label.pack(side=tk.LEFT, padx=(16, 0))

        right_hdr = tk.Frame(header, bg=CARD)
        right_hdr.pack(side=tk.RIGHT, padx=14)
        self._make_btn(right_hdr, "▶ Start", self.engine.start, bg=GREEN, fg="#052E16", hover="#16A34A", pad=(12, 7)).pack(side=tk.LEFT, padx=4)
        self._make_btn(right_hdr, "⏸ Pause", self.engine.pause_toggle, bg=AMBER, fg="#451A03", hover="#D97706", pad=(12, 7)).pack(side=tk.LEFT, padx=4)
        self._make_btn(right_hdr, "■ Stop", self.engine.stop, bg=RED, fg="#FFFFFF", hover="#DC2626", pad=(12, 7)).pack(side=tk.LEFT, padx=4)
        self._make_btn(right_hdr, "Tray", self._hide_to_tray, bg=CARD_ALT, fg=MUTED, hover=BORDER, pad=(10, 7)).pack(side=tk.LEFT, padx=(6, 0))

        # Main split body
        body = tk.Frame(self.root, bg=BG)
        body.pack(fill=tk.BOTH, expand=True, padx=14, pady=(0, 14))
        body.columnconfigure(0, weight=6)
        body.columnconfigure(1, weight=5)
        body.rowconfigure(0, weight=1)

        # Left Panel: Targets
        left_card = tk.Frame(body, bg=CARD, highlightbackground=BORDER, highlightthickness=1)
        left_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        t_hdr = tk.Frame(left_card, bg=CARD)
        t_hdr.pack(fill=tk.X, padx=14, pady=(12, 6))
        tk.Label(t_hdr, text="Targets (Priority Order)", bg=CARD, fg=TEXT, font=("Segoe UI", 12, "bold")).pack(side=tk.LEFT)
        self.target_count_label = tk.Label(t_hdr, text="0", bg=CARD, fg=MUTED, font=("Segoe UI", 10))
        self.target_count_label.pack(side=tk.RIGHT)

        list_wrap = tk.Frame(left_card, bg=CARD)
        list_wrap.pack(fill=tk.BOTH, expand=True, padx=10)

        self.canvas = tk.Canvas(list_wrap, bg=CARD, highlightthickness=0)
        self.scrollbar = ttk.Scrollbar(list_wrap, orient="vertical", command=self.canvas.yview, style="Dark.Vertical.TScrollbar")
        self.items_frame = tk.Frame(self.canvas, bg=CARD)
        self.items_frame.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas_win = self.canvas.create_window((0, 0), window=self.items_frame, anchor="nw")
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self.canvas_win, width=e.width))
        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        t_actions = tk.Frame(left_card, bg=CARD)
        t_actions.pack(fill=tk.X, padx=12, pady=12)
        self._make_btn(t_actions, "+ Capture", self._capture_new_button, bg=ACCENT, fg="#FFFFFF", hover=ACCENT_HOVER, pad=(12, 6)).pack(side=tk.LEFT, padx=(0, 6))
        self._make_btn(t_actions, "+ Import PNG", self._import_png, bg=CARD_ALT, fg=TEXT, hover=BORDER, pad=(10, 6)).pack(side=tk.LEFT, padx=(0, 6))
        self._make_btn(t_actions, "Folder", self._open_templates_folder, bg=CARD_ALT, fg=MUTED, hover=BORDER, pad=(10, 6)).pack(side=tk.RIGHT)

        # Right Column: Settings + Live Log
        right_col = tk.Frame(body, bg=BG)
        right_col.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        right_col.rowconfigure(0, weight=0)
        right_col.rowconfigure(1, weight=1)
        right_col.columnconfigure(0, weight=1)

        cfg_card = tk.Frame(right_col, bg=CARD, highlightbackground=BORDER, highlightthickness=1)
        cfg_card.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        tk.Label(cfg_card, text="Settings", bg=CARD, fg=TEXT, font=("Segoe UI", 12, "bold")).pack(anchor="w", padx=14, pady=(10, 4))

        cfg = self.engine.config

        # Global confidence slider
        grid = tk.Frame(cfg_card, bg=CARD)
        grid.pack(fill=tk.X, padx=14, pady=(0, 6))
        grid.columnconfigure(1, weight=1)
        self.conf_var = tk.DoubleVar(value=float(cfg.get("confidence", 0.88)))
        self.conf_val_lbl = tk.Label(grid, text=f"{self.conf_var.get():.2f}", bg=CARD, fg=TEXT, width=5, font=("Segoe UI", 9, "bold"))
        tk.Label(grid, text="Global Conf", bg=CARD, fg=MUTED, font=("Segoe UI", 9)).grid(row=0, column=0, sticky="w", pady=2)
        tk.Scale(
            grid,
            from_=0.60,
            to=0.99,
            resolution=0.01,
            orient=tk.HORIZONTAL,
            variable=self.conf_var,
            showvalue=False,
            bg=CARD,
            fg=TEXT,
            troughcolor=CARD_ALT,
            highlightthickness=0,
            activebackground=ACCENT,
            command=lambda v: self._on_conf_change(float(v)),
        ).grid(row=0, column=1, sticky="ew", padx=8)
        self.conf_val_lbl.grid(row=0, column=2, sticky="e")

        # Numeric row
        nums = tk.Frame(cfg_card, bg=CARD)
        nums.pack(fill=tk.X, padx=14, pady=(0, 6))
        self.interval_var = tk.StringVar(value=str(cfg.get("interval", 1.0)))
        self.cooldown_var = tk.StringVar(value=str(cfg.get("cooldown", 3.0)))
        self.inset_var = tk.StringVar(value=str(cfg.get("inset", 5)))
        for idx, (label_text, var) in enumerate([
            ("Scan (s)", self.interval_var),
            ("Cooldown (s)", self.cooldown_var),
            ("Inset (px)", self.inset_var),
        ]):
            box = tk.Frame(nums, bg=CARD)
            box.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0 if idx == 0 else 8, 0))
            tk.Label(box, text=label_text, bg=CARD, fg=MUTED, font=("Segoe UI", 8)).pack(anchor="w")
            entry = tk.Entry(box, textvariable=var, bg=CARD_ALT, fg=TEXT, insertbackground=TEXT, relief=tk.FLAT, font=("Segoe UI", 9))
            entry.pack(fill=tk.X, ipady=3, pady=(1, 0))
            entry.bind("<FocusOut>", lambda e: self._apply_numeric_settings())
            entry.bind("<Return>", lambda e: self._apply_numeric_settings())

        # Checkboxes (2 compact rows)
        self.restore_var = tk.BooleanVar(value=bool(cfg.get("restore_cursor", True)))
        self.gray_var = tk.BooleanVar(value=bool(cfg.get("grayscale", False)))
        self.autostart_var = tk.BooleanVar(value=bool(cfg.get("auto_start", True)))
        self.all_screens_var = tk.BooleanVar(value=bool(cfg.get("all_screens", False)))
        self.ripple_var = tk.BooleanVar(value=bool(cfg.get("click_ripple", True)))
        self.ocr_var = tk.BooleanVar(value=bool(cfg.get("ocr_enabled", True)))

        c1 = tk.Frame(cfg_card, bg=CARD)
        c1.pack(fill=tk.X, padx=14, pady=(2, 0))
        c2 = tk.Frame(cfg_card, bg=CARD)
        c2.pack(fill=tk.X, padx=14, pady=(0, 6))

        for parent, items in [
            (c1, [("Restore cursor", self.restore_var), ("Grayscale", self.gray_var), ("Start active", self.autostart_var)]),
            (c2, [("Multi-monitor", self.all_screens_var), ("Click ripple", self.ripple_var), ("AI OCR fallback", self.ocr_var)]),
        ]:
            for text, var in items:
                tk.Checkbutton(
                    parent,
                    text=text,
                    variable=var,
                    command=self._apply_bool_settings,
                    bg=CARD,
                    fg=TEXT,
                    selectcolor=CARD_ALT,
                    activebackground=CARD,
                    activeforeground=TEXT,
                    font=("Segoe UI", 8),
                ).pack(side=tk.LEFT, padx=(0, 10))

        # AI OCR keywords
        ocr_row = tk.Frame(cfg_card, bg=CARD)
        ocr_row.pack(fill=tk.X, padx=14, pady=(0, 6))
        tk.Label(ocr_row, text="AI OCR keywords (comma-separated, runs only if no PNG matches)", bg=CARD, fg=MUTED, font=("Segoe UI", 8)).pack(anchor="w")
        self.ocr_kw_var = tk.StringVar(value=", ".join(cfg.get("ocr_keywords", [])))
        ocr_entry = tk.Entry(ocr_row, textvariable=self.ocr_kw_var, bg=CARD_ALT, fg=TEXT, insertbackground=TEXT, relief=tk.FLAT, font=("Segoe UI", 9))
        ocr_entry.pack(fill=tk.X, ipady=3, pady=(1, 0))
        ocr_entry.bind("<FocusOut>", lambda e: self._apply_ocr_keywords())
        ocr_entry.bind("<Return>", lambda e: self._apply_ocr_keywords())

        # Custom hotkeys row
        hk_row = tk.Frame(cfg_card, bg=CARD_ALT)
        hk_row.pack(fill=tk.X)
        hk_inner = tk.Frame(hk_row, bg=CARD_ALT)
        hk_inner.pack(pady=6, padx=12, fill=tk.X)
        self.pause_hk_var = tk.StringVar(value=cfg.get("pause_key", "f8"))
        self.stop_hk_var = tk.StringVar(value=cfg.get("stop_key", "esc"))
        tk.Label(hk_inner, text="Pause key:", bg=CARD_ALT, fg=MUTED, font=("Segoe UI", 8)).pack(side=tk.LEFT)
        e_p = tk.Entry(hk_inner, textvariable=self.pause_hk_var, width=8, bg=CARD, fg=TEXT, insertbackground=TEXT, relief=tk.FLAT, font=("Segoe UI", 8, "bold"))
        e_p.pack(side=tk.LEFT, padx=(4, 10), ipady=2)
        tk.Label(hk_inner, text="Stop key:", bg=CARD_ALT, fg=MUTED, font=("Segoe UI", 8)).pack(side=tk.LEFT)
        e_s = tk.Entry(hk_inner, textvariable=self.stop_hk_var, width=8, bg=CARD, fg=TEXT, insertbackground=TEXT, relief=tk.FLAT, font=("Segoe UI", 8, "bold"))
        e_s.pack(side=tk.LEFT, padx=(4, 10), ipady=2)
        self._make_btn(hk_inner, "Apply", self._apply_hotkeys, bg=ACCENT, fg="#FFFFFF", hover=ACCENT_HOVER, pad=(8, 2), font=("Segoe UI", 8, "bold")).pack(side=tk.LEFT)
        tk.Label(hk_inner, text="Corner = Fail-Safe", bg=CARD_ALT, fg=MUTED, font=("Segoe UI", 8)).pack(side=tk.RIGHT)

        # Log card
        log_card = tk.Frame(right_col, bg=CARD, highlightbackground=BORDER, highlightthickness=1)
        log_card.grid(row=1, column=0, sticky="nsew")
        l_hdr = tk.Frame(log_card, bg=CARD)
        l_hdr.pack(fill=tk.X, padx=14, pady=(10, 6))
        tk.Label(l_hdr, text="Activity Log", bg=CARD, fg=TEXT, font=("Segoe UI", 12, "bold")).pack(side=tk.LEFT)
        self._make_btn(l_hdr, "Clear", self._clear_log, bg=CARD_ALT, fg=MUTED, hover=BORDER, pad=(8, 3), font=("Segoe UI", 8)).pack(side=tk.RIGHT)

        self.log_text = tk.Text(
            log_card,
            bg=LOG_BG,
            fg="#CBD5E1",
            font=("Consolas", 9),
            relief=tk.FLAT,
            state=tk.DISABLED,
            wrap=tk.WORD,
            padx=10,
            pady=8,
        )
        self.log_text.pack(fill=tk.BOTH, expand=True, padx=12, pady=(0, 12))
        self.log_text.tag_configure("click", foreground=GREEN)
        self.log_text.tag_configure("error", foreground=RED)
        self.log_text.tag_configure("test", foreground="#38BDF8")
        self.log_text.tag_configure("info", foreground="#CBD5E1")

    def _on_conf_change(self, val: float):
        self.conf_val_lbl.configure(text=f"{val:.2f}")
        self.engine.update_config({"confidence": round(val, 2)})

    def _apply_numeric_settings(self):
        try:
            interval = max(0.15, float(self.interval_var.get()))
            cooldown = max(0.2, float(self.cooldown_var.get()))
            inset = max(0, min(20, int(self.inset_var.get())))
        except ValueError:
            self._append_log("Invalid number in settings.", level="error")
            return
        old_inset = int(self.engine.config.get("inset", 5))
        self.engine.update_config(
            {"interval": interval, "cooldown": cooldown, "inset": inset},
            reload_images=(inset != old_inset),
        )
        self._append_log(f"Saved settings (scan {interval}s, cooldown {cooldown}s, inset {inset}px).")

    def _update_self_rect(self):
        try:
            if self.root.winfo_viewable():
                x1 = self.root.winfo_rootx()
                y1 = self.root.winfo_rooty()
                x2 = x1 + self.root.winfo_width()
                y2 = y1 + self.root.winfo_height()
                self._self_rect = (x1, y1, x2, y2)
            else:
                self._self_rect = None
        except Exception:
            self._self_rect = None

    def _apply_bool_settings(self):
        self.engine.update_config(
            {
                "restore_cursor": self.restore_var.get(),
                "grayscale": self.gray_var.get(),
                "auto_start": self.autostart_var.get(),
                "all_screens": self.all_screens_var.get(),
                "click_ripple": self.ripple_var.get(),
                "ocr_enabled": self.ocr_var.get(),
            }
        )

    def _apply_ocr_keywords(self):
        raw = self.ocr_kw_var.get()
        kws = [k.strip() for k in raw.split(",") if k.strip()]
        self.engine.update_config({"ocr_keywords": kws})
        self._append_log(f"Saved AI OCR keywords ({len(kws)}).")

    def _apply_hotkeys(self):
        pk = self.pause_hk_var.get().strip().lower()
        sk = self.stop_hk_var.get().strip().lower()
        if not pk or not sk:
            self._append_log("Hotkeys cannot be empty.", level="error")
            return
        self.engine.update_config({"pause_key": pk, "stop_key": sk})
        self._bind_hotkeys()
        self._append_log(f"Hotkeys updated: Pause={pk.upper()}, Stop={sk.upper()}.")

    def _render_templates(self):
        for w in self.items_frame.winfo_children():
            w.destroy()
        self._thumbs.clear()
        self._item_count_labels.clear()

        items = self.engine.templates
        self.target_count_label.configure(text=f"{len(items)} saved")

        if not items:
            tk.Label(
                self.items_frame,
                text="No button targets yet.\nClick '+ Capture' to grab one.",
                bg=CARD,
                fg=MUTED,
                font=("Segoe UI", 10),
                pady=40,
            ).pack()
            return

        for idx, item in enumerate(items):
            row = tk.Frame(self.items_frame, bg=CARD_ALT, highlightbackground=BORDER, highlightthickness=1)
            row.pack(fill=tk.X, padx=4, pady=3)

            # Up / Down priority buttons
            order_box = tk.Frame(row, bg=CARD_ALT)
            order_box.pack(side=tk.LEFT, padx=(4, 0))
            tk.Button(
                order_box,
                text="▲",
                command=lambda fn=item.filename: self.engine.move_template(fn, -1),
                bg=CARD_ALT,
                fg=MUTED if idx > 0 else BORDER,
                relief=tk.FLAT,
                bd=0,
                font=("Segoe UI", 7),
                cursor="hand2",
                padx=2,
                pady=0,
            ).pack()
            tk.Button(
                order_box,
                text="▼",
                command=lambda fn=item.filename: self.engine.move_template(fn, 1),
                bg=CARD_ALT,
                fg=MUTED if idx < len(items) - 1 else BORDER,
                relief=tk.FLAT,
                bd=0,
                font=("Segoe UI", 7),
                cursor="hand2",
                padx=2,
                pady=0,
            ).pack()

            var = tk.BooleanVar(value=item.enabled)
            tk.Checkbutton(
                row,
                variable=var,
                command=lambda fn=item.filename, v=var: self.engine.set_template_enabled(fn, v.get()),
                bg=CARD_ALT,
                selectcolor=CARD,
                activebackground=CARD_ALT,
            ).pack(side=tk.LEFT, padx=(2, 2))

            try:
                pil_img = Image.open(item.path).convert("RGB")
                pil_img.thumbnail((60, 28))
                tk_img = ImageTk.PhotoImage(pil_img)
                self._thumbs[item.filename] = tk_img
                tk.Label(row, image=tk_img, bg="#000000", bd=1).pack(side=tk.LEFT, padx=4, pady=5)
            except Exception:
                pass

            info = tk.Frame(row, bg=CARD_ALT)
            info.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=4)
            tk.Label(info, text=item.label, bg=CARD_ALT, fg=TEXT, font=("Segoe UI", 9, "bold"), anchor="w").pack(fill=tk.X)
            tk.Label(info, text=item.filename, bg=CARD_ALT, fg=MUTED, font=("Segoe UI", 7), anchor="w").pack(fill=tk.X)

            # Optional per-target confidence
            c_str = f"{item.confidence:.2f}" if item.confidence is not None else ""
            c_var = tk.StringVar(value=c_str)
            c_entry = tk.Entry(
                row,
                textvariable=c_var,
                width=5,
                bg=CARD,
                fg=TEXT,
                insertbackground=TEXT,
                relief=tk.FLAT,
                justify="center",
                font=("Segoe UI", 8),
            )
            c_entry.pack(side=tk.LEFT, padx=3, ipady=2)
            c_entry.bind("<FocusOut>", lambda e, fn=item.filename, v=c_var: self._set_item_conf(fn, v.get()))
            c_entry.bind("<Return>", lambda e, fn=item.filename, v=c_var: self._set_item_conf(fn, v.get()))

            # Test match button
            self._make_btn(
                row,
                "Test",
                lambda fn=item.filename: self._test_target(fn),
                bg=CARD,
                fg="#38BDF8",
                hover=BORDER,
                pad=(6, 2),
                font=("Segoe UI", 8, "bold"),
            ).pack(side=tk.LEFT, padx=3)

            cnt = tk.Label(row, text=f"{item.clicks}", bg=CARD, fg=GREEN, font=("Segoe UI", 8, "bold"), padx=6, pady=2)
            cnt.pack(side=tk.LEFT, padx=3)
            self._item_count_labels[item.filename] = cnt

            tk.Button(
                row,
                text="✕",
                command=lambda fn=item.filename: self._delete_target(fn),
                bg=CARD_ALT,
                fg=MUTED,
                activebackground=RED,
                activeforeground="#FFFFFF",
                relief=tk.FLAT,
                bd=0,
                padx=6,
                cursor="hand2",
            ).pack(side=tk.RIGHT, padx=(0, 4))

    def _set_item_conf(self, filename: str, raw: str):
        raw = raw.strip()
        if not raw:
            self.engine.set_template_confidence(filename, None)
            return
        try:
            val = float(raw)
        except ValueError:
            self._append_log(f"Invalid confidence '{raw}' for {filename}.", level="error")
            return
        self.engine.set_template_confidence(filename, val)

    def _test_target(self, filename: str):
        res = self.engine.test_match_template(filename)
        if not res:
            return
        status = "MATCH" if res["matched"] else "MISS"
        self._append_log(
            f"[TEST] {res['label']}: {status} — {res['score']*100:.1f}% (need {res['threshold']*100:.0f}%) at ({res['x']}, {res['y']})",
            level="test" if res["matched"] else "info",
        )
        if res["matched"] and self.ripple_var.get():
            ClickRipple(self.root, res["x"], res["y"], color="#38BDF8")

    def _delete_target(self, filename: str):
        if messagebox.askyesno("Remove Target", f"Delete '{filename}' from AutoTap?"):
            self.engine.delete_template(filename)

    def _capture_new_button(self):
        was_running = self.engine.running and not self.engine.paused
        if was_running:
            self.engine.pause_toggle()
        self.root.withdraw()
        self.root.update()
        time.sleep(0.2)

        def on_done(img: Image.Image):
            self.root.deiconify()
            name = simpledialog.askstring("Name Button", "Enter a label for this button:", parent=self.root)
            if name and name.strip():
                self.engine.add_template_image(img, name.strip())
            if was_running:
                self.engine.pause_toggle()

        snipper = ScreenSnipper(self.root, on_done)

        def check_closed():
            if not snipper.winfo_exists():
                if not self.root.winfo_viewable():
                    self.root.deiconify()
                    if was_running and self.engine.paused:
                        self.engine.pause_toggle()
            else:
                self.root.after(150, check_closed)

        self.root.after(150, check_closed)

    def _import_png(self):
        path = filedialog.askopenfilename(title="Import Button PNG", filetypes=[("PNG Images", "*.png")])
        if not path:
            return
        try:
            img = Image.open(path).convert("RGB")
            default_label = pretty_label(Path(path).name)
            name = simpledialog.askstring("Name Button", "Label for this target:", initialvalue=default_label, parent=self.root)
            if name is None:
                return
            self.engine.add_template_image(img, name or default_label)
        except Exception as exc:
            messagebox.showerror("Import Failed", str(exc))

    def _open_templates_folder(self):
        TEMPLATES_DIR.mkdir(parents=True, exist_ok=True)
        os.startfile(str(TEMPLATES_DIR))

    def _append_log(self, msg: str, level: str = "info"):
        ts = datetime.now().strftime("%H:%M:%S")
        self.log_text.configure(state=tk.NORMAL)
        self.log_text.insert(tk.END, f"[{ts}] {msg}\n", level)
        self.log_text.see(tk.END)
        self.log_text.configure(state=tk.DISABLED)

    def _clear_log(self):
        self.log_text.configure(state=tk.NORMAL)
        self.log_text.delete("1.0", tk.END)
        self.log_text.configure(state=tk.DISABLED)

    def _update_status_ui(self, status: str):
        color = {"ACTIVE": GREEN, "PAUSED": AMBER, "STOPPED": BORDER}.get(status, BORDER)
        fg = "#052E16" if status == "ACTIVE" else ("#451A03" if status == "PAUSED" else TEXT)
        self.status_badge.configure(text=status, bg=color, fg=fg)

    def _bind_hotkeys(self):
        try:
            keyboard.unhook_all_hotkeys()
        except Exception:
            pass
        pause_key = self.engine.config.get("pause_key", "f8")
        stop_key = self.engine.config.get("stop_key", "esc")
        try:
            keyboard.add_hotkey(pause_key, lambda: self.events.put(("hotkey_pause", {})))
            keyboard.add_hotkey(stop_key, lambda: self.events.put(("hotkey_stop", {})))
        except Exception as exc:
            self._append_log(f"Hotkey warning: {exc}", level="error")

    def _process_events(self):
        try:
            while True:
                event, payload = self.events.get_nowait()
                if event == "status":
                    self._update_status_ui(payload["status"])
                elif event == "log":
                    self._append_log(payload["message"], payload.get("level", "info"))
                elif event == "click":
                    self.total_label.configure(text=f"Clicks: {payload['total']}")
                    src = payload.get("source", "PNG")
                    fn = payload.get("filename")
                    if fn:
                        lbl = self._item_count_labels.get(fn)
                        if lbl:
                            lbl.configure(text=str(payload["item_clicks"]))
                    detail = f"{payload['score']*100:.0f}%" if src == "PNG" else "AI text"
                    self._append_log(
                        f"[{src}] Clicked {payload['label']} at ({payload['x']}, {payload['y']})  [{detail}]",
                        level="click",
                    )
                    if self.ripple_var.get():
                        ClickRipple(self.root, payload["x"], payload["y"], color=GREEN if src == "PNG" else AMBER)
                elif event == "templates_changed":
                    self._render_templates()
                elif event == "hotkey_pause":
                    self.engine.pause_toggle()
                elif event == "hotkey_stop":
                    self.engine.stop()
                elif event == "tray_show":
                    self._show_from_tray()
                elif event == "tray_exit":
                    self._quit_app()
        except queue.Empty:
            pass
        self.root.after(80, self._process_events)

    def _start_tray(self):
        if pystray is None or not ICON_PATH.exists():
            return
        try:
            tray_img = Image.open(ICON_PATH)
            menu = pystray.Menu(
                pystray.MenuItem("Show AutoTap", lambda: self.events.put(("tray_show", {})), default=True),
                pystray.MenuItem("Pause / Resume", lambda: self.events.put(("hotkey_pause", {}))),
                pystray.MenuItem("Stop", lambda: self.events.put(("hotkey_stop", {}))),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("Exit", lambda: self.events.put(("tray_exit", {}))),
            )
            self._tray_icon = pystray.Icon("AutoTap", tray_img, "AutoTap", menu)
            threading.Thread(target=self._tray_icon.run, daemon=True).start()
        except Exception:
            self._tray_icon = None

    def _hide_to_tray(self):
        if self._tray_icon is not None:
            self.root.withdraw()
            self._self_rect = None
        else:
            self.root.iconify()

    def _show_from_tray(self):
        self.root.deiconify()
        self.root.lift()
        self._update_self_rect()

    def _on_close(self):
        self._quit_app()

    def _quit_app(self):
        try:
            keyboard.unhook_all_hotkeys()
        except Exception:
            pass
        if self._tray_icon is not None:
            try:
                self._tray_icon.stop()
            except Exception:
                pass
            self._tray_icon = None
        self.engine.shutdown()
        self.root.destroy()


def main():
    root = tk.Tk()
    AutoTapApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
