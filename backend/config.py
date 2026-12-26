import os
import sys
import json
import ctypes
import platform
from pathlib import Path

APP_NAME = "SupSpeedyStrap"
APP_VERSION = "1.0.0-stage1"

def get_resource_dir() -> Path:
    """Return bundled resource root (supports PyInstaller _MEIPASS and dev mode)."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent.parent

def get_data_dir() -> Path:
    """User AppData folder for configs, backups, and profiles."""
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        p = Path(base) / APP_NAME
    else:
        p = Path.home() / f".{APP_NAME.lower()}"
    p.mkdir(parents=True, exist_ok=True)
    (p / "backups").mkdir(exist_ok=True)
    (p / "profiles").mkdir(exist_ok=True)
    (p / "custom_meshes").mkdir(exist_ok=True)
    return p

def detect_windows_theme() -> str:
    """Returns 'dark' or 'light' based on Windows system theme."""
    if os.name != "nt":
        return "dark"
    try:
        import winreg
        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
        )
        val, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
        winreg.CloseKey(key)
        return "light" if val == 1 else "dark"
    except Exception:
        return "dark"

def detect_windows_language() -> str:
    """Auto-detect system UI language code (ru, en, uk, es, de, fr, pl, pt, tr)."""
    lang_map = {
        0x0419: "ru",  # Russian
        0x0422: "uk",  # Ukrainian
        0x0407: "de",  # German
        0x040C: "fr",  # French
        0x040A: "es",  # Spanish (Spain)
        0x080A: "es",  # Spanish (Mexico)
        0x0415: "pl",  # Polish
        0x0416: "pt",  # Portuguese (BR)
        0x0816: "pt",  # Portuguese (PT)
        0x041F: "tr",  # Turkish
        0x0409: "en",  # English (US)
        0x0809: "en",  # English (UK)
    }
    if os.name == "nt":
        try:
            lang_id = ctypes.windll.kernel32.GetUserDefaultUILanguage()
            if lang_id in lang_map:
                return lang_map[lang_id]
            primary = lang_id & 0x3FF
            primary_map = {
                0x19: "ru", 0x22: "uk", 0x07: "de", 0x0C: "fr",
                0x0A: "es", 0x15: "pl", 0x16: "pt", 0x1F: "tr", 0x09: "en"
            }
            return primary_map.get(primary, "en")
        except Exception:
            pass
    env_lang = (os.environ.get("LANG") or "").lower()
    for code in ["ru", "uk", "de", "fr", "es", "pl", "pt", "tr"]:
        if env_lang.startswith(code):
            return code
    return "ru"

DEFAULT_CONFIG = {
    "version": APP_VERSION,
    "ui": {
        "theme": "auto",            # auto | crimson | cyber | obsidian | frost | toxic | sunset | midnight | light | sakura | gold
        "language": "auto",         # auto | ru | en | uk | es | de | fr | pl | pt | tr
        "accent_override": "",      # optional hex color override
        "glass_blur": 18,           # px
        "corner_radius": 16,        # px
        "animations": True,
        "custom_bg": "",            # data URL or file path for custom wallpaper/GIF
        "bg_opacity": 0.28,
    },
    "launch": {
        "stealth_mode": False,      # 100% vanilla client signals, zero extra flags
        "multi_instance": False,    # Hold Roblox singleton mutex via Rust core
        "show_splash": True,
        "splash_media": "",         # Custom image/GIF for splash screen
        "studio_mode": False,       # Apply flags to Studio instead of Player
        "last_version_hash": "",
    },
    "avatar_mods": {
        "headless_enabled": False,
        "korblox_enabled": False,
        "auto_reapply_on_update": True,
    },
    "fastflags": {
        "preset": "esports",        # default | balance | esports | ultra_fps | custom
        "enabled_flags": {},        # dict of allowlist flag_name -> value
        "custom_json": {},          # validated user flags
    },
    "basic_settings": {
        "fps_cap": 240,
        "graphics_quality": 0,      # 0 = Auto, 1..21 = manual
        "mouse_sensitivity": 0.5,
        "fullscreen": False,
        "reduced_motion": False,
    },
}

class ConfigManager:
    def __init__(self):
        self.data_dir = get_data_dir()
        self.config_path = self.data_dir / "config.json"
        self.data = self._load()

    def _deep_merge(self, default: dict, loaded: dict) -> dict:
        out = {}
        for k, v in default.items():
            if k in loaded:
                if isinstance(v, dict) and isinstance(loaded[k], dict):
                    out[k] = self._deep_merge(v, loaded[k])
                else:
                    out[k] = loaded[k]
            else:
                out[k] = json.loads(json.dumps(v))
        for k, v in loaded.items():
            if k not in out:
                out[k] = v
        return out

    def _load(self) -> dict:
        if self.config_path.exists():
            try:
                with open(self.config_path, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                return self._deep_merge(DEFAULT_CONFIG, loaded)
            except Exception:
                pass
        cfg = json.loads(json.dumps(DEFAULT_CONFIG))
        self.save(cfg)
        return cfg

    def save(self, data: dict = None) -> dict:
        if data is not None:
            self.data = self._deep_merge(DEFAULT_CONFIG, data)
        with open(self.config_path, "w", encoding="utf-8") as f:
            json.dump(self.data, f, ensure_ascii=False, indent=2)
        return self.data

    def update_section(self, section: str, values: dict) -> dict:
        if section not in self.data or not isinstance(self.data[section], dict):
            self.data[section] = {}
        self.data[section].update(values)
        return self.save()

    def export_ssstrap(self, target_path: str) -> dict:
        bundle = {
            "format": "SupSpeedyStrapBundle",
            "schema_version": 1,
            "app_version": APP_VERSION,
            "config": self.data,
        }
        with open(target_path, "w", encoding="utf-8") as f:
            json.dump(bundle, f, ensure_ascii=False, indent=2)
        return {"ok": True, "path": target_path}

    def import_ssstrap(self, source_path: str) -> dict:
        with open(source_path, "r", encoding="utf-8") as f:
            raw = json.load(f)
        if isinstance(raw, dict) and raw.get("format") == "SupSpeedyStrapBundle" and "config" in raw:
            self.save(raw["config"])
            return {"ok": True, "config": self.data}
        if isinstance(raw, dict) and "ui" in raw and "fastflags" in raw:
            self.save(raw)
            return {"ok": True, "config": self.data}
        return {"ok": False, "error": "Invalid .ssstrap bundle format"}
