import base64
import shutil
import webview
from pathlib import Path
from .config import ConfigManager, detect_windows_theme, detect_windows_language, APP_VERSION, get_data_dir
from .rust_bridge import RustCoreBridge
from .roblox import RobloxManager
from .mods import MOD_PACKS, SHADER_PRESETS


class SupSpeedyAPI:
    def __init__(self):
        self.cfg = ConfigManager()
        self.rust = RustCoreBridge()
        self.roblox = RobloxManager(self.cfg, self.rust)
        self._window = None

        if self.cfg.data["launch"].get("multi_instance", False):
            self.rust.enable_multi_instance()
        if self.cfg.data.get("overlays", {}).get("daemon_enabled", False):
            self.roblox.start_overlay_daemon()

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
            "overlay_running": self.roblox.is_overlay_daemon_running(),
            "avatar_status": self.roblox.avatar_mods.get_status(pdir),
            "fastflags_catalog": self.roblox.fastflags.get_catalog(),
            "fastflags_presets": self.roblox.fastflags.get_presets(),
            "basic_settings_disk": self.roblox.basic_settings.read_current(),
            "gallery": self.roblox.asset_mods.get_gallery_catalog(),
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

    # --- Custom Splash Screen / Bootstrapper ---
    def update_splash(self, values: dict) -> dict:
        self.cfg.update_section("splash", values)
        return {"ok": True, "splash": self.cfg.data["splash"]}

    def pick_splash_media(self) -> dict:
        if not self._window:
            return {"ok": False}
        res = self._window.create_file_dialog(
            webview.OPEN_DIALOG,
            file_types=("Images & GIF (*.png;*.jpg;*.jpeg;*.webp;*.gif)", "All files (*.*)"),
        )
        if not res:
            return {"ok": False, "cancelled": True}
        src = Path(res[0])
        dst = get_data_dir() / "splash_media" / f"banner{src.suffix.lower()}"
        shutil.copy2(src, dst)
        self.cfg.update_section("splash", {"style": "custom", "custom_media": str(dst)})
        return {"ok": True, "filename": src.name, "splash": self.cfg.data["splash"]}

    def preview_splash(self) -> dict:
        return self.roblox.preview_custom_splash()

    # --- Launch & System ---
    def launch_roblox(self) -> dict:
        return self.roblox.launch_via_custom_splash()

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

    # --- Overlays Engine (HUD, Keystrokes, Music, Crosshair) ---
    def set_overlay_daemon(self, enable: bool) -> dict:
        self.cfg.update_section("overlays", {"daemon_enabled": bool(enable)})
        if enable:
            res = self.roblox.start_overlay_daemon()
        else:
            res = self.roblox.stop_overlay_daemon()
        return {"ok": True, "running": res.get("running", False)}

    def update_overlays(self, values: dict) -> dict:
        self.cfg.update_section("overlays", values)
        # Auto-boot overlay daemon if user enables any overlay widget
        ov = self.cfg.data["overlays"]
        any_on = (
            ov.get("hud", {}).get("enabled")
            or ov.get("keystrokes", {}).get("enabled")
            or ov.get("music", {}).get("enabled")
            or ov.get("crosshair", {}).get("enabled")
        )
        if any_on and not self.roblox.is_overlay_daemon_running():
            self.cfg.update_section("overlays", {"daemon_enabled": True})
            self.roblox.start_overlay_daemon()
        return {"ok": True, "overlays": self.cfg.data["overlays"], "overlay_running": self.roblox.is_overlay_daemon_running()}

    # --- Safe Post-FX Shaders ---
    def update_shaders(self, values: dict) -> dict:
        preset = values.get("preset")
        if preset and preset in SHADER_PRESETS and preset != "custom":
            merged = dict(SHADER_PRESETS[preset])
            merged["preset"] = preset
            merged["enabled"] = (preset != "off") if "enabled" not in values else bool(values["enabled"])
            self.cfg.update_section("shaders", merged)
        else:
            self.cfg.update_section("shaders", values)

        sh = self.cfg.data["shaders"]
        if sh.get("enabled") and sh.get("preset") != "off":
            if not self.roblox.is_overlay_daemon_running():
                self.cfg.update_section("overlays", {"daemon_enabled": True})
                self.roblox.start_overlay_daemon()
        else:
            self.rust.reset_gamma_ramp()

        return {"ok": True, "shaders": self.cfg.data["shaders"], "overlay_running": self.roblox.is_overlay_daemon_running()}

    def reset_shaders(self) -> dict:
        self.rust.reset_gamma_ramp()
        self.cfg.update_section("shaders", {"enabled": False, "preset": "off"})
        return {"ok": True, "shaders": self.cfg.data["shaders"]}

    # --- Global Hotkeys ---
    def update_hotkeys(self, values: dict) -> dict:
        self.cfg.update_section("hotkeys", values)
        return {"ok": True, "hotkeys": self.cfg.data["hotkeys"]}

    # --- Asset Gallery & Mod Packs ---
    def apply_mod_item(self, mod_type: str, item_id: str) -> dict:
        pdir = self.roblox.get_player_dir()
        key_map = {
            "cursor": "cursor",
            "skybox": "skybox",
            "death_sound": "death_sound",
            "font": "font",
            "smooth_plastic": "smooth_plastic",
        }
        if mod_type in key_map:
            self.cfg.update_section("mods", {key_map[mod_type]: item_id, "active_pack": "custom"})
        if not pdir:
            return {"ok": True, "saved_only": True, "mods": self.cfg.data["mods"]}

        mods = self.cfg.data["mods"]
        if mod_type == "cursor":
            res = self.roblox.asset_mods.apply_cursor(pdir, item_id, mods.get("custom_cursor_path", ""))
        elif mod_type == "skybox":
            res = self.roblox.asset_mods.apply_skybox(pdir, item_id)
        elif mod_type == "death_sound":
            res = self.roblox.asset_mods.apply_death_sound(pdir, item_id, mods.get("custom_sound_path", ""))
        elif mod_type == "font":
            res = self.roblox.asset_mods.apply_font(pdir, item_id, mods.get("custom_font_path", ""))
        elif mod_type == "smooth_plastic":
            res = self.roblox.asset_mods.apply_smooth_plastic(pdir, bool(item_id))
        else:
            res = {"ok": False, "error": "Unknown mod type"}
        res["mods"] = self.cfg.data["mods"]
        return res

    def apply_mod_pack(self, pack_id: str) -> dict:
        if pack_id not in MOD_PACKS:
            return {"ok": False, "error": "Unknown pack"}
        pack = dict(MOD_PACKS[pack_id])
        pack.pop("name", None)
        pack["active_pack"] = pack_id
        self.cfg.update_section("mods", pack)
        pdir = self.roblox.get_player_dir()
        if pdir:
            self.roblox.asset_mods.apply_all_from_config(pdir, self.cfg.data["mods"])
        return {"ok": True, "mods": self.cfg.data["mods"]}

    def pick_custom_mod_file(self, mod_type: str) -> dict:
        if not self._window:
            return {"ok": False}
        ft_map = {
            "cursor": ("Cursor PNG (*.png)", "All files (*.*)"),
            "death_sound": ("Audio (*.ogg;*.wav;*.mp3)", "All files (*.*)"),
            "font": ("Font (*.ttf;*.otf)", "All files (*.*)"),
        }
        res = self._window.create_file_dialog(webview.OPEN_DIALOG, file_types=ft_map.get(mod_type, ("All files (*.*)",)))
        if not res:
            return {"ok": False, "cancelled": True}
        src = Path(res[0])
        dst = get_data_dir() / "custom_mods" / f"{mod_type}{src.suffix.lower()}"
        shutil.copy2(src, dst)
        path_key = {"cursor": "custom_cursor_path", "death_sound": "custom_sound_path", "font": "custom_font_path"}[mod_type]
        self.cfg.update_section("mods", {mod_type: "custom", path_key: str(dst), "active_pack": "custom"})
        pdir = self.roblox.get_player_dir()
        if pdir:
            self.roblox.asset_mods.apply_all_from_config(pdir, self.cfg.data["mods"])
        return {"ok": True, "filename": src.name, "mods": self.cfg.data["mods"]}

    def restore_all_mods(self) -> dict:
        self.cfg.update_section("mods", {
            "cursor": "default", "skybox": "default", "death_sound": "default",
            "font": "default", "smooth_plastic": False, "active_pack": "clean_default",
        })
        pdir = self.roblox.get_player_dir()
        if pdir:
            self.roblox.asset_mods.restore_all(pdir)
        return {"ok": True, "mods": self.cfg.data["mods"]}

    # --- Avatar Mods (Headless & Korblox) ---
    def toggle_headless(self, enable: bool) -> dict:
        pdir = self.roblox.get_player_dir()
        self.cfg.update_section("avatar_mods", {"headless_enabled": bool(enable)})
        if not pdir:
            return {"ok": True, "saved_only": True}
        res = self.roblox.avatar_mods.apply_headless(pdir, bool(enable))
        res["status"] = self.roblox.avatar_mods.get_status(pdir)
        return res

    def toggle_korblox(self, enable: bool) -> dict:
        pdir = self.roblox.get_player_dir()
        self.cfg.update_section("avatar_mods", {"korblox_enabled": bool(enable)})
        if not pdir:
            return {"ok": True, "saved_only": True}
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
            return {"ok": True}
        res = self.roblox.avatar_mods.restore_all(pdir)
        res["status"] = self.roblox.avatar_mods.get_status(pdir)
        return res

    def import_custom_mesh(self) -> dict:
        if not self._window:
            return {"ok": False}
        res = self._window.create_file_dialog(webview.OPEN_DIALOG, file_types=("Roblox Mesh (*.mesh)", "All files (*.*)"))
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
            self.cfg.update_section("fastflags", {"preset": "custom", "custom_json": report["valid_flags"]})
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
