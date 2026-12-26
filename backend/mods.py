import os
import base64
import shutil
from pathlib import Path
from .config import get_resource_dir, get_data_dir

SHADER_PRESETS = {
    "off": {
        "name_ru": "Выкл (Дефолт)", "name_en": "Off (Default)",
        "gamma": 1.0, "contrast": 1.0, "brightness": 0.0,
        "r_mul": 1.0, "g_mul": 1.0, "b_mul": 1.0,
        "tint_hex": "#000000", "tint_alpha": 0.0, "scanlines": False,
    },
    "rtx_glow": {
        "name_ru": "RTX Glow (Сочное свечение)", "name_en": "RTX Glow",
        "gamma": 1.08, "contrast": 1.16, "brightness": 0.02,
        "r_mul": 1.05, "g_mul": 1.01, "b_mul": 0.96,
        "tint_hex": "#ff9955", "tint_alpha": 0.05, "scanlines": False,
    },
    "cyber_crisp": {
        "name_ru": "Cyber Crisp (Кибер чёткость)", "name_en": "Cyber Crisp",
        "gamma": 1.04, "contrast": 1.20, "brightness": 0.00,
        "r_mul": 0.95, "g_mul": 1.02, "b_mul": 1.09,
        "tint_hex": "#38bdf8", "tint_alpha": 0.05, "scanlines": False,
    },
    "horror_vhs": {
        "name_ru": "Horror VHS (Для хорроров)", "name_en": "Horror VHS",
        "gamma": 0.86, "contrast": 1.28, "brightness": -0.04,
        "r_mul": 1.06, "g_mul": 0.94, "b_mul": 0.94,
        "tint_hex": "#18040c", "tint_alpha": 0.12, "scanlines": True,
    },
    "night_vision": {
        "name_ru": "Night Vision (Ночное зрение)", "name_en": "Night Vision",
        "gamma": 1.75, "contrast": 1.12, "brightness": 0.14,
        "r_mul": 0.88, "g_mul": 1.12, "b_mul": 0.92,
        "tint_hex": "#22c55e", "tint_alpha": 0.08, "scanlines": False,
    },
    "vibrant": {
        "name_ru": "Vibrant (Digital Vibrance)", "name_en": "Vibrant Boost",
        "gamma": 1.06, "contrast": 1.24, "brightness": 0.01,
        "r_mul": 1.04, "g_mul": 1.04, "b_mul": 1.04,
        "tint_hex": "#000000", "tint_alpha": 0.0, "scanlines": False,
    },
    "ultra_light": {
        "name_ru": "Ultra Light (0% нагрузки)", "name_en": "Ultra Light (0% Load)",
        "gamma": 1.05, "contrast": 1.10, "brightness": 0.01,
        "r_mul": 1.02, "g_mul": 1.00, "b_mul": 1.02,
        "tint_hex": "#000000", "tint_alpha": 0.0, "scanlines": False,
    },
}

MOD_PACKS = {
    "esports": {
        "name": "Киберспорт (Max FPS)",
        "cursor": "esports_dot",
        "skybox": "esports_clean",
        "death_sound": "retro_oof",
        "font": "consolas",
        "smooth_plastic": True,
    },
    "dark_vibe": {
        "name": "Тёмный вайб (Crimson / Cyber)",
        "cursor": "crimson_blade",
        "skybox": "crimson_moon",
        "death_sound": "retro_oof",
        "font": "segoe_bold",
        "smooth_plastic": False,
    },
    "neon_space": {
        "name": "Неоновый космос",
        "cursor": "neon_cyan",
        "skybox": "cyber_neon",
        "death_sound": "retro_oof",
        "font": "default",
        "smooth_plastic": False,
    },
    "clean_default": {
        "name": "Чистый дефолт Roblox",
        "cursor": "default",
        "skybox": "default",
        "death_sound": "default",
        "font": "default",
        "smooth_plastic": False,
    },
}

SYSTEM_FONTS = {
    "segoe_bold": r"C:\Windows\Fonts\segoeuib.ttf",
    "consolas": r"C:\Windows\Fonts\consolab.ttf",
    "impact": r"C:\Windows\Fonts\impact.ttf",
    "arial_bold": r"C:\Windows\Fonts\arialbd.ttf",
}

