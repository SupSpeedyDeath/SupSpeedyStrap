import os
import ctypes
from pathlib import Path
from .config import get_resource_dir

VK_MAP = {
    "F1": 0x70, "F2": 0x71, "F3": 0x72, "F4": 0x73,
    "F5": 0x74, "F6": 0x75, "F7": 0x76, "F8": 0x77,
    "F9": 0x78, "F10": 0x79, "F11": 0x7A, "F12": 0x7B,
    "INSERT": 0x2D, "HOME": 0x24, "END": 0x23, "DELETE": 0x2E,
}

class RustCoreBridge:
    """Loads native ssstrap_core.dll v2.0 (Rust) with full Python WinAPI fallback."""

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

                    # v2.0 exports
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

                    _ = dll.ss_core_version()
                    self._dll = dll
                    self._mode = "rust-native"
                    return
                except Exception:
                    continue

    def status(self) -> dict:
        ver = int(self._dll.ss_core_version()) if self._dll else 0
        return {
            "native_rust": self._dll is not None,
            "mode": self._mode,
            "core_version": ver,
            "multi_instance_active": self._multi_active,
        }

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
        if self._dll:
            return bool(self._dll.ss_is_key_down(int(vk)))
        if os.name == "nt":
            try:
                return bool(ctypes.windll.user32.GetAsyncKeyState(int(vk)) & 0x8000)
            except Exception:
                return False
        return False

    def is_hotkey_down(self, key_name: str) -> bool:
        vk = VK_MAP.get(str(key_name).upper(), 0)
        return self.is_key_down(vk) if vk else False

    def poll_keystrokes(self) -> int:
        if self._dll and hasattr(self._dll, "ss_poll_keystrokes"):
            return int(self._dll.ss_poll_keystrokes())
        if os.name == "nt":
            keys = [0x57, 0x41, 0x53, 0x44, 0x20, 0x10, 0x11, 0x01, 0x02]
            u32 = ctypes.windll.user32
            mask = 0
            for i, vk in enumerate(keys):
                if u32.GetAsyncKeyState(vk) & 0x8000:
                    mask |= (1 << i)
            return mask
        return 0

    def make_window_clickthrough(self, hwnd: int, enable: bool) -> bool:
        if not hwnd:
            return False
        if self._dll and hasattr(self._dll, "ss_make_window_clickthrough"):
            return bool(self._dll.ss_make_window_clickthrough(int(hwnd), 1 if enable else 0))
        if os.name == "nt":
            try:
                u32 = ctypes.windll.user32
                GWL_EXSTYLE = -20
                style = u32.GetWindowLongW(hwnd, GWL_EXSTYLE)
                style |= 0x00080000 | 0x00000080  # LAYERED | TOOLWINDOW
                if enable:
                    style |= 0x00000020 | 0x08000000  # TRANSPARENT | NOACTIVATE
                else:
                    style &= ~(0x00000020 | 0x08000000)
                u32.SetWindowLongW(hwnd, GWL_EXSTYLE, style)
                return True
            except Exception:
                return False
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
            if hwnd:
                return bool(u32.SetWindowTextW(hwnd, str(title)))
        except Exception:
            pass
        return False

    def set_gamma_ramp(self, gamma=1.0, contrast=1.0, brightness=0.0, r_mul=1.0, g_mul=1.0, b_mul=1.0) -> bool:
        if os.name != "nt":
            return False
        if self._dll and hasattr(self._dll, "ss_set_gamma_ramp"):
            return bool(self._dll.ss_set_gamma_ramp(
                float(gamma), float(contrast), float(brightness),
                float(r_mul), float(g_mul), float(b_mul),
            ))
        return False

    def reset_gamma_ramp(self) -> bool:
        if os.name != "nt":
            return False
        if self._dll and hasattr(self._dll, "ss_reset_gamma_ramp"):
            return bool(self._dll.ss_reset_gamma_ramp())
        return False
