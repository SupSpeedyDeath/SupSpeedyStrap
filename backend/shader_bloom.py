"""
Zero-injection external Post-FX Bloom & Vignette compositor for SupSpeedyStrap.
Captures the foreground Roblox window (or screen fallback) at low resolution,
extracts bright highlights, blurs them for soft bloom/halo, and blends a
click-through RGBA overlay. Auto-pauses when Roblox is not focused.
"""

import os
import ctypes
from PIL import Image, ImageFilter, ImageEnhance


def _get_roblox_rect():
    if os.name != "nt":
        return None
    try:
        u32 = ctypes.windll.user32
        hwnd = u32.FindWindowW("WINDOWSCLIENT", None)
        if not hwnd or not u32.IsWindowVisible(hwnd):
            return None
        rect = ctypes.wintypes.RECT() if hasattr(ctypes, "wintypes") else None
        if rect is None:
            class RECT(ctypes.Structure):
                _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long), ("right", ctypes.c_long), ("bottom", ctypes.c_long)]
            rect = RECT()
        if not u32.GetWindowRect(hwnd, ctypes.byref(rect)):
            return None
        w = int(rect.right - rect.left)
        h = int(rect.bottom - rect.top)
        if w < 200 or h < 200:
            return None
        return (int(rect.left), int(rect.top), w, h)
    except Exception:
        return None


def capture_window_thumbnail(rect, downscale: int = 5):
    if os.name != "nt" or not rect:
        return None
    x, y, w, h = rect
    tw = max(64, w // max(2, int(downscale)))
    th = max(36, h // max(2, int(downscale)))
    try:
        from PIL import ImageGrab
        img = ImageGrab.grab(bbox=(x, y, x + w, y + h), all_screens=True)
        return img.convert("RGB").resize((tw, th), Image.Resampling.BILINEAR)
    except Exception:
        return None


def build_bloom_overlay(thumb_rgb: Image.Image, target_w: int, target_h: int,
                        threshold: int = 180, radius: int = 10,
                        intensity: float = 0.28, saturation: float = 1.25,
                        vignette_strength: float = 0.18) -> Image.Image:
    """Builds an RGBA bloom + subtle vignette layer ready for UpdateLayeredWindow."""
    if thumb_rgb is None:
        return None
    img = thumb_rgb
    if abs(saturation - 1.0) > 0.02:
        img = ImageEnhance.Color(img).enhance(max(0.5, min(1.8, saturation)))

    # Threshold bright pixels for bloom mask
    thr = max(90, min(240, int(threshold)))
    r, g, b = img.split()
    lum = Image.eval(img.convert("L"), lambda p: 255 if p >= thr else int((p / max(1, thr)) * 45))
    bloom_rgb = Image.composite(img, Image.new("RGB", img.size, (0, 0, 0)), lum)
    if radius > 0:
        bloom_rgb = bloom_rgb.filter(ImageFilter.GaussianBlur(radius=max(2, int(radius))))

    bloom_up = bloom_rgb.resize((target_w, target_h), Image.Resampling.BILINEAR)
    alpha_val = int(max(0, min(160, intensity * 220)))
    br, bg, bb = bloom_up.split()
    # Weight alpha by luminance so dark areas stay transparent
    b_lum = bloom_up.convert("L").point(lambda p: int((p / 255.0) * alpha_val))
    out = Image.merge("RGBA", (br, bg, bb, b_lum))

    # Optional subtle dark vignette around edges
    if vignette_strength > 0.02:
        vw, vh = max(64, target_w // 4), max(36, target_h // 4)
        vig = Image.new("L", (vw, vh), 0)
        px = vig.load()
        cx, cy = vw / 2.0, vh / 2.0
        max_d = (cx * cx + cy * cy) ** 0.5 or 1.0
        strength = max(0.0, min(0.65, float(vignette_strength)))
        for yy in range(vh):
            dy = (yy - cy) / cy
            for xx in range(vw):
                dx = (xx - cx) / cx
                dist = min(1.2, (dx * dx + dy * dy) ** 0.5 * 0.72)
                v = int(max(0.0, (dist - 0.45) / 0.55) ** 1.6 * 255 * strength)
                px[xx, yy] = min(230, v)
        vig_up = vig.resize((target_w, target_h), Image.Resampling.BILINEAR)
        vig_rgba = Image.merge("RGBA", (
            Image.new("L", (target_w, target_h), 6),
            Image.new("L", (target_w, target_h), 8),
            Image.new("L", (target_w, target_h), 16),
            vig_up,
        ))
        out = Image.alpha_composite(out, vig_rgba)

    return out
