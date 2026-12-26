import json
import re
from pathlib import Path

# Curated Official Safe / Allowlist FastFlags catalog (Zero memory bypasses, Zero ban risk)
OFFICIAL_ALLOWLIST_CATALOG = [
    {
        "flag": "DFIntTaskSchedulerTargetFps",
        "type": "int",
        "default": 240,
        "min": 30,
        "max": 999,
        "category": "performance",
        "name_ru": "Лимит FPS (TaskScheduler)",
        "name_en": "FPS Cap (TaskScheduler)",
        "desc_ru": "Официальный флаг цели FPS (работает в паре с GlobalBasicSettings).",
        "desc_en": "Official target FPS flag (paired with GlobalBasicSettings).",
    },
    {
        "flag": "FFlagDebugGraphicsPreferD3D11",
        "type": "bool",
        "default": True,
        "category": "rendering",
        "name_ru": "Рендер Direct3D 11 (Рекомендуется)",
        "name_en": "Prefer Direct3D 11 Renderer",
        "desc_ru": "Стабильный и быстрый рендер на Windows с минимумом микрофризов.",
        "desc_en": "Stable, fast Windows renderer with minimal stutter.",
    },
    {
        "flag": "FFlagDebugGraphicsPreferVulkan",
        "type": "bool",
        "default": False,
        "category": "rendering",
        "name_ru": "Рендер Vulkan",
        "name_en": "Prefer Vulkan Renderer",
        "desc_ru": "Альтернативный рендер (может бустить FPS на свежих AMD/NVIDIA).",
        "desc_en": "Alternative renderer (can boost FPS on modern GPUs).",
    },
    {
        "flag": "FFlagDebugDisableTelemetryEphemeralCounter",
        "type": "bool",
        "default": True,
        "category": "performance",
        "name_ru": "Отключить лишнюю телеметрию (Ephemeral)",
        "name_en": "Disable Ephemeral Telemetry",
        "desc_ru": "Убирает фоновые счётчики телеметрии клиента.",
        "desc_en": "Reduces background telemetry counter overhead.",
    },
    {
        "flag": "FFlagDebugDisableTelemetryEventIngest",
        "type": "bool",
        "default": True,
        "category": "performance",
        "name_ru": "Отключить отправку EventIngest",
        "name_en": "Disable EventIngest Telemetry",
        "desc_ru": "Снижает фоновую сетевую нагрузку клиента.",
        "desc_en": "Reduces background client network pings.",
    },
    {
        "flag": "FFlagDebugDisableTelemetryV2Counter",
        "type": "bool",
        "default": True,
        "category": "performance",
        "name_ru": "Отключить телеметрию V2 Counter",
        "name_en": "Disable V2 Counter Telemetry",
        "desc_ru": "Меньше фонового мусора в работе движка.",
        "desc_en": "Cuts unnecessary background telemetry calls.",
    },
    {
        "flag": "DFIntTextureQualityOverride",
        "type": "int",
        "default": 2,
        "min": 0,
        "max": 3,
        "category": "visual",
        "name_ru": "Уровень качества текстур (0=Картошка, 3=Ультра)",
        "name_en": "Texture Quality Level (0=Low, 3=Ultra)",
        "desc_ru": "Позволяет снизить нагрузку на видеопамять для максимума FPS.",
        "desc_en": "Override texture detail to save VRAM and boost FPS.",
    },
    {
        "flag": "DFFlagTextureQualityOverrideEnabled",
        "type": "bool",
        "default": False,
        "category": "visual",
        "name_ru": "Включить управление качеством текстур",
        "name_en": "Enable Texture Quality Override",
        "desc_ru": "Активирует параметр DFIntTextureQualityOverride выше.",
        "desc_en": "Activates DFIntTextureQualityOverride.",
    },
    {
        "flag": "FIntDebugForceMSAASamples",
        "type": "int",
        "default": 0,
        "min": 0,
        "max": 4,
        "category": "rendering",
        "name_ru": "Сглаживание MSAA (0=Выкл, 4=Макс)",
        "name_en": "MSAA Anti-Aliasing (0=Off, 4=Max)",
        "desc_ru": "0 даёт максимум FPS и минимум инпут-лага.",
        "desc_en": "0 gives maximum FPS and lowest input latency.",
    },
    {
        "flag": "FFlagHandleAltEnterFullscreenManually",
        "type": "bool",
        "default": False,
        "category": "ui",
        "name_ru": "Настоящий Fullscreen по Alt+Enter",
        "name_en": "True Fullscreen via Alt+Enter",
        "desc_ru": "Включает эксклюзивный полноэкранный режим без верхней рамки.",
        "desc_en": "Enables true borderless/exclusive fullscreen on Alt+Enter.",
    },
    {
        "flag": "FFlagDisablePostFx",
        "type": "bool",
        "default": False,
        "category": "visual",
        "name_ru": "Отключить встроенный PostFX (блюр/свечение)",
        "name_en": "Disable Built-in PostFX",
        "desc_ru": "Убирает мыло в играх и добавляет FPS в замесах.",
        "desc_en": "Removes in-game blur/bloom for cleaner Esports visuals.",
    },
    {
        "flag": "FIntFRMMaxGrassDistance",
        "type": "int",
        "default": 100,
        "min": 0,
        "max": 290,
        "category": "visual",
        "name_ru": "Дальность прорисовки травы",
        "name_en": "Grass Render Distance",
        "desc_ru": "Поставь 0, чтобы убрать траву и поднять FPS на открытых картах.",
        "desc_en": "Set to 0 to disable grass rendering for extra FPS.",
    },
    {
        "flag": "FIntRenderShadowIntensity",
        "type": "int",
        "default": 0,
        "min": 0,
        "max": 100,
        "category": "visual",
        "name_ru": "Интенсивность теней (0 = без теней)",
        "name_en": "Shadow Intensity (0 = No Shadows)",
        "desc_ru": "Отключение теней заметно снижает нагрузку на слабых ПК.",
        "desc_en": "Disabling shadows reduces GPU load significantly.",
    },
    {
        "flag": "DFIntDebugFRMQualityLevelOverride",
        "type": "int",
        "default": 3,
        "min": 1,
        "max": 21,
        "category": "visual",
        "name_ru": "Точный уровень графики (1–21)",
        "name_en": "Exact Graphics Quality (1–21)",
        "desc_ru": "Тонкая настройка уровня графики вместо 10 шагов в меню.",
        "desc_en": "Fine-grained graphics quality level.",
    },
]

