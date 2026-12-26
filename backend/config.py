import os
import sys
import json
import ctypes
from pathlib import Path

APP_NAME = "SupSpeedyStrap"
APP_VERSION = "2.0.0-stage2"

def get_resource_dir() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent.parent

def get_data_dir() -> Path:
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        p = Path(base) / APP_NAME
    else:
        p = Path.home() / f".{APP_NAME.lower()}"
    p.mkdir(parents=True, exist_ok=True)
    for sub in ("backups", "profiles", "custom_meshes", "custom_mods", "splash_media"):
        (p / sub).mkdir(exist_ok=True)
    return p

def detect_windows_theme() -> str:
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
    lang_map = {
        0x0419: "ru", 0x0422: "uk", 0x0407: "de", 0x040C: "fr",
        0x040A: "es", 0x080A: "es", 0x0415: "pl", 0x0416: "pt",
        0x0816: "pt", 0x041F: "tr", 0x0409: "en", 0x0809: "en",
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
        "theme": "auto",
        "language": "auto",
        "accent_override": "",
        "glass_blur": 18,
        "corner_radius": 16,
        "animations": True,
        "custom_bg": "",
        "bg_opacity": 0.28,
    },
    "launch": {
        "stealth_mode": False,
        "multi_instance": False,
        "show_splash": True,
        "studio_mode": False,
        "last_version_hash": "",
        "custom_window_title": "",
    },
    "splash": {
        "enabled": True,
        "style": "cyber_glass",     # cyber_glass | crimson_neon | obsidian_minimal | frost_glass | custom
        "custom_media": "",         # saved path to user PNG/JPG/GIF
        "tagline": "Запуск Roblox без лагов и банов",
        "show_steps": True,
    },
    "avatar_mods": {
        "headless_enabled": False,
        "korblox_enabled": False,
        "auto_reapply_on_update": True,
    },
    "fastflags": {
        "preset": "esports",
        "enabled_flags": {},
        "custom_json": {},
    },
    "basic_settings": {
        "fps_cap": 240,
        "graphics_quality": 0,
        "mouse_sensitivity": 0.5,
        "fullscreen": False,
        "reduced_motion": False,
    },
    "mods": {
        "cursor": "default",        # default | classic_2013 | neon_cyan | crimson_blade | esports_dot | custom
        "custom_cursor_path": "",
        "skybox": "default",        # default | cyber_neon | crimson_moon | deep_space | sunset_vapor | esports_clean
        "death_sound": "default",   # default | retro_oof | custom
        "custom_sound_path": "",
        "font": "default",          # default | segoe_bold | consolas | impact | custom
        "custom_font_path": "",
        "smooth_plastic": False,
        "auto_reapply_on_update": True,
        "active_pack": "none",
    },
    "overlays": {
        "daemon_enabled": False,
        "only_over_roblox": False,
        "ghost_mode": True,
        "hud": {
            "enabled": True,
            "preset": "cyber_corner",   # minimal_pill | cyber_corner | streamer_bar | full_telemetry
            "x": 22,
            "y": 22,
            "show_fps": True,
            "show_1low": True,
            "show_ping": True,
            "show_timer": True,
            "show_clock": True,
            "show_shader": True,
            "opacity": 0.88,
            "accent": "#38bdf8",
        },
        "keystrokes": {
            "enabled": False,
            "x": 22,
            "y": 145,
            "show_space": True,
            "show_mouse": True,
            "show_cps": True,
            "scale": 1.0,
            "opacity": 0.88,
            "accent": "#a855f7",
        },
        "music": {
            "enabled": False,
            "x": 22,
            "y": 390,
            "show_cover": True,
            "show_lyrics": True,
            "adaptive_color": True,
            "ghost_mode": True,
            "scale": 1.0,
            "opacity": 0.90,
            "accent": "#f43f5e",
        },
        "crosshair": {
            "enabled": False,
            "style": "cross_dot",       # dot | cross | cross_dot | circle | t_cross
            "size": 10,
            "thickness": 2,
            "gap": 4,
            "color": "#38bdf8",
            "outline": True,
            "opacity": 0.92,
        },
    },
    "shaders": {
        "enabled": False,
        "preset": "rtx_glow",           # off | rtx_glow | cyber_crisp | horror_vhs | night_vision | vibrant | ultra_light | custom
        "gamma": 1.08,
        "contrast": 1.14,
        "brightness": 0.02,
        "r_mul": 1.04,
        "g_mul": 1.00,
        "b_mul": 0.97,
        "tint_hex": "#ff8844",
        "tint_alpha": 0.06,
        "scanlines": False,
    },
    "hotkeys": {
        "toggle_hud": "F6",
        "toggle_keystrokes": "F7",
        "toggle_music": "F8",
        "toggle_crosshair": "F9",
        "cycle_shader": "F10",
        "toggle_ghost": "F11",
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

    def reload(self) -> dict:
        self.data = self._load()
        return self.data

    def save(self, data: dict = None) -> dict:
        if data is not None:
            self.data = self._deep_merge(DEFAULT_CONFIG, data)
        tmp = self.config_path.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.data, f, ensure_ascii=False, indent=2)
        tmp.replace(self.config_path)
        return self.data

    def update_section(self, section: str, values: dict) -> dict:
        if section not in self.data or not isinstance(self.data[section], dict):
            self.data[section] = {}
        self.data[section] = self._deep_merge(self.data[section], values)
        return self.save()

    def export_ssstrap(self, target_path: str) -> dict:
        bundle = {
            "format": "SupSpeedyStrapBundle",
            "schema_version": 2,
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
