import json, base64, shutil, webbrowser, webview
from pathlib import Path
from .config import ConfigManager, detect_windows_theme, detect_windows_language, APP_VERSION, get_data_dir
from .rust_bridge import RustCoreBridge
from .roblox import RobloxManager
from .mods import MOD_PACKS, SHADER_PRESETS
from .network_hub import RobloxNetworkHub
from .translator import translate_text, ocr_and_translate_chat
from .automation import arrange_roblox_grid, enumerate_roblox_windows
from .hub_extras import lookup_place_info, inspect_roblox_user, check_roblox_update_radar, create_desktop_game_shortcut

class SupSpeedyAPI:
    def __init__(self):
        self.cfg = ConfigManager()
        self.rust = RustCoreBridge()
        self.roblox = RobloxManager(self.cfg, self.rust)
        self.net = RobloxNetworkHub()
        self._window = None
        if self.cfg.data["launch"].get("multi_instance", False): self.rust.enable_multi_instance()
        if self.cfg.data.get("overlays", {}).get("daemon_enabled", False): self.roblox.start_overlay_daemon()

    def attach_window(self, window): self._window = window

    def _read_live_server(self) -> dict:
        p = get_data_dir() / "live_server.json"
        if p.exists():
            try: return json.loads(p.read_text(encoding="utf-8"))
            except Exception: pass
        return self.net.poll_log()[2]

    def get_initial_state(self) -> dict:
        installs = self.roblox.find_installations()
        pdir = Path(installs["player_dir"]) if installs["player_found"] else None
        return {
            "app_version": APP_VERSION, "config": self.cfg.data,
            "system_theme": detect_windows_theme(), "system_language": detect_windows_language(),
            "rust": self.rust.status(), "roblox": installs,
            "protocol_registered": self.roblox.is_protocol_registered(),
            "overlay_running": self.roblox.is_overlay_daemon_running(),
            "avatar_status": self.roblox.avatar_mods.get_status(pdir),
            "fastflags_catalog": self.roblox.fastflags.get_catalog(),
            "fastflags_presets": self.roblox.fastflags.get_presets(),
            "basic_settings_disk": self.roblox.basic_settings.read_current(),
            "gallery": self.roblox.asset_mods.get_gallery_catalog(),
            "live_server": self._read_live_server(),
        }

    def update_ui(self, values: dict) -> dict:
        self.cfg.update_section("ui", values); return {"ok": True, "ui": self.cfg.data["ui"]}

    def pick_custom_background(self) -> dict:
        if not self._window: return {"ok": False}
        res = self._window.create_file_dialog(webview.OPEN_DIALOG, file_types=("Images & GIF (*.png;*.jpg;*.jpeg;*.webp;*.gif)", "All files (*.*)"))
        if not res: return {"ok": False, "cancelled": True}
        fp = Path(res[0])
        ext = fp.suffix.lower().lstrip(".")
        mime = "image/jpeg" if ext in ("jpg", "jpeg") else f"image/{ext or 'png'}"
        data_url = f"data:{mime};base64,{base64.b64encode(fp.read_bytes()).decode('ascii')}"
        self.cfg.update_section("ui", {"custom_bg": data_url})
        return {"ok": True, "custom_bg": data_url, "filename": fp.name}

    def clear_custom_background(self) -> dict:
        self.cfg.update_section("ui", {"custom_bg": ""}); return {"ok": True}

    def update_splash(self, values: dict) -> dict:
        self.cfg.update_section("splash", values); return {"ok": True, "splash": self.cfg.data["splash"]}

    def pick_splash_media(self) -> dict:
        if not self._window: return {"ok": False}
        res = self._window.create_file_dialog(webview.OPEN_DIALOG, file_types=("Images & GIF (*.png;*.jpg;*.jpeg;*.webp;*.gif)", "All files (*.*)"))
        if not res: return {"ok": False, "cancelled": True}
        src = Path(res[0]); dst = get_data_dir() / "splash_media" / f"banner{src.suffix.lower()}"
        shutil.copy2(src, dst)
        self.cfg.update_section("splash", {"style": "custom", "custom_media": str(dst)})
        return {"ok": True, "filename": src.name, "splash": self.cfg.data["splash"]}

    def preview_splash(self) -> dict: return self.roblox.preview_custom_splash()
    def launch_roblox(self) -> dict: return self.roblox.launch_via_custom_splash()
    def launch_place(self, place_id: int, job_id: str = "") -> dict: return self.roblox.launch_place(int(place_id), str(job_id or ""))
    def open_url(self, url: str) -> dict:
        if url: webbrowser.open(str(url)); return {"ok": True}
        return {"ok": False}

    def update_launch(self, values: dict) -> dict:
        self.cfg.update_section("launch", values)
        if "multi_instance" in values:
            self.rust.enable_multi_instance() if values["multi_instance"] else self.rust.disable_multi_instance()
        return {"ok": True, "launch": self.cfg.data["launch"], "rust": self.rust.status()}

    def toggle_protocol(self, enable: bool) -> dict: return self.roblox.set_protocol_registration(bool(enable))
    def clean_cache(self) -> dict: return self.roblox.clean_cache()
    def repair_roblox(self) -> dict: return self.roblox.repair_roblox()
    def trim_ram(self) -> dict: return self.roblox.trim_running_roblox_ram()

    def set_overlay_daemon(self, enable: bool) -> dict:
        self.cfg.update_section("overlays", {"daemon_enabled": bool(enable)})
        res = self.roblox.start_overlay_daemon() if enable else self.roblox.stop_overlay_daemon()
        return {"ok": True, "running": res.get("running", False)}

    def update_overlays(self, values: dict) -> dict:
        self.cfg.update_section("overlays", values)
        ov = self.cfg.data["overlays"]
        if any(ov.get(k, {}).get("enabled") for k in ("hud", "keystrokes", "music", "crosshair")) and not self.roblox.is_overlay_daemon_running():
            self.cfg.update_section("overlays", {"daemon_enabled": True})
            self.roblox.start_overlay_daemon()
        return {"ok": True, "overlays": self.cfg.data["overlays"], "overlay_running": self.roblox.is_overlay_daemon_running()}

    def update_shaders(self, values: dict) -> dict:
        preset = values.get("preset")
        if preset and preset in SHADER_PRESETS and preset != "custom":
            merged = dict(SHADER_PRESETS[preset]); merged["preset"] = preset
            merged["enabled"] = (preset != "off") if "enabled" not in values else bool(values["enabled"])
            self.cfg.update_section("shaders", merged)
        else:
            self.cfg.update_section("shaders", values)
        sh = self.cfg.data["shaders"]
        if sh.get("enabled") and sh.get("preset") != "off":
            if not self.roblox.is_overlay_daemon_running():
                self.cfg.update_section("overlays", {"daemon_enabled": True}); self.roblox.start_overlay_daemon()
        else:
            self.rust.reset_gamma_ramp()
        return {"ok": True, "shaders": self.cfg.data["shaders"], "overlay_running": self.roblox.is_overlay_daemon_running()}

    def reset_shaders(self) -> dict:
        self.rust.reset_gamma_ramp(); self.cfg.update_section("shaders", {"enabled": False, "preset": "off"})
        return {"ok": True, "shaders": self.cfg.data["shaders"]}

    def update_hotkeys(self, values: dict) -> dict:
        self.cfg.update_section("hotkeys", values); return {"ok": True, "hotkeys": self.cfg.data["hotkeys"]}

    def get_live_server(self) -> dict: return {"ok": True, "server": self._read_live_server()}
    def update_network(self, values: dict) -> dict:
        self.cfg.update_section("network", values); return {"ok": True, "network": self.cfg.data["network"]}
    def find_public_servers(self, place_id: int, sort_order: str = "Asc") -> dict: return self.net.find_servers(int(place_id), sort_order=sort_order)
    def quick_rejoin(self, new_server: bool = False) -> dict:
        srv = self._read_live_server()
        pid = int(srv.get("place_id") or 0)
        if not pid: return {"ok": False, "error": "Сначала зайди в любой плейс Roblox."}
        return self.roblox.launch_place(pid, "" if new_server else str(srv.get("job_id") or ""))
    def get_invite_link(self) -> dict:
        srv = self._read_live_server()
        return self.net.get_invite_links(srv.get("place_id"), srv.get("job_id"))

    def update_translator(self, values: dict) -> dict:
        self.cfg.update_section("translator", values); return {"ok": True, "translator": self.cfg.data["translator"]}
    def translate_quick(self, text: str, target_lang: str = "en", slang_mode: bool = True) -> dict:
        return translate_text(text, target_lang=target_lang, slang_mode=bool(slang_mode))
    def test_ocr_chat(self) -> dict:
        tr = self.cfg.data.get("translator", {})
        return ocr_and_translate_chat(tr.get("ocr_region", {}), tr.get("incoming_lang", "ru"))

    def update_automation(self, values: dict) -> dict:
        self.cfg.update_section("automation", values)
        auto = self.cfg.data["automation"]
        if (auto.get("anti_afk_enabled") or auto.get("autoclicker", {}).get("enabled") or any(m.get("enabled") for m in auto.get("macros", []))) and not self.roblox.is_overlay_daemon_running():
            self.cfg.update_section("overlays", {"daemon_enabled": True}); self.roblox.start_overlay_daemon()
        return {"ok": True, "automation": self.cfg.data["automation"], "overlay_running": self.roblox.is_overlay_daemon_running()}

    def save_macros_list(self, macros: list) -> dict:
        self.cfg.data["automation"]["macros"] = list(macros); self.cfg.save()
        return {"ok": True, "macros": self.cfg.data["automation"]["macros"]}
    def arrange_window_grid(self, layout: str) -> dict: return arrange_roblox_grid(layout, self.rust)
    def get_roblox_window_count(self) -> dict: return {"ok": True, "count": len(enumerate_roblox_windows())}

    def update_discord_rpc(self, values: dict) -> dict:
        self.cfg.update_section("discord_rpc", values)
        if self.cfg.data["discord_rpc"].get("enabled") and not self.roblox.is_overlay_daemon_running():
            self.cfg.update_section("overlays", {"daemon_enabled": True}); self.roblox.start_overlay_daemon()
        return {"ok": True, "discord_rpc": self.cfg.data["discord_rpc"]}

    def add_favorite_game(self, place_id: int, custom_note: str = "") -> dict:
        info = lookup_place_info(int(place_id))
        name = info["name"] if info.get("ok") else f"Place {place_id}"
        favs = [f for f in self.cfg.data["quick_hub"].get("favorites", []) if int(f.get("place_id", 0)) != int(place_id)]
        favs.insert(0, {"place_id": int(place_id), "name": name, "note": custom_note or info.get("creator", ""), "icon": info.get("icon", "") if info.get("ok") else ""})
        self.cfg.data["quick_hub"]["favorites"] = favs; self.cfg.save()
        return {"ok": True, "favorites": favs, "added": name}

    def remove_favorite_game(self, place_id: int) -> dict:
        favs = [f for f in self.cfg.data["quick_hub"].get("favorites", []) if int(f.get("place_id", 0)) != int(place_id)]
        self.cfg.data["quick_hub"]["favorites"] = favs; self.cfg.save()
        return {"ok": True, "favorites": favs}

    def create_game_shortcut(self, name: str, place_id: int) -> dict: return create_desktop_game_shortcut(name, int(place_id))
    def save_hub_list(self, list_key: str, items: list) -> dict:
        if list_key not in ("game_profiles", "vip_servers", "alts", "favorites"): return {"ok": False, "error": "Invalid list key"}
        self.cfg.data["quick_hub"][list_key] = list(items); self.cfg.save()
        return {"ok": True, list_key: self.cfg.data["quick_hub"][list_key]}
    def inspect_skin(self, query: str) -> dict: return inspect_roblox_user(query)
    def check_update_radar(self) -> dict: return check_roblox_update_radar(self.roblox.find_installations().get("player_version", ""))

    def apply_mod_item(self, mod_type: str, item_id: str) -> dict:
        pdir = self.roblox.get_player_dir()
        if mod_type in ("cursor", "skybox", "death_sound", "font", "smooth_plastic"):
            self.cfg.update_section("mods", {mod_type: item_id, "active_pack": "custom"})
        if not pdir: return {"ok": True, "saved_only": True, "mods": self.cfg.data["mods"]}
        mods = self.cfg.data["mods"]
        if mod_type == "cursor": res = self.roblox.asset_mods.apply_cursor(pdir, item_id, mods.get("custom_cursor_path", ""))
        elif mod_type == "skybox": res = self.roblox.asset_mods.apply_skybox(pdir, item_id)
        elif mod_type == "death_sound": res = self.roblox.asset_mods.apply_death_sound(pdir, item_id, mods.get("custom_sound_path", ""))
        elif mod_type == "font": res = self.roblox.asset_mods.apply_font(pdir, item_id, mods.get("custom_font_path", ""))
        elif mod_type == "smooth_plastic": res = self.roblox.asset_mods.apply_smooth_plastic(pdir, bool(item_id))
        else: res = {"ok": False, "error": "Unknown mod type"}
        res["mods"] = self.cfg.data["mods"]; return res

    def apply_mod_pack(self, pack_id: str) -> dict:
        if pack_id not in MOD_PACKS: return {"ok": False, "error": "Unknown pack"}
        pack = dict(MOD_PACKS[pack_id]); pack.pop("name", None); pack["active_pack"] = pack_id
        self.cfg.update_section("mods", pack)
        pdir = self.roblox.get_player_dir()
        if pdir: self.roblox.asset_mods.apply_all_from_config(pdir, self.cfg.data["mods"])
        return {"ok": True, "mods": self.cfg.data["mods"]}

    def pick_custom_mod_file(self, mod_type: str) -> dict:
        if not self._window: return {"ok": False}
        ft_map = {"cursor": ("Cursor PNG (*.png)", "All files (*.*)"), "death_sound": ("Audio (*.ogg;*.wav;*.mp3)", "All files (*.*)"), "font": ("Font (*.ttf;*.otf)", "All files (*.*)")}
        res = self._window.create_file_dialog(webview.OPEN_DIALOG, file_types=ft_map.get(mod_type, ("All files (*.*)",)))
        if not res: return {"ok": False, "cancelled": True}
        src = Path(res[0]); dst = get_data_dir() / "custom_mods" / f"{mod_type}{src.suffix.lower()}"
        shutil.copy2(src, dst)
        pk = {"cursor": "custom_cursor_path", "death_sound": "custom_sound_path", "font": "custom_font_path"}[mod_type]
        self.cfg.update_section("mods", {mod_type: "custom", pk: str(dst), "active_pack": "custom"})
        pdir = self.roblox.get_player_dir()
        if pdir: self.roblox.asset_mods.apply_all_from_config(pdir, self.cfg.data["mods"])
        return {"ok": True, "filename": src.name, "mods": self.cfg.data["mods"]}

    def restore_all_mods(self) -> dict:
        self.cfg.update_section("mods", {"cursor": "default", "skybox": "default", "death_sound": "default", "font": "default", "smooth_plastic": False, "active_pack": "clean_default"})
        pdir = self.roblox.get_player_dir()
        if pdir: self.roblox.asset_mods.restore_all(pdir)
        return {"ok": True, "mods": self.cfg.data["mods"]}

    def toggle_headless(self, enable: bool) -> dict:
        pdir = self.roblox.get_player_dir()
        self.cfg.update_section("avatar_mods", {"headless_enabled": bool(enable)})
        if not pdir: return {"ok": True, "saved_only": True}
        res = self.roblox.avatar_mods.apply_headless(pdir, bool(enable)); res["status"] = self.roblox.avatar_mods.get_status(pdir); return res

    def toggle_korblox(self, enable: bool) -> dict:
        pdir = self.roblox.get_player_dir()
        self.cfg.update_section("avatar_mods", {"korblox_enabled": bool(enable)})
        if not pdir: return {"ok": True, "saved_only": True}
        res = self.roblox.avatar_mods.apply_korblox(pdir, bool(enable)); res["status"] = self.roblox.avatar_mods.get_status(pdir); return res

    def update_avatar_settings(self, values: dict) -> dict:
        self.cfg.update_section("avatar_mods", values); return {"ok": True, "avatar_mods": self.cfg.data["avatar_mods"]}

    def restore_avatar_defaults(self) -> dict:
        pdir = self.roblox.get_player_dir()
        self.cfg.update_section("avatar_mods", {"headless_enabled": False, "korblox_enabled": False})
        if not pdir: return {"ok": True}
        res = self.roblox.avatar_mods.restore_all(pdir); res["status"] = self.roblox.avatar_mods.get_status(pdir); return res

    def import_custom_mesh(self) -> dict:
        if not self._window: return {"ok": False}
        res = self._window.create_file_dialog(webview.OPEN_DIALOG, file_types=("Roblox Mesh (*.mesh)", "All files (*.*)"))
        return self.roblox.avatar_mods.import_custom_mesh(res[0]) if res else {"ok": False, "cancelled": True}

    def save_basic_settings(self, values: dict) -> dict:
        self.cfg.update_section("basic_settings", values)
        ar = self.roblox.basic_settings.apply(self.cfg.data["basic_settings"])
        return {"ok": True, "applied_to_disk": ar.get("ok", False), "detail": ar}

    def set_fastflags_preset(self, preset_name: str) -> dict:
        presets = self.roblox.fastflags.get_presets()
        if preset_name not in presets and preset_name != "custom": return {"ok": False, "error": "Unknown preset"}
        self.cfg.update_section("fastflags", {"preset": preset_name, "enabled_flags": dict(presets.get(preset_name, {}))})
        pdir = self.roblox.get_player_dir()
        if pdir: self.roblox.fastflags.apply_to_roblox(pdir, self.roblox.get_active_flags(), stealth_mode=self.cfg.data["launch"].get("stealth_mode", False))
        return {"ok": True, "fastflags": self.cfg.data["fastflags"]}

    def update_fastflag_value(self, flag_name: str, value) -> dict:
        enabled = dict(self.cfg.data["fastflags"].get("enabled_flags", {}))
        if value is None: enabled.pop(flag_name, None)
        else: enabled[flag_name] = value
        self.cfg.update_section("fastflags", {"preset": "custom", "enabled_flags": enabled})
        pdir = self.roblox.get_player_dir()
        if pdir: self.roblox.fastflags.apply_to_roblox(pdir, self.roblox.get_active_flags(), stealth_mode=self.cfg.data["launch"].get("stealth_mode", False))
        return {"ok": True, "fastflags": self.cfg.data["fastflags"]}

    def run_config_doctor(self, raw_json: str, apply_cleaned: bool = False) -> dict:
        rep = self.roblox.fastflags.auto_fix_json(raw_json, allow_studio_all=bool(self.cfg.data["launch"].get("studio_mode", False)))
        if apply_cleaned and rep.get("ok"):
            self.cfg.update_section("fastflags", {"preset": "custom", "custom_json": rep["valid_flags"]})
            pdir = self.roblox.get_player_dir()
            if pdir: self.roblox.fastflags.apply_to_roblox(pdir, self.roblox.get_active_flags(), stealth_mode=self.cfg.data["launch"].get("stealth_mode", False))
        return rep

    def export_bundle(self) -> dict:
        if not self._window: return {"ok": False}
        res = self._window.create_file_dialog(webview.SAVE_DIALOG, save_filename="MyConfig.ssstrap", file_types=("SupSpeedyStrap Bundle (*.ssstrap)", "JSON (*.json)"))
        if not res: return {"ok": False, "cancelled": True}
        return self.cfg.export_ssstrap(res if isinstance(res, str) else res[0])

    def import_bundle(self) -> dict:
        if not self._window: return {"ok": False}
        res = self._window.create_file_dialog(webview.OPEN_DIALOG, file_types=("SupSpeedyStrap Bundle (*.ssstrap;*.json)", "All files (*.*)"))
        return self.cfg.import_ssstrap(res[0]) if res else {"ok": False, "cancelled": True}
