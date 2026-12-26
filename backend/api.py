import base64
import webview
from pathlib import Path
from .config import ConfigManager, detect_windows_theme, detect_windows_language, APP_VERSION
from .rust_bridge import RustCoreBridge
from .roblox import RobloxManager

class SupSpeedyAPI:
    def __init__(self):
        self.cfg = ConfigManager()
        self.rust = RustCoreBridge()
        self.roblox = RobloxManager(self.cfg, self.rust)
        self._window = None

        # Sync multi-instance on startup if enabled
        if self.cfg.data["launch"].get("multi_instance", False):
            self.rust.enable_multi_instance()

    def attach_window(self, window):
        self._window = window

    def get_initial_state(self) -> dict:
        installs = self.roblox.find_installations()
        pdir = Path(installs["player_dir"]) if installs["player_found"] else None
        return {
            "app_version": APP_VERSION,
            "config": self.cfg.data,
            "system_theme": detect_windows_theme(),
            "system_language": detect_windows_language(),
            "rust": self.rust.status(),
            "roblox": installs,
            "protocol_registered": self.roblox.is_protocol_registered(),
            "avatar_status": self.roblox.avatar_mods.get_status(pdir),
            "fastflags_catalog": self.roblox.fastflags.get_catalog(),
            "fastflags_presets": self.roblox.fastflags.get_presets(),
            "basic_settings_disk": self.roblox.basic_settings.read_current(),
        }

    # --- UI / Theme / Language ---
    def update_ui(self, values: dict) -> dict:
        self.cfg.update_section("ui", values)
        return {"ok": True, "ui": self.cfg.data["ui"]}

    def pick_custom_background(self) -> dict:
        if not self._window:
            return {"ok": False}
        res = self._window.create_file_dialog(
            webview.OPEN_DIALOG,
            file_types=("Images & GIF (*.png;*.jpg;*.jpeg;*.webp;*.gif)", "All files (*.*)"),
        )
        if not res:
            return {"ok": False, "cancelled": True}
        fpath = Path(res[0])
        ext = fpath.suffix.lower().lstrip(".")
        mime = "image/jpeg" if ext in ("jpg", "jpeg") else f"image/{ext or 'png'}"
        b64 = base64.b64encode(fpath.read_bytes()).decode("ascii")
        data_url = f"data:{mime};base64,{b64}"
        self.cfg.update_section("ui", {"custom_bg": data_url})
        return {"ok": True, "custom_bg": data_url, "filename": fpath.name}

    def clear_custom_background(self) -> dict:
        self.cfg.update_section("ui", {"custom_bg": ""})
        return {"ok": True}

    # --- Launch & System ---
    def launch_roblox(self) -> dict:
        return self.roblox.launch_roblox()

    def update_launch(self, values: dict) -> dict:
        self.cfg.update_section("launch", values)
        if "multi_instance" in values:
            if values["multi_instance"]:
                self.rust.enable_multi_instance()
            else:
                self.rust.disable_multi_instance()
        return {"ok": True, "launch": self.cfg.data["launch"], "rust": self.rust.status()}

    def toggle_protocol(self, enable: bool) -> dict:
        return self.roblox.set_protocol_registration(bool(enable))

    def clean_cache(self) -> dict:
        return self.roblox.clean_cache()

    def repair_roblox(self) -> dict:
        return self.roblox.repair_roblox()

    def trim_ram(self) -> dict:
        return self.roblox.trim_running_roblox_ram()

    # --- Avatar Mods (Headless & Korblox) ---
    def toggle_headless(self, enable: bool) -> dict:
        pdir = self.roblox.get_player_dir()
        self.cfg.update_section("avatar_mods", {"headless_enabled": bool(enable)})
        if not pdir:
            return {"ok": True, "saved_only": True, "warning": "Сохранено, применится после установки Roblox."}
        res = self.roblox.avatar_mods.apply_headless(pdir, bool(enable))
        res["status"] = self.roblox.avatar_mods.get_status(pdir)
        return res

    def toggle_korblox(self, enable: bool) -> dict:
        pdir = self.roblox.get_player_dir()
        self.cfg.update_section("avatar_mods", {"korblox_enabled": bool(enable)})
        if not pdir:
            return {"ok": True, "saved_only": True, "warning": "Сохранено, применится после установки Roblox."}
        res = self.roblox.avatar_mods.apply_korblox(pdir, bool(enable))
        res["status"] = self.roblox.avatar_mods.get_status(pdir)
        return res

    def update_avatar_settings(self, values: dict) -> dict:
        self.cfg.update_section("avatar_mods", values)
        return {"ok": True, "avatar_mods": self.cfg.data["avatar_mods"]}

    def restore_avatar_defaults(self) -> dict:
        pdir = self.roblox.get_player_dir()
        self.cfg.update_section("avatar_mods", {"headless_enabled": False, "korblox_enabled": False})
        if not pdir:
            return {"ok": True, "message": "Настройки сброшены."}
        res = self.roblox.avatar_mods.restore_all(pdir)
        res["status"] = self.roblox.avatar_mods.get_status(pdir)
        return res

    def import_custom_mesh(self) -> dict:
        if not self._window:
            return {"ok": False}
        res = self._window.create_file_dialog(
            webview.OPEN_DIALOG,
            file_types=("Roblox Mesh (*.mesh)", "All files (*.*)"),
        )
        if not res:
            return {"ok": False, "cancelled": True}
        return self.roblox.avatar_mods.import_custom_mesh(res[0])

    # --- Basic Settings (GlobalBasicSettings_13.xml) ---
    def save_basic_settings(self, values: dict) -> dict:
        self.cfg.update_section("basic_settings", values)
        apply_res = self.roblox.basic_settings.apply(self.cfg.data["basic_settings"])
        return {"ok": True, "applied_to_disk": apply_res.get("ok", False), "detail": apply_res}

    # --- FastFlags + Auto-Fixer ---
    def set_fastflags_preset(self, preset_name: str) -> dict:
        presets = self.roblox.fastflags.get_presets()
        if preset_name not in presets and preset_name != "custom":
            return {"ok": False, "error": "Unknown preset"}
        self.cfg.update_section("fastflags", {
            "preset": preset_name,
            "enabled_flags": dict(presets.get(preset_name, {})),
        })
        pdir = self.roblox.get_player_dir()
        if pdir:
            stealth = self.cfg.data["launch"].get("stealth_mode", False)
            self.roblox.fastflags.apply_to_roblox(pdir, self.roblox.get_active_flags(), stealth_mode=stealth)
        return {"ok": True, "fastflags": self.cfg.data["fastflags"]}

    def update_fastflag_value(self, flag_name: str, value) -> dict:
        ff = self.cfg.data["fastflags"]
        enabled = dict(ff.get("enabled_flags", {}))
        if value is None:
            enabled.pop(flag_name, None)
        else:
            enabled[flag_name] = value
        self.cfg.update_section("fastflags", {"preset": "custom", "enabled_flags": enabled})
        pdir = self.roblox.get_player_dir()
        if pdir:
            stealth = self.cfg.data["launch"].get("stealth_mode", False)
            self.roblox.fastflags.apply_to_roblox(pdir, self.roblox.get_active_flags(), stealth_mode=stealth)
        return {"ok": True, "fastflags": self.cfg.data["fastflags"]}

    def run_config_doctor(self, raw_json: str, apply_cleaned: bool = False) -> dict:
        studio = bool(self.cfg.data["launch"].get("studio_mode", False))
        report = self.roblox.fastflags.auto_fix_json(raw_json, allow_studio_all=studio)
        if apply_cleaned and report.get("ok"):
            self.cfg.update_section("fastflags", {
                "preset": "custom",
                "custom_json": report["valid_flags"],
            })
            pdir = self.roblox.get_player_dir()
            if pdir:
                stealth = self.cfg.data["launch"].get("stealth_mode", False)
                self.roblox.fastflags.apply_to_roblox(pdir, self.roblox.get_active_flags(), stealth_mode=stealth)
        return report

    # --- Export / Import .ssstrap ---
    def export_bundle(self) -> dict:
        if not self._window:
            return {"ok": False}
        res = self._window.create_file_dialog(
            webview.SAVE_DIALOG,
            save_filename="MyConfig.ssstrap",
            file_types=("SupSpeedyStrap Bundle (*.ssstrap)", "JSON (*.json)"),
        )
        if not res:
            return {"ok": False, "cancelled": True}
        path = res if isinstance(res, str) else res[0]
        return self.cfg.export_ssstrap(path)

    def import_bundle(self) -> dict:
        if not self._window:
            return {"ok": False}
        res = self._window.create_file_dialog(
            webview.OPEN_DIALOG,
            file_types=("SupSpeedyStrap Bundle (*.ssstrap;*.json)", "All files (*.*)"),
        )
        if not res:
            return {"ok": False, "cancelled": True}
        return self.cfg.import_ssstrap(res[0])
