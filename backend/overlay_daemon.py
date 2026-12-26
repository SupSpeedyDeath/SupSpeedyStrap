import os, sys, time, json, atexit, socket, ctypes, threading
from collections import deque
import tkinter as tk
from PIL import ImageTk

from .config import ConfigManager, get_data_dir
from .rust_bridge import RustCoreBridge
from .mods import SHADER_PRESETS
from .music_smtc import MusicSMTCWatcher
from .overlay_renderers import render_music_card, render_keystrokes, render_mini_hud, render_toast_card, rgba_to_premul_bgra
from .network_hub import RobloxNetworkHub
from .translator import translate_text, ocr_and_translate_chat
from .automation import MacroAndAfkRunner
from .discord_rpc import DiscordRPCClient

def _get_tk_hwnd(win: tk.Toplevel) -> int:
    try:
        win.update_idletasks()
        if os.name == "nt":
            return ctypes.windll.user32.GetParent(win.winfo_id()) or win.winfo_id()
        return win.winfo_id()
    except Exception:
        return 0

class DwmFpsMeter:
    def __init__(self):
        self.fps, self.low_1pct = 60, 60
        self._deltas = deque(maxlen=120)
        self._last_t = time.perf_counter()
        self._last_present = 0
        self._dwmapi = None
        if os.name == "nt":
            try: self._dwmapi = ctypes.windll.dwmapi
            except Exception: pass

    def sample(self):
        now = time.perf_counter()
        dt = now - self._last_t
        self._last_t = now
        if dt <= 0: return
        if self._dwmapi:
            try:
                class DWM_TIMING_INFO(ctypes.Structure):
                    _fields_ = [
                        ("cbSize", ctypes.c_uint32), ("rateRefreshNum", ctypes.c_uint32), ("rateRefreshDen", ctypes.c_uint32),
                        ("qpcRefreshPeriod", ctypes.c_uint64), ("rateComposeNum", ctypes.c_uint32), ("rateComposeDen", ctypes.c_uint32),
                        ("qpcVBlank", ctypes.c_uint64), ("cRefresh", ctypes.c_uint64), ("cDXRefresh", ctypes.c_uint32),
                        ("qpcCompose", ctypes.c_uint64), ("cFrame", ctypes.c_uint64), ("cDXPresent", ctypes.c_uint32),
                        ("cRefreshFrame", ctypes.c_uint64), ("cFrameSubmitted", ctypes.c_uint64), ("cDXPresentSubmitted", ctypes.c_uint32),
                        ("cFrameConfirmed", ctypes.c_uint64), ("cDXPresentConfirmed", ctypes.c_uint32), ("cRefreshConfirmed", ctypes.c_uint64),
                        ("cDXRefreshConfirmed", ctypes.c_uint32), ("cFramesLate", ctypes.c_uint64), ("cFramesOutstanding", ctypes.c_uint32),
                        ("cFrameDisplayed", ctypes.c_uint64), ("qpcFrameDisplayed", ctypes.c_uint64), ("cRefreshFrameDisplayed", ctypes.c_uint64),
                        ("cFrameComplete", ctypes.c_uint64), ("qpcFrameComplete", ctypes.c_uint64), ("cFramePending", ctypes.c_uint64),
                        ("qpcFramePending", ctypes.c_uint64), ("cFramesDisplayed", ctypes.c_uint64), ("cFramesComplete", ctypes.c_uint64),
                        ("cFramesPending", ctypes.c_uint64), ("cFramesAvailable", ctypes.c_uint64), ("cFramesDropped", ctypes.c_uint64),
                        ("cFramesMissed", ctypes.c_uint64), ("cRefreshNextDisplayed", ctypes.c_uint64), ("cRefreshNextPresented", ctypes.c_uint64),
                        ("cRefreshesDisplayed", ctypes.c_uint64), ("cRefreshesPresented", ctypes.c_uint64), ("cRefreshStarted", ctypes.c_uint64),
                        ("cPixelsReceived", ctypes.c_uint64), ("cPixelsDrawn", ctypes.c_uint64), ("cBuffersEmpty", ctypes.c_uint64),
                    ]
                info = DWM_TIMING_INFO()
                info.cbSize = ctypes.sizeof(DWM_TIMING_INFO)
                if self._dwmapi.DwmGetCompositionTimingInfo(0, ctypes.byref(info)) == 0:
                    cf = int(info.cRefresh)
                    if self._last_present > 0 and cf > self._last_present:
                        self._deltas.append(max(1.0, min(999.0, (cf - self._last_present) / dt)))
                    self._last_present = cf
            except Exception:
                pass
        if self._deltas:
            sorted_f = sorted(self._deltas)
            self.fps = int(round(sum(self._deltas) / len(self._deltas)))
            self.low_1pct = int(round(sorted_f[max(0, int(len(sorted_f) * 0.05) - 1)]))