class AssetModManager:
    """
    100% Ban-Safe Local Asset Gallery & Mod Pack Manager:
    - Cursors, HD Skyboxes, Classic Retro Oof / custom death sound,
      Fonts, Smooth Plastic (Potato Textures), 1-click Mod Packs + Auto-Backup/Restore.
    """

    def __init__(self):
        self.res_mods = get_resource_dir() / "assets" / "mods"
        self.data_dir = get_data_dir()
        self.backup_root = self.data_dir / "backups" / "assets_original"
        self.backup_root.mkdir(parents=True, exist_ok=True)
        self.custom_dir = self.data_dir / "custom_mods"
        self.custom_dir.mkdir(parents=True, exist_ok=True)

    def _file_to_data_url(self, path: Path) -> str:
        if not path.exists():
            return ""
        b64 = base64.b64encode(path.read_bytes()).decode("ascii")
        return f"data:image/png;base64,{b64}"

    def get_gallery_catalog(self) -> dict:
        cursors = [
            {"id": "default", "name": "Дефолт Roblox", "preview": ""},
            {"id": "classic_2013", "name": "Classic 2013", "preview": self._file_to_data_url(self.res_mods / "cursors" / "classic_2013.png")},
            {"id": "neon_cyan", "name": "Neon Cyber", "preview": self._file_to_data_url(self.res_mods / "cursors" / "neon_cyan.png")},
            {"id": "crimson_blade", "name": "Crimson Blade", "preview": self._file_to_data_url(self.res_mods / "cursors" / "crimson_blade.png")},
            {"id": "esports_dot", "name": "Esports Cross", "preview": self._file_to_data_url(self.res_mods / "cursors" / "esports_dot.png")},
        ]
        skyboxes = [
            {"id": "default", "name": "Дефолт Roblox", "preview": ""},
            {"id": "cyber_neon", "name": "Cyber Neon", "preview": self._file_to_data_url(self.res_mods / "skyboxes" / "cyber_neon" / "preview.png")},
            {"id": "crimson_moon", "name": "Crimson Moon", "preview": self._file_to_data_url(self.res_mods / "skyboxes" / "crimson_moon" / "preview.png")},
            {"id": "deep_space", "name": "Deep Space", "preview": self._file_to_data_url(self.res_mods / "skyboxes" / "deep_space" / "preview.png")},
            {"id": "sunset_vapor", "name": "Sunset Vapor", "preview": self._file_to_data_url(self.res_mods / "skyboxes" / "sunset_vapor" / "preview.png")},
            {"id": "esports_clean", "name": "Esports Clean", "preview": self._file_to_data_url(self.res_mods / "skyboxes" / "esports_clean" / "preview.png")},
        ]
        sounds = [
            {"id": "default", "name": "Стандартный звук (Deh)"},
            {"id": "retro_oof", "name": "Classic Retro Oof (Встроен)"},
        ]
        fonts = [
            {"id": "default", "name": "Дефолт Roblox (Builder)"},
            {"id": "segoe_bold", "name": "Segoe UI Bold (Чистый)"},
            {"id": "consolas", "name": "Consolas Mono (Кибер)"},
            {"id": "impact", "name": "Impact Heavy (Мемный)"},
            {"id": "arial_bold", "name": "Arial Bold (Классика)"},
        ]
        return {
            "cursors": cursors,
            "skyboxes": skyboxes,
            "sounds": sounds,
            "fonts": fonts,
            "packs": MOD_PACKS,
            "shader_presets": SHADER_PRESETS,
        }

    def _backup_file_once(self, src: Path, rel_key: str):
        dst = self.backup_root / rel_key
        if src.exists() and not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)

    def apply_cursor(self, pdir: Path, cursor_id: str, custom_path: str = "") -> dict:
        cdir = pdir / "content" / "textures" / "Cursors" / "KeyboardMouse"
        if not cdir.exists():
            return {"ok": False, "error": "Папка курсоров Roblox не найдена."}
        targets = ["ArrowCursor.png", "ArrowFarCursor.png"]
        for t in targets:
            self._backup_file_once(cdir / t, f"cursors/{t}")

        if cursor_id == "default":
            for t in targets:
                bkp = self.backup_root / "cursors" / t
                if bkp.exists():
                    shutil.copy2(bkp, cdir / t)
            return {"ok": True, "cursor": "default"}

        src = Path(custom_path) if cursor_id == "custom" and custom_path else (self.res_mods / "cursors" / f"{cursor_id}.png")
        if not src.exists():
            return {"ok": False, "error": "Файл курсора не найден."}
        for t in targets:
            shutil.copy2(src, cdir / t)
        return {"ok": True, "cursor": cursor_id}

    def apply_skybox(self, pdir: Path, sky_id: str) -> dict:
        sdir = pdir / "content" / "sky"
        if not sdir.exists():
            return {"ok": False, "error": "Папка content/sky не найдена."}
        faces = ["bk", "dn", "ft", "lf", "rt", "up"]
        for f in faces:
            self._backup_file_once(sdir / f"sky512_{f}.tex", f"sky/sky512_{f}.tex")

        if sky_id == "default":
            for f in faces:
                bkp = self.backup_root / "sky" / f"sky512_{f}.tex"
                if bkp.exists():
                    shutil.copy2(bkp, sdir / f"sky512_{f}.tex")
            return {"ok": True, "skybox": "default"}

        pack_dir = self.res_mods / "skyboxes" / sky_id
        if not pack_dir.exists():
            return {"ok": False, "error": "Пак неба не найден."}
        for f in faces:
            src = pack_dir / f"sky512_{f}.tex"
            if src.exists():
                shutil.copy2(src, sdir / f"sky512_{f}.tex")
        return {"ok": True, "skybox": sky_id}

    def apply_death_sound(self, pdir: Path, sound_id: str, custom_path: str = "") -> dict:
        snd_dir = pdir / "content" / "sounds"
        target = snd_dir / "ouch.ogg"
        if not snd_dir.exists():
            return {"ok": False, "error": "Папка content/sounds не найдена."}
        self._backup_file_once(target, "sounds/ouch.ogg")

        if sound_id == "default":
            bkp = self.backup_root / "sounds" / "ouch.ogg"
            if bkp.exists():
                shutil.copy2(bkp, target)
            return {"ok": True, "death_sound": "default"}

        src = Path(custom_path) if sound_id == "custom" and custom_path else (self.res_mods / "sounds" / "retro_oof.wav")
        if not src.exists():
            return {"ok": False, "error": "Аудиофайл не найден."}
        shutil.copy2(src, target)
        return {"ok": True, "death_sound": sound_id}

    def apply_font(self, pdir: Path, font_id: str, custom_path: str = "") -> dict:
        fdir = pdir / "content" / "fonts"
        if not fdir.exists():
            return {"ok": False, "error": "Папка content/fonts не найдена."}

        # Target primary UI font files used by Roblox
        key_fonts = ["SourceSansPro-Regular.ttf", "SourceSansPro-Bold.ttf", "BuilderSans-Regular.otf", "BuilderSans-Bold.otf"]
        for kf in key_fonts:
            self._backup_file_once(fdir / kf, f"fonts/{kf}")

        if font_id == "default":
            for kf in key_fonts:
                bkp = self.backup_root / "fonts" / kf
                if bkp.exists():
                    shutil.copy2(bkp, fdir / kf)
            return {"ok": True, "font": "default"}

        src = Path(custom_path) if font_id == "custom" and custom_path else Path(SYSTEM_FONTS.get(font_id, ""))
        if not src.exists():
            return {"ok": False, "error": "Шрифт не найден на системе."}
        for kf in key_fonts:
            if (fdir / kf).exists():
                shutil.copy2(src, fdir / kf)
        return {"ok": True, "font": font_id}

    def apply_smooth_plastic(self, pdir: Path, enable: bool) -> dict:
        tdir = pdir / "PlatformContent" / "pc" / "textures"
        if not tdir.exists():
            return {"ok": False, "error": "Папка текстур Roblox не найдена."}
        bkp_dir = self.backup_root / "pc_textures"

        if enable:
            if not bkp_dir.exists():
                shutil.copytree(tdir, bkp_dir)
            # Clear heavy material subfolders (keep sky/ui)
            for item in tdir.iterdir():
                if item.is_dir() and item.name.lower() not in ("sky",):
                    shutil.rmtree(item, ignore_errors=True)
            return {"ok": True, "smooth_plastic": True}
        else:
            if bkp_dir.exists():
                for item in bkp_dir.iterdir():
                    dst = tdir / item.name
                    if item.is_dir():
                        if dst.exists():
                            shutil.rmtree(dst, ignore_errors=True)
                        shutil.copytree(item, dst)
                    else:
                        shutil.copy2(item, dst)
            return {"ok": True, "smooth_plastic": False}

    def apply_all_from_config(self, pdir: Path, mods_cfg: dict) -> dict:
        if not pdir or not pdir.exists():
            return {"ok": False, "error": "Roblox не найден."}
        self.apply_cursor(pdir, mods_cfg.get("cursor", "default"), mods_cfg.get("custom_cursor_path", ""))
        self.apply_skybox(pdir, mods_cfg.get("skybox", "default"))
        self.apply_death_sound(pdir, mods_cfg.get("death_sound", "default"), mods_cfg.get("custom_sound_path", ""))
        self.apply_font(pdir, mods_cfg.get("font", "default"), mods_cfg.get("custom_font_path", ""))
        self.apply_smooth_plastic(pdir, bool(mods_cfg.get("smooth_plastic", False)))
        return {"ok": True}

    def restore_all(self, pdir: Path) -> dict:
        if not pdir or not pdir.exists():
            return {"ok": False, "error": "Roblox не найден."}
        self.apply_cursor(pdir, "default")
        self.apply_skybox(pdir, "default")
        self.apply_death_sound(pdir, "default")
        self.apply_font(pdir, "default")
        self.apply_smooth_plastic(pdir, False)
        return {"ok": True}

