"""
Custom SupSpeedyStrap Bootstrapper / Splash Screen
Replaces the boring blue default Roblox launcher box with our sleek animated glass loader:
- Top hero banner (Cyber Glass / Crimson Neon / Obsidian / Frost / Custom User Image or GIF)
- Live progress bar + real launch stage status
- Bottom dark brand bar with SupSpeedyStrap logo & real working Cancel button
"""

import time
import base64
import threading
import webview
from pathlib import Path

from .config import ConfigManager, get_resource_dir, APP_NAME
from .rust_bridge import RustCoreBridge
from .roblox import RobloxManager

SPLASH_THEMES = {
    "cyber_glass": {
        "bg": "radial-gradient(circle at 25% 20%, #1d3a6e 0%, #161036 55%, #090c18 100%)",
        "accent1": "#38bdf8",
        "accent2": "#a855f7",
        "glow": "rgba(56, 189, 248, 0.55)",
    },
    "crimson_neon": {
        "bg": "radial-gradient(circle at 30% 25%, #5c0b1e 0%, #1d070e 58%, #090407 100%)",
        "accent1": "#f43f5e",
        "accent2": "#fb7185",
        "glow": "rgba(244, 63, 94, 0.58)",
    },
    "obsidian_minimal": {
        "bg": "radial-gradient(circle at 50% 30%, #1f222a 0%, #0d0e12 65%, #050507 100%)",
        "accent1": "#e4e4e7",
        "accent2": "#71717a",
        "glow": "rgba(255, 255, 255, 0.25)",
    },
    "frost_glass": {
        "bg": "radial-gradient(circle at 25% 20%, #0c4a6e 0%, #0e243d 55%, #07111e 100%)",
        "accent1": "#7dd3fc",
        "accent2": "#38bdf8",
        "glow": "rgba(125, 211, 252, 0.55)",
    },
}