class LayeredGlassWindow:
    def __init__(self, root: tk.Tk, rust: RustCoreBridge, screen_w: int, screen_h: int,
                 on_save_geom=None, on_action=None, get_scale=None, set_scale=None):
        self.rust, self.screen_w, self.screen_h = rust, screen_w, screen_h
        self.on_save_geom, self.on_action, self.get_scale, self.set_scale = on_save_geom, on_action, get_scale, set_scale
        self.win = tk.Toplevel(root)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.win.configure(bg="#000000")
        self.win.withdraw()
        self.fallback_canvas = tk.Canvas(self.win, bg="#000000", highlightthickness=0)
        self.fallback_canvas.pack(fill="both", expand=True)
        self._tk_img = None
        self.x, self.y, self.w, self.h = 24, 24, 100, 50
        self.visible, self.ghost_applied, self.hitboxes, self._last_bgra = False, None, {}, None
        self._mode, self._drag_off_x, self._drag_off_y = None, 0, 0
        self._resize_start_x, self._resize_start_y, self._resize_start_scale = 0, 0, 1.0
        self._dirty_render = False
        for target in (self.win, self.fallback_canvas):
            target.bind("<ButtonPress-1>", self._on_press)
            target.bind("<B1-Motion>", self._on_motion)
            target.bind("<ButtonRelease-1>", self._on_release)

    def clamp_xy(self, x: int, y: int) -> tuple:
        return (max(0, min(max(0, self.screen_w - self.w), int(x))), max(0, min(max(0, self.screen_h - self.h), int(y))))

    def _hit_test(self, px: int, py: int):
        for name, (x1, y1, x2, y2) in self.hitboxes.items():
            if x1 <= px <= x2 and y1 <= py <= y2:
                return name
        return None

    def _on_press(self, ev):
        hit = self._hit_test(ev.x, ev.y)
        if hit == "resize" and self.get_scale and self.set_scale:
            self._mode = "resize"
            self._resize_start_x, self._resize_start_y, self._resize_start_scale = ev.x_root, ev.y_root, float(self.get_scale())
            return
        if hit and self.on_action:
            self._mode = None
            self.on_action(hit)
            return
        self._mode = "drag"
        self._drag_off_x, self._drag_off_y = ev.x_root - self.x, ev.y_root - self.y

    def _on_motion(self, ev):
        if self._mode == "drag":
            nx, ny = self.clamp_xy(ev.x_root - self._drag_off_x, ev.y_root - self._drag_off_y)
            if nx != self.x or ny != self.y:
                self.x, self.y = nx, ny
                self.win.geometry(f"{self.w}x{self.h}+{self.x}+{self.y}")
                if self._last_bgra:
                    self.rust.update_layered_rgba(_get_tk_hwnd(self.win), self.x, self.y, self.w, self.h, self._last_bgra)
        elif self._mode == "resize" and self.set_scale:
            delta = ((ev.x_root - self._resize_start_x) + (ev.y_root - self._resize_start_y)) / 260.0
            self.set_scale(round(max(0.65, min(1.65, self._resize_start_scale + delta)), 2))
            self._dirty_render = True

    def _on_release(self, _ev):
        if self._mode in ("drag", "resize") and self.on_save_geom:
            self.x, self.y = self.clamp_xy(self.x, self.y)
            self.on_save_geom(self.x, self.y, float(self.get_scale()) if self.get_scale else 1.0)
        self._mode = None

    def show_image(self, pil_img, x: int, y: int, hitboxes: dict, ghost: bool):
        self.hitboxes = hitboxes or {}
        self.w, self.h = pil_img.size
        self.x, self.y = self.clamp_xy(self.x if self._mode == "drag" else x, self.y if self._mode == "drag" else y)
        if not self.visible:
            self.win.geometry(f"{self.w}x{self.h}+{self.x}+{self.y}")
            self.win.deiconify()
            self.visible, self.ghost_applied = True, None
        hwnd = _get_tk_hwnd(self.win)
        bgra = rgba_to_premul_bgra(pil_img)
        self._last_bgra = bgra
        if not self.rust.update_layered_rgba(hwnd, self.x, self.y, self.w, self.h, bgra):
            self.win.geometry(f"{self.w}x{self.h}+{self.x}+{self.y}")
            self.fallback_canvas.config(width=self.w, height=self.h)
            self._tk_img = ImageTk.PhotoImage(pil_img)
            self.fallback_canvas.delete("all")
            self.fallback_canvas.create_image(0, 0, anchor="nw", image=self._tk_img)
        if self.ghost_applied != ghost:
            self.rust.make_window_clickthrough(hwnd, ghost)
            self.ghost_applied = ghost

    def hide(self):
        if self.visible:
            self.win.withdraw()
            self.visible, self.ghost_applied = False, None