SHADER_TIERS = {
    "lite": {
        "name_ru": "Слабый ПК (LUT only • 0 мс)",
        "bloom_enabled": False,
        "bloom_radius": 0,
        "bloom_intensity": 0.0,
        "vignette": 0.0,
        "fps_limit": 0,
        "downscale": 4,
    },
    "medium": {
        "name_ru": "Средний ПК (Bloom + Tint • ~30 FPS)",
        "bloom_enabled": True,
        "bloom_radius": 10,
        "bloom_intensity": 0.24,
        "vignette": 0.14,
        "fps_limit": 30,
        "downscale": 6,
    },
    "ultra": {
        "name_ru": "Сильный ПК (HDR Bloom + Виньетка • ~60 FPS)",
        "bloom_enabled": True,
        "bloom_radius": 18,
        "bloom_intensity": 0.38,
        "vignette": 0.24,
        "fps_limit": 60,
        "downscale": 4,
    },
}

EXTRA_SHADER_PRESETS = {
    "ref_neon_gloss": {
        "name_ru": "Ref Neon Gloss (Неон и глянец)", "name_en": "Ref Neon Gloss",
        "gamma": 1.12, "contrast": 1.32, "brightness": 0.03,
        "r_mul": 1.08, "g_mul": 0.96, "b_mul": 1.12,
        "tint_hex": "#7c3aed", "tint_alpha": 0.05, "scanlines": False,
        "bloom_threshold": 175, "bloom_strength": 0.36, "saturation": 1.35, "vignette": 0.22,
    },
    "ref_golden_temple": {
        "name_ru": "Ref Golden Temple (Тёплое золото)", "name_en": "Ref Golden Temple",
        "gamma": 1.04, "contrast": 1.34, "brightness": 0.01,
        "r_mul": 1.13, "g_mul": 1.02, "b_mul": 0.86,
        "tint_hex": "#f59e0b", "tint_alpha": 0.06, "scanlines": False,
        "bloom_threshold": 180, "bloom_strength": 0.32, "saturation": 1.28, "vignette": 0.26,
    },
    "ref_hdr_sky": {
        "name_ru": "Ref HDR Sky (Яркий HDR-день)", "name_en": "Ref HDR Sky",
        "gamma": 1.14, "contrast": 1.28, "brightness": 0.04,
        "r_mul": 1.05, "g_mul": 1.04, "b_mul": 1.08,
        "tint_hex": "#38bdf8", "tint_alpha": 0.04, "scanlines": False,
        "bloom_threshold": 190, "bloom_strength": 0.28, "saturation": 1.24, "vignette": 0.16,
    },
}

SHADER_PRESETS.update(EXTRA_SHADER_PRESETS)
