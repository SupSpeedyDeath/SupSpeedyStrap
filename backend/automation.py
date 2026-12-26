import os
import time
import ctypes
import threading


def enumerate_roblox_windows() -> list:
    if os.name != "nt":
        return []
    u32, k32 = ctypes.windll.user32, ctypes.windll.kernel32
    found = []
    WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_ssize_t, ctypes.c_ssize_t)

    def cb(hwnd, _lp):
        if not u32.IsWindowVisible(hwnd):
            return True
        pid = ctypes.c_uint32(0)
        u32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if not pid.value:
            return True
        hproc = k32.OpenProcess(0x1000, False, pid.value)
        if not hproc:
            return True
        try:
            buf, sz = ctypes.create_unicode_buffer(512), ctypes.c_uint32(512)
            if k32.QueryFullProcessImageNameW(hproc, 0, buf, ctypes.byref(sz)):
                if buf.value.lower().endswith("robloxplayerbeta.exe"):
                    found.append((int(hwnd), int(pid.value)))
        finally:
            k32.CloseHandle(hproc)
        return True

    u32.EnumWindows(WNDENUMPROC(cb), 0)
    return found


def arrange_roblox_grid(layout: str, rust) -> dict:
    wins = enumerate_roblox_windows()
    if not wins:
        return {"ok": False, "error": "Открытых окон Roblox не найдено.", "count": 0}
    sw, sh = rust.get_screen_size()
    work_h = max(400, sh - 44)
    n, rects = len(wins), []
    if layout == "1x2":
        w = sw // 2
        rects = [((i % 2) * w, 0, w, work_h) for i in range(n)]
    elif layout == "2x2":
        w, h = sw // 2, work_h // 2
        rects = [((i % 2) * w, ((i // 2) % 2) * h, w, h) for i in range(n)]
    elif layout == "2x3":
        w, h = sw // 3, work_h // 2
        rects = [((i % 3) * w, ((i // 3) % 2) * h, w, h) for i in range(n)]
    elif layout == "focus_side":
        main_w = int(sw * 0.68)
        side_w = sw - main_w
        rects.append((0, 0, main_w, work_h))
        side_h = work_h // max(1, n - 1)
        for i in range(1, n):
            rects.append((main_w, (i - 1) * side_h, side_w, side_h))
    else:
        w = sw // min(n, 2)
        rects = [((i % 2) * w, 0, w, work_h) for i in range(n)]
    for (hwnd, _pid), (x, y, w, h) in zip(wins, rects):
        rust.move_window_exact(hwnd, x, y, w, h)
    return {"ok": True, "count": n, "layout": layout}


def trim_background_roblox_ram(rust) -> int:
    if os.name != "nt":
        return 0
    fg = int(ctypes.windll.user32.GetForegroundWindow())
    return sum(1 for hwnd, pid in enumerate_roblox_windows() if hwnd != fg and rust.trim_process_ram(pid))


class MacroAndAfkRunner:
    def __init__(self, rust):
        self.rust = rust
        self._last_click_ts = 0.0
        self._ac_toggled = False
        self._ac_prev_key = False
        self._macro_prev_keys = {}
        self._macro_running = set()
        self._last_afk_pulse_ts = 0.0
        self._last_eco_trim_ts = 0.0

    def _run_macro_steps(self, macro_id: str, steps: list):
        try:
            for st in steps:
                t = st.get("type", "key")
                delay = max(5, min(5000, int(st.get("delay_ms", 25)))) / 1000.0
                if t == "key":
                    k = st.get("key", "")
                    if k:
                        self.rust.send_key(k, False)
                        time.sleep(0.022)
                        self.rust.send_key(k, True)
                elif t == "mouse":
                    btn = st.get("button", "lmb")
                    self.rust.send_mouse_btn(btn, False)
                    time.sleep(0.018)
                    self.rust.send_mouse_btn(btn, True)
                elif t == "mouse_move":
                    dx = int(st.get("dx", 0))
                    dy = int(st.get("dy", 0))
                    self.rust.send_mouse_move(dx, dy)
                time.sleep(delay)
        finally:
            self._macro_running.discard(macro_id)

    def tick_fast(self, auto_cfg: dict, roblox_focused: bool):
        if not roblox_focused:
            return
        ac = auto_cfg.get("autoclicker", {})
        trig_ac = (ac.get("trigger_key") or "").strip()
        if ac.get("enabled") and trig_ac:
            down = self.rust.is_hotkey_down(trig_ac)
            if ac.get("mode", "hold") == "toggle":
                if down and not self._ac_prev_key:
                    self._ac_toggled = not self._ac_toggled
                self._ac_prev_key = down
                active = self._ac_toggled
            else:
                active = down
            if active:
                cps = max(1, min(25, int(ac.get("cps", 12))))
                now = time.perf_counter()
                if now - self._last_click_ts >= (1.0 / cps):
                    self._last_click_ts = now
                    btn = ac.get("button", "lmb")
                    self.rust.send_mouse_btn(btn, False)
                    self.rust.send_mouse_btn(btn, True)

        for m in auto_cfg.get("macros", []):
            if not m.get("enabled"):
                continue
            mid = m.get("id", m.get("name", "m"))
            trig = (m.get("trigger_key") or "").strip()
            if not trig:
                continue
            down = self.rust.is_hotkey_down(trig)
            prev = self._macro_prev_keys.get(mid, False)
            self._macro_prev_keys[mid] = down
            should_fire = (down and not prev) if m.get("mode", "once") == "once" else down
            if should_fire and mid not in self._macro_running:
                self._macro_running.add(mid)
                threading.Thread(target=self._run_macro_steps, args=(mid, list(m.get("steps", []))), daemon=True).start()

    def tick_slow(self, auto_cfg: dict):
        now = time.time()
        if auto_cfg.get("anti_afk_enabled"):
            interval_sec = max(60, int(auto_cfg.get("anti_afk_interval_min", 14)) * 60)
            if (self.rust.get_idle_ms() / 1000.0) >= interval_sec and (now - self._last_afk_pulse_ts) >= 60:
                if enumerate_roblox_windows():
                    self.rust.send_safe_afk_pulse()
                    self._last_afk_pulse_ts = now
        if auto_cfg.get("eco_ram_auto") and (now - self._last_eco_trim_ts) >= 60:
            self._last_eco_trim_ts = now
            trim_background_roblox_ram(self.rust)
