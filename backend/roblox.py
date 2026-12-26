import os
import sys
import shutil
import subprocess
from pathlib import Path
from .config import ConfigManager
from .avatar_mods import AvatarModManager
from .fastflags import FastFlagManager
from .basic_settings import BasicSettingsEditor
from .rust_bridge import RustCoreBridge

class RobloxManager:
    def __init__(self, cfg: ConfigManager, rust: RustCoreBridge):
        self.cfg = cfg
        self.rust = rust
        self.avatar_mods = AvatarModManager()
        self.fastflags = FastFlagManager()
        self.basic_settings = BasicSettingsEditor()

    def find_installations(self) -> dict:
        """Locate active RobloxPlayerBeta.exe and RobloxStudioBeta.exe."""
        roots = []
        if os.name == "nt":
            local = os.environ.get("LOCALAPPDATA")
            if local:
                roots.append(Path(local) / "Roblox" / "Versions")
            roots.append(Path(r"C:\Program Files (x86)\Roblox\Versions"))
            roots.append(Path(r"C:\Program Files\Roblox\Versions"))

        player_dir = None
        studio_dir = None
        latest_player_mtime = 0
        latest_studio_mtime = 0

        for root in roots:
            if not root.exists():
                continue
            for sub in root.iterdir():
                if not sub.is_dir():
                    continue
                p_exe = sub / "RobloxPlayerBeta.exe"
                if p_exe.exists():
                    mt = p_exe.stat().st_mtime
                    if mt > latest_player_mtime:
                        latest_player_mtime = mt
                        player_dir = sub
                s_exe = sub / "RobloxStudioBeta.exe"
                if s_exe.exists():
                    mt = s_exe.stat().st_mtime
                    if mt > latest_studio_mtime:
                        latest_studio_mtime = mt
                        studio_dir = sub

        return {
            "player_found": player_dir is not None,
            "player_dir": str(player_dir) if player_dir else "",
            "player_version": player_dir.name if player_dir else "",
            "studio_found": studio_dir is not None,
            "studio_dir": str(studio_dir) if studio_dir else "",
            "studio_version": studio_dir.name if studio_dir else "",
        }

    def get_player_dir(self):
        info = self.find_installations()
        return Path(info["player_dir"]) if info["player_found"] else None

    def get_active_flags(self) -> dict:
        ff_cfg = self.cfg.data["fastflags"]
        preset = ff_cfg.get("preset", "esports")
        presets = self.fastflags.get_presets()
        merged = {}
        if preset in presets:
            merged.update(presets[preset])
        merged.update(ff_cfg.get("enabled_flags", {}))
        merged.update(ff_cfg.get("custom_json", {}))
        return merged

    def prepare_before_launch(self) -> dict:
        """
        Pre-launch pipeline:
        1. Avatar Update Guard (re-applies Korblox/Headless if Roblox updated)
        2. GlobalBasicSettings_13.xml sync
        3. Official Allowlist FastFlags (or clean vanilla in Stealth Mode)
        4. Multi-Instance Rust Mutex
        """
        pdir = self.get_player_dir()
        if not pdir:
            return {"ok": False, "error": "Roblox не найден на ПК."}

        launch_cfg = self.cfg.data["launch"]
        av_cfg = self.cfg.data["avatar_mods"]
        stealth = bool(launch_cfg.get("stealth_mode", False))

        # 1. Avatar Update Guard
        if av_cfg.get("auto_reapply_on_update", True):
            if av_cfg.get("headless_enabled"):
                self.avatar_mods.apply_headless(pdir, True)
            if av_cfg.get("korblox_enabled"):
                self.avatar_mods.apply_korblox(pdir, True)

        # Save latest detected version hash
        self.cfg.update_section("launch", {"last_version_hash": pdir.name})

        # 2. GlobalBasicSettings (safe native settings)
        self.basic_settings.apply(self.cfg.data["basic_settings"])

        # 3. FastFlags or Stealth Mode clean
        flags = {} if stealth else self.get_active_flags()
        self.fastflags.apply_to_roblox(pdir, flags, stealth_mode=stealth)

        # 4. Multi-Instance via Rust core
        if launch_cfg.get("multi_instance", False):
            self.rust.enable_multi_instance()
        else:
            self.rust.disable_multi_instance()

        return {"ok": True, "player_dir": str(pdir), "stealth": stealth}

    def launch_roblox(self, launch_uri: str = None) -> dict:
        prep = self.prepare_before_launch()
        if not prep.get("ok"):
            return prep

        pdir = Path(prep["player_dir"])
        exe = pdir / "RobloxPlayerBeta.exe"
        if not exe.exists():
            return {"ok": False, "error": "RobloxPlayerBeta.exe не найден."}

        cmd = [str(exe)]
        if launch_uri:
            cmd.append(launch_uri)
        else:
            cmd.append("--app")

        try:
            creationflags = 0x00000008 if os.name == "nt" else 0  # DETACHED_PROCESS
            subprocess.Popen(cmd, cwd=str(pdir), creationflags=creationflags)
            return {"ok": True, "launched": str(exe), "stealth": prep["stealth"]}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def clean_cache(self) -> dict:
        """1-Click Cache Cleaner: clears Roblox temp/downloads/http/logs safely without touching mods."""
        if os.name != "nt":
            return {"ok": True, "freed_mb": 0.0, "cleaned": []}

        local = Path(os.environ.get("LOCALAPPDATA", ""))
        temp = Path(os.environ.get("TEMP", ""))
        targets = [
            temp / "Roblox",
            local / "Roblox" / "Downloads",
            local / "Roblox" / "http",
            local / "Roblox" / "logs",
            local / "Roblox" / "LocalStorage",
        ]
        freed_bytes = 0
        cleaned = []
        for t in targets:
            if not t.exists():
                continue
            for item in t.iterdir():
                try:
                    if item.is_file():
                        freed_bytes += item.stat().st_size
                        item.unlink(missing_ok=True)
                    elif item.is_dir():
                        for f in item.rglob("*"):
                            if f.is_file():
                                freed_bytes += f.stat().st_size
                        shutil.rmtree(item, ignore_errors=True)
                except Exception:
                    pass
            cleaned.append(str(t.name))

        return {"ok": True, "freed_mb": round(freed_bytes / (1024 * 1024), 2), "cleaned": cleaned}

    def repair_roblox(self) -> dict:
        """Triggers official RobloxPlayerLauncher.exe to verify & repair client files."""
        pdir = self.get_player_dir()
        if pdir:
            launcher = pdir / "RobloxPlayerLauncher.exe"
            if launcher.exists():
                subprocess.Popen([str(launcher)], cwd=str(pdir))
                return {"ok": True, "message": "Запущен официальный ремонт RobloxPlayerLauncher.exe"}
        return {"ok": False, "error": "RobloxPlayerLauncher.exe не найден. Скачайте установщик с roblox.com."}

    def trim_running_roblox_ram(self) -> dict:
        """Eco RAM trimmer for active RobloxPlayerBeta.exe processes using Rust core."""
        if os.name != "nt":
            return {"ok": False, "trimmed": 0}
        try:
            out = subprocess.check_output(
                ["tasklist", "/FI", "IMAGENAME eq RobloxPlayerBeta.exe", "/FO", "CSV", "/NH"],
                text=True,
                creationflags=0x08000000,
            )
            trimmed = 0
            for line in out.strip().splitlines():
                parts = [p.strip('"') for p in line.split(",")]
                if len(parts) >= 2 and parts[1].isdigit():
                    if self.rust.trim_process_ram(int(parts[1])):
                        trimmed += 1
            return {"ok": True, "trimmed": trimmed}
        except Exception as e:
            return {"ok": False, "trimmed": 0, "error": str(e)}

    def is_protocol_registered(self) -> bool:
        if os.name != "nt":
            return False
        try:
            import winreg
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Classes\roblox-player\shell\open\command")
            val, _ = winreg.QueryValueEx(key, "")
            winreg.CloseKey(key)
            return "SupSpeedyStrap" in str(val)
        except Exception:
            return False

    def set_protocol_registration(self, enable: bool) -> dict:
        if os.name != "nt":
            return {"ok": False, "error": "Доступно только на Windows."}
        try:
            import winreg
            if enable:
                if getattr(sys, "frozen", False):
                    cmd = f'"{sys.executable}" "%1"'
                else:
                    main_py = Path(__file__).resolve().parent.parent / "main.py"
                    cmd = f'"{sys.executable}" "{main_py}" "%1"'
                for subkey, val_name, val_data in [
                    (r"Software\Classes\roblox-player", "", "URL: Roblox Protocol (SupSpeedyStrap)"),
                    (r"Software\Classes\roblox-player", "URL Protocol", ""),
                    (r"Software\Classes\roblox-player\shell\open\command", "", cmd),
                ]:
                    k = winreg.CreateKey(winreg.HKEY_CURRENT_USER, subkey)
                    winreg.SetValueEx(k, val_name, 0, winreg.REG_SZ, val_data)
                    winreg.CloseKey(k)
                return {"ok": True, "registered": True}
            else:
                pdir = self.get_player_dir()
                if pdir and (pdir / "RobloxPlayerBeta.exe").exists():
                    default_cmd = f'"{pdir / "RobloxPlayerBeta.exe"}" %1'
                    k = winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Classes\roblox-player\shell\open\command")
                    winreg.SetValueEx(k, "", 0, winreg.REG_SZ, default_cmd)
                    winreg.CloseKey(k)
                return {"ok": True, "registered": False}
        except Exception as e:
            return {"ok": False, "error": str(e)}