def _file_to_data_url(path: Path) -> str:
    if not path or not path.exists():
        return ""
    ext = path.suffix.lower().lstrip(".")
    mime = "image/jpeg" if ext in ("jpg", "jpeg") else f"image/{ext or 'png'}"
    b64 = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def build_splash_html(splash_cfg: dict, icon_data_url: str) -> str:
    style_id = splash_cfg.get("style", "cyber_glass")
    st = SPLASH_THEMES.get(style_id, SPLASH_THEMES["cyber_glass"])
    tagline = splash_cfg.get("tagline") or "Запуск Roblox без лагов и банов"

    custom_bg_css = ""
    custom_path_str = splash_cfg.get("custom_media") or ""
    if style_id == "custom" and custom_path_str:
        cp = Path(custom_path_str)
        if cp.exists():
            data_url = _file_to_data_url(cp)
            custom_bg_css = f'background-image: linear-gradient(180deg, rgba(8,10,18,0.22), rgba(8,10,18,0.68)), url("{data_url}"); background-size: cover; background-position: center;'

    return f"""<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8"/>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; font-family: 'Segoe UI', Inter, system-ui, sans-serif; }}
  body {{
    width: 100vw; height: 100vh; overflow: hidden;
    background: #0d1019; color: #f8fafc;
    display: flex; flex-direction: column;
    border: 1px solid rgba(255,255,255,0.14);
    user-select: none;
  }}
  /* Top Hero Banner (replaces the boring blue Roblox square) */
  .banner {{
    position: relative; flex: 1;
    background: {st["bg"]};
    {custom_bg_css}
    display: flex; flex-direction: column;
    align-items: center; justify-content: center; gap: 12px;
    overflow: hidden;
  }}
  .grid-overlay {{
    position: absolute; inset: 0; opacity: 0.16;
    background-image: linear-gradient(rgba(255,255,255,0.12) 1px, transparent 1px),
                      linear-gradient(90deg, rgba(255,255,255,0.12) 1px, transparent 1px);
    background-size: 28px 28px;
    pointer-events: none;
  }}
  .orb {{
    position: absolute; width: 260px; height: 260px; border-radius: 50%;
    background: {st["glow"]}; filter: blur(75px); opacity: 0.45;
    animation: breathe 3s ease-in-out infinite alternate;
  }}
  .logo-wrap {{
    position: relative; z-index: 2;
    width: 112px; height: 112px; border-radius: 26px;
    display: flex; align-items: center; justify-content: center;
    background: rgba(10, 14, 24, 0.45);
    backdrop-filter: blur(12px);
    border: 1px solid rgba(255,255,255,0.18);
    box-shadow: 0 0 36px {st["glow"]};
    animation: floatLogo 2.2s ease-in-out infinite;
  }}
  .logo-wrap img {{
    width: 96px; height: 96px; border-radius: 20px;
  }}
  .hero-title {{
    position: relative; z-index: 2;
    font-size: 22px; font-weight: 900; letter-spacing: 2.2px;
    background: linear-gradient(90deg, #ffffff, {st["accent1"]}, {st["accent2"]});
    -webkit-background-clip: text; -webkit-text-fill-color: transparent;
    text-shadow: 0 4px 24px rgba(0,0,0,0.45);
  }}
  .tagline {{
    position: relative; z-index: 2;
    font-size: 12px; color: rgba(241, 245, 249, 0.78);
    background: rgba(8, 11, 20, 0.48);
    padding: 4px 12px; border-radius: 99px;
    border: 1px solid rgba(255,255,255,0.12);
  }}

  /* Neon Progress Track between banner and footer */
  .progress-track {{
    width: 100%; height: 4px;
    background: rgba(255,255,255,0.10);
    overflow: hidden;
  }}
  .progress-fill {{
    width: 12%; height: 100%;
    background: linear-gradient(90deg, {st["accent1"]}, {st["accent2"]});
    box-shadow: 0 0 14px {st["accent1"]};
    transition: width 0.35s cubic-bezier(0.22, 1, 0.36, 1);
  }}

  /* Bottom Dark Footer Bar (exact clean layout with brand + status + Cancel) */
  .footer {{
    height: 76px;
    background: #141720;
    padding: 0 22px;
    display: flex; align-items: center; justify-content: space-between;
    gap: 14px;
  }}
  .footer-left {{
    display: flex; flex-direction: column; gap: 3px;
  }}
  .brand-row {{
    display: flex; align-items: center; gap: 8px;
    font-weight: 900; font-size: 14px; letter-spacing: 1px; color: #ffffff;
  }}
  .brand-pill {{
    font-size: 10px; font-weight: 800; padding: 2px 7px; border-radius: 99px;
    background: rgba(34, 197, 94, 0.16); color: #4ade80; border: 1px solid rgba(34, 197, 94, 0.4);
  }}
  .status-txt {{
    font-size: 12px; color: rgba(203, 213, 225, 0.78);
  }}
  .cancel-btn {{
    padding: 8px 20px; border-radius: 8px;
    background: #232836; color: #e2e8f0;
    border: 1px solid rgba(255,255,255,0.14);
    font-size: 13px; font-weight: 600; cursor: pointer;
    transition: all 0.18s;
  }}
  .cancel-btn:hover {{
    background: rgba(244, 63, 94, 0.22);
    border-color: rgba(244, 63, 94, 0.6);
    color: #ffffff;
  }}

  @keyframes floatLogo {{
    0%, 100% {{ transform: translateY(0px) scale(1); }}
    50% {{ transform: translateY(-5px) scale(1.03); }}
  }}
  @keyframes breathe {{
    0% {{ transform: scale(0.95); opacity: 0.35; }}
    100% {{ transform: scale(1.15); opacity: 0.6; }}
  }}
</style>
</head>
<body>
  <div class="banner">
    <div class="grid-overlay"></div>
    <div class="orb"></div>
    <div class="logo-wrap"><img src="{icon_data_url}" alt="SS"/></div>
    <div class="hero-title">SUPSPEEDYSTRAP</div>
    <div class="tagline">{tagline}</div>
  </div>
  <div class="progress-track"><div class="progress-fill" id="pfill"></div></div>
  <div class="footer">
    <div class="footer-left">
      <div class="brand-row">
        <span>SUPSPEEDYSTRAP</span>
        <span class="brand-pill">NO BAN</span>
      </div>
      <div class="status-txt" id="st">Инициализация загрузчика...</div>
    </div>
    <button class="cancel-btn" onclick="pywebview.api.cancel()">Cancel</button>
  </div>
</body>
</html>"""


