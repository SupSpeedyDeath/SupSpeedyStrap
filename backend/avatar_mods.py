import os
import shutil
from pathlib import Path
from .config import get_resource_dir, get_data_dir

KORBLOX_MESH_NAMES = [
    "rightleg.mesh",
    "rightarm.mesh",
    "leftleg.mesh",
    "leftarm.mesh",
    "torso.mesh",
]

class AvatarModManager:
    """
    100% client-side safe Avatar Mods:
    - Free Headless (backs up & removes content/avatar/heads & head)
    - Free Korblox (backs up original meshes & replaces with bundled/custom .mesh files)
    - Instant Restore + Auto-Backup + Update Protection
    """

    def __init__(self):
        self.data_dir = get_data_dir()
        self.backup_root = self.data_dir / "backups" / "avatar_original"
        self.backup_root.mkdir(parents=True, exist_ok=True)
        self.bundled_korblox = get_resource_dir() / "assets" / "korblox"
        self.custom_korblox = self.data_dir / "custom_meshes"
        self.custom_korblox.mkdir(parents=True, exist_ok=True)

    def _get_avatar_dir(self, roblox_version_dir: Path) -> Path:
        return roblox_version_dir / "content" / "avatar"

    def list_available_meshes(self) -> list:
        items = []
        for name in KORBLOX_MESH_NAMES:
            custom_p = self.custom_korblox / name
            bundled_p = self.bundled_korblox / name
            if custom_p.exists():
                items.append({"name": name, "source": "custom", "size": custom_p.stat().st_size, "ready": True})
            elif bundled_p.exists():
                items.append({"name": name, "source": "bundled", "size": bundled_p.stat().st_size, "ready": True})
            else:
                items.append({"name": name, "source": "missing", "size": 0, "ready": False})
        return items

    def _resolve_mesh_source(self, name: str):
        custom_p = self.custom_korblox / name
        if custom_p.exists():
            return custom_p
        bundled_p = self.bundled_korblox / name
        if bundled_p.exists():
            return bundled_p
        return None

    def ensure_backup(self, roblox_version_dir: Path) -> dict:
        """Create untouched backup of original Roblox avatar heads & meshes."""
        avatar_dir = self._get_avatar_dir(roblox_version_dir)
        if not avatar_dir.exists():
            return {"ok": False, "error": "Roblox content/avatar folder not found"}

        backed_up = []
        # Backup heads / head folders if not already backed up
        for folder_name in ("heads", "head"):
            src = avatar_dir / folder_name
            dst = self.backup_root / folder_name
            if src.exists() and not dst.exists():
                shutil.copytree(src, dst)
                backed_up.append(folder_name)

        # Backup original meshes
        meshes_src = avatar_dir / "meshes"
        meshes_dst = self.backup_root / "meshes"
        meshes_dst.mkdir(parents=True, exist_ok=True)
        if meshes_src.exists():
            for mf in meshes_src.glob("*.mesh"):
                target = meshes_dst / mf.name
                if not target.exists():
                    shutil.copy2(mf, target)
                    backed_up.append(f"meshes/{mf.name}")

        return {"ok": True, "backed_up": backed_up, "backup_dir": str(self.backup_root)}

    def apply_headless(self, roblox_version_dir: Path, enable: bool) -> dict:
        avatar_dir = self._get_avatar_dir(roblox_version_dir)
        if not avatar_dir.exists():
            return {"ok": False, "error": "Roblox не найден. Установите Roblox или выберите путь."}

        self.ensure_backup(roblox_version_dir)

        if enable:
            removed = []
            for folder_name in ("heads", "head"):
                target = avatar_dir / folder_name
                if target.exists():
                    shutil.rmtree(target, ignore_errors=True)
                    removed.append(folder_name)
            return {"ok": True, "enabled": True, "removed": removed}
        else:
            restored = []
            for folder_name in ("heads", "head"):
                bkp = self.backup_root / folder_name
                target = avatar_dir / folder_name
                if bkp.exists():
                    if target.exists():
                        shutil.rmtree(target, ignore_errors=True)
                    shutil.copytree(bkp, target)
                    restored.append(folder_name)
            return {"ok": True, "enabled": False, "restored": restored}

    def apply_korblox(self, roblox_version_dir: Path, enable: bool) -> dict:
        avatar_dir = self._get_avatar_dir(roblox_version_dir)
        meshes_dir = avatar_dir / "meshes"
        if not meshes_dir.exists():
            return {"ok": False, "error": "Папка content/avatar/meshes не найдена."}

        self.ensure_backup(roblox_version_dir)

        if enable:
            replaced = []
            for name in KORBLOX_MESH_NAMES:
                src = self._resolve_mesh_source(name)
                if src and src.exists():
                    shutil.copy2(src, meshes_dir / name)
                    replaced.append(name)
            if not replaced:
                return {"ok": False, "error": "Нет .mesh файлов для Korblox!"}
            return {"ok": True, "enabled": True, "replaced": replaced}
        else:
            restored = []
            bkp_meshes = self.backup_root / "meshes"
            if bkp_meshes.exists():
                for name in KORBLOX_MESH_NAMES:
                    bkp_file = bkp_meshes / name
                    if bkp_file.exists():
                        shutil.copy2(bkp_file, meshes_dir / name)
                        restored.append(name)
            return {"ok": True, "enabled": False, "restored": restored}

    def restore_all(self, roblox_version_dir: Path) -> dict:
        r1 = self.apply_headless(roblox_version_dir, False)
        r2 = self.apply_korblox(roblox_version_dir, False)
        return {"ok": r1.get("ok", False) or r2.get("ok", False), "headless": r1, "korblox": r2}

    def import_custom_mesh(self, file_path: str) -> dict:
        src = Path(file_path)
        if not src.exists() or src.suffix.lower() != ".mesh":
            return {"ok": False, "error": "Выберите файл формата .mesh"}
        dst = self.custom_korblox / src.name.lower()
        shutil.copy2(src, dst)
        return {"ok": True, "name": dst.name, "meshes": self.list_available_meshes()}

    def get_status(self, roblox_version_dir: Path = None) -> dict:
        has_backup = (self.backup_root / "heads").exists() or (self.backup_root / "meshes").exists()
        headless_active = False
        if roblox_version_dir:
            avatar_dir = self._get_avatar_dir(roblox_version_dir)
            if avatar_dir.exists():
                headless_active = not (avatar_dir / "heads").exists() and not (avatar_dir / "head").exists()
        return {
            "has_backup": has_backup,
            "backup_dir": str(self.backup_root),
            "headless_detected_on_disk": headless_active,
            "meshes": self.list_available_meshes(),
        }
