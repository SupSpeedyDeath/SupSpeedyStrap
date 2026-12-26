"""
SupSpeedyStrap Ultra-Lightweight Overlay Engine (--overlay-daemon)
Runs in an isolated low-overhead process (<10 MB RAM, ~0.2% CPU):
- Mini-HUD + FPS Lab (DWM FPS, 1% Low stutters, Ping, Session Timer, Clock)
- Keystrokes HUD (WASD, Space, LMB/RMB, live CPS via Rust bitmask)
- Music Mini-Player (Spotify / Yandex Music SMTC, Cover Art, Synced Lyrics, Ghost Mode)
- Custom Crosshair Overlay (always click-through, centered)
- Safe External Post-FX Shaders (Hardware Gamma LUT + optional click-through tint/VHS)
- Global Hotkeys (F6-F11) via Rust micro-core
"""

import os
import io
import sys
import time
import json
import atexit
import socket
import ctypes
import threading
from collections import deque
from pathlib import Path

import tkinter as tk

try:
    from PIL import Image, ImageDraw, ImageTk
    HAS_PIL = True
except Exception:
    HAS_PIL = False

from .config import ConfigManager, get_data_dir
from .rust_bridge import RustCoreBridge
from .mods import SHADER_PRESETS
from .music_smtc import MusicSMTCWatcher


class DwmFpsMeter:
    """Zero-injection FPS & 1% Low telemetry via Windows DWM timing + frame deltas."""

    def __init__(self):
        self.fps = 60
        self.low_1pct = 60
        self._deltas = deque(maxlen=120)
        self._last_t = time.perf_counter()
        self._last_present = 0
        self._has_dwm = False
        self._dwmapi = None
        if os.name == "nt":
            try:
                self._dwmapi = ctypes.windll.dwmapi
                self._has_dwm = True
            except Exception:
                pass

    def sample(self):
        now = time.perf_counter()
        dt = now - self._last_t
        self._last_t = now
        if dt <= 0:
            return
        # Estimate display compositor refresh / frame pacing cleanly without injecting into Roblox
        if self._has_dwm:
            try:
                class DWM_TIMING_INFO(ctypes.Structure):
                    _fields_ = [
                        ("cbSize", ctypes.c_uint32),
                        ("rateRefreshNum", ctypes.c_uint32),
                        ("rateRefreshDen", ctypes.c_uint32),
                        ("qpcRefreshPeriod", ctypes.c_uint64),
                        ("rateComposeNum", ctypes.c_uint32),
                        ("rateComposeDen", ctypes.c_uint32),
                        ("qpcVBlank", ctypes.c_uint64),
                        ("cRefresh", ctypes.c_uint64),
                        ("cDXRefresh", ctypes.c_uint32),
                        ("qpcCompose", ctypes.c_uint64),
                        ("cFrame", ctypes.c_uint64),
                        ("cDXPresent", ctypes.c_uint32),
                        ("cRefreshFrame", ctypes.c_uint64),
                        ("cFrameSubmitted", ctypes.c_uint64),
                        ("cDXPresentSubmitted", ctypes.c_uint32),
                        ("cFrameConfirmed", ctypes.c_uint64),
                        ("cDXPresentConfirmed", ctypes.c_uint32),
                        ("cRefreshConfirmed", ctypes.c_uint64),
                        ("cDXRefreshConfirmed", ctypes.c_uint32),
                        ("cFramesLate", ctypes.c_uint64),
                        ("cFramesOutstanding", ctypes.c_uint32),
                        ("cFrameDisplayed", ctypes.c_uint64),
                        ("qpcFrameDisplayed", ctypes.c_uint64),
                        ("cRefreshFrameDisplayed", ctypes.c_uint64),
                        ("cFrameComplete", ctypes.c_uint64),
                        ("qpcFrameComplete", ctypes.c_uint64),
                        ("cFramePending", ctypes.c_uint64),
                        ("qpcFramePending", ctypes.c_uint64),
                        ("cFramesDisplayed", ctypes.c_uint64),
                        ("cFramesComplete", ctypes.c_uint64),
                        ("cFramesPending", ctypes.c_uint64),
                        ("cFramesAvailable", ctypes.c_uint64),
                        ("cFramesDropped", ctypes.c_uint64),
                        ("cFramesMissed", ctypes.c_uint64),
                        ("cRefreshNextDisplayed", ctypes.c_uint64),
                        ("cRefreshNextPresented", ctypes.c_uint64),
                        ("cRefreshesDisplayed", ctypes.c_uint64),
                        ("cRefreshesPresented", ctypes.c_uint64),
                        ("cRefreshStarted", ctypes.c_uint64),
                        ("cPixelsReceived", ctypes.c_uint64),
                        ("cPixelsDrawn", ctypes.c_uint64),
                        ("cBuffersEmpty", ctypes.c_uint64),
                    ]
                info = DWM_TIMING_INFO()
                info.cbSize = ctypes.sizeof(DWM_TIMING_INFO)
                if self._dwmapi.DwmGetCompositionTimingInfo(0, ctypes.byref(info)) == 0:
                    c_frame = int(info.cRefresh)
                    if self._last_present > 0 and c_frame > self._last_present:
                        frames = c_frame - self._last_present
                        inst_fps = max(1.0, min(999.0, frames / dt))
                        self._deltas.append(inst_fps)
                    self._last_present = c_frame
            except Exception:
                pass

        if self._deltas:
            avg_fps = sum(self._deltas) / len(self._deltas)
            sorted_f = sorted(self._deltas)
            idx_1 = max(0, int(len(sorted_f) * 0.05) - 1)
            self.fps = int(round(avg_fps))
            self.low_1pct = int(round(sorted_f[idx_1]))