class SplashAPI:
    def __init__(self, on_cancel):
        self._on_cancel = on_cancel

    def cancel(self):
        self._on_cancel()
        return True


def run_splash_launcher(launch_uri: str = None, preview_only: bool = False):
    """Show the custom SupSpeedyStrap bootstrapper splash screen and launch Roblox."""
    cfg = ConfigManager()
    rust = RustCoreBridge()
    roblox = RobloxManager(cfg, rust)

    if not preview_only and not cfg.data.get("splash", {}).get("enabled", True):
        roblox.launch_roblox(launch_uri)
        return

    icon_path = get_resource_dir() / "ui" / "icon.png"
    icon_data_url = _file_to_data_url(icon_path)
    html = build_splash_html(cfg.data.get("splash", {}), icon_data_url)

    cancelled = {"flag": False}
    win_holder = {"win": None}

    def handle_cancel():
        cancelled["flag"] = True
        try:
            if win_holder["win"]:
                win_holder["win"].destroy()
        except Exception:
            pass

    splash_api = SplashAPI(handle_cancel)
    win = webview.create_window(
        f"{APP_NAME} Launcher",
        html=html,
        js_api=splash_api,
        width=520,
        height=390,
        frameless=True,
        easy_drag=True,
        on_top=True,
        resizable=False,
    )
    win_holder["win"] = win

    def set_step(pct: int, text: str):
        if cancelled["flag"]:
            return
        try:
            win.evaluate_js(
                f"document.getElementById('pfill').style.width='{pct}%';"
                f"document.getElementById('st').innerText={text!r};"
            )
        except Exception:
            pass

    def worker():
        time.sleep(0.25)
        if cancelled["flag"]:
            return

        if preview_only:
            steps = [
                (22, "Проверка версии клиента Roblox..."),
                (48, "Защита Korblox / Headless и витрины модов..."),
                (74, "Синхронизация FPS, FastFlags и Stealth Mode..."),
                (94, "Подключение оверлеев и шейдеров..."),
                (100, "Предпросмотр завершён! Готово к запуску 🔥"),
            ]
            for pct, msg in steps:
                if cancelled["flag"]:
                    return
                set_step(pct, msg)
                time.sleep(0.55)
            time.sleep(0.7)
            try:
                win.destroy()
            except Exception:
                pass
            return

        # Real launch sequence
        set_step(25, "Проверка клиента и бэкапов...")
        time.sleep(0.2)
        if cancelled["flag"]:
            return

        set_step(52, "Применение Korblox, Headless и модов...")
        prep = roblox.prepare_before_launch()
        if cancelled["flag"]:
            return
        if not prep.get("ok"):
            set_step(100, f"Ошибка: {prep.get('error', 'Roblox не найден')}")
            time.sleep(2.2)
            try: win.destroy()
            except Exception: pass
            return

        set_step(80, "Запуск RobloxPlayerBeta.exe...")
        res = roblox.launch_roblox_prepared(prep, launch_uri)
        if not res.get("ok"):
            set_step(100, f"Ошибка: {res.get('error', 'Не удалось запустить')}")
            time.sleep(2.2)
        else:
            set_step(100, "Roblox запущен! Удачной катки 🔥")
            time.sleep(1.1)

        try:
            win.destroy()
        except Exception:
            pass

    threading.Thread(target=worker, daemon=True).start()
    webview.start(gui="edgechromium")
