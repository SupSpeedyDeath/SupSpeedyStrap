import os, re, sys, shutil, subprocess
from pathlib import Path
from .config import ConfigManager, get_data_dir
from .avatar_mods import AvatarModManager
from .fastflags import FastFlagManager
from .basic_settings import BasicSettingsEditor
from .mods import AssetModManager, SHADER_PRESETS
from .rust_bridge import RustCoreBridge


def get_self_command(extra_args: list) -> list:
    if getattr(sys, "frozen", False):
        return [sys.executable] + extra_args
    return [sys.executable, str(Path(__file__).resolve().parent.parent / "main.py")] + extra_args


class RobloxManager:
    def __init__(self, cfg: ConfigManager, rust: RustCoreBridge):
        self.cfg, self.rust = cfg, rust
        self.avatar_mods = AvatarModManager()
        self.fastflags = FastFlagManager()
        self.basic_settings = BasicSettingsEditor()
        self.asset_mods = AssetModManager()

    def find_installations(self) -> dict:
        roots = []
        if os.name == "nt":
            if os.environ.get("LOCALAPPDATA"):
                roots.append(Path(os.environ["LOCALAPPDATA"]) / "Roblox" / "Versions")
            roots += [Path(r"C:\Program Files (x86)\Roblox\Versions"), Path(r"C:\Program Files\Roblox\Versions")]
        player_dir, studio_dir, lp_mt, ls_mt = None, None, 0, 0
        for root in roots:
            if not root.exists(): continue
            for sub in root.iterdir():
                if not sub.is_dir(): continue
                pe, se = sub / "RobloxPlayerBeta.exe", sub / "RobloxStudioBeta.exe"
                if pe.exists() and pe.stat().st_mtime > lp_mt:
                    lp_mt, player_dir = pe.stat().st_mtime, sub
                if se.exists() and se.stat().st_mtime > ls_mt:
                    ls_mt, studio_dir = se.stat().st_mtime, sub
        return {
            "player_found": player_dir is not None, "player_dir": str(player_dir) if player_dir else "", "player_version": player_dir.name if player_dir else "",
            "studio_found": studio_dir is not None, "studio_dir": str(studio_dir) if studio_dir else "", "studio_version": studio_dir.name if studio_dir else "",
        }

    def get_player_dir(self):
        info = self.find_installations()
        return Path(info["player_dir"]) if info["player_found"] else None

    def get_active_flags(self, override_preset: str = None) -> dict:
        ff_cfg = self.cfg.data["fastflags"]
        preset = override_preset or ff_cfg.get("preset", "default")
        presets = self.fastflags.get_presets()
        merged = dict(presets.get(preset, {}))
        if not override_preset:
            merged.update(ff_cfg.get("enabled_flags", {}))
            merged.update(ff_cfg.get("custom_json", {}))
        return merged

    def get_active_raw_flags(self) -> dict:
        ff_cfg = self.cfg.data["fastflags"]
        if ff_cfg.get("raw_enabled") and isinstance(ff_cfg.get("raw_json"), dict):
            return dict(ff_cfg["raw_json"])
        return {}

    def apply_current_fastflags(self, override_preset: str = None) -> dict:
        pdir = self.get_player_dir()
        if not pdir:
            return {"ok": False, "error": "Roblox не найден."}
        stealth = bool(self.cfg.data["launch"].get("stealth_mode", False))
        safe = {} if stealth else self.get_active_flags(override_preset=override_preset)
        raw = {} if stealth else self.get_active_raw_flags()
        return self.fastflags.apply_to_roblox(pdir, safe, stealth_mode=stealth, raw_flags=raw)

    def _apply_matching_game_profile(self, launch_uri: str = None):
        if not launch_uri: return None
        m = re.search(r"placeId(?:=|%3D)(\d+)", str(launch_uri), re.IGNORECASE)
        if not m: return None
        pid = int(m.group(1))
        prof = next((p for p in self.cfg.data.get("quick_hub", {}).get("game_profiles", []) if int(p.get("place_id", 0)) == pid), None)
        if not prof: return None
        sh_p = prof.get("shader_preset")
        if sh_p and sh_p in SHADER_PRESETS:
            sh_data = dict(SHADER_PRESETS[sh_p]); sh_data["preset"], sh_data["enabled"] = sh_p, (sh_p != "off")
            self.cfg.update_section("shaders", sh_data)
        if "crosshair" in prof:
            self.cfg.update_section("overlays", {"crosshair": {"enabled": bool(prof["crosshair"])}})
        return prof.get("fastflags_preset")

    def is_overlay_daemon_running(self) -> bool:
        pid_file = get_data_dir() / "overlay_daemon.pid"
        if not pid_file.exists(): return False
        try:
            pid = int(pid_file.read_text(encoding="utf-8").strip())
            if os.name == "nt":
                out = subprocess.check_output(["tasklist", "/FI", f"PID eq {pid}", "/NH"], text=True, creationflags=0x08000000)
                return str(pid) in out
            os.kill(pid, 0); return True
        except Exception:
            return False

    def start_overlay_daemon(self) -> dict:
        if self.is_overlay_daemon_running(): return {"ok": True, "running": True, "already": True}
        sf = get_data_dir() / "overlay_daemon.stop"
        if sf.exists():
            try: sf.unlink()
            except Exception: pass
        subprocess.Popen(get_self_command(["--overlay-daemon"]), creationflags=(0x00000008 if os.name == "nt" else 0))
        return {"ok": True, "running": True}

    def stop_overlay_daemon(self) -> dict:
        (get_data_dir() / "overlay_daemon.stop").write_text("stop", encoding="utf-8")
        self.rust.reset_gamma_ramp()
        return {"ok": True, "running": False}

    def prepare_before_launch(self, launch_uri: str = None) -> dict:
        pdir = self.get_player_dir()
        if not pdir: return {"ok": False, "error": "Roblox не найден на ПК."}
        override_preset = self._apply_matching_game_profile(launch_uri)
        launch_cfg, av_cfg, mods_cfg = self.cfg.data["launch"], self.cfg.data["avatar_mods"], self.cfg.data["mods"]
        stealth = bool(launch_cfg.get("stealth_mode", False))
        if av_cfg.get("auto_reapply_on_update", True):
            if av_cfg.get("headless_enabled"): self.avatar_mods.apply_headless(pdir, True)
            if av_cfg.get("korblox_enabled"): self.avatar_mods.apply_korblox(pdir, True)
        if mods_cfg.get("auto_reapply_on_update", True):
            self.asset_mods.apply_all_from_config(pdir, mods_cfg)
        self.cfg.update_section("launch", {"last_version_hash": pdir.name})
        self.basic_settings.apply(self.cfg.data["basic_settings"])
        self.apply_current_fastflags(override_preset=override_preset)
        if launch_cfg.get("multi_instance", False): self.rust.enable_multi_instance()
        else: self.rust.disable_multi_instance()

        # Stage 4 Item 4: ALWAYS start daemon when Roblox launches so SupSpeedyStrap appears in System Tray!
        self.start_overlay_daemon()
        return {"ok": True, "player_dir": str(pdir), "stealth": stealth}

    def launch_roblox_prepared(self, prep: dict, launch_uri: str = None) -> dict:
        pdir = Path(prep["player_dir"])
        exe = pdir / "RobloxPlayerBeta.exe"
        if not exe.exists(): return {"ok": False, "error": "RobloxPlayerBeta.exe не найден."}
        try:
            subprocess.Popen([str(exe), launch_uri if launch_uri else "--app"], cwd=str(pdir), creationflags=(0x00000008 if os.name == "nt" else 0))
            return {"ok": True, "launched": str(exe), "stealth": prep["stealth"]}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def launch_roblox(self, launch_uri: str = None) -> dict:
        prep = self.prepare_before_launch(launch_uri=launch_uri)
        return self.launch_roblox_prepared(prep, launch_uri) if prep.get("ok") else prep

    def launch_place(self, place_id: int, job_id: str = "") -> dict:
        """Launches a Roblox place/server DIRECTLY via SupSpeedyStrap (never delegates to Voidstrap or external protocol handlers)."""
        pid = int(place_id)
        jid = str(job_id or "").strip()
        deeplink = f"roblox://experiences/start?placeId={pid}" + (f"&gameInstanceId={jid}" if jid else "")
        prep = self.prepare_before_launch(launch_uri=deeplink)
        if not prep.get("ok"):
            return prep
        if self.cfg.data.get("splash", {}).get("enabled", True):
            try:
                subprocess.Popen(
                    get_self_command(["--launch-with-splash", f"--uri={deeplink}"]),
                    creationflags=(0x00000008 if os.name == "nt" else 0),
                )
                return {"ok": True, "deeplink": deeplink, "via_splash": True}
            except Exception:
                pass
        return self.launch_roblox_prepared(prep, launch_uri=deeplink)

    def launch_via_custom_splash(self) -> dict:
        if not self.cfg.data.get("splash", {}).get("enabled", True): return self.launch_roblox()
        subprocess.Popen(get_self_command(["--launch-with-splash"]), creationflags=(0x00000008 if os.name == "nt" else 0))
        return {"ok": True, "via_splash": True}

    def preview_custom_splash(self) -> dict:
        subprocess.Popen(get_self_command(["--preview-splash"]), creationflags=(0x00000008 if os.name == "nt" else 0))
        return {"ok": True}

    def clean_cache(self) -> dict:
        if os.name != "nt": return {"ok": True, "freed_mb": 0.0, "cleaned": []}
        local, temp = Path(os.environ.get("LOCALAPPDATA", "")), Path(os.environ.get("TEMP", ""))
        freed_bytes, cleaned = 0, []
        for t in [temp / "Roblox", local / "Roblox" / "Downloads", local / "Roblox" / "http", local / "Roblox" / "logs", local / "Roblox" / "LocalStorage"]:
            if not t.exists(): continue
            for item in t.iterdir():
                try:
                    if item.is_file(): freed_bytes += item.stat().st_size; item.unlink(missing_ok=True)
                    elif item.is_dir():
                        freed_bytes += sum(f.stat().st_size for f in item.rglob("*") if f.is_file())
                        shutil.rmtree(item, ignore_errors=True)
                except Exception: pass
            cleaned.append(str(t.name))
        return {"ok": True, "freed_mb": round(freed_bytes / (1024 * 1024), 2), "cleaned": cleaned}

    def repair_roblox(self) -> dict:
        pdir = self.get_player_dir()
        if pdir and (pdir / "RobloxPlayerLauncher.exe").exists():
            subprocess.Popen([str(pdir / "RobloxPlayerLauncher.exe")], cwd=str(pdir))
            return {"ok": True, "message": "Запущен официальный ремонт RobloxPlayerLauncher.exe"}
        return {"ok": False, "error": "RobloxPlayerLauncher.exe не найден."}

    def trim_running_roblox_ram(self) -> dict:
        if os.name != "nt": return {"ok": False, "trimmed": 0}
        try:
            out = subprocess.check_output(["tasklist", "/FI", "IMAGENAME eq RobloxPlayerBeta.exe", "/FO", "CSV", "/NH"], text=True, creationflags=0x08000000)
            trimmed = sum(1 for line in out.strip().splitlines() if len(line.split(",")) >= 2 and line.split(",")[1].strip('"').isdigit() and self.rust.trim_process_ram(int(line.split(",")[1].strip('"'))))
            return {"ok": True, "trimmed": trimmed}
        except Exception as e:
            return {"ok": False, "trimmed": 0, "error": str(e)}

    def is_protocol_registered(self) -> bool:
        if os.name != "nt": return False
        try:
            import winreg
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Classes\roblox-player\shell\open\command")
            val, _ = winreg.QueryValueEx(key, ""); winreg.CloseKey(key)
            return "SupSpeedyStrap" in str(val)
        except Exception:
            return False

    def set_protocol_registration(self, enable: bool) -> dict:
        if os.name != "nt": return {"ok": False, "error": "Доступно только на Windows."}
        try:
            import winreg
            if enable:
                cmd = f'"{sys.executable}" "%1"' if getattr(sys, "frozen", False) else f'"{sys.executable}" "{Path(__file__).resolve().parent.parent / "main.py"}" "%1"'
                for subkey, vn, vd in [
                    (r"Software\Classes\roblox-player", "", "URL: Roblox Protocol (SupSpeedyStrap)"),
                    (r"Software\Classes\roblox-player", "URL Protocol", ""),
                    (r"Software\Classes\roblox-player\shell\open\command", "", cmd),
                ]:
                    k = winreg.CreateKey(winreg.HKEY_CURRENT_USER, subkey); winreg.SetValueEx(k, vn, 0, winreg.REG_SZ, vd); winreg.CloseKey(k)
                return {"ok": True, "registered": True}
            pdir = self.get_player_dir()
            if pdir and (pdir / "RobloxPlayerBeta.exe").exists():
                k = winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Classes\roblox-player\shell\open\command")
                winreg.SetValueEx(k, "", 0, winreg.REG_SZ, f'"{pdir / "RobloxPlayerBeta.exe"}" %1'); winreg.CloseKey(k)
            return {"ok": True, "registered": False}
        except Exception as e:
            return {"ok": False, "error": str(e)}
