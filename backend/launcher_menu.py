"""
SupSpeedyStrap v4.0 Compact Startup Launcher (Voidstrap-style)
Opens centered on launch with 2 clean cards (no Studio):
- Запустить Roblox (launches Splash + Roblox)
- Настройки (opens full SupSpeedyStrap Settings UI)
"""

import os
import base64
import ctypes
import subprocess
import webview
from pathlib import Path

from .config import ConfigManager, get_resource_dir, APP_NAME, APP_VERSION
from .roblox import get_self_command

MENU_W = 470
MENU_H = 310


def _get_center_coords(win_w: int, win_h: int) -> tuple:
    try:
        screens = webview.screens
        if screens:
            s = screens[0]
            sw, sh = int(s.width), int(s.height)
            sx = int(getattr(s, "x", 0) or 0)
            sy = int(getattr(s, "y", 0) or 0)
            if sw > win_w and sh > win_h:
                return (sx + (sw - win_w) // 2, sy + (sh - win_h) // 2)
    except Exception:
        pass
    if os.name == "nt":
        try:
            u32 = ctypes.windll.user32
            return (max(0, (int(u32.GetSystemMetrics(0)) - win_w) // 2), max(0, (int(u32.GetSystemMetrics(1)) - win_h) // 2))
        except Exception:
            pass
    return (480, 280)


def _icon_data_url() -> str:
    p = get_resource_dir() / "ui" / "icon.png"
    if not p.exists():
        return ""
    return "data:image/png;base64," + base64.b64encode(p.read_bytes()).decode("ascii")


def build_launcher_html(icon_url: str, accent: str = "#38bdf8") -> str:
    return f"""<!DOCTYPE html>
<html lang="ru"><head><meta charset="utf-8"/>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; font-family: 'Segoe UI', Inter, system-ui, sans-serif; }}
  body {{
    width: 100vw; height: 100vh; overflow: hidden; user-select: none;
    background: radial-gradient(circle at 18% 15%, rgba(56,189,248,0.16), transparent 55%),
                radial-gradient(circle at 88% 88%, rgba(168,85,247,0.16), transparent 55%),
                #0b0e17;
    color: #f8fafc;
    border: 1px solid rgba(255,255,255,0.13);
    display: flex; flex-direction: column; padding: 20px 22px 18px;
  }}
  .top {{
    display: flex; align-items: center; justify-content: space-between;
    margin-bottom: 18px;
  }}
  .brand {{ display: flex; align-items: center; gap: 12px; }}
  .brand img {{
    width: 44px; height: 44px; border-radius: 12px;
    box-shadow: 0 0 22px rgba(56,189,248,0.45);
  }}
  .brand-name {{
    font-size: 18px; font-weight: 900; letter-spacing: 0.9px;
    background: linear-gradient(90deg, #ffffff, {accent}, #a855f7);
    -webkit-background-clip: text; -webkit-text-fill-color: transparent;
  }}
  .brand-sub {{ font-size: 11.5px; color: #94a3b8; margin-top: 1px; }}
  .close-btn {{
    width: 30px; height: 30px; border-radius: 9px;
    border: 1px solid rgba(255,255,255,0.12);
    background: rgba(255,255,255,0.04); color: #94a3b8;
    font-size: 15px; cursor: pointer; transition: 0.16s;
  }}
  .close-btn:hover {{ background: rgba(244,63,94,0.22); border-color: rgba(244,63,94,0.55); color: #fff; }}
  .cards {{ display: flex; flex-direction: column; gap: 11px; flex: 1; justify-content: center; }}
  .action-card {{
    display: flex; align-items: center; gap: 15px;
    width: 100%; padding: 16px 18px; border-radius: 15px;
    border: 1px solid rgba(255,255,255,0.11);
    background: rgba(20, 25, 38, 0.78);
    color: #f8fafc; cursor: pointer; text-align: left;
    transition: all 0.2s cubic-bezier(0.22, 1, 0.36, 1);
  }}
  .action-card:hover {{
    transform: translateY(-2px);
    border-color: {accent};
    background: rgba(28, 36, 54, 0.92);
    box-shadow: 0 10px 28px rgba(0,0,0,0.35), 0 0 18px rgba(56,189,248,0.22);
  }}
  .action-card.primary {{
    background: linear-gradient(135deg, rgba(56,189,248,0.20), rgba(168,85,247,0.18));
    border-color: rgba(56,189,248,0.42);
  }}
  .action-card.primary:hover {{
    background: linear-gradient(135deg, rgba(56,189,248,0.30), rgba(168,85,247,0.28));
    box-shadow: 0 12px 30px rgba(56,189,248,0.26);
  }}
  .ico {{
    width: 44px; height: 44px; border-radius: 12px; flex-shrink: 0;
    display: flex; align-items: center; justify-content: center;
    font-size: 21px; background: rgba(255,255,255,0.07);
    border: 1px solid rgba(255,255,255,0.10);
  }}
  .card-title {{ font-size: 15.5px; font-weight: 800; }}
  .card-desc {{ font-size: 12px; color: #94a3b8; margin-top: 2px; }}
  .arrow {{ margin-left: auto; font-size: 18px; color: #64748b; transition: 0.18s; }}
  .action-card:hover .arrow {{ color: {accent}; transform: translateX(3px); }}
  .foot {{
    margin-top: 12px; display: flex; justify-content: space-between; align-items: center;
    font-size: 11px; color: #64748b;
  }}
  .pill {{ padding: 2px 8px; border-radius: 99px; background: rgba(34,197,94,0.15); color: #4ade80; border: 1px solid rgba(34,197,94,0.35); font-weight: 700; }}
</style></head>
<body>
  <div class="top">
    <div class="brand">
      <img src="{icon_url}" alt="SS"/>
      <div>
        <div class="brand-name">SUPSPEEDYSTRAP</div>
        <div class="brand-sub">v{APP_VERSION} • Выбери действие</div>
      </div>
    </div>
    <button class="close-btn" onclick="pywebview.api.close()">✕</button>
  </div>
  <div class="cards">
    <button class="action-card primary" onclick="pywebview.api.launch_roblox()">
      <div class="ico">▶</div>
      <div>
        <div class="card-title">Запустить Roblox</div>
        <div class="card-desc">Запуск через загрузчик со всеми модами, оверлеями и FastFlags</div>
      </div>
      <div class="arrow">→</div>
    </button>
    <button class="action-card" onclick="pywebview.api.open_settings()">
      <div class="ico">⚙️</div>
      <div>
        <div class="card-title">Настройки</div>
        <div class="card-desc">Оверлеи, музыка, шейдеры, хоткеи, макросы, скины и Discord RPC</div>
      </div>
      <div class="arrow">→</div>
    </button>
  </div>
  <div class="foot">
    <span>Готов к запуску</span>
    <span class="pill">v4.0 Final</span>
  </div>
</body></html>"""


def run_startup_launcher():
    cfg = ConfigManager()
    accent = cfg.data.get("ui", {}).get("accent_override") or "#38bdf8"
    html = build_launcher_html(_icon_data_url(), accent)
    chosen = {"action": None}
    win_holder = {"win": None}

    class LauncherAPI:
        def launch_roblox(self):
            chosen["action"] = "launch"
            try: win_holder["win"].destroy()
            except Exception: pass
            return True

        def open_settings(self):
            chosen["action"] = "settings"
            try: win_holder["win"].destroy()
            except Exception: pass
            return True

        def close(self):
            chosen["action"] = "close"
            try: win_holder["win"].destroy()
            except Exception: pass
            return True

    cx, cy = _get_center_coords(MENU_W, MENU_H)
    win = webview.create_window(
        APP_NAME,
        html=html,
        js_api=LauncherAPI(),
        width=MENU_W,
        height=MENU_H,
        x=cx,
        y=cy,
        frameless=True,
        easy_drag=True,
        resizable=False,
    )
    win_holder["win"] = win
    webview.start(gui="edgechromium")

    flags = 0x00000008 if os.name == "nt" else 0
    if chosen["action"] == "launch":
        subprocess.Popen(get_self_command(["--launch-with-splash"]), creationflags=flags)
    elif chosen["action"] == "settings":
        subprocess.Popen(get_self_command(["--settings"]), creationflags=flags)