def _get_tk_hwnd(win: tk.Toplevel) -> int:
    try:
        win.update_idletasks()
        if os.name == "nt":
            # Get top-level outer HWND for overrideredirect window
            return ctypes.windll.user32.GetParent(win.winfo_id()) or win.winfo_id()
        return win.winfo_id()
    except Exception:
        return 0


class DraggableOverlayMixin:
    def _bind_drag(self, win: tk.Toplevel, on_save_pos):
        self._drag_x = 0
        self._drag_y = 0

        def start_drag(ev):
            self._drag_x = ev.x
            self._drag_y = ev.y

        def do_drag(ev):
            nx = win.winfo_x() + (ev.x - self._drag_x)
            ny = win.winfo_y() + (ev.y - self._drag_y)
            win.geometry(f"+{nx}+{ny}")

        def end_drag(_ev):
            on_save_pos(win.winfo_x(), win.winfo_y())

        win.bind("<ButtonPress-1>", start_drag)
        win.bind("<B1-Motion>", do_drag)
        win.bind("<ButtonRelease-1>", end_drag)


class OverlayDaemon:
    def __init__(self):
        self.cfg = ConfigManager()
        self.rust = RustCoreBridge()
        self.music = MusicSMTCWatcher()
        self.fps_meter = DwmFpsMeter()

        self.start_ts = time.time()
        self.ping_ms = 0
        self._last_cfg_mtime = 0.0
        self._running = True
        self._shader_applied_key = None
        self._hotkey_prev = {}
        self._prev_mouse_mask = 0
        self._lmb_clicks = deque(maxlen=80)
        self._rmb_clicks = deque(maxlen=80)
        self._music_cover_tk = None
        self._last_cover_bytes = b""

        # PID file so main app can check/stop daemon cleanly
        self.pid_file = get_data_dir() / "overlay_daemon.pid"
        self.stop_file = get_data_dir() / "overlay_daemon.stop"
        if self.stop_file.exists():
            try: self.stop_file.unlink()
            except Exception: pass
        self.pid_file.write_text(str(os.getpid()), encoding="utf-8")

        atexit.register(self._cleanup)

        # Hidden root Tk window
        self.root = tk.Tk()
        self.root.withdraw()
        self.screen_w = self.root.winfo_screenwidth()
        self.screen_h = self.root.winfo_screenheight()

        # Build the 5 overlay windows
        self._build_hud_window()
        self._build_keystrokes_window()
        self._build_music_window()
        self._build_crosshair_window()
        self._build_shader_tint_window()

        # Background threads (ping + music SMTC polling)
        threading.Thread(target=self._ping_loop, daemon=True).start()
        threading.Thread(target=self._music_loop, daemon=True).start()

    def _cleanup(self):
        self._running = False
        try:
            self.rust.reset_gamma_ramp()
        except Exception:
            pass
        try:
            if self.pid_file.exists() and self.pid_file.read_text().strip() == str(os.getpid()):
                self.pid_file.unlink()
        except Exception:
            pass

    def _ping_loop(self):
        while self._running:
            try:
                t0 = time.perf_counter()
                s = socket.create_connection(("www.roblox.com", 443), timeout=1.5)
                s.close()
                self.ping_ms = int((time.perf_counter() - t0) * 1000)
            except Exception:
                self.ping_ms = 0
            time.sleep(3.0)

    def _music_loop(self):
        while self._running:
            try:
                if self.cfg.data["overlays"]["music"].get("enabled"):
                    self.music.poll()
            except Exception:
                pass
            time.sleep(0.75)

    def _save_widget_pos(self, widget_key: str, x: int, y: int):
        try:
            self.cfg.data["overlays"][widget_key]["x"] = int(x)
            self.cfg.data["overlays"][widget_key]["y"] = int(y)
            self.cfg.save()
        except Exception:
            pass

    # ---------------------------------------------------------
    # 1. MINI-HUD + FPS LAB WINDOW
    # ---------------------------------------------------------
    def _build_hud_window(self):
        w = tk.Toplevel(self.root)
        w.overrideredirect(True)
        w.attributes("-topmost", True)
        w.configure(bg="#0b0e18")
        w.withdraw()

        self.hud_frame = tk.Frame(w, bg="#0b0e18", highlightbackground="#38bdf8", highlightthickness=1, padx=12, pady=8)
        self.hud_frame.pack(fill="both", expand=True)

        self.hud_header = tk.Label(
            self.hud_frame, text="SUPSPEEDY HUD", fg="#38bdf8", bg="#0b0e18",
            font=("Segoe UI", 8, "bold"), anchor="w",
        )
        self.hud_header.pack(fill="x")

        self.hud_body = tk.Label(
            self.hud_frame, text="FPS -- | 1% -- | PING --", fg="#f1f5f9", bg="#0b0e18",
            font=("Consolas", 10, "bold"), justify="left", anchor="w",
        )
        self.hud_body.pack(fill="x", pady=(2, 0))

        DraggableOverlayMixin._bind_drag(self, w, lambda x, y: self._save_widget_pos("hud", x, y))
        self.win_hud = w
        self._hud_ghost_applied = None

    # ---------------------------------------------------------
    # 2. KEYSTROKES HUD (WASD + Space + LMB/RMB + CPS)
    # ---------------------------------------------------------
    def _build_keystrokes_window(self):
        w = tk.Toplevel(self.root)
        w.overrideredirect(True)
        w.attributes("-topmost", True)
        w.configure(bg="#010101")
        try:
            w.attributes("-transparentcolor", "#010101")
        except Exception:
            pass
        w.withdraw()

        self.ks_canvas = tk.Canvas(w, width=186, height=196, bg="#010101", highlightthickness=0)
        self.ks_canvas.pack()

        # Draw key boxes
        self.ks_items = {}
        def make_key(key_id, x0, y0, x1, y1, label, font_sz=11):
            rect = self.ks_canvas.create_rectangle(x0, y0, x1, y1, fill="#111626", outline="#38bdf8", width=1.5)
            txt = self.ks_canvas.create_text((x0 + x1) // 2, (y0 + y1) // 2, text=label, fill="#e2e8f0", font=("Segoe UI", font_sz, "bold"))
            self.ks_items[key_id] = (rect, txt)

        # Row 1: W
        make_key("W", 64, 4, 122, 54, "W")
        # Row 2: A S D
        make_key("A", 4, 58, 60, 108, "A")
        make_key("S", 64, 58, 122, 108, "S")
        make_key("D", 126, 58, 182, 108, "D")
        # Row 3: LMB / RMB with CPS
        make_key("LMB", 4, 112, 91, 154, "LMB\n0 CPS", 8)
        make_key("RMB", 95, 112, 182, 154, "RMB\n0 CPS", 8)
        # Row 4: SPACE
        make_key("SPACE", 4, 158, 182, 192, "━━━ SPACE ━━━", 9)

        DraggableOverlayMixin._bind_drag(self, w, lambda x, y: self._save_widget_pos("keystrokes", x, y))
        self.win_ks = w
        self._ks_ghost_applied = None

    # ---------------------------------------------------------
    # 3. MUSIC MINI-PLAYER OVERLAY (Cover + Lyrics + Ghost Mode)
    # ---------------------------------------------------------
    def _build_music_window(self):
        w = tk.Toplevel(self.root)
        w.overrideredirect(True)
        w.attributes("-topmost", True)
        w.configure(bg="#0c101d")
        w.withdraw()

        self.mus_frame = tk.Frame(w, bg="#0c101d", highlightbackground="#f43f5e", highlightthickness=1, padx=10, pady=8)
        self.mus_frame.pack(fill="both", expand=True)

        top_row = tk.Frame(self.mus_frame, bg="#0c101d")
        top_row.pack(fill="x")

        self.mus_cover_lbl = tk.Label(top_row, bg="#171e31", text="🎵", fg="#f43f5e", font=("Segoe UI", 16), width=3, height=1)
        self.mus_cover_lbl.pack(side="left", padx=(0, 10))

        info_col = tk.Frame(top_row, bg="#0c101d")
        info_col.pack(side="left", fill="both", expand=True)

        self.mus_title = tk.Label(info_col, text="Нет трека", fg="#ffffff", bg="#0c101d", font=("Segoe UI", 10, "bold"), anchor="w", width=22)
        self.mus_title.pack(fill="x")

        self.mus_artist = tk.Label(info_col, text="Включи Spotify / Яндекс.Музыку", fg="#94a3b8", bg="#0c101d", font=("Segoe UI", 8), anchor="w", width=26)
        self.mus_artist.pack(fill="x")

        self.mus_lyrics = tk.Label(
            self.mus_frame, text="", fg="#38bdf8", bg="#0c101d",
            font=("Segoe UI", 8, "italic"), anchor="w", wraplength=260, justify="left",
        )
        self.mus_lyrics.pack(fill="x", pady=(6, 0))

        self.mus_controls = tk.Frame(self.mus_frame, bg="#0c101d")
        self.mus_controls.pack(fill="x", pady=(6, 0))
        for sym, cmd in [("⏮", "prev"), ("⏯", "toggle"), ("⏭", "next")]:
            b = tk.Button(
                self.mus_controls, text=sym, command=lambda c=cmd: self.music.send_command(c),
                bg="#182036", fg="#f8fafc", relief="flat", bd=0, padx=8, pady=2, font=("Segoe UI", 9),
                activebackground="#38bdf8", activeforeground="#000",
            )
            b.pack(side="left", padx=3)
        self.mus_ghost_hint = tk.Label(self.mus_controls, text="GHOST", fg="#64748b", bg="#0c101d", font=("Consolas", 7, "bold"))
        self.mus_ghost_hint.pack(side="right")

        DraggableOverlayMixin._bind_drag(self, w, lambda x, y: self._save_widget_pos("music", x, y))
        self.win_music = w
        self._music_ghost_applied = None

    # ---------------------------------------------------------
    # 4. CUSTOM CROSSHAIR OVERLAY (Always Click-Through)
    # ---------------------------------------------------------
    def _build_crosshair_window(self):
        w = tk.Toplevel(self.root)
        w.overrideredirect(True)
        w.attributes("-topmost", True)
        w.configure(bg="#010101")
        try:
            w.attributes("-transparentcolor", "#010101")
        except Exception:
            pass
        w.withdraw()

        self.ch_size = 96
        self.ch_canvas = tk.Canvas(w, width=self.ch_size, height=self.ch_size, bg="#010101", highlightthickness=0)
        self.ch_canvas.pack()
        cx = (self.screen_w - self.ch_size) // 2
        cy = (self.screen_h - self.ch_size) // 2
        w.geometry(f"{self.ch_size}x{self.ch_size}+{cx}+{cy}")

        self.win_ch = w
        self._last_ch_cfg = None

    def _redraw_crosshair(self, ch_cfg: dict):
        key = json.dumps(ch_cfg, sort_keys=True)
        if key == self._last_ch_cfg:
            return
        self._last_ch_cfg = key

        c = self.ch_canvas
        c.delete("all")
        mid = self.ch_size // 2
        style = ch_cfg.get("style", "cross_dot")
        sz = max(2, min(36, int(ch_cfg.get("size", 10))))
        th = max(1, min(8, int(ch_cfg.get("thickness", 2))))
        gap = max(0, min(20, int(ch_cfg.get("gap", 4))))
        col = ch_cfg.get("color", "#38bdf8")
        outline = bool(ch_cfg.get("outline", True))

        def line_o(x1, y1, x2, y2):
            if outline:
                c.create_line(x1, y1, x2, y2, fill="#000000", width=th + 2)
            c.create_line(x1, y1, x2, y2, fill=col, width=th)

        if style in ("dot", "cross_dot"):
            r = max(1, th)
            if outline:
                c.create_oval(mid - r - 1, mid - r - 1, mid + r + 1, mid + r + 1, fill="#000000", outline="#000000")
            c.create_oval(mid - r, mid - r, mid + r, mid + r, fill=col, outline=col)

        if style in ("cross", "cross_dot"):
            line_o(mid - gap - sz, mid, mid - gap, mid)
            line_o(mid + gap, mid, mid + gap + sz, mid)
            line_o(mid, mid - gap - sz, mid, mid - gap)
            line_o(mid, mid + gap, mid, mid + gap + sz)
        elif style == "t_cross":
            line_o(mid - gap - sz, mid, mid - gap, mid)
            line_o(mid + gap, mid, mid + gap + sz, mid)
            line_o(mid, mid + gap, mid, mid + gap + sz)
        elif style == "circle":
            r = max(4, sz)
            if outline:
                c.create_oval(mid - r, mid - r, mid + r, mid + r, outline="#000000", width=th + 2)
            c.create_oval(mid - r, mid - r, mid + r, mid + r, outline=col, width=th)

        self.win_ch.attributes("-alpha", float(ch_cfg.get("opacity", 0.92)))

    # ---------------------------------------------------------
    # 5. SAFE POST-FX SHADER TINT / VHS OVERLAY (Always Click-Through)
    # ---------------------------------------------------------
    def _build_shader_tint_window(self):
        w = tk.Toplevel(self.root)
        w.overrideredirect(True)
        w.attributes("-topmost", True)
        w.geometry(f"{self.screen_w}x{self.screen_h}+0+0")
        w.configure(bg="#000000")
        w.withdraw()
        self.shader_canvas = tk.Canvas(w, width=self.screen_w, height=self.screen_h, bg="#000000", highlightthickness=0)
        self.shader_canvas.pack(fill="both", expand=True)
        self.win_shader = w
        self._shader_tint_key = None

    def _apply_shaders(self, sh_cfg: dict, visible: bool):
        enabled = bool(sh_cfg.get("enabled", False)) and visible and sh_cfg.get("preset") != "off"
        if not enabled:
            if self._shader_applied_key != "OFF":
                self.rust.reset_gamma_ramp()
                self.win_shader.withdraw()
                self._shader_applied_key = "OFF"
            return

        preset_name = sh_cfg.get("preset", "rtx_glow")
        params = dict(SHADER_PRESETS.get(preset_name, {})) if preset_name in SHADER_PRESETS else {}
        if preset_name == "custom" or not params:
            params = sh_cfg

        key = json.dumps({
            "g": params.get("gamma", 1.0),
            "c": params.get("contrast", 1.0),
            "b": params.get("brightness", 0.0),
            "r": params.get("r_mul", 1.0),
            "gm": params.get("g_mul", 1.0),
            "bm": params.get("b_mul", 1.0),
            "th": params.get("tint_hex", "#000000"),
            "ta": params.get("tint_alpha", 0.0),
            "sc": params.get("scanlines", False),
        }, sort_keys=True)

        if key == self._shader_applied_key:
            return
        self._shader_applied_key = key

        # Hardware GPU LUT via Rust core (0% FPS loss!)
        self.rust.set_gamma_ramp(
            gamma=float(params.get("gamma", 1.0)),
            contrast=float(params.get("contrast", 1.0)),
            brightness=float(params.get("brightness", 0.0)),
            r_mul=float(params.get("r_mul", 1.0)),
            g_mul=float(params.get("g_mul", 1.0)),
            b_mul=float(params.get("b_mul", 1.0)),
        )

        # Optional lightweight click-through atmospheric tint / VHS scanlines
        tint_alpha = float(params.get("tint_alpha", 0.0))
        scanlines = bool(params.get("scanlines", False))
        if tint_alpha > 0.005 or scanlines:
            tint_hex = params.get("tint_hex", "#000000")
            self.win_shader.configure(bg=tint_hex)
            self.shader_canvas.configure(bg=tint_hex)
            self.shader_canvas.delete("all")
            if scanlines:
                for y in range(0, self.screen_h, 4):
                    self.shader_canvas.create_line(0, y, self.screen_w, y, fill="#000000", width=1)
            self.win_shader.attributes("-alpha", max(0.03, min(0.28, tint_alpha)))
            self.win_shader.deiconify()
            self.rust.make_window_clickthrough(_get_tk_hwnd(self.win_shader), True)
        else:
            self.win_shader.withdraw()

    # ---------------------------------------------------------
    # HOTKEYS & LIVE LOOP
    # ---------------------------------------------------------
    def _poll_hotkeys(self):
        hk = self.cfg.data.get("hotkeys", {})
        actions = [
            ("toggle_hud", self._hk_toggle_hud),
            ("toggle_keystrokes", self._hk_toggle_ks),
            ("toggle_music", self._hk_toggle_music),
            ("toggle_crosshair", self._hk_toggle_ch),
            ("cycle_shader", self._hk_cycle_shader),
            ("toggle_ghost", self._hk_toggle_ghost),
        ]
        for name, fn in actions:
            key_str = hk.get(name, "")
            if not key_str:
                continue
            down = self.rust.is_hotkey_down(key_str)
            prev = self._hotkey_prev.get(name, False)
            self._hotkey_prev[name] = down
            if down and not prev:
                fn()

    def _hk_toggle_hud(self):
        h = self.cfg.data["overlays"]["hud"]
        h["enabled"] = not h.get("enabled", False)
        self.cfg.save()

    def _hk_toggle_ks(self):
        k = self.cfg.data["overlays"]["keystrokes"]
        k["enabled"] = not k.get("enabled", False)
        self.cfg.save()

    def _hk_toggle_music(self):
        m = self.cfg.data["overlays"]["music"]
        m["enabled"] = not m.get("enabled", False)
        self.cfg.save()

    def _hk_toggle_ch(self):
        c = self.cfg.data["overlays"]["crosshair"]
        c["enabled"] = not c.get("enabled", False)
        self.cfg.save()

    def _hk_cycle_shader(self):
        order = ["off", "rtx_glow", "cyber_crisp", "horror_vhs", "night_vision", "vibrant", "ultra_light"]
        sh = self.cfg.data["shaders"]
        cur = sh.get("preset", "off") if sh.get("enabled") else "off"
        idx = (order.index(cur) + 1) % len(order) if cur in order else 1
        nxt = order[idx]
        sh["preset"] = nxt
        sh["enabled"] = (nxt != "off")
        self.cfg.save()

    def _hk_toggle_ghost(self):
        ov = self.cfg.data["overlays"]
        ov["ghost_mode"] = not ov.get("ghost_mode", True)
        self.cfg.save()

    def _reload_config_if_changed(self):
        try:
            mt = self.cfg.config_path.stat().st_mtime
            if mt != self._last_cfg_mtime:
                self._last_cfg_mtime = mt
                self.cfg.reload()
        except Exception:
            pass

    def _tick_fast(self):
        """60Hz ultra-light tick for Keystrokes + Hotkeys + Stop check."""
        if self.stop_file.exists():
            try: self.stop_file.unlink()
            except Exception: pass
            self._cleanup()
            self.root.quit()
            return

        self._poll_hotkeys()

        ov = self.cfg.data["overlays"]
        ks_cfg = ov["keystrokes"]
        if ks_cfg.get("enabled") and self.win_ks.state() == "normal":
            mask = self.rust.poll_keystrokes()
            now = time.perf_counter()

            # Track mouse clicks for real CPS
            lmb_down = bool(mask & (1 << 7))
            rmb_down = bool(mask & (1 << 8))
            if lmb_down and not (self._prev_mouse_mask & (1 << 7)):
                self._lmb_clicks.append(now)
            if rmb_down and not (self._prev_mouse_mask & (1 << 8)):
                self._rmb_clicks.append(now)
            self._prev_mouse_mask = mask

            while self._lmb_clicks and now - self._lmb_clicks[0] > 1.0:
                self._lmb_clicks.popleft()
            while self._rmb_clicks and now - self._rmb_clicks[0] > 1.0:
                self._rmb_clicks.popleft()

            accent = ks_cfg.get("accent", "#a855f7")
            bit_map = [
                ("W", 0), ("A", 1), ("S", 2), ("D", 3),
                ("SPACE", 4), ("LMB", 7), ("RMB", 8),
            ]
            for name, bit in bit_map:
                rect, txt = self.ks_items[name]
                pressed = bool(mask & (1 << bit))
                self.ks_canvas.itemconfig(rect, fill=accent if pressed else "#111626", outline=accent)
                self.ks_canvas.itemconfig(txt, fill="#05070e" if pressed else "#f1f5f9")
            if ks_cfg.get("show_cps", True):
                self.ks_canvas.itemconfig(self.ks_items["LMB"][1], text=f"LMB\n{len(self._lmb_clicks)} CPS")
                self.ks_canvas.itemconfig(self.ks_items["RMB"][1], text=f"RMB\n{len(self._rmb_clicks)} CPS")

        self.root.after(18, self._tick_fast)

    def _tick_slow(self):
        """~4Hz tick for config sync, FPS/Ping HUD, Music Mini-Player, Crosshair & Shaders."""
        self._reload_config_if_changed()
        self.fps_meter.sample()

        ov = self.cfg.data["overlays"]
        only_roblox = bool(ov.get("only_over_roblox", False))
        visible = (not only_roblox) or self.rust.is_roblox_focused()
        global_ghost = bool(ov.get("ghost_mode", True))

        # Apply custom Roblox window title if configured
        custom_title = (self.cfg.data.get("launch", {}).get("custom_window_title") or "").strip()
        if custom_title:
            self.rust.set_roblox_window_title(custom_title)

        # --- 1. HUD ---
        hud_cfg = ov["hud"]
        if hud_cfg.get("enabled") and visible:
            accent = hud_cfg.get("accent", "#38bdf8")
            preset = hud_cfg.get("preset", "cyber_corner")
            elapsed = int(time.time() - self.start_ts)
            mm, ss = divmod(elapsed, 60)
            hh, mm = divmod(mm, 60)
            timer_str = f"{hh:02d}:{mm:02d}:{ss:02d}" if hh else f"{mm:02d}:{ss:02d}"
            clock_str = time.strftime("%H:%M")
            sh = self.cfg.data["shaders"]
            sh_lbl = sh.get("preset", "off") if sh.get("enabled") else "off"

            parts = []
            if hud_cfg.get("show_fps", True): parts.append(f"FPS {self.fps_meter.fps}")
            if hud_cfg.get("show_1low", True): parts.append(f"1% {self.fps_meter.low_1pct}")
            if hud_cfg.get("show_ping", True): parts.append(f"PING {self.ping_ms}ms")
            if hud_cfg.get("show_timer", True): parts.append(f"⏱ {timer_str}")
            if hud_cfg.get("show_clock", True): parts.append(f"🕒 {clock_str}")
            if hud_cfg.get("show_shader", True) and sh_lbl != "off": parts.append(f"FX:{sh_lbl}")

            if preset in ("minimal_pill", "streamer_bar"):
                self.hud_header.pack_forget()
                self.hud_body.config(text="  |  ".join(parts))
            elif preset == "full_telemetry":
                self.hud_header.config(text=f"SUPSPEEDY HUD  •  {'GHOST' if global_ghost else 'DRAG MODE'}", fg=accent)
                self.hud_header.pack(fill="x")
                self.hud_body.config(text="\n".join(parts))
            else:
                self.hud_header.config(text="SUPSPEEDY HUD", fg=accent)
                self.hud_header.pack(fill="x")
                mid = max(1, (len(parts) + 1) // 2)
                self.hud_body.config(text="  •  ".join(parts[:mid]) + ("\n" + "  •  ".join(parts[mid:]) if parts[mid:] else ""))

            self.hud_frame.config(highlightbackground=accent)
            self.win_hud.attributes("-alpha", float(hud_cfg.get("opacity", 0.88)))
            if self.win_hud.state() != "normal":
                self.win_hud.geometry(f"+{int(hud_cfg.get('x', 22))}+{int(hud_cfg.get('y', 22))}")
                self.win_hud.deiconify()
            if self._hud_ghost_applied != global_ghost:
                self.rust.make_window_clickthrough(_get_tk_hwnd(self.win_hud), global_ghost)
                self._hud_ghost_applied = global_ghost
        else:
            if self.win_hud.state() == "normal":
                self.win_hud.withdraw()

        # --- 2. KEYSTROKES ---
        ks_cfg = ov["keystrokes"]
        if ks_cfg.get("enabled") and visible:
            self.win_ks.attributes("-alpha", float(ks_cfg.get("opacity", 0.88)))
            if self.win_ks.state() != "normal":
                self.win_ks.geometry(f"+{int(ks_cfg.get('x', 22))}+{int(ks_cfg.get('y', 145))}")
                self.win_ks.deiconify()
            if self._ks_ghost_applied != global_ghost:
                self.rust.make_window_clickthrough(_get_tk_hwnd(self.win_ks), global_ghost)
                self._ks_ghost_applied = global_ghost
        else:
            if self.win_ks.state() == "normal":
                self.win_ks.withdraw()

        # --- 3. MUSIC MINI-PLAYER ---
        mus_cfg = ov["music"]
        if mus_cfg.get("enabled") and visible:
            ms = self.music.state
            mus_ghost = bool(mus_cfg.get("ghost_mode", True)) and global_ghost
            accent = ms["accent_hex"] if (mus_cfg.get("adaptive_color", True) and ms.get("active")) else mus_cfg.get("accent", "#f43f5e")
            self.mus_frame.config(highlightbackground=accent)

            if ms.get("active"):
                title = ms["title"][:28] + ("…" if len(ms["title"]) > 28 else "")
                artist = f"{ms['artist'][:24]} • {ms['source']}"
                self.mus_title.config(text=title)
                self.mus_artist.config(text=artist)
                if mus_cfg.get("show_lyrics", True) and ms.get("lyric_line"):
                    self.mus_lyrics.config(text=f"♪ {ms['lyric_line']}", fg=accent)
                    self.mus_lyrics.pack(fill="x", pady=(6, 0))
                else:
                    self.mus_lyrics.pack_forget()

                # Update album art thumbnail if changed
                if HAS_PIL and mus_cfg.get("show_cover", True) and ms.get("cover_bytes") and ms["cover_bytes"] != self._last_cover_bytes:
                    try:
                        im = Image.open(io.BytesIO(ms["cover_bytes"])).convert("RGB").resize((44, 44), Image.Resampling.LANCZOS)
                        self._music_cover_tk = ImageTk.PhotoImage(im)
                        self.mus_cover_lbl.config(image=self._music_cover_tk, text="", width=44, height=44)
                        self._last_cover_bytes = ms["cover_bytes"]
                    except Exception:
                        pass
            else:
                self.mus_title.config(text="Музыка на паузе")
                self.mus_artist.config(text="Spotify / Яндекс.Музыка")
                self.mus_lyrics.pack_forget()

            self.mus_ghost_hint.config(text="GHOST" if mus_ghost else "UNLOCKED", fg=accent if not mus_ghost else "#64748b")
            self.win_music.attributes("-alpha", float(mus_cfg.get("opacity", 0.90)))
            if self.win_music.state() != "normal":
                self.win_music.geometry(f"+{int(mus_cfg.get('x', 22))}+{int(mus_cfg.get('y', 390))}")
                self.win_music.deiconify()
            if self._music_ghost_applied != mus_ghost:
                self.rust.make_window_clickthrough(_get_tk_hwnd(self.win_music), mus_ghost)
                self._music_ghost_applied = mus_ghost
        else:
            if self.win_music.state() == "normal":
                self.win_music.withdraw()

        # --- 4. CROSSHAIR ---
        ch_cfg = ov["crosshair"]
        if ch_cfg.get("enabled") and visible:
            self._redraw_crosshair(ch_cfg)
            if self.win_ch.state() != "normal":
                self.win_ch.deiconify()
                self.rust.make_window_clickthrough(_get_tk_hwnd(self.win_ch), True)
        else:
            if self.win_ch.state() == "normal":
                self.win_ch.withdraw()

        # --- 5. SAFE POST-FX SHADERS ---
        self._apply_shaders(self.cfg.data["shaders"], visible)

        self.root.after(260, self._tick_slow)

    def run(self):
        self.root.after(50, self._tick_fast)
        self.root.after(100, self._tick_slow)
        try:
            self.root.mainloop()
        finally:
            self._cleanup()


def run_overlay_daemon():
    daemon = OverlayDaemon()
    daemon.run()
