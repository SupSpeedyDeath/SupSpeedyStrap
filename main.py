import sys
import time
import threading
import webview
from pathlib import Path

from backend.config import get_resource_dir, APP_NAME
from backend.api import SupSpeedyAPI

SPLASH_HTML = """<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8"/>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; font-family: 'Segoe UI', system-ui, sans-serif; }
  body {
    width: 100vw; height: 100vh; overflow: hidden;
    background: radial-gradient(circle at 20% 20%, #1c1030 0%, #090b12 65%, #06070c 100%);
    color: #fff; display: flex; flex-direction: column;
    align-items: center; justify-content: center; gap: 14px;
    border: 1px solid rgba(56, 189, 248, 0.35);
    user-select: none;
  }
  .logo {
    width: 92px; height: 92px; border-radius: 22px;
    box-shadow: 0 0 32px rgba(56, 189, 248, 0.45), 0 0 60px rgba(168, 85, 247, 0.35);
    animation: pulse 1.6s ease-in-out infinite;
  }
  h1 { font-size: 20px; letter-spacing: 2px; font-weight: 800; background: linear-gradient(90deg, #38bdf8, #c084fc); -webkit-background-clip: text; -webkit-text-fill-color: transparent; }
  .status { font-size: 12px; color: rgba(255,255,255,0.72); }
  .bar { width: 240px; height: 6px; border-radius: 99px; background: rgba(255,255,255,0.1); overflow: hidden; }
  .fill { width: 45%; height: 100%; border-radius: 99px; background: linear-gradient(90deg, #38bdf8, #a855f7); animation: slide 1.1s ease-in-out infinite; }
  @keyframes pulse { 0%,100%{ transform: scale(1); } 50%{ transform: scale(1.06); } }
  @keyframes slide { 0%{ transform: translateX(-100%); } 100%{ transform: translateX(260%); } }
</style>
</head>
<body>
  <img class="logo" src="ICON_SRC" alt="logo" />
  <h1>SUPSPEEDYSTRAP</h1>
  <div class="status" id="st">Подготовка клиента и защита модов...</div>
  <div class="bar"><div class="fill"></div></div>
</body>
</html>"""

def handle_uri_launch(uri: str):
    """Launched via roblox-player: protocol from browser."""
    api = SupSpeedyAPI()
    show_splash = api.cfg.data["launch"].get("show_splash", True)

    if not show_splash:
        api.roblox.launch_roblox(uri)
        return

    icon_path = get_resource_dir() / "ui" / "icon.png"
    icon_uri = icon_path.as_uri() if icon_path.exists() else ""
    html = SPLASH_HTML.replace("ICON_SRC", icon_uri)

    splash = webview.create_window(
        APP_NAME,
        html=html,
        width=360,
        height=250,
        frameless=True,
        easy_drag=True,
        on_top=True,
        resizable=False,
    )

    def _worker():
        time.sleep(0.35)
        try:
            splash.evaluate_js("document.getElementById('st').innerText='Синхронизация Korblox / FPS / Stealth...';")
        except Exception:
            pass
        res = api.roblox.launch_roblox(uri)
        try:
            msg = "Запускаем Roblox..." if res.get("ok") else (res.get("error") or "Ошибка запуска")
            splash.evaluate_js(f"document.getElementById('st').innerText={msg!r};")
        except Exception:
            pass
        time.sleep(1.25)
        try:
            splash.destroy()
        except Exception:
            pass

    threading.Thread(target=_worker, daemon=True).start()
    webview.start(gui="edgechromium")

def run_main_ui():
    api = SupSpeedyAPI()
    ui_index = get_resource_dir() / "ui" / "index.html"

    window = webview.create_window(
        f"{APP_NAME} v1.0",
        url=ui_index.as_uri(),
        js_api=api,
        width=1180,
        height=760,
        min_size=(960, 620),
        background_color="#090b12",
    )
    api.attach_window(window)
    webview.start(gui="edgechromium", debug=False)

if __name__ == "__main__":
    # Check if launched via roblox-player: URI from browser
    uri_arg = next((a for a in sys.argv[1:] if a.lower().startswith("roblox-player:")), None)
    if uri_arg:
        handle_uri_launch(uri_arg)
    else:
        run_main_ui()
