import os
import ctypes
from pathlib import Path
from .config import get_resource_dir

VK_MAP = {
    "F1": 0x70, "F2": 0x71, "F3": 0x72, "F4": 0x73,
    "F5": 0x74, "F6": 0x75, "F7": 0x76, "F8": 0x77,
    "F9": 0x78, "F10": 0x79, "F11": 0x7A, "F12": 0x7B,
    "INSERT": 0x2D, "HOME": 0x24, "END": 0x23, "DELETE": 0x2E,
    "PAGEUP": 0x21, "PAGEDOWN": 0x22, "PGUP": 0x21, "PGDN": 0x22,
    "SPACE": 0x20, "SHIFT": 0x10, "CTRL": 0x11, "CONTROL": 0x11, "ALT": 0x12,
    "TAB": 0x09, "ENTER": 0x0D, "ESC": 0x1B, "ESCAPE": 0x1B, "BACKSPACE": 0x08,
    "CAPSLOCK": 0x14, "PAUSE": 0x13, "PRINTSCREEN": 0x2C,
    "UP": 0x26, "DOWN": 0x28, "LEFT": 0x25, "RIGHT": 0x27,
    "ARROWUP": 0x26, "ARROWDOWN": 0x28, "ARROWLEFT": 0x25, "ARROWRIGHT": 0x27,
    "LMB": 0x01, "RMB": 0x02, "MMB": 0x04, "MOUSE3": 0x04,
    "XBUTTON1": 0x05, "MOUSE4": 0x05, "XBUTTON2": 0x06, "MOUSE5": 0x06,
    "NUM0": 0x60, "NUM1": 0x61, "NUM2": 0x62, "NUM3": 0x63, "NUM4": 0x64,
    "NUM5": 0x65, "NUM6": 0x66, "NUM7": 0x67, "NUM8": 0x68, "NUM9": 0x69,
    "NUMPAD0": 0x60, "NUMPAD1": 0x61, "NUMPAD2": 0x62, "NUMPAD3": 0x63, "NUMPAD4": 0x64,
    "NUMPAD5": 0x65, "NUMPAD6": 0x66, "NUMPAD7": 0x67, "NUMPAD8": 0x68, "NUMPAD9": 0x69,
    "NUMPADMULTIPLY": 0x6A, "NUMPADADD": 0x6B, "NUMPADSUBTRACT": 0x6D,
    "NUMPADDECIMAL": 0x6E, "NUMPADDIVIDE": 0x6F,
    "MINUS": 0xBD, "EQUAL": 0xBB, "BRACKETLEFT": 0xDB, "BRACKETRIGHT": 0xDD,
    "BACKSLASH": 0xDC, "SEMICOLON": 0xBA, "QUOTE": 0xDE, "COMMA": 0xBC,
    "PERIOD": 0xBE, "SLASH": 0xBF, "BACKQUOTE": 0xC0, "`": 0xC0,
    "-": 0xBD, "=": 0xBB, "[": 0xDB, "]": 0xDD, "\\": 0xDC, ";": 0xBA, "'": 0xDE,
    ",": 0xBC, ".": 0xBE, "/": 0xBF,
}
for _c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789":
    VK_MAP[_c] = ord(_c)

MOD_VKS = {"CTRL": 0x11, "CONTROL": 0x11, "SHIFT": 0x10, "ALT": 0x12}


