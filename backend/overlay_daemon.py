import os
import sys
import time
import json
import queue
import atexit
import ctypes
import threading
from collections import deque
import tkinter as tk
from PIL import ImageTk

from .config import ConfigManager, get_data_dir
from .rust_bridge import RustCoreBridge
from .mods import SHADER_PRESETS
from .music_smtc import MusicSMTCWatcher
from .fps_etw import DxgiEtwFpsMeter
from .overlay_renderers import (
    render_music_card,
    render_keystrokes,
    render_mini_hud,
    render_server_join_card,
    render_toast_card,
    rgba_to_premul_bgra,
)
from .network_hub import RobloxNetworkHub
from .translator import translate_text, ocr_and_translate_chat
from .ocr_selector import open_ocr_region_selector, show_mini_translation_popup
from .shader_bloom import _get_roblox_rect, capture_window_thumbnail, build_bloom_overlay
from .automation import MacroAndAfkRunner, enumerate_roblox_windows, trim_background_roblox_ram
from .discord_rpc import DiscordRPCClient
from .tray import TrayController


def _get_tk_hwnd(win: tk.Toplevel) -> int:
    try:
        win.update_idletasks()
        if os.name == "nt":
            return ctypes.windll.user32.GetParent(win.winfo_id()) or win.winfo_id()
        return win.winfo_id()
    except Exception:
        return 0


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
        self.x, self.y, self.w, self.h = 0, 0, 100, 50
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
        self.fps_meter = DxgiEtwFpsMeter()
        self.net = RobloxNetworkHub()
        self.auto = MacroAndAfkRunner(self.rust)
        self.rpc = DiscordRPCClient(self.cfg.data.get("discord_rpc", {}).get("client_id", ""))
        self.tray = TrayController(self)

        self.ping_ms = -1
        self._last_cfg_mtime = 0.0
        self._running = True
        self._shader_applied_key = None
        self._hotkey_prev = {}
        self._prev_mouse_mask = 0
        self._lmb_clicks, self._rmb_clicks = deque(maxlen=80), deque(maxlen=80)
        self._last_ks_render_key, self._last_hud_render_key = None, None
        self._toast_until = 0.0
        self._toast_img = None
        self._toast_corner = "bottom_right"
        self._last_reconnect_ts = 0.0
        self._action_queue = queue.Queue()

        self.data_dir = get_data_dir()
        self.pid_file = self.data_dir / "overlay_daemon.pid"
        self.stop_file = self.data_dir / "overlay_daemon.stop"
        self.cmd_file = self.data_dir / "overlay_daemon.cmd"
        self.live_srv_file = self.data_dir / "live_server.json"
        self.live_rpc_file = self.data_dir / "live_rpc.json"

        for f in (self.stop_file, self.cmd_file):
            if f.exists():
                try: f.unlink()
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

        # Start persistent subsystems
        self.fps_meter.start()
        self.tray.start()
        mus_cfg = self.cfg.data["overlays"]["music"]
        self.music.set_options(bool(mus_cfg.get("enabled")), mus_cfg.get("source_filter", "all"))

        threading.Thread(target=self._ping_loop, daemon=True).start()
        threading.Thread(target=self._network_log_loop, daemon=True).start()

    def _cleanup(self):
        self._running = False
        try: self.music.stop()
        except Exception: pass
        try: self.fps_meter.stop()
        except Exception: pass
        try: self.tray.stop()
        except Exception: pass
        try: self.rust.reset_gamma_ramp()
        except Exception: pass
        try:
            self.rpc.clear()
            self.rpc.close()
        except Exception:
            pass
        try:
            if self.pid_file.exists() and self.pid_file.read_text().strip() == str(os.getpid()):
                self.pid_file.unlink()
        except Exception:
            pass

    def schedule_ui_action(self, action: str):
        self._action_queue.put(action)

    def _process_queued_actions(self):
        # Also poll command file written by Settings UI (e.g. test_server_toast)
        if self.cmd_file.exists():
            try:
                cmd_txt = self.cmd_file.read_text(encoding="utf-8").strip()
                self.cmd_file.unlink(missing_ok=True)
                if cmd_txt:
                    self._action_queue.put(cmd_txt)
            except Exception:
                pass

        while not self._action_queue.empty():
            act = self._action_queue.get_nowait()
            if act == "exit":
                self._cleanup()
                self.root.quit()
                return
            elif act == "toggle_ghost":
                self._hk_toggle_ghost()
            elif act in ("toggle_hud", "toggle_keystrokes", "toggle_music", "toggle_crosshair"):
                self._toggle_ov_flag(act.replace("toggle_", ""))
            elif act == "toggle_shaders":
                sh = self.cfg.data["shaders"]
                en = not bool(sh.get("enabled", False))
                sh["enabled"] = en
                if en and sh.get("preset") == "off":
                    sh["preset"] = "rtx_glow"
                self.cfg.save()
            elif act == "reset_shaders":
                self.cfg.data["shaders"]["enabled"] = False
                self.cfg.data["shaders"]["preset"] = "off"
                self.cfg.save()
                self.rust.reset_gamma_ramp()
            elif act == "trim_ram":
                cnt = trim_background_roblox_ram(self.rust)
                for _hwnd, pid in enumerate_roblox_windows():
                    self.rust.trim_process_ram(pid)
                self.push_toast("⚡ Rust Eco-RAM", [f"Память Roblox оптимизирована ({max(cnt, len(enumerate_roblox_windows()))} ок.)"], "#22c55e", 3.0)
            elif act == "rejoin":
                self._rejoin_current(False)
            elif act == "ocr_select":
                self._hk_translate_ocr()
            elif act == "test_server_toast":
                sample = {
                    "place_id": 0,
                    "game_name": self.net.current.get("game_name") or "Пример игры Roblox",
                    "game_icon_path": self.net.current.get("game_icon_path") or "",
                    "server_type": self.net.current.get("server_type") or "public",
                    "full_location": self.net.current.get("full_location") or "Frankfurt, Hesse, Germany",
                    "flag_path": self.net.current.get("flag_path") or "",
                    "server_uptime_sec": self.net.current.get("server_uptime_sec") if self.net.current.get("server_uptime_sec", -1) >= 0 else 5420,
                }
                self.push_server_toast(sample, False)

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

    def push_toast(self, title: str, lines: list, accent: str = "#38bdf8", duration: float = 5.0):
        self._toast_img = render_toast_card(title, lines, accent)
        self._toast_corner = self.cfg.data.get("network", {}).get("toast_corner", "bottom_right")
        self._toast_until = time.time() + duration

    def push_server_toast(self, srv: dict, is_blacklisted: bool = False):
        net_cfg = self.cfg.data.get("network", {})
        self._toast_img = render_server_join_card(srv, net_cfg, is_blacklisted=is_blacklisted)
        self._toast_corner = net_cfg.get("toast_corner", "bottom_right")
        dur = max(2, min(20, int(net_cfg.get("toast_duration_sec", 6))))
        self._toast_until = time.time() + dur

    def _toast_coords(self, w: int, h: int) -> tuple:
        c = self._toast_corner or "bottom_right"
        if c == "top_right":
            return (self.screen_w - w - 18, 18)
        elif c == "top_left":
            return (18, 18)
        elif c == "bottom_left":
            return (18, self.screen_h - h - 58)
        return (self.screen_w - w - 18, self.screen_h - h - 58)

    def _ping_loop(self):
        """Real ICMP Echo ping strictly to the current Roblox game server IP (no fake website ping!)."""
        while self._running:
            try:
                srv = self.net.current
                ip = srv.get("server_ip") or ""
                if srv.get("in_game") and ip and not ip.startswith("127."):
                    rtt = self.rust.icmp_ping_ip(ip, timeout_ms=1200)
                    self.ping_ms = rtt if rtt >= 0 else -1
                else:
                    self.ping_ms = -1
            except Exception:
                self.ping_ms = -1
            time.sleep(2.0)

    def _write_json_atomic(self, path, data: dict):
        try:
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            tmp.replace(path)
        except Exception:
            pass

    def _network_log_loop(self):
        while self._running:
            try:
                wins = enumerate_roblox_windows()
                pids = [pid for _hwnd, pid in wins]
                self.fps_meter.set_target_pids(pids)

                changed, disc_code, srv = self.net.poll_log(roblox_running=bool(wins))
                self._write_json_atomic(self.live_srv_file, srv)

                net_cfg = self.cfg.data.get("network", {})
                if changed and srv.get("in_game"):
                    cc = (srv.get("country_code") or "").upper()
                    bl = [c.upper() for c in net_cfg.get("blacklist_regions", [])]
                    is_bad = bool(cc and cc in bl and net_cfg.get("auto_warn_blacklist", True))
                    if net_cfg.get("server_toast_enabled", True):
                        self.push_server_toast(srv, is_blacklisted=is_bad)

                if disc_code and net_cfg.get("auto_reconnect", False):
                    if disc_code in net_cfg.get("reconnect_codes", [277, 278, 279]) and srv.get("place_id") and (time.time() - self._last_reconnect_ts > 20):
                        self._last_reconnect_ts = time.time()
                        self.push_toast(f"🔄 Авто-реконнект (Код {disc_code})", ["Переподключаемся к серверу..."], "#a855f7", 4.5)
                        self._rejoin_current(False)

                # Smart Discord RPC v4.0 (Custom Client ID + real status reporting + game icon URL)
                rpc_cfg = self.cfg.data.get("discord_rpc", {})
                stealth = bool(self.cfg.data.get("launch", {}).get("stealth_mode", False))
                self.rpc.set_client_id(rpc_cfg.get("client_id", ""))
                if rpc_cfg.get("enabled") and not stealth:
                    if srv.get("in_game"):
                        det = srv.get("game_name") or f"Roblox ({srv.get('place_id')})" if rpc_cfg.get("show_game", True) else "Играет в Roblox"
                        reg_part = f"{srv.get('region_label')}" if (rpc_cfg.get("show_region", True) and srv.get("region_label")) else ""
                        st_custom = rpc_cfg.get("custom_state") or "SupSpeedyStrap"
                        state_line = f"{reg_part} • {st_custom}" if reg_part else st_custom
                        ts_val = int(srv.get("joined_ts")) if (rpc_cfg.get("show_timer", True) and srv.get("joined_ts")) else None
                        self.rpc.update(det, state_line, start_ts=ts_val, large_image=srv.get("game_icon_url") or "", large_text=det)
                    else:
                        self.rpc.update("SupSpeedyStrap v4.0", rpc_cfg.get("custom_state") or "В меню лаунчера", start_ts=None)
                else:
                    self.rpc.clear()
                    if stealth and rpc_cfg.get("enabled"):
                        self.rpc.status.update({"connected": False, "code": "stealth", "message": "На паузе (Стелс-режим)"})
                self._write_json_atomic(self.live_rpc_file, self.rpc.status)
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
        if not tr_cfg.get("enabled", True):
            return
        def on_saved(region):
            self.cfg.data["translator"]["ocr_region"] = region
            self.cfg.save()
        def on_res(region, res):
            self.root.after(0, lambda: show_mini_translation_popup(
                self.root, self.screen_w, self.screen_h, region,
                res.get("original", ""), res.get("translated", ""),
                res.get("error", "") if not res.get("ok") else "",
            ))
        self.root.after(0, lambda: open_ocr_region_selector(
            self.root, self.screen_w, self.screen_h,
            tr_cfg.get("incoming_lang", "ru"),
            on_region_saved=on_saved,
            on_result=on_res,
        ))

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
            key_str = (hk.get(name) or "").strip()
            if not key_str:
                continue
            down = self.rust.is_hotkey_down(key_str)
            if down and not self._hotkey_prev.get(name, False):
                fn()
            self._hotkey_prev[name] = down

    def _toggle_ov_flag(self, key: str):
        d = self.cfg.data["overlays"][key]
        new_state = not bool(d.get("enabled", False))
        d["enabled"] = new_state
        # Stage 4 Item 6: when enabling, snap to top-left (0, 0) & never force Ghost Mode!
        if new_state and key in ("hud", "keystrokes", "music"):
            d["x"] = 0
            d["y"] = 0
        self.cfg.save()
        self._last_hud_render_key = self._last_ks_render_key = None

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
        ov["ghost_mode"] = not bool(ov.get("ghost_mode", False))
        self.cfg.save()
        self._last_hud_render_key = self._last_ks_render_key = None
        self.push_toast("👻 Режим призрака", ["ВКЛ (клики сквозь)" if ov["ghost_mode"] else "ВЫКЛ (можно двигать и ресайзить)"], "#38bdf8", 3.0)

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

        self._process_queued_actions()
        if not self._running:
            return

        self._poll_hotkeys()
        ov = self.cfg.data["overlays"]
        roblox_fg = self.rust.is_roblox_focused()
        self.auto.tick_fast(self.cfg.data.get("automation", {}), roblox_fg)
        visible = (not bool(ov.get("only_over_roblox", False))) or roblox_fg
        global_ghost = bool(ov.get("ghost_mode", False))

        ks_cfg = ov["keystrokes"]
        if ks_cfg.get("enabled") and visible:
            mask, now = self.rust.poll_keystrokes(), time.perf_counter()
            if (mask & (1 << 7)) and not (self._prev_mouse_mask & (1 << 7)): self._lmb_clicks.append(now)
            if (mask & (1 << 8)) and not (self._prev_mouse_mask & (1 << 8)): self._rmb_clicks.append(now)
            self._prev_mouse_mask = mask
            while self._lmb_clicks and now - self._lmb_clicks[0] > 1.0: self._lmb_clicks.popleft()
            while self._rmb_clicks and now - self._rmb_clicks[0] > 1.0: self._rmb_clicks.popleft()
            lc, rc = len(self._lmb_clicks), len(self._rmb_clicks)
            rkey = (mask, lc if ks_cfg.get("show_mouse") else 0, rc if ks_cfg.get("show_mouse") else 0, ks_cfg.get("scale",1.0), ks_cfg.get("opacity",0.9), ks_cfg.get("accent"), bool(ks_cfg.get("show_mouse")), bool(ks_cfg.get("show_cps")), global_ghost, ks_cfg.get("x",0), ks_cfg.get("y",0))
            if rkey != self._last_ks_render_key or self.ov_ks._dirty_render or not self.ov_ks.visible:
                self._last_ks_render_key, self.ov_ks._dirty_render = rkey, False
                img, hb = render_keystrokes(mask, lc, rc, ks_cfg, unlocked=(not global_ghost))
                self.ov_ks.show_image(img, int(ks_cfg.get("x", 0)), int(ks_cfg.get("y", 0)), hb, global_ghost)
        else:
            self.ov_ks.hide()

        self.root.after(18, self._tick_fast)

    def _tick_slow(self):
        self._reload_config_if_changed()
        self.fps_meter.sample()
        self.auto.tick_slow(self.cfg.data.get("automation", {}))

        ov = self.cfg.data["overlays"]
        visible = (not bool(ov.get("only_over_roblox", False))) or self.rust.is_roblox_focused()
        global_ghost = bool(ov.get("ghost_mode", False))

        custom_title = (self.cfg.data.get("launch", {}).get("custom_window_title") or "").strip()
        if custom_title:
            self.rust.set_roblox_window_title(custom_title)

        # --- 1. MINI-HUD (Real ETW FPS, Real Server ICMP Ping, Strict In-Game Timer!) ---
        hud_cfg = ov["hud"]
        if hud_cfg.get("enabled") and visible:
            srv = self.net.current
            in_game = bool(srv.get("in_game", False))
            sh = self.cfg.data["shaders"]
            sh_lbl = sh.get("preset", "off") if sh.get("enabled") else "off"

            parts = []
            if hud_cfg.get("show_fps", True):
                if self.fps_meter.fps > 0:
                    parts.append(f"{self.fps_meter.fps} FPS")
                elif self.fps_meter.needs_admin:
                    parts.append("FPS: Админ")
                else:
                    parts.append("— FPS")

            if hud_cfg.get("show_1low", False):
                parts.append(f"1% {self.fps_meter.low_1pct}" if self.fps_meter.low_1pct > 0 else "1% —")

            if hud_cfg.get("show_ping", True):
                if in_game and self.ping_ms >= 0:
                    parts.append(f"{self.ping_ms} ms")
                else:
                    parts.append("— ms")

            # Server Timer ONLY counts while actually on a Roblox server!
            if hud_cfg.get("show_timer", True) and in_game and srv.get("joined_ts", 0) > 0:
                elapsed = max(0, int(time.time() - float(srv["joined_ts"])))
                mm, ss = divmod(elapsed, 60)
                hh, mm = divmod(mm, 60)
                parts.append(f"{hh:02d}:{mm:02d}:{ss:02d}" if hh else f"{mm:02d}:{ss:02d}")

            if hud_cfg.get("show_clock", False):
                parts.append(time.strftime("%H:%M"))
            if hud_cfg.get("show_shader", False) and sh_lbl != "off":
                parts.append(f"FX:{sh_lbl}")

            hkey = (tuple(parts), hud_cfg.get("scale", 1.0), hud_cfg.get("opacity", 0.88), global_ghost, hud_cfg.get("x", 0), hud_cfg.get("y", 0))
            if hkey != self._last_hud_render_key or self.ov_hud._dirty_render or not self.ov_hud.visible:
                self._last_hud_render_key, self.ov_hud._dirty_render = hkey, False
                img, hb = render_mini_hud(parts, hud_cfg, unlocked=(not global_ghost))
                self.ov_hud.show_image(img, int(hud_cfg.get("x", 0)), int(hud_cfg.get("y", 0)), hb, global_ghost)
        else:
            self.ov_hud.hide()

        # --- 2. AURAHUD-POWERED GLASS MUSIC MINI-PLAYER ---
        mus_cfg = ov["music"]
        mus_enabled = bool(mus_cfg.get("enabled", False))
        self.music.set_options(mus_enabled, mus_cfg.get("source_filter", "all"))
        if mus_enabled and visible:
            snap = self.music.get_snapshot()
            auto_hide = bool(mus_cfg.get("auto_hide_idle", False))
            if auto_hide and (not snap.get("active") or not snap.get("playing")):
                self.ov_music.hide()
            else:
                mus_ghost = bool(mus_cfg.get("ghost_mode", False)) or global_ghost
                pos_sec = self.music.get_live_position()
                triplet = self.music.get_live_lyrics_triplet(float(mus_cfg.get("lyrics_offset", 0.0)))
                img, hb = render_music_card(snap, pos_sec, triplet, mus_cfg, unlocked=(not mus_ghost), anim_phase=time.perf_counter())
                self.ov_music._dirty_render = False
                self.ov_music.show_image(img, int(mus_cfg.get("x", 0)), int(mus_cfg.get("y", 0)), hb, mus_ghost)
        else:
            self.ov_music.hide()

        # --- 3. VOIDSTRAP-STYLE SERVER JOIN / SYSTEM TOAST ---
        if self._toast_img is not None and time.time() < self._toast_until:
            tx, ty = self._toast_coords(self._toast_img.width, self._toast_img.height)
            self.ov_toast.show_image(self._toast_img, tx, ty, {}, True)
        else:
            self.ov_toast.hide()

        # --- 4. CROSSHAIR (always centered & click-through) ---
        ch_cfg = ov["crosshair"]
        if ch_cfg.get("enabled") and visible:
            self._redraw_crosshair(ch_cfg)
            if self.win_ch.state() != "normal":
                self.win_ch.deiconify()
                self.rust.make_window_clickthrough(_get_tk_hwnd(self.win_ch), True)
        elif self.win_ch.state() == "normal":
            self.win_ch.withdraw()

        # --- 5. SAFE POST-FX SHADERS ---
        self._apply_shaders(self.cfg.data["shaders"], visible)

        self.root.after(240, self._tick_slow)

    def run(self):
        self.root.after(50, self._tick_fast)
        self.root.after(100, self._tick_slow)
        try:
            self.root.mainloop()
        finally:
            self._cleanup()


def run_overlay_daemon():
    OverlayDaemon().run()
