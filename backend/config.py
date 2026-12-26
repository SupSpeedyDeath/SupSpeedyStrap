import os
import sys
import json
import ctypes
from pathlib import Path

APP_NAME = "SupSpeedyStrap"
APP_VERSION = "5.1.0-final"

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
    for sub in ("backups", "profiles", "custom_meshes", "custom_mods", "splash_media", "cache"):
        (p / sub).mkdir(exist_ok=True)
    return p

def detect_windows_theme() -> str:
    if os.name != "nt":
        return "dark"
    try:
        import winreg
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize")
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
        "theme": "auto", "language": "auto", "accent_override": "",
        "glass_blur": 18, "corner_radius": 16, "animations": True,
        "custom_bg": "", "bg_opacity": 0.28,
    },
    "launch": {
        "stealth_mode": False, "multi_instance": False, "show_splash": True,
        "studio_mode": False, "last_version_hash": "", "custom_window_title": "",
    },
    "splash": {
        "enabled": True, "style": "cyber_glass", "custom_media": "",
        "tagline": "Запуск Roblox без лагов и банов", "show_steps": True,
    },
    "avatar_mods": {
        "headless_enabled": False, "korblox_enabled": False, "auto_reapply_on_update": True,
    },
    "fastflags": {
        "preset": "default",
        "enabled_flags": {},
        "custom_json": {},
        "raw_json": {},
        "raw_enabled": False,
    },
    "basic_settings": {
        "fps_cap": 240, "graphics_quality": 0, "mouse_sensitivity": 0.5,
        "fullscreen": False, "reduced_motion": False,
    },
    "mods": {
        "cursor": "default", "custom_cursor_path": "", "skybox": "default",
        "death_sound": "default", "custom_sound_path": "", "font": "default",
        "custom_font_path": "", "smooth_plastic": False, "auto_reapply_on_update": True,
        "active_pack": "none",
    },
    "overlays": {
        "daemon_enabled": False,
        "only_over_roblox": False,
        "ghost_mode": False,  # Stage 4: OFF by default so overlays are immediately draggable
        "hud": {
            "enabled": False, "preset": "clean_pill", "x": 0, "y": 0, "scale": 1.0,
            "show_fps": True, "show_1low": False, "show_ping": True,
            "show_timer": True, "show_clock": False, "show_shader": False,
            "opacity": 0.88, "accent": "#38bdf8",
        },
        "keystrokes": {
            "enabled": False, "x": 0, "y": 0, "scale": 1.0,
            "show_space": True, "show_mouse": False, "show_cps": True,
            "opacity": 0.90, "accent": "#9b7bff",
        },
        "music": {
            "enabled": False, "x": 0, "y": 0, "scale": 1.0,
            "size_preset": "standard",     # micro, compact, standard, karaoke
            "source_filter": "all",        # all, spotify, yandex
            "cover_shape": "circle",       # circle, rounded, vinyl
            "cover_backdrop": True,
            "backdrop_strength": 0.45,
            "show_cover": True,
            "show_lyrics": True,
            "lyrics_offset": 0.0,
            "adaptive_color": True,
            "auto_hide_idle": False,
            "ghost_mode": False,           # Stage 4: OFF by default
            "opacity": 0.92,
            "accent": "#9b7bff",
        },
        "crosshair": {
            "enabled": False, "style": "cross_dot", "size": 10, "thickness": 2,
            "gap": 4, "color": "#38bdf8", "outline": True, "opacity": 0.92,
        },
    },
    "shaders": {
        "enabled": False, "preset": "off", "gamma": 1.08, "contrast": 1.14,
        "brightness": 0.02, "r_mul": 1.04, "g_mul": 1.00, "b_mul": 0.97,
        "tint_hex": "#ff8844", "tint_alpha": 0.06, "scanlines": False, "tier": "medium", "bloom_enabled": True, "bloom_threshold": 180, "bloom_strength": 0.26, "saturation": 1.22, "vignette": 0.16,
    },
    # Stage 4: ALL global hotkeys UNBOUND ("") by default!
    "hotkeys": {
        "toggle_hud": "",
        "toggle_keystrokes": "",
        "toggle_music": "",
        "toggle_crosshair": "",
        "cycle_shader": "",
        "toggle_ghost": "",
        "translate_out": "",
        "translate_ocr": "",
        "quick_rejoin": "",
    },
    "network": {
        "server_toast_enabled": True,
        "toast_show_icon": True,
        "toast_show_type": True,
        "toast_show_location": True,
        "toast_show_uptime": True,
        "toast_duration_sec": 6,
        "toast_corner": "bottom_right",  # bottom_right, top_right, bottom_left, top_left
        "preferred_regions": [],
        "blacklist_regions": [],
        "auto_warn_blacklist": True,
        "auto_reconnect": False,
        "reconnect_codes": [277, 278, 279],
    },
    "translator": {
        "enabled": True, "slang_mode": True, "target_lang": "en", "incoming_lang": "ru",
        "ocr_region": {"x": 10, "y": 40, "w": 460, "h": 280},
    },
    "automation": {
        "anti_afk_enabled": False, "anti_afk_interval_min": 14, "eco_ram_auto": False,
        "autoclicker": {
            "enabled": False, "button": "lmb", "cps": 12, "mode": "hold", "trigger_key": "",
        },
        "macros": [
            {
                "id": "builtin_wallhop",
                "name": "Wallhop (Стандартный)",
                "builtin": True,
                "enabled": False,
                "trigger_key": "",
                "mode": "once",
                "flick_dx": 420,
                "flick_delay_ms": 22,
                "steps": [
                    {"type": "mouse_move", "dx": 420, "dy": 0, "delay_ms": 18},
                    {"type": "key", "key": "SPACE", "delay_ms": 22},
                    {"type": "mouse_move", "dx": -420, "dy": 0, "delay_ms": 20},
                ],
            }
        ],
    },
    "discord_rpc": {
        "enabled": False,
        "client_id": "",
        "show_game": True,
        "show_region": True,
        "show_timer": True,
        "custom_state": "SupSpeedyStrap",
    },
    "quick_hub": {
        "favorites": [],
        "game_profiles": [],
        "vip_servers": [],
        "alts": [],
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

    def _migrate_v3_to_v4(self, cfg: dict) -> bool:
        """One-time migration when upgrading from Stage 3 -> Stage 4."""
        ver = str(cfg.get("version", ""))
        if ver.startswith("4."):
            return False
        changed = True
        cfg["version"] = APP_VERSION
        # Clear Stage 3 default hotkeys so user starts clean on Stage 4
        cfg["hotkeys"] = {k: "" for k in DEFAULT_CONFIG["hotkeys"]}
        # Disable auto ghost mode
        cfg["overlays"]["ghost_mode"] = False
        cfg["overlays"]["music"]["ghost_mode"] = False
        # Ensure built-in Wallhop exists and remove old personal TSB macro if untouched
        macros = list(cfg.get("automation", {}).get("macros", []))
        macros = [m for m in macros if m.get("id") != "tsb_dash_m1"]
        if not any(m.get("id") == "builtin_wallhop" for m in macros):
            macros.insert(0, json.loads(json.dumps(DEFAULT_CONFIG["automation"]["macros"][0])))
        cfg["automation"]["macros"] = macros
        if cfg["automation"]["autoclicker"].get("trigger_key") == "F5" and not cfg["automation"]["autoclicker"].get("enabled"):
            cfg["automation"]["autoclicker"]["trigger_key"] = ""
        # Remove old hardcoded Discord dummy Client ID if absent
        if not cfg.get("discord_rpc", {}).get("client_id"):
            cfg["discord_rpc"]["client_id"] = ""
        return changed

    def _load(self) -> dict:
        if self.config_path.exists():
            try:
                with open(self.config_path, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                merged = self._deep_merge(DEFAULT_CONFIG, loaded)
                if self._migrate_v3_to_v4(merged):
                    self.data = merged
                    self.save(merged)
                return merged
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
            "schema_version": 4,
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
