import sys
import webview

from backend.config import get_resource_dir, APP_NAME
from backend.api import SupSpeedyAPI
from backend.splash import run_splash_launcher
from backend.overlay_daemon import run_overlay_daemon
from backend.launcher_menu import run_startup_launcher


def run_main_ui():
    api = SupSpeedyAPI()
    ui_index = get_resource_dir() / "ui" / "index.html"
    window = webview.create_window(
        f"{APP_NAME} v4.0",
        url=ui_index.as_uri(),
        js_api=api,
        width=1280,
        height=820,
        min_size=(1000, 650),
        background_color="#080a12",
    )
    api.attach_window(window)
    webview.start(gui="edgechromium", debug=False)


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--overlay-daemon" in args:
        run_overlay_daemon()
    elif "--preview-splash" in args:
        run_splash_launcher(launch_uri=None, preview_only=True)
    elif "--launch-with-splash" in args:
        uri_param = next((a[6:] for a in args if a.startswith("--uri=")), None)
        run_splash_launcher(launch_uri=uri_param, preview_only=False)
    elif "--settings" in args:
        run_main_ui()
    else:
        uri_arg = next((a for a in args if a.lower().startswith("roblox-player:")), None)
        if uri_arg:
            run_splash_launcher(launch_uri=uri_arg, preview_only=False)
        else:
            run_startup_launcher()
