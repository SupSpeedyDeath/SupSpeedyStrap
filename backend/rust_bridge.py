import os
import ctypes
from pathlib import Path
from .config import get_resource_dir

class RustCoreBridge:
    """Loads native ssstrap_core.dll (Rust) with seamless Python WinAPI fallback."""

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
                if h1:
                    self._py_mutex_handles.append(h1)
                if h2:
                    self._py_mutex_handles.append(h2)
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
                try:
                    k32.CloseHandle(h)
                except Exception:
                    pass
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
                if not h:
                    return False
                ok = bool(psapi.EmptyWorkingSet(h))
                k32.CloseHandle(h)
                return ok
            except Exception:
                return False
        return False

    def get_idle_ms(self) -> int:
        if self._dll:
            return int(self._dll.ss_get_idle_ms())
        return 0