class RustCoreBridge:
    def __init__(self):
        self._dll = None
        self._mode = "python-fallback"
        self._py_mutex_handles = []
        self._multi_active = False
        self._load_dll()

    def _load_dll(self):
        if os.name != "nt":
            return
        res = get_resource_dir()
        candidates = [
            res / "ssstrap_core.dll",
            Path(__file__).resolve().parent.parent / "ssstrap_core.dll",
            Path(__file__).resolve().parent.parent / "rust_core" / "target" / "release" / "ssstrap_core.dll",
        ]
        for path in candidates:
            if path.exists():
                try:
                    dll = ctypes.CDLL(str(path))
                    dll.ss_core_version.restype = ctypes.c_uint32
                    dll.ss_enable_multi_instance.restype = ctypes.c_int32
                    dll.ss_disable_multi_instance.restype = ctypes.c_int32
                    dll.ss_get_idle_ms.restype = ctypes.c_uint32
                    dll.ss_send_safe_afk_pulse.restype = ctypes.c_int32
                    dll.ss_trim_process_ram.argtypes = [ctypes.c_uint32]
                    dll.ss_trim_process_ram.restype = ctypes.c_int32
                    dll.ss_is_key_down.argtypes = [ctypes.c_int32]
                    dll.ss_is_key_down.restype = ctypes.c_int32

                    if hasattr(dll, "ss_poll_keystrokes"):
                        dll.ss_poll_keystrokes.restype = ctypes.c_uint32
                    if hasattr(dll, "ss_make_window_clickthrough"):
                        dll.ss_make_window_clickthrough.argtypes = [ctypes.c_ssize_t, ctypes.c_int32]
                        dll.ss_make_window_clickthrough.restype = ctypes.c_int32
                    if hasattr(dll, "ss_set_window_alpha"):
                        dll.ss_set_window_alpha.argtypes = [ctypes.c_ssize_t, ctypes.c_uint8]
                        dll.ss_set_window_alpha.restype = ctypes.c_int32
                    if hasattr(dll, "ss_get_foreground_is_roblox"):
                        dll.ss_get_foreground_is_roblox.restype = ctypes.c_int32
                    if hasattr(dll, "ss_set_roblox_window_title"):
                        dll.ss_set_roblox_window_title.argtypes = [ctypes.c_wchar_p]
                        dll.ss_set_roblox_window_title.restype = ctypes.c_int32
                    if hasattr(dll, "ss_set_gamma_ramp"):
                        dll.ss_set_gamma_ramp.argtypes = [
                            ctypes.c_float, ctypes.c_float, ctypes.c_float,
                            ctypes.c_float, ctypes.c_float, ctypes.c_float,
                        ]
                        dll.ss_set_gamma_ramp.restype = ctypes.c_int32
                    if hasattr(dll, "ss_reset_gamma_ramp"):
                        dll.ss_reset_gamma_ramp.restype = ctypes.c_int32
                    if hasattr(dll, "ss_update_layered_rgba"):
                        dll.ss_update_layered_rgba.argtypes = [
                            ctypes.c_ssize_t, ctypes.c_int32, ctypes.c_int32,
                            ctypes.c_int32, ctypes.c_int32, ctypes.c_void_p,
                        ]
                        dll.ss_update_layered_rgba.restype = ctypes.c_int32
                    if hasattr(dll, "ss_send_key_vk"):
                        dll.ss_send_key_vk.argtypes = [ctypes.c_uint16, ctypes.c_int32]
                        dll.ss_send_key_vk.restype = ctypes.c_int32
                    if hasattr(dll, "ss_send_mouse_btn"):
                        dll.ss_send_mouse_btn.argtypes = [ctypes.c_int32, ctypes.c_int32]
                        dll.ss_send_mouse_btn.restype = ctypes.c_int32
                    if hasattr(dll, "ss_send_mouse_move"):
                        dll.ss_send_mouse_move.argtypes = [ctypes.c_int32, ctypes.c_int32]
                        dll.ss_send_mouse_move.restype = ctypes.c_int32
                    if hasattr(dll, "ss_icmp_ping_ipv4"):
                        dll.ss_icmp_ping_ipv4.argtypes = [ctypes.c_uint8, ctypes.c_uint8, ctypes.c_uint8, ctypes.c_uint8, ctypes.c_uint32]
                        dll.ss_icmp_ping_ipv4.restype = ctypes.c_int32
                    if hasattr(dll, "ss_get_screen_size"):
                        dll.ss_get_screen_size.argtypes = [ctypes.POINTER(ctypes.c_int32), ctypes.POINTER(ctypes.c_int32)]
                        dll.ss_get_screen_size.restype = ctypes.c_int32
                    if hasattr(dll, "ss_move_window_exact"):
                        dll.ss_move_window_exact.argtypes = [
                            ctypes.c_ssize_t, ctypes.c_int32, ctypes.c_int32, ctypes.c_int32, ctypes.c_int32
                        ]
                        dll.ss_move_window_exact.restype = ctypes.c_int32

                    _ = dll.ss_core_version()
                    self._dll = dll
                    self._mode = "rust-native"
                    return
                except Exception:
                    continue

    def status(self) -> dict:
        ver = int(self._dll.ss_core_version()) if self._dll else 0
        return {"native_rust": self._dll is not None, "mode": self._mode, "core_version": ver, "multi_instance_active": self._multi_active}

    def enable_multi_instance(self) -> bool:
        if self._dll:
            ok = bool(self._dll.ss_enable_multi_instance())
            self._multi_active = ok
            return ok
        if os.name == "nt":
            try:
                k32 = ctypes.windll.kernel32
                h1 = k32.CreateMutexW(None, True, "ROBLOX_singletonEvent")
                h2 = k32.CreateMutexW(None, True, "ROBLOX_singletonMutex")
                if h1: self._py_mutex_handles.append(h1)
                if h2: self._py_mutex_handles.append(h2)
                self._multi_active = bool(self._py_mutex_handles)
                return self._multi_active
            except Exception:
                return False
        return False

    def disable_multi_instance(self) -> bool:
        if self._dll:
            self._dll.ss_disable_multi_instance()
            self._multi_active = False
            return True
        if os.name == "nt":
            k32 = ctypes.windll.kernel32
            for h in self._py_mutex_handles:
                try: k32.CloseHandle(h)
                except Exception: pass
            self._py_mutex_handles.clear()
        self._multi_active = False
        return True

    def get_idle_ms(self) -> int:
        return int(self._dll.ss_get_idle_ms()) if self._dll else 0

    def send_safe_afk_pulse(self) -> bool:
        return bool(self._dll.ss_send_safe_afk_pulse()) if self._dll else False

    def send_mouse_move(self, dx: int, dy: int = 0) -> bool:
        if self._dll and hasattr(self._dll, "ss_send_mouse_move"):
            return bool(self._dll.ss_send_mouse_move(int(dx), int(dy)))
        if os.name == "nt":
            try:
                ctypes.windll.user32.mouse_event(0x0001, int(dx), int(dy), 0, 0)
                return True
            except Exception:
                pass
        return False

    def send_key(self, key_name: str, is_up: bool = False) -> bool:
        vk = VK_MAP.get(str(key_name).upper(), 0)
        if not vk:
            return False
        if self._dll and hasattr(self._dll, "ss_send_key_vk"):
            return bool(self._dll.ss_send_key_vk(vk, 1 if is_up else 0))
        if os.name == "nt":
            try:
                ctypes.windll.user32.keybd_event(vk, 0, 0x0002 if is_up else 0, 0)
                return True
            except Exception:
                pass
        return False

    def send_mouse_btn(self, button: str = "lmb", is_up: bool = False) -> bool:
        b = str(button).lower()
        btn = 0 if b == "lmb" else (1 if b == "rmb" else 2)
        if self._dll and hasattr(self._dll, "ss_send_mouse_btn"):
            return bool(self._dll.ss_send_mouse_btn(btn, 1 if is_up else 0))
        if os.name == "nt":
            try:
                flag = {(0, False): 2, (0, True): 4, (1, False): 8, (1, True): 16, (2, False): 32, (2, True): 64}[(btn, is_up)]
                ctypes.windll.user32.mouse_event(flag, 0, 0, 0, 0)
                return True
            except Exception:
                pass
        return False

    def icmp_ping_ip(self, ip_str: str, timeout_ms: int = 1200) -> int:
        """Native Win32 ICMP ping to IPv4 string. Returns RTT ms or -1."""
        if not ip_str or os.name != "nt":
            return -1
        parts = ip_str.strip().split(".")
        if len(parts) != 4:
            return -1
        try:
            octets = [int(p) for p in parts]
            if any(o < 0 or o > 255 for o in octets):
                return -1
        except Exception:
            return -1

        if self._dll and hasattr(self._dll, "ss_icmp_ping_ipv4"):
            return int(self._dll.ss_icmp_ping_ipv4(octets[0], octets[1], octets[2], octets[3], int(timeout_ms)))

        # Pure ctypes iphlpapi fallback
        try:
            iphlp = ctypes.windll.iphlpapi
            iphlp.IcmpCreateFile.restype = ctypes.c_void_p
            h = iphlp.IcmpCreateFile()
            if not h or h == -1:
                return -1
            dest = octets[0] | (octets[1] << 8) | (octets[2] << 16) | (octets[3] << 24)
            req = b"SupSpeedyStrap16"
            rep = ctypes.create_string_buffer(128)
            cnt = iphlp.IcmpSendEcho(ctypes.c_void_p(h), ctypes.c_uint32(dest), req, len(req), None, rep, 128, int(timeout_ms))
            iphlp.IcmpCloseHandle(ctypes.c_void_p(h))
            if cnt == 0:
                return -1
            import struct
            _addr, status, rtt = struct.unpack_from("<III", rep.raw, 0)
            return int(rtt) if status == 0 else -1
        except Exception:
            return -1

    def trim_process_ram(self, pid: int) -> bool:
        if self._dll:
            return bool(self._dll.ss_trim_process_ram(int(pid)))
        if os.name == "nt":
            try:
                k32 = ctypes.windll.kernel32
                psapi = ctypes.windll.psapi
                h = k32.OpenProcess(0x0400 | 0x0100, False, int(pid))
                if not h: return False
                ok = bool(psapi.EmptyWorkingSet(h))
                k32.CloseHandle(h)
                return ok
            except Exception:
                return False
        return False

    def is_key_down(self, vk: int) -> bool:
        if not vk:
            return False
        if self._dll:
            return bool(self._dll.ss_is_key_down(int(vk)))
        if os.name == "nt":
            try: return bool(ctypes.windll.user32.GetAsyncKeyState(int(vk)) & 0x8000)
            except Exception: return False
        return False

    def is_hotkey_down(self, combo_str: str) -> bool:
        """
        Supports single keys ("F6", "Z", "MOUSE4", "NUM1") AND combinations ("CTRL+SHIFT+H", "ALT+F4").
        Also ensures unwanted modifiers are NOT held when triggering a single non-modifier key combo.
        """
        raw = (combo_str or "").strip().upper()
        if not raw:
            return False
        tokens = [t.strip() for t in raw.split("+") if t.strip()]
        if not tokens:
            return False

        req_mods = set()
        main_vks = []
        for tok in tokens:
            if tok in MOD_VKS and len(tokens) > 1:
                req_mods.add(MOD_VKS[tok])
            else:
                vk = VK_MAP.get(tok, 0)
                if not vk:
                    return False
                main_vks.append(vk)

        if not main_vks:
            return False

        # All required modifiers & main keys must be down
        for mvk in req_mods:
            if not self.is_key_down(mvk):
                return False
        for vk in main_vks:
            if not self.is_key_down(vk):
                return False

        # If combo specifies modifiers, ensure extra modifiers aren't accidentally held
        if req_mods:
            for mvk in (0x10, 0x11, 0x12):
                if mvk not in req_mods and mvk not in main_vks and self.is_key_down(mvk):
                    return False

        return True

    def poll_keystrokes(self) -> int:
        if self._dll and hasattr(self._dll, "ss_poll_keystrokes"):
            return int(self._dll.ss_poll_keystrokes())
        if os.name == "nt":
            keys = [0x57, 0x41, 0x53, 0x44, 0x20, 0x10, 0x11, 0x01, 0x02, 0x51, 0x45]
            u32 = ctypes.windll.user32
            mask = 0
            for i, vk in enumerate(keys):
                if u32.GetAsyncKeyState(vk) & 0x8000:
                    mask |= (1 << i)
            return mask
        return 0

    def update_layered_rgba(self, hwnd: int, x: int, y: int, w: int, h: int, bgra_bytes: bytes) -> bool:
        if not hwnd or not bgra_bytes or w <= 0 or h <= 0:
            return False
        if self._dll and hasattr(self._dll, "ss_update_layered_rgba"):
            buf = ctypes.c_char_p(bgra_bytes)
            return bool(self._dll.ss_update_layered_rgba(
                int(hwnd), int(x), int(y), int(w), int(h), ctypes.cast(buf, ctypes.c_void_p)
            ))
        return False

    def make_window_clickthrough(self, hwnd: int, enable: bool) -> bool:
        if not hwnd:
            return False
        if self._dll and hasattr(self._dll, "ss_make_window_clickthrough"):
            return bool(self._dll.ss_make_window_clickthrough(int(hwnd), 1 if enable else 0))
        if os.name == "nt":
            try:
                u32 = ctypes.windll.user32
                style = u32.GetWindowLongW(hwnd, -20) | 0x00080000 | 0x00000080
                if enable: style |= 0x00000020 | 0x08000000
                else: style &= ~(0x00000020 | 0x08000000)
                u32.SetWindowLongW(hwnd, -20, style)
                return True
            except Exception:
                return False
        return False

    def get_screen_size(self) -> tuple:
        if self._dll and hasattr(self._dll, "ss_get_screen_size"):
            w, h = ctypes.c_int32(1920), ctypes.c_int32(1080)
            self._dll.ss_get_screen_size(ctypes.byref(w), ctypes.byref(h))
            if w.value > 0 and h.value > 0:
                return (int(w.value), int(h.value))
        if os.name == "nt":
            try:
                u32 = ctypes.windll.user32
                return (int(u32.GetSystemMetrics(0)), int(u32.GetSystemMetrics(1)))
            except Exception:
                pass
        return (1920, 1080)

    def move_window_exact(self, hwnd: int, x: int, y: int, w: int, h: int) -> bool:
        if not hwnd:
            return False
        if self._dll and hasattr(self._dll, "ss_move_window_exact"):
            return bool(self._dll.ss_move_window_exact(int(hwnd), int(x), int(y), int(w), int(h)))
        if os.name == "nt":
            try: return bool(ctypes.windll.user32.SetWindowPos(int(hwnd), 0, int(x), int(y), int(w), int(h), 0x0004 | 0x0010))
            except Exception: pass
        return False

    def is_roblox_focused(self) -> bool:
        if self._dll and hasattr(self._dll, "ss_get_foreground_is_roblox"):
            return bool(self._dll.ss_get_foreground_is_roblox())
        return False

    def set_roblox_window_title(self, title: str) -> bool:
        if not title or os.name != "nt":
            return False
        if self._dll and hasattr(self._dll, "ss_set_roblox_window_title"):
            return bool(self._dll.ss_set_roblox_window_title(str(title)))
        try:
            u32 = ctypes.windll.user32
            hwnd = u32.FindWindowW("WINDOWSCLIENT", None)
            if hwnd: return bool(u32.SetWindowTextW(hwnd, str(title)))
        except Exception:
            pass
        return False

    def set_gamma_ramp(self, gamma=1.0, contrast=1.0, brightness=0.0, r_mul=1.0, g_mul=1.0, b_mul=1.0) -> bool:
        if os.name != "nt":
            return False
        if self._dll and hasattr(self._dll, "ss_set_gamma_ramp"):
            return bool(self._dll.ss_set_gamma_ramp(
                float(gamma), float(contrast), float(brightness), float(r_mul), float(g_mul), float(b_mul),
            ))
        return False

    def reset_gamma_ramp(self) -> bool:
        if os.name != "nt":
            return False
        if self._dll and hasattr(self._dll, "ss_reset_gamma_ramp"):
            return bool(self._dll.ss_reset_gamma_ramp())
        return False