class OverlayDaemon:
    def __init__(self):
        self.cfg = ConfigManager()
        self.rust = RustCoreBridge()
        self.music = MusicSMTCWatcher()
        self.fps_meter = DwmFpsMeter()
        self.net = RobloxNetworkHub()
        self.auto = MacroAndAfkRunner(self.rust)
        self.rpc = DiscordRPCClient()

        self.start_ts, self.ping_ms, self._last_cfg_mtime, self._running = time.time(), 0, 0.0, True
        self._shader_applied_key, self._hotkey_prev, self._prev_mouse_mask = None, {}, 0
        self._lmb_clicks, self._rmb_clicks = deque(maxlen=80), deque(maxlen=80)
        self._last_ks_render_key, self._last_hud_render_key = None, None
        self._toast_until, self._toast_data, self._last_reconnect_ts = 0.0, None, 0.0

        self.data_dir = get_data_dir()
        self.pid_file = self.data_dir / "overlay_daemon.pid"
        self.stop_file = self.data_dir / "overlay_daemon.stop"
        self.live_srv_file = self.data_dir / "live_server.json"
        if self.stop_file.exists():
            try: self.stop_file.unlink()
            except Exception: pass
        self.pid_file.write_text(str(os.getpid()), encoding="utf-8")
        atexit.register(self._cleanup)

        self.root = tk.Tk()
        self.root.withdraw()
        sw, sh = self.rust.get_screen_size()
        self.screen_w = sw if sw > 0 else self.root.winfo_screenwidth()
        self.screen_h = sh if sh > 0 else self.root.winfo_screenheight()

        self.ov_hud = LayeredGlassWindow(
            self.root, self.rust, self.screen_w, self.screen_h,
            on_save_geom=lambda x, y, sc: self._save_ov_geom("hud", x, y, sc),
            get_scale=lambda: self.cfg.data["overlays"]["hud"].get("scale", 1.0),
            set_scale=lambda s: self._set_live_scale("hud", s),
        )
        self.ov_ks = LayeredGlassWindow(
            self.root, self.rust, self.screen_w, self.screen_h,
            on_save_geom=lambda x, y, sc: self._save_ov_geom("keystrokes", x, y, sc),
            get_scale=lambda: self.cfg.data["overlays"]["keystrokes"].get("scale", 1.0),
            set_scale=lambda s: self._set_live_scale("keystrokes", s),
        )
        self.ov_music = LayeredGlassWindow(
            self.root, self.rust, self.screen_w, self.screen_h,
            on_save_geom=lambda x, y, sc: self._save_ov_geom("music", x, y, sc),
            on_action=self._on_music_action,
            get_scale=lambda: self.cfg.data["overlays"]["music"].get("scale", 1.0),
            set_scale=lambda s: self._set_live_scale("music", s),
        )
        self.ov_toast = LayeredGlassWindow(self.root, self.rust, self.screen_w, self.screen_h)
        self._build_crosshair_window()
        self._build_shader_tint_window()

        threading.Thread(target=self._ping_loop, daemon=True).start()
        threading.Thread(target=self._music_loop, daemon=True).start()
        threading.Thread(target=self._network_log_loop, daemon=True).start()

    def _cleanup(self):
        self._running = False
        try: self.rust.reset_gamma_ramp()
        except Exception: pass
        try: self.rpc.close()
        except Exception: pass
        try:
            if self.pid_file.exists() and self.pid_file.read_text().strip() == str(os.getpid()):
                self.pid_file.unlink()
        except Exception:
            pass

    def _set_live_scale(self, key: str, scale: float):
        self.cfg.data["overlays"][key]["scale"] = round(float(scale), 2)
        if key == "hud": self._last_hud_render_key = None
        elif key == "keystrokes": self._last_ks_render_key = None

    def _save_ov_geom(self, key: str, x: int, y: int, scale: float):
        try:
            self.cfg.data["overlays"][key].update({"x": int(x), "y": int(y), "scale": round(float(scale), 2)})
            self.cfg.save()
        except Exception:
            pass

    def _on_music_action(self, action: str):
        if action in ("prev", "toggle", "next"):
            self.music.send_command(action)
        elif action == "gear":
            m = self.cfg.data["overlays"]["music"]
            m["show_lyrics"] = not bool(m.get("show_lyrics", True))
            self.cfg.save()

    def push_toast(self, title: str, lines: list, accent: str = "#38bdf8", duration: float = 5.5):
        self._toast_data = (title, lines, accent)
        self._toast_until = time.time() + duration

    def _ping_loop(self):
        while self._running:
            try:
                t0 = time.perf_counter()
                s = socket.create_connection(("www.roblox.com", 443), timeout=1.5)
                s.close()
                self.ping_ms = int((time.perf_counter() - t0) * 1000)
            except Exception:
                self.ping_ms = 0
            time.sleep(2.5)

    def _music_loop(self):
        while self._running:
            try:
                if self.cfg.data["overlays"]["music"].get("enabled"):
                    self.music.poll()
            except Exception:
                pass
            time.sleep(0.70)

    def _network_log_loop(self):
        while self._running:
            try:
                changed, disc_code, srv = self.net.poll_log()
                try:
                    tmp = self.live_srv_file.with_suffix(".tmp")
                    tmp.write_text(json.dumps(srv, ensure_ascii=False), encoding="utf-8")
                    tmp.replace(self.live_srv_file)
                except Exception:
                    pass
                net_cfg = self.cfg.data.get("network", {})
                if changed and srv.get("in_game"):
                    self.start_ts = srv.get("joined_ts") or time.time()
                    cc = (srv.get("country_code") or "").upper()
                    bl = [c.upper() for c in net_cfg.get("blacklist_regions", [])]
                    is_bad = bool(cc and cc in bl and net_cfg.get("auto_warn_blacklist", True))
                    if net_cfg.get("server_toast_enabled", True):
                        title = f"⚠️ Чёрный список: {srv['region_label']}" if is_bad else f"🌍 Сервер: {srv['region_label']}"
                        lines = [
                            f"Игра: {srv.get('game_name') or srv.get('place_id')}",
                            f"Пинг: ~{self.ping_ms} ms • Жми F4 для быстрого реджойна" if is_bad else f"Пинг: ~{self.ping_ms} ms • Удачной катки!",
                        ]
                        self.push_toast(title, lines, "#f43f5e" if is_bad else "#38bdf8", 6.0)

                if disc_code and net_cfg.get("auto_reconnect", False):
                    if disc_code in net_cfg.get("reconnect_codes", [277, 278, 279]) and srv.get("place_id") and (time.time() - self._last_reconnect_ts > 20):
                        self._last_reconnect_ts = time.time()
                        self.push_toast(f"🔄 Авто-реконнект (Код {disc_code})", ["Переподключаемся к серверу..."], "#a855f7", 4.5)
                        self._rejoin_current(False)

                rpc_cfg = self.cfg.data.get("discord_rpc", {})
                if rpc_cfg.get("enabled") and not self.cfg.data.get("launch", {}).get("stealth_mode", False):
                    if srv.get("in_game"):
                        det = srv.get("game_name") or f"Roblox ({srv.get('place_id')})" if rpc_cfg.get("show_game", True) else "Играет в Roblox"
                        reg_part = f"🌍 {srv.get('region_label')}" if (rpc_cfg.get("show_region", True) and srv.get("region_label")) else ""
                        st_custom = rpc_cfg.get("custom_state") or "SupSpeedyStrap v3.0"
                        self.rpc.update(det, f"{reg_part} • {st_custom}" if reg_part else st_custom, int(srv.get("joined_ts") or self.start_ts) if rpc_cfg.get("show_timer", True) else None)
                    else:
                        self.rpc.update("SupSpeedyStrap v3.0", rpc_cfg.get("custom_state") or "В меню лаунчера", None)
                else:
                    self.rpc.clear()
            except Exception:
                pass
            time.sleep(2.0)

    def _rejoin_current(self, new_server: bool = False):
        links = self.net.get_invite_links(job_id="" if new_server else None)
        if links.get("ok") and os.name == "nt":
            try: os.startfile(links["deeplink"])
            except Exception: pass

    def _build_crosshair_window(self):
        w = tk.Toplevel(self.root)
        w.overrideredirect(True); w.attributes("-topmost", True); w.configure(bg="#010101")
        try: w.attributes("-transparentcolor", "#010101")
        except Exception: pass
        w.withdraw()
        self.ch_size = 96
        self.ch_canvas = tk.Canvas(w, width=self.ch_size, height=self.ch_size, bg="#010101", highlightthickness=0)
        self.ch_canvas.pack()
        w.geometry(f"{self.ch_size}x{self.ch_size}+{(self.screen_w - self.ch_size)//2}+{(self.screen_h - self.ch_size)//2}")
        self.win_ch, self._last_ch_cfg = w, None

    def _redraw_crosshair(self, ch_cfg: dict):
        key = json.dumps(ch_cfg, sort_keys=True)
        if key == self._last_ch_cfg: return
        self._last_ch_cfg = key
        c = self.ch_canvas; c.delete("all")
        mid, style = self.ch_size // 2, ch_cfg.get("style", "cross_dot")
        sz, th, gap = max(2, min(36, int(ch_cfg.get("size", 10)))), max(1, min(8, int(ch_cfg.get("thickness", 2)))), max(0, min(20, int(ch_cfg.get("gap", 4))))
        col, outline = ch_cfg.get("color", "#38bdf8"), bool(ch_cfg.get("outline", True))
        def line_o(x1, y1, x2, y2):
            if outline: c.create_line(x1, y1, x2, y2, fill="#000000", width=th + 2)
            c.create_line(x1, y1, x2, y2, fill=col, width=th)
        if style in ("dot", "cross_dot"):
            r = max(1, th)
            if outline: c.create_oval(mid-r-1, mid-r-1, mid+r+1, mid+r+1, fill="#000000", outline="#000000")
            c.create_oval(mid-r, mid-r, mid+r, mid+r, fill=col, outline=col)
        if style in ("cross", "cross_dot"):
            line_o(mid-gap-sz, mid, mid-gap, mid); line_o(mid+gap, mid, mid+gap+sz, mid)
            line_o(mid, mid-gap-sz, mid, mid-gap); line_o(mid, mid+gap, mid, mid+gap+sz)
        elif style == "t_cross":
            line_o(mid-gap-sz, mid, mid-gap, mid); line_o(mid+gap, mid, mid+gap+sz, mid); line_o(mid, mid+gap, mid, mid+gap+sz)
        elif style == "circle":
            r = max(4, sz)
            if outline: c.create_oval(mid-r, mid-r, mid+r, mid+r, outline="#000000", width=th+2)
            c.create_oval(mid-r, mid-r, mid+r, mid+r, outline=col, width=th)
        self.win_ch.attributes("-alpha", float(ch_cfg.get("opacity", 0.92)))

    def _build_shader_tint_window(self):
        w = tk.Toplevel(self.root)
        w.overrideredirect(True); w.attributes("-topmost", True)
        w.geometry(f"{self.screen_w}x{self.screen_h}+0+0"); w.configure(bg="#000000"); w.withdraw()
        self.shader_canvas = tk.Canvas(w, width=self.screen_w, height=self.screen_h, bg="#000000", highlightthickness=0)
        self.shader_canvas.pack(fill="both", expand=True)
        self.win_shader = w

    def _apply_shaders(self, sh_cfg: dict, visible: bool):
        enabled = bool(sh_cfg.get("enabled", False)) and visible and sh_cfg.get("preset") != "off"
        if not enabled:
            if self._shader_applied_key != "OFF":
                self.rust.reset_gamma_ramp(); self.win_shader.withdraw(); self._shader_applied_key = "OFF"
            return
        preset_name = sh_cfg.get("preset", "rtx_glow")
        params = dict(SHADER_PRESETS.get(preset_name, {})) if (preset_name in SHADER_PRESETS and preset_name != "custom") else sh_cfg
        key = json.dumps({k: params.get(k) for k in ("gamma","contrast","brightness","r_mul","g_mul","b_mul","tint_hex","tint_alpha","scanlines")}, sort_keys=True)
        if key == self._shader_applied_key: return
        self._shader_applied_key = key
        self.rust.set_gamma_ramp(float(params.get("gamma",1.0)), float(params.get("contrast",1.0)), float(params.get("brightness",0.0)), float(params.get("r_mul",1.0)), float(params.get("g_mul",1.0)), float(params.get("b_mul",1.0)))
        ta, sc = float(params.get("tint_alpha", 0.0)), bool(params.get("scanlines", False))
        if ta > 0.005 or sc:
            th = params.get("tint_hex", "#000000")
            self.win_shader.configure(bg=th); self.shader_canvas.configure(bg=th); self.shader_canvas.delete("all")
            if sc:
                for y in range(0, self.screen_h, 4): self.shader_canvas.create_line(0, y, self.screen_w, y, fill="#000000", width=1)
            self.win_shader.attributes("-alpha", max(0.03, min(0.28, ta)))
            self.win_shader.deiconify()
            self.rust.make_window_clickthrough(_get_tk_hwnd(self.win_shader), True)
        else:
            self.win_shader.withdraw()

    def _hk_translate_outgoing(self):
        tr_cfg = self.cfg.data.get("translator", {})
        if not tr_cfg.get("enabled", True): return
        def worker():
            try:
                self.rust.send_key("CTRL", False)
                self.rust.send_key("A", False); time.sleep(0.02); self.rust.send_key("A", True)
                self.rust.send_key("C", False); time.sleep(0.03); self.rust.send_key("C", True)
                self.rust.send_key("CTRL", True)
                time.sleep(0.08)
                txt = self.root.clipboard_get()
                res = translate_text(txt, target_lang=tr_cfg.get("target_lang", "en"), slang_mode=bool(tr_cfg.get("slang_mode", True)))
                if res.get("ok") and res.get("translated"):
                    self.root.clipboard_clear(); self.root.clipboard_append(res["translated"]); self.root.update()
                    time.sleep(0.05)
                    self.rust.send_key("CTRL", False)
                    self.rust.send_key("V", False); time.sleep(0.03); self.rust.send_key("V", True)
                    self.rust.send_key("CTRL", True)
                    self.push_toast("🌐 Переведено (RU → EN)", [res["translated"]], "#22c55e", 3.5)
            except Exception:
                pass
        threading.Thread(target=worker, daemon=True).start()

    def _hk_translate_ocr(self):
        tr_cfg = self.cfg.data.get("translator", {})
        if not tr_cfg.get("enabled", True): return
        def worker():
            res = ocr_and_translate_chat(tr_cfg.get("ocr_region", {}), tr_cfg.get("incoming_lang", "ru"))
            if res.get("ok") and res.get("translated"):
                self.push_toast("👁️ Перевод чата (OCR)", [ln.strip() for ln in res["translated"].splitlines() if ln.strip()][:4], "#a855f7", 6.5)
            else:
                self.push_toast("👁️ OCR Переводчик", [res.get("error", "Текст не найден")], "#f43f5e", 3.5)
        threading.Thread(target=worker, daemon=True).start()

    def _poll_hotkeys(self):
        hk = self.cfg.data.get("hotkeys", {})
        for name, fn in [
            ("toggle_hud", lambda: self._toggle_ov_flag("hud")),
            ("toggle_keystrokes", lambda: self._toggle_ov_flag("keystrokes")),
            ("toggle_music", lambda: self._toggle_ov_flag("music")),
            ("toggle_crosshair", lambda: self._toggle_ov_flag("crosshair")),
            ("cycle_shader", self._hk_cycle_shader),
            ("toggle_ghost", self._hk_toggle_ghost),
            ("translate_out", self._hk_translate_outgoing),
            ("translate_ocr", self._hk_translate_ocr),
            ("quick_rejoin", lambda: self._rejoin_current(False)),
        ]:
            key_str = hk.get(name, "")
            if not key_str: continue
            down = self.rust.is_hotkey_down(key_str)
            if down and not self._hotkey_prev.get(name, False): fn()
            self._hotkey_prev[name] = down

    def _toggle_ov_flag(self, key: str):
        self.cfg.data["overlays"][key]["enabled"] = not bool(self.cfg.data["overlays"][key].get("enabled", False))
        self.cfg.save()

    def _hk_cycle_shader(self):
        order = ["off", "rtx_glow", "cyber_crisp", "horror_vhs", "night_vision", "vibrant", "ultra_light"]
        sh = self.cfg.data["shaders"]
        cur = sh.get("preset", "off") if sh.get("enabled") else "off"
        nxt = order[(order.index(cur) + 1) % len(order)] if cur in order else "rtx_glow"
        sh["preset"], sh["enabled"] = nxt, (nxt != "off")
        self.cfg.save()
        self.push_toast("🌈 Шейдер переключён", [f"Активный пресет: {nxt}"], "#a855f7", 2.5)

    def _hk_toggle_ghost(self):
        ov = self.cfg.data["overlays"]
        ov["ghost_mode"] = not bool(ov.get("ghost_mode", True))
        self.cfg.save()
        self._last_hud_render_key = self._last_ks_render_key = None
        self.push_toast("👻 Режим оверлеев", ["Призрак ВКЛ (клики сквозь)" if ov["ghost_mode"] else "Режим правки! Двигай и меняй размер за угол"], "#38bdf8", 3.0)

    def _reload_config_if_changed(self):
        try:
            mt = self.cfg.config_path.stat().st_mtime
            if mt != self._last_cfg_mtime:
                self._last_cfg_mtime = mt
                self.cfg.reload()
                self._last_hud_render_key = self._last_ks_render_key = None
        except Exception:
            pass

    def _tick_fast(self):
        if self.stop_file.exists():
            try: self.stop_file.unlink()
            except Exception: pass
            self._cleanup(); self.root.quit(); return
        self._poll_hotkeys()
        ov = self.cfg.data["overlays"]
        roblox_fg = self.rust.is_roblox_focused()
        self.auto.tick_fast(self.cfg.data.get("automation", {}), roblox_fg)
        visible = (not bool(ov.get("only_over_roblox", False))) or roblox_fg
        global_ghost = bool(ov.get("ghost_mode", True))
        ks_cfg = ov["keystrokes"]
        if ks_cfg.get("enabled") and visible:
            mask, now = self.rust.poll_keystrokes(), time.perf_counter()
            if (mask & (1 << 7)) and not (self._prev_mouse_mask & (1 << 7)): self._lmb_clicks.append(now)
            if (mask & (1 << 8)) and not (self._prev_mouse_mask & (1 << 8)): self._rmb_clicks.append(now)
            self._prev_mouse_mask = mask
            while self._lmb_clicks and now - self._lmb_clicks[0] > 1.0: self._lmb_clicks.popleft()
            while self._rmb_clicks and now - self._rmb_clicks[0] > 1.0: self._rmb_clicks.popleft()
            lc, rc = len(self._lmb_clicks), len(self._rmb_clicks)
            rkey = (mask, lc if ks_cfg.get("show_mouse") else 0, rc if ks_cfg.get("show_mouse") else 0, ks_cfg.get("scale",1.0), ks_cfg.get("opacity",0.9), ks_cfg.get("accent"), bool(ks_cfg.get("show_mouse")), bool(ks_cfg.get("show_cps")), global_ghost)
            if rkey != self._last_ks_render_key or self.ov_ks._dirty_render or not self.ov_ks.visible:
                self._last_ks_render_key, self.ov_ks._dirty_render = rkey, False
                img, hb = render_keystrokes(mask, lc, rc, ks_cfg, unlocked=(not global_ghost))
                self.ov_ks.show_image(img, int(ks_cfg.get("x", 24)), int(ks_cfg.get("y", 110)), hb, global_ghost)
        else:
            self.ov_ks.hide()
        self.root.after(18, self._tick_fast)

    def _tick_slow(self):
        self._reload_config_if_changed()
        self.fps_meter.sample()
        self.auto.tick_slow(self.cfg.data.get("automation", {}))
        ov = self.cfg.data["overlays"]
        visible = (not bool(ov.get("only_over_roblox", False))) or self.rust.is_roblox_focused()
        global_ghost = bool(ov.get("ghost_mode", True))
        custom_title = (self.cfg.data.get("launch", {}).get("custom_window_title") or "").strip()
        if custom_title: self.rust.set_roblox_window_title(custom_title)

        hud_cfg = ov["hud"]
        if hud_cfg.get("enabled") and visible:
            elapsed = max(0, int(time.time() - (self.net.current.get("joined_ts") or self.start_ts)))
            mm, ss = divmod(elapsed, 60); hh, mm = divmod(mm, 60)
            timer_str = f"{hh:02d}:{mm:02d}:{ss:02d}" if hh else f"{mm:02d}:{ss:02d}"
            sh = self.cfg.data["shaders"]
            sh_lbl = sh.get("preset", "off") if sh.get("enabled") else "off"
            parts = []
            if hud_cfg.get("show_fps", True): parts.append(f"{self.fps_meter.fps} FPS")
            if hud_cfg.get("show_1low", False): parts.append(f"1% {self.fps_meter.low_1pct}")
            if hud_cfg.get("show_ping", True): parts.append(f"{self.ping_ms} ms")
            if hud_cfg.get("show_timer", True): parts.append(timer_str)
            if hud_cfg.get("show_clock", False): parts.append(time.strftime("%H:%M"))
            if hud_cfg.get("show_shader", False) and sh_lbl != "off": parts.append(f"FX:{sh_lbl}")
            hkey = (tuple(parts), hud_cfg.get("scale",1.0), hud_cfg.get("opacity",0.88), global_ghost)
            if hkey != self._last_hud_render_key or self.ov_hud._dirty_render or not self.ov_hud.visible:
                self._last_hud_render_key, self.ov_hud._dirty_render = hkey, False
                img, hb = render_mini_hud(parts, hud_cfg, unlocked=(not global_ghost))
                self.ov_hud.show_image(img, int(hud_cfg.get("x", 24)), int(hud_cfg.get("y", 20)), hb, global_ghost)
        else:
            self.ov_hud.hide()

        mus_cfg = ov["music"]
        if mus_cfg.get("enabled") and visible:
            mus_ghost = bool(mus_cfg.get("ghost_mode", True)) and global_ghost
            img, hb = render_music_card(self.music.state, self.music.get_live_position(), self.music.get_live_lyrics_triplet(), mus_cfg, unlocked=(not mus_ghost), anim_phase=time.perf_counter())
            self.ov_music._dirty_render = False
            self.ov_music.show_image(img, int(mus_cfg.get("x", 24)), int(mus_cfg.get("y", 340)), hb, mus_ghost)
        else:
            self.ov_music.hide()

        if self._toast_data and time.time() < self._toast_until:
            t_img = render_toast_card(*self._toast_data)
            self.ov_toast.show_image(t_img, self.screen_w - t_img.width - 20, self.screen_h - t_img.height - 62, {}, True)
        else:
            self.ov_toast.hide()

        ch_cfg = ov["crosshair"]
        if ch_cfg.get("enabled") and visible:
            self._redraw_crosshair(ch_cfg)
            if self.win_ch.state() != "normal":
                self.win_ch.deiconify()
                self.rust.make_window_clickthrough(_get_tk_hwnd(self.win_ch), True)
        elif self.win_ch.state() == "normal":
            self.win_ch.withdraw()

        self._apply_shaders(self.cfg.data["shaders"], visible)
        self.root.after(240, self._tick_slow)

    def run(self):
        self.root.after(50, self._tick_fast)
        self.root.after(100, self._tick_slow)
        try: self.root.mainloop()
        finally: self._cleanup()

def run_overlay_daemon():
    OverlayDaemon().run()