ALLOWLIST_NAMES = {item["flag"] for item in OFFICIAL_ALLOWLIST_CATALOG}

# Patterns known to be unsafe / blocked / exploit-adjacent / crash-prone
DANGEROUS_PATTERNS = [
    r"bypass", r"hyperion", r"byfron", r"anti.?cheat", r"hitbox",
    r"walkspeed", r"jumppower", r"noclip", r"wallhack", r"esp",
    r"physics.*sender", r"dfintsimulat", r"s2physics", r"raknet.*mtu",
    r"lagswitch", r"desync", r"telemetry.*url", r"baseurl",
]

PRESETS = {
    "default": {},
    "balance": {
        "DFIntTaskSchedulerTargetFps": 165,
        "FFlagDebugGraphicsPreferD3D11": True,
        "FFlagDebugDisableTelemetryEphemeralCounter": True,
        "FFlagDebugDisableTelemetryEventIngest": True,
        "FFlagHandleAltEnterFullscreenManually": False,
    },
    "esports": {
        "DFIntTaskSchedulerTargetFps": 240,
        "FFlagDebugGraphicsPreferD3D11": True,
        "FFlagDebugDisableTelemetryEphemeralCounter": True,
        "FFlagDebugDisableTelemetryEventIngest": True,
        "FFlagDebugDisableTelemetryV2Counter": True,
        "FIntDebugForceMSAASamples": 0,
        "FFlagDisablePostFx": True,
        "FIntRenderShadowIntensity": 0,
        "FFlagHandleAltEnterFullscreenManually": False,
    },
    "ultra_fps": {
        "DFIntTaskSchedulerTargetFps": 999,
        "FFlagDebugGraphicsPreferD3D11": True,
        "FFlagDebugDisableTelemetryEphemeralCounter": True,
        "FFlagDebugDisableTelemetryEventIngest": True,
        "FFlagDebugDisableTelemetryV2Counter": True,
        "DFFlagTextureQualityOverrideEnabled": True,
        "DFIntTextureQualityOverride": 0,
        "FIntDebugForceMSAASamples": 0,
        "FFlagDisablePostFx": True,
        "FIntFRMMaxGrassDistance": 0,
        "FIntRenderShadowIntensity": 0,
        "DFIntDebugFRMQualityLevelOverride": 1,
        "FFlagHandleAltEnterFullscreenManually": False,
    },
}

