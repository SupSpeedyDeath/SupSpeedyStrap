import os
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path
from .config import get_data_dir

class BasicSettingsEditor:
    """
    Safe editor for %LOCALAPPDATA%\\Roblox\\GlobalBasicSettings_13.xml
    Unlocks FPS cap, exact GraphicsQualityLevel (1-21), MouseSensitivity, Fullscreen, ReducedMotion
    completely legally without memory injection or deprecated FastFlags.
    """

    def __init__(self):
        self.backup_path = get_data_dir() / "backups" / "GlobalBasicSettings_13.xml.bak"

    def get_xml_path(self) -> Path:
        if os.name == "nt":
            base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
            return Path(base) / "Roblox" / "GlobalBasicSettings_13.xml"
        return get_data_dir() / "GlobalBasicSettings_13.xml"

    def read_current(self) -> dict:
        xml_path = self.get_xml_path()
        result = {
            "exists": xml_path.exists(),
            "path": str(xml_path),
            "fps_cap": 240,
            "graphics_quality": 0,
            "mouse_sensitivity": 0.5,
            "fullscreen": False,
            "reduced_motion": False,
        }
        if not xml_path.exists():
            return result
        try:
            tree = ET.parse(xml_path)
            root = tree.getroot()
            for elem in root.iter():
                name = elem.attrib.get("name", "")
                if name == "FramerateCap" and elem.text:
                    result["fps_cap"] = int(float(elem.text))
                elif name == "SavedQualityLevel" and elem.text:
                    result["graphics_quality"] = int(float(elem.text))
                elif name == "MouseSensitivity" and elem.text:
                    result["mouse_sensitivity"] = round(float(elem.text), 3)
                elif name == "Fullscreen" and elem.text:
                    result["fullscreen"] = elem.text.strip().lower() == "true"
                elif name == "ReducedMotion" and elem.text:
                    result["reduced_motion"] = elem.text.strip().lower() == "true"
        except Exception as e:
            result["error"] = str(e)
        return result

    def _set_or_create_prop(self, props_elem, tag: str, name: str, value: str):
        for child in props_elem:
            if child.attrib.get("name") == name:
                child.text = value
                return
        new_el = ET.SubElement(props_elem, tag, {"name": name})
        new_el.text = value

    def apply(self, settings: dict) -> dict:
        xml_path = self.get_xml_path()
        if not xml_path.exists():
            return {"ok": False, "error": "Файл GlobalBasicSettings_13.xml не найден. Запустите Roblox хотя бы один раз."}

        # Keep first clean backup
        if not self.backup_path.exists():
            shutil.copy2(xml_path, self.backup_path)

        try:
            tree = ET.parse(xml_path)
            root = tree.getroot()

            # Find UserGameSettings Properties node
            props_node = None
            for item in root.iter("Item"):
                if item.attrib.get("class") == "UserGameSettings":
                    props_node = item.find("Properties")
                    break

            if props_node is None:
                return {"ok": False, "error": "Секция UserGameSettings не найдена в XML."}

            fps = int(settings.get("fps_cap", 240))
            fps = max(30, min(999, fps))
            self._set_or_create_prop(props_node, "int", "FramerateCap", str(fps))

            gq = int(settings.get("graphics_quality", 0))
            gq = max(0, min(21, gq))
            self._set_or_create_prop(props_node, "token", "SavedQualityLevel", str(gq))

            sens = float(settings.get("mouse_sensitivity", 0.5))
            sens = max(0.01, min(10.0, sens))
            self._set_or_create_prop(props_node, "float", "MouseSensitivity", f"{sens:.4f}")

            fs = "true" if settings.get("fullscreen", False) else "false"
            self._set_or_create_prop(props_node, "bool", "Fullscreen", fs)

            rm = "true" if settings.get("reduced_motion", False) else "false"
            self._set_or_create_prop(props_node, "bool", "ReducedMotion", rm)

            tree.write(xml_path, encoding="utf-8", xml_declaration=False)
            return {"ok": True, "path": str(xml_path)}
        except Exception as e:
            return {"ok": False, "error": str(e)}
