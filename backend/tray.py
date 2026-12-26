"""
SupSpeedyStrap v4.0 System Tray Controller
Runs cleanly alongside OverlayDaemon in Windows Notification Area (Tray):
- Open Settings directly (--settings)
- Toggle Ghost Mode (click-through overlays)
- Toggle Mini-HUD / Keystrokes / Music / Crosshair / Shaders
- Trim Roblox RAM (Eco-RAM) & Quick Rejoin
- Clean Exit SupSpeedyStrap (stops daemon, resets gamma, clears Discord RPC, removes tray icon)
"""

import os
import threading
import subprocess
from PIL import Image, ImageDraw

from .config import get_resource_dir, APP_NAME
from .roblox import get_self_command

try:
    import pystray
    HAS_PYSTRAY = True
except Exception:
    pystray = None
    HAS_PYSTRAY = False


def _load_tray_image() -> Image.Image:
    res = get_resource_dir()
    for rel in ("assets/icon.ico", "ui/icon.png", "assets/icon.png"):
        p = res / rel
        if p.exists():
            try:
                return Image.open(p).convert("RGBA").resize((64, 64), Image.Resampling.LANCZOS)
            except Exception:
                pass
    img = Image.new("RGBA", (64, 64), (14, 18, 30, 255))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((4, 4, 60, 60), radius=14, fill=(56, 189, 248, 255))
    return img


class TrayController:
    def __init__(self, daemon):
        self.daemon = daemon
        self._icon = None
        self._thread = None

    def start(self):
        if not HAS_PYSTRAY or os.name != "nt":
            return
        if self._icon is not None:
            return
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        if self._icon is not None:
            try:
                self._icon.stop()
            except Exception:
                pass
            self._icon = None

    def _open_settings(self, _icon=None, _item=None):
        try:
            flags = 0x00000008 if os.name == "nt" else 0
            subprocess.Popen(get_self_command(["--settings"]), creationflags=flags)
        except Exception:
            pass

    def _toggle_ghost(self, _icon=None, _item=None):
        self.daemon.schedule_ui_action("toggle_ghost")

    def _toggle_ov(self, key: str):
        self.daemon.schedule_ui_action(f"toggle_{key}")

    def _toggle_shaders(self, _icon=None, _item=None):
        self.daemon.schedule_ui_action("toggle_shaders")

    def _reset_shaders(self, _icon=None, _item=None):
        self.daemon.schedule_ui_action("reset_shaders")

    def _trim_ram(self, _icon=None, _item=None):
        self.daemon.schedule_ui_action("trim_ram")

    def _rejoin(self, _icon=None, _item=None):
        self.daemon.schedule_ui_action("rejoin")

    def _exit_all(self, _icon=None, _item=None):
        self.daemon.schedule_ui_action("exit")

    def _run(self):
        try:
            cfg = self.daemon.cfg
            ov_menu = pystray.Menu(
                pystray.MenuItem("Мини-HUD", lambda i, it: self._toggle_ov("hud"), checked=lambda it: bool(cfg.data["overlays"]["hud"].get("enabled"))),
                pystray.MenuItem("Keystrokes", lambda i, it: self._toggle_ov("keystrokes"), checked=lambda it: bool(cfg.data["overlays"]["keystrokes"].get("enabled"))),
                pystray.MenuItem("Музыкальный плеер", lambda i, it: self._toggle_ov("music"), checked=lambda it: bool(cfg.data["overlays"]["music"].get("enabled"))),
                pystray.MenuItem("Прицел", lambda i, it: self._toggle_ov("crosshair"), checked=lambda it: bool(cfg.data["overlays"]["crosshair"].get("enabled"))),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("Шейдеры (Post-FX)", self._toggle_shaders, checked=lambda it: bool(cfg.data["shaders"].get("enabled"))),
                pystray.MenuItem("Сбросить цвета экрана", self._reset_shaders),
            )

            menu = pystray.Menu(
                pystray.MenuItem("Открыть настройки SupSpeedyStrap", self._open_settings, default=True),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("Режим призрака (клики сквозь)", self._toggle_ghost, checked=lambda it: bool(cfg.data["overlays"].get("ghost_mode", False))),
                pystray.MenuItem("Оверлеи и FX", ov_menu),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("Сжать ОЗУ Roblox (Eco-RAM)", self._trim_ram),
                pystray.MenuItem("Быстрый реджойн", self._rejoin),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("Выключить SupSpeedyStrap", self._exit_all),
            )

            self._icon = pystray.Icon(APP_NAME, _load_tray_image(), f"{APP_NAME} v4.0", menu)
            self._icon.run()
        except Exception:
            self._icon = None