class FastFlagManager:
    def get_catalog(self) -> list:
        return OFFICIAL_ALLOWLIST_CATALOG

    def get_presets(self) -> dict:
        return PRESETS

    def _is_dangerous_flag(self, name: str) -> bool:
        low = name.lower()
        for pat in DANGEROUS_PATTERNS:
            if re.search(pat, low):
                return True
        return False

    def auto_fix_json(self, raw_text: str, allow_studio_all: bool = False) -> dict:
        """
        Config Doctor (Авто-фиксер конфигов):
        - Repairs minor JSON mistakes (trailing commas, Python True/False, comments)
        - Strips banned / dangerous / non-allowlisted flags
        - Normalizes types (int / bool)
        """
        report = {
            "ok": True,
            "fixed_syntax": False,
            "removed_dangerous": [],
            "removed_non_allowlist": [],
            "fixed_types": [],
            "valid_flags": {},
            "error": "",
        }

        txt = (raw_text or "").strip()
        if not txt:
            return report

        # Step 1: Attempt direct parse, otherwise repair common syntax errors
        parsed = None
        try:
            parsed = json.loads(txt)
        except json.JSONDecodeError:
            repaired = txt
            # Strip // and /* */ comments
            repaired = re.sub(r"//.*?$", "", repaired, flags=re.MULTILINE)
            repaired = re.sub(r"/\*.*?\*/", "", repaired, flags=re.DOTALL)
            # Replace Python booleans
            repaired = re.sub(r"\bTrue\b", "true", repaired)
            repaired = re.sub(r"\bFalse\b", "false", repaired)
            # Replace single quotes with double quotes when safe
            if '"' not in repaired and "'" in repaired:
                repaired = repaired.replace("'", '"')
            # Remove trailing commas before } or ]
            repaired = re.sub(r",\s*([}\]])", r"\1", repaired)
            # Wrap if missing outer braces
            if not repaired.strip().startswith("{"):
                repaired = "{" + repaired + "}"
            try:
                parsed = json.loads(repaired)
                report["fixed_syntax"] = True
            except Exception as e:
                report["ok"] = False
                report["error"] = f"Не удалось починить JSON: {e}"
                return report

        if not isinstance(parsed, dict):
            report["ok"] = False
            report["error"] = "Конфиг должен быть JSON-объектом { ... }"
            return report

        catalog_by_name = {c["flag"]: c for c in OFFICIAL_ALLOWLIST_CATALOG}

        for k, v in parsed.items():
            key = str(k).strip()
            if self._is_dangerous_flag(key):
                report["removed_dangerous"].append(key)
                continue

            if not allow_studio_all and key not in ALLOWLIST_NAMES:
                report["removed_non_allowlist"].append(key)
                continue

            # Type normalization
            spec = catalog_by_name.get(key)
            if spec:
                if spec["type"] == "bool":
                    if isinstance(v, str):
                        v = v.lower() in ("true", "1", "yes", "on")
                        report["fixed_types"].append(key)
                    elif not isinstance(v, bool):
                        v = bool(v)
                        report["fixed_types"].append(key)
                elif spec["type"] == "int":
                    try:
                        nv = int(float(v))
                        nv = max(spec.get("min", -99999), min(spec.get("max", 99999), nv))
                        if nv != v:
                            report["fixed_types"].append(key)
                        v = nv
                    except Exception:
                        v = spec["default"]
                        report["fixed_types"].append(key)

            report["valid_flags"][key] = v

        # Prevent conflicting D3D11 + Vulkan simultaneously
        if report["valid_flags"].get("FFlagDebugGraphicsPreferD3D11") and report["valid_flags"].get("FFlagDebugGraphicsPreferVulkan"):
            report["valid_flags"]["FFlagDebugGraphicsPreferVulkan"] = False
            report["fixed_types"].append("Conflict:D3D11+Vulkan")

        return report

    def parse_raw_json(self, raw_text: str) -> dict:
        """Parses arbitrary FastFlags JSON WITHOUT Allowlist filtering (user's own risk)."""
        cleaned = re.sub(r"//.*?$", "", raw_text or "", flags=re.MULTILINE)
        cleaned = re.sub(r"/\*.*?\*/", "", cleaned, flags=re.DOTALL)
        cleaned = re.sub(r",\s*([}\]])", r"\1", cleaned).strip()
        if not cleaned:
            return {"ok": True, "flags": {}, "count": 0}
        try:
            data = json.loads(cleaned)
        except Exception as e:
            return {"ok": False, "error": f"Ошибка синтаксиса JSON: {e}", "flags": {}}
        if not isinstance(data, dict):
            return {"ok": False, "error": "JSON должен быть объектом { ... }", "flags": {}}
        return {"ok": True, "flags": data, "count": len(data)}

    def apply_to_roblox(self, roblox_version_dir: Path, flags: dict, stealth_mode: bool = False, raw_flags: dict = None) -> dict:
        cs_dir = roblox_version_dir / "ClientSettings"
        cs_file = cs_dir / "ClientAppSettings.json"

        if stealth_mode or (not flags and not raw_flags):
            if cs_file.exists():
                try:
                    cs_file.unlink()
                except Exception:
                    pass
            return {"ok": True, "stealth_cleaned": True, "count": 0}

        # Safe allowlist flags first
        final_flags = {k: v for k, v in (flags or {}).items() if k in ALLOWLIST_NAMES and not self._is_dangerous_flag(k)}
        # Unrestricted raw flags (explicitly enabled by user at own risk)
        if raw_flags and isinstance(raw_flags, dict):
            final_flags.update(raw_flags)

        if not final_flags:
            if cs_file.exists():
                try: cs_file.unlink()
                except Exception: pass
            return {"ok": True, "count": 0}

        cs_dir.mkdir(parents=True, exist_ok=True)
        with open(cs_file, "w", encoding="utf-8") as f:
            json.dump(final_flags, f, indent=2)
        return {"ok": True, "path": str(cs_file), "count": len(final_flags)}
