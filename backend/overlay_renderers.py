import os
import io
import math
from PIL import Image, ImageDraw, ImageFont, ImageChops, ImageFilter

_FONT_CACHE = {}


def hex_to_rgb(hex_col: str, fallback=(155, 123, 255)) -> tuple:
    try:
        s = (hex_col or "").strip().lstrip("#")
        if len(s) == 6:
            return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))
    except Exception:
        pass
    return fallback


def rgba_to_premul_bgra(img: Image.Image) -> bytes:
    if img.mode != "RGBA":
        img = img.convert("RGBA")
    r, g, b, a = img.split()
    r = ImageChops.multiply(r, a)
    g = ImageChops.multiply(g, a)
    b = ImageChops.multiply(b, a)
    return Image.merge("RGBA", (b, g, r, a)).tobytes()


def get_font(size: int, bold: bool = False, italic: bool = False):
    key = (int(size), bool(bold), bool(italic))
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]
    candidates = []
    if os.name == "nt":
        wf = r"C:\Windows\Fonts"
        if bold and italic: candidates += [f"{wf}\\segoeuiz.ttf", f"{wf}\\arialbi.ttf"]
        elif bold: candidates += [f"{wf}\\segoeuib.ttf", f"{wf}\\arialbd.ttf"]
        elif italic: candidates += [f"{wf}\\segoeuii.ttf", f"{wf}\\ariali.ttf"]
        else: candidates += [f"{wf}\\segoeui.ttf", f"{wf}\\arial.ttf"]
    else:
        if bold and italic: candidates += ["/usr/share/fonts/truetype/dejavu/DejaVuSans-BoldOblique.ttf"]
        elif bold: candidates += ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
        else: candidates += ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
    font = None
    for p in candidates:
        if os.path.exists(p):
            try:
                font = ImageFont.truetype(p, int(size))
                break
            except Exception:
                continue
    if font is None:
        font = ImageFont.load_default()
    _FONT_CACHE[key] = font
    return font


def truncate_text(draw: ImageDraw.ImageDraw, text: str, font, max_w: int) -> str:
    if not text:
        return ""
    bbox = draw.textbbox((0, 0), text, font=font)
    if (bbox[2] - bbox[0]) <= max_w:
        return text
    ell = "..."
    lo, hi = 0, len(text)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        b = draw.textbbox((0, 0), text[:mid] + ell, font=font)
        if (b[2] - b[0]) <= max_w:
            lo = mid
        else:
            hi = mid - 1
    return text[:lo].rstrip() + ell


def fmt_mmss(sec: float) -> str:
    s = max(0, int(sec or 0))
    m, r = divmod(s, 60)
    return f"{m}:{r:02d}"


def fmt_uptime(sec: int) -> str:
    if sec < 0:
        return ""
    h, rem = divmod(int(sec), 3600)
    m, s = divmod(rem, 60)
    if h > 0:
        return f"{h}h {m}m {s}s"
    return f"{m}m {s}s"


def _draw_resize_grip(d: ImageDraw.ImageDraw, x2: int, y2: int, S: int, col=(255, 255, 255, 130)):
    for offset in (6, 11, 16):
        d.line([(x2 - offset * S, y2 - 4 * S), (x2 - 4 * S, y2 - offset * S)], fill=col, width=max(1, int(1.5 * S)))


# =========================================================
# 1. AURAHUD-POWERED GLASS MUSIC MINI-PLAYER
# =========================================================
MUSIC_PRESETS = {
    "micro":    (290, 66),
    "compact":  (370, 112),
    "standard": (436, 212),
    "karaoke":  (460, 268),
}


def render_music_card(state: dict, pos_sec: float, lyrics_triplet: tuple, cfg: dict, unlocked: bool = False, anim_phase: float = 0.0) -> tuple:
    scale = max(0.65, min(1.65, float(cfg.get("scale", 1.0))))
    opacity = max(0.35, min(1.0, float(cfg.get("opacity", 0.92))))
    preset = str(cfg.get("size_preset", "standard"))
    if preset not in MUSIC_PRESETS:
        preset = "standard"

    show_lyrics = bool(cfg.get("show_lyrics", True)) and preset in ("standard", "karaoke")
    show_cover = bool(cfg.get("show_cover", True))
    adaptive = bool(cfg.get("adaptive_color", True))
    cover_backdrop = bool(cfg.get("cover_backdrop", True))
    backdrop_str = max(0.1, min(0.85, float(cfg.get("backdrop_strength", 0.45))))
    cover_shape = str(cfg.get("cover_shape", "circle"))  # circle | rounded | vinyl

    base_w, base_h = MUSIC_PRESETS[preset]
    if preset == "standard" and not show_lyrics:
        base_h = 114
    pad, S = 8, 2
    W, H = int(round((base_w + pad * 2) * scale)), int(round((base_h + pad * 2) * scale))
    cw, ch, sc = W * S, H * S, scale * S
    def u(v): return int(round(v * sc))

    img = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    x0, y0, x1, y1 = u(pad), u(pad), cw - u(pad), ch - u(pad)
    rad = u(24 if preset != "micro" else 28)

    # Outer drop shadow
    shadow = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    ImageDraw.Draw(shadow, "RGBA").rounded_rectangle((x0, y0 + u(2), x1, y1 + u(3)), radius=rad, fill=(0, 0, 0, int(115 * opacity)))
    img = Image.alpha_composite(img, shadow.filter(ImageFilter.GaussianBlur(radius=u(5))))

    # Card base
    card = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    ImageDraw.Draw(card, "RGBA").rounded_rectangle((x0, y0, x1, y1), radius=rad, fill=(20, 21, 28, int(218 * opacity)))

    active = bool(state.get("active", False))
    playing = bool(state.get("playing", False))
    accent_rgb = hex_to_rgb(state.get("accent_hex") if (adaptive and active) else cfg.get("accent", "#9b7bff"))

    mask = Image.new("L", (cw, ch), 0)
    ImageDraw.Draw(mask).rounded_rectangle((x0, y0, x1, y1), radius=rad, fill=255)

    # AuraHUD Blurred Cover Backdrop
    if active and cover_backdrop and state.get("cover_bytes"):
        try:
            bg_raw = Image.open(io.BytesIO(state["cover_bytes"])).convert("RGBA")
            bg_raw = bg_raw.resize((x1 - x0, y1 - y0), Image.Resampling.BILINEAR)
            bg_blur = bg_raw.filter(ImageFilter.GaussianBlur(radius=max(6, u(18))))
            # Darken blurred cover so white text stays crisp
            dark_tint = Image.new("RGBA", bg_blur.size, (14, 15, 22, int(255 * (1.0 - backdrop_str * 0.58))))
            bg_final = Image.alpha_composite(bg_blur, dark_tint)
            layer = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
            layer.paste(bg_final, (x0, y0))
            # Apply card opacity
            r, g, b, a = layer.split()
            a = a.point(lambda p: int(p * opacity))
            layer = Image.merge("RGBA", (r, g, b, a))
            card.paste(layer, (0, 0), mask)
        except Exception:
            pass
    elif active and adaptive:
        glow = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
        ImageDraw.Draw(glow, "RGBA").ellipse((x0 - u(30), y0 - u(20), x0 + u(170), y0 + u(150)), fill=(*accent_rgb, int(56 * opacity)))
        glow = glow.filter(ImageFilter.GaussianBlur(radius=u(36)))
        card.paste(Image.alpha_composite(card, glow), (0, 0), mask)

    border_col = (*accent_rgb, int(105 * opacity)) if (active and adaptive) else (255, 255, 255, int(44 * opacity))
    ImageDraw.Draw(card, "RGBA").rounded_rectangle((x0, y0, x1, y1), radius=rad, outline=border_col, width=max(1, u(1.3)))
    img = Image.alpha_composite(img, card)
    d = ImageDraw.Draw(img, "RGBA")

    hitboxes = {}
    def reg_hit(name, hx1, hy1, hx2, hy2):
        hitboxes[name] = (int(hx1 / S), int(hy1 / S), int(hx2 / S), int(hy2 / S))

    # --- MICRO CAPSULE MODE ---
    if preset == "micro":
        cov_d = u(42)
        cov_x, cov_y = x0 + u(12), y0 + (y1 - y0 - cov_d) // 2
        if show_cover:
            _draw_cover_art(img, d, state, cov_x, cov_y, cov_d, cover_shape, opacity, anim_phase, playing, u)
        tx = (cov_x + cov_d + u(10)) if show_cover else (x0 + u(16))
        cy_btn = (y0 + y1) // 2
        text_max_w = max(u(60), (x1 - u(72)) - tx)
        f_t = get_font(u(14.5), bold=True)
        f_a = get_font(u(11), bold=False)
        d.text((tx, y0 + u(13)), truncate_text(d, state["title"] if active else "Ожидание музыки...", f_t, text_max_w), font=f_t, fill=(255, 255, 255, 250))
        d.text((tx, y0 + u(34)), truncate_text(d, state["artist"] if active else "Spotify / Яндекс", f_a, text_max_w), font=f_a, fill=(195, 202, 218, 220))

        # Play/Pause + Next compact
        ppx, pr = x1 - u(46), u(14)
        d.ellipse((ppx - pr, cy_btn - pr, ppx + pr, cy_btn + pr), fill=(220, 228, 245, 245))
        if playing:
            d.rounded_rectangle((ppx - u(4.5), cy_btn - u(5.5), ppx - u(1.4), cy_btn + u(5.5)), radius=u(1), fill=(15, 18, 26, 255))
            d.rounded_rectangle((ppx + u(1.4), cy_btn - u(5.5), ppx + u(4.5), cy_btn + u(5.5)), radius=u(1), fill=(15, 18, 26, 255))
        else:
            d.polygon([(ppx - u(3.2), cy_btn - u(6)), (ppx - u(3.2), cy_btn + u(6)), (ppx + u(6), cy_btn)], fill=(15, 18, 26, 255))
        reg_hit("toggle", ppx - pr - u(2), cy_btn - pr - u(2), ppx + pr + u(2), cy_btn + pr + u(2))

        nx_b = x1 - u(20)
        d.polygon([(nx_b - u(5), cy_btn - u(5)), (nx_b - u(5), cy_btn + u(5)), (nx_b + u(2.5), cy_btn)], fill=(215, 222, 235, 225))
        d.rectangle((nx_b + u(3.5), cy_btn - u(5), nx_b + u(5), cy_btn + u(5)), fill=(215, 222, 235, 225))
        reg_hit("next", nx_b - u(10), cy_btn - u(12), nx_b + u(10), cy_btn + u(12))

        if unlocked:
            _draw_resize_grip(d, x1 - u(4), y1 - u(4), S)
            reg_hit("resize", x1 - u(24), y1 - u(24), x1 + u(4), y1 + u(4))
        return img.resize((W, H), Image.Resampling.LANCZOS), hitboxes

    # --- COMPACT / STANDARD / KARAOKE ---
    cov_d, cov_x, cov_y = u(62), x0 + u(16), y0 + u(14)
    if show_cover:
        _draw_cover_art(img, d, state, cov_x, cov_y, cov_d, cover_shape, opacity, anim_phase, playing, u)

    tx = (cov_x + cov_d + u(14)) if show_cover else (x0 + u(18))
    btn_area_x = x1 - u(132)
    text_max_w = max(u(80), btn_area_x - tx - u(8))

    # Mini equalizer + Source badge
    eq_x, eq_y_bot = tx, y0 + u(26)
    for i in range(4):
        h_bar = u(4 + 7 * (0.5 + 0.5 * math.sin(anim_phase * 4.5 + i * 1.4))) if playing else u(3.5)
        bx0 = eq_x + i * u(5.5)
        d.rounded_rectangle((bx0, eq_y_bot - h_bar, bx0 + u(3.2), eq_y_bot), radius=u(1.5), fill=(*accent_rgb, 245) if active else (235, 240, 250, 220))

    if active and state.get("source"):
        src_txt = state["source"]
        f_badge = get_font(u(10.5), bold=True)
        bb = d.textbbox((0, 0), src_txt, font=f_badge)
        bw, bh, bx, by = (bb[2] - bb[0]) + u(14), u(18), eq_x + u(28), y0 + u(13)
        d.rounded_rectangle((bx, by, bx + bw, by + bh), radius=u(7), fill=(255, 255, 255, 36))
        d.text((bx + u(7), by + u(2)), src_txt, font=f_badge, fill=(240, 244, 252, 235))

    f_title, f_artist = get_font(u(18), bold=True), get_font(u(13), bold=False)
    d.text((tx, y0 + u(32)), truncate_text(d, state["title"] if active else "Ожидание музыки...", f_title, text_max_w), font=f_title, fill=(255, 255, 255, 250))
    d.text((tx, y0 + u(56)), truncate_text(d, state["artist"] if active else "Открой Spotify / Яндекс Музыку", f_artist, text_max_w), font=f_artist, fill=(195, 202, 218, 225))

    # Transport buttons
    cy_btn = y0 + u(44)
    px = x1 - u(116)
    d.rectangle((px - u(6), cy_btn - u(6), px - u(4), cy_btn + u(6)), fill=(215, 222, 235, 225))
    d.polygon([(px - u(3), cy_btn), (px + u(6), cy_btn - u(6)), (px + u(6), cy_btn + u(6))], fill=(215, 222, 235, 225))
    reg_hit("prev", px - u(12), cy_btn - u(14), px + u(11), cy_btn + u(14))

    ppx, pr = x1 - u(82), u(17)
    d.ellipse((ppx - pr, cy_btn - pr, ppx + pr, cy_btn + pr), fill=(215, 225, 244, 245))
    if playing:
        d.rounded_rectangle((ppx - u(5.5), cy_btn - u(7), ppx - u(1.8), cy_btn + u(7)), radius=u(1.2), fill=(15, 18, 26, 255))
        d.rounded_rectangle((ppx + u(1.8), cy_btn - u(7), ppx + u(5.5), cy_btn + u(7)), radius=u(1.2), fill=(15, 18, 26, 255))
    else:
        d.polygon([(ppx - u(4), cy_btn - u(7.5)), (ppx - u(4), cy_btn + u(7.5)), (ppx + u(7.5), cy_btn)], fill=(15, 18, 26, 255))
    reg_hit("toggle", ppx - pr - u(2), cy_btn - pr - u(2), ppx + pr + u(2), cy_btn + pr + u(2))

    nx_b = x1 - u(48)
    d.polygon([(nx_b - u(6), cy_btn - u(6)), (nx_b - u(6), cy_btn + u(6)), (nx_b + u(3), cy_btn)], fill=(215, 222, 235, 225))
    d.rectangle((nx_b + u(4), cy_btn - u(6), nx_b + u(6), cy_btn + u(6)), fill=(215, 222, 235, 225))
    reg_hit("next", nx_b - u(11), cy_btn - u(14), nx_b + u(11), cy_btn + u(14))

    gx, gr = x1 - u(22), u(4.2)
    for ang in range(0, 360, 45):
        ra = math.radians(ang)
        d.line([(gx + math.cos(ra) * u(4.5), cy_btn + math.sin(ra) * u(4.5)), (gx + math.cos(ra) * u(7.5), cy_btn + math.sin(ra) * u(7.5))], fill=(195, 205, 220, 215), width=max(1, u(1.8)))
    d.ellipse((gx - gr, cy_btn - gr, gx + gr, cy_btn + gr), outline=(195, 205, 220, 215), width=max(1, u(1.8)))
    reg_hit("gear", gx - u(11), cy_btn - u(14), gx + u(11), cy_btn + u(14))

    # Progress bar
    py_bar, f_time = y0 + u(92), get_font(u(11.5), bold=False)
    dur_sec = float(state.get("duration_sec", 0.0)) if active else 0.0
    cur_sec = pos_sec if active else 0.0
    t_left, t_right = fmt_mmss(cur_sec), fmt_mmss(dur_sec)
    d.text((x0 + u(16), py_bar - u(7)), t_left, font=f_time, fill=(190, 198, 212, 220))
    bb_r = d.textbbox((0, 0), t_right, font=f_time)
    d.text((x1 - u(16) - (bb_r[2] - bb_r[0]), py_bar - u(7)), t_right, font=f_time, fill=(190, 198, 212, 220))

    bar_x0, bar_x1, bar_h = x0 + u(48), x1 - u(48), u(5)
    d.rounded_rectangle((bar_x0, py_bar - bar_h // 2, bar_x1, py_bar + bar_h // 2), radius=u(2.5), fill=(255, 255, 255, 42))
    frac = max(0.0, min(1.0, (cur_sec / dur_sec) if dur_sec > 0.5 else 0.0))
    if frac > 0.005:
        fill_x = bar_x0 + max(u(10), int((bar_x1 - bar_x0) * frac))
        d.rounded_rectangle((bar_x0, py_bar - bar_h // 2 - u(0.5), fill_x, py_bar + bar_h // 2 + u(0.5)), radius=u(3), fill=(*accent_rgb, 245) if adaptive else (235, 240, 252, 240))

    # 3-line Karaoke lyrics box
    if show_lyrics:
        lx0, ly0, lx1, ly1 = x0 + u(14), y0 + u(110), x1 - u(14), y1 - u(12)
        d.rounded_rectangle((lx0, ly0, lx1, ly1), radius=u(14), fill=(10, 12, 18, int(86 * opacity)), outline=(255, 255, 255, 18), width=1)
        prev_l, curr_l, next_l, has_l = lyrics_triplet
        l_cx, l_max_w = (lx0 + lx1) // 2, (lx1 - lx0) - u(26)
        box_h = ly1 - ly0

        if not active:
            f_idle = get_font(u(13), bold=False)
            msg = "Включи трек, чтобы увидеть текст"
            bb = d.textbbox((0, 0), msg, font=f_idle)
            d.text((l_cx - (bb[2] - bb[0]) // 2, (ly0 + ly1) // 2 - (bb[3] - bb[1]) // 2), msg, font=f_idle, fill=(155, 162, 178, 200))
        elif has_l and curr_l:
            big = (preset == "karaoke")
            f_dim = get_font(u(13.5 if big else 12), bold=False)
            f_cur = get_font(u(17.5 if big else 15.5), bold=True)
            mid_cy = (ly0 + ly1) // 2
            pill_h = u(36 if big else 30)
            pill_y0, pill_y1 = mid_cy - pill_h // 2, mid_cy + pill_h // 2

            if prev_l:
                t1 = truncate_text(d, prev_l, f_dim, l_max_w)
                bb = d.textbbox((0, 0), t1, font=f_dim)
                d.text((l_cx - (bb[2] - bb[0]) // 2, pill_y0 - (bb[3] - bb[1]) - u(10 if big else 7)), t1, font=f_dim, fill=(180, 188, 205, 180))

            d.rounded_rectangle((lx0 + u(8), pill_y0, lx1 - u(8), pill_y1), radius=u(10), fill=(255, 255, 255, int(30 * opacity)))
            t2 = truncate_text(d, curr_l, f_cur, l_max_w)
            bb2 = d.textbbox((0, 0), t2, font=f_cur)
            d.text((l_cx - (bb2[2] - bb2[0]) // 2, mid_cy - (bb2[3] - bb2[1]) // 2 - u(1)), t2, font=f_cur, fill=(255, 255, 255, 252))

            if next_l:
                t3 = truncate_text(d, next_l, f_dim, l_max_w)
                bb3 = d.textbbox((0, 0), t3, font=f_dim)
                d.text((l_cx - (bb3[2] - bb3[0]) // 2, pill_y1 + u(8 if big else 5)), t3, font=f_dim, fill=(180, 188, 205, 180))
        else:
            f_idle = get_font(u(12.5), bold=False)
            msg = "Текст для этого трека не найден"
            bb = d.textbbox((0, 0), msg, font=f_idle)
            d.text((l_cx - (bb[2] - bb[0]) // 2, (ly0 + ly1) // 2 - (bb[3] - bb[1]) // 2), msg, font=f_idle, fill=(155, 162, 178, 190))

    if unlocked:
        _draw_resize_grip(d, x1 - u(4), y1 - u(4), S, col=(255, 255, 255, 155))
        reg_hit("resize", x1 - u(26), y1 - u(26), x1 + u(4), y1 + u(4))

    return img.resize((W, H), Image.Resampling.LANCZOS), hitboxes


def _draw_cover_art(img, d, state, cov_x, cov_y, cov_d, shape, opacity, anim_phase, playing, u):
    active = bool(state.get("active", False))
    drawn = False
    if active and state.get("cover_bytes"):
        try:
            raw_cov = Image.open(io.BytesIO(state["cover_bytes"])).convert("RGBA").resize((cov_d, cov_d), Image.Resampling.LANCZOS)
            if shape == "vinyl" and playing:
                angle = -(anim_phase * 28.0) % 360.0
                raw_cov = raw_cov.rotate(angle, resample=Image.Resampling.BICUBIC)
            cmask = Image.new("L", (cov_d, cov_d), 0)
            if shape == "rounded":
                ImageDraw.Draw(cmask).rounded_rectangle((0, 0, cov_d - 1, cov_d - 1), radius=u(14), fill=255)
            else:
                ImageDraw.Draw(cmask).ellipse((0, 0, cov_d - 1, cov_d - 1), fill=255)
            img.paste(raw_cov, (cov_x, cov_y), cmask)
            drawn = True
        except Exception:
            pass
    if not drawn:
        if shape == "rounded":
            d.rounded_rectangle((cov_x, cov_y, cov_x + cov_d, cov_y + cov_d), radius=u(14), fill=(118, 125, 142, int(215 * opacity)))
        else:
            d.ellipse((cov_x, cov_y, cov_x + cov_d, cov_y + cov_d), fill=(118, 125, 142, int(215 * opacity)))
        nx, ny = cov_x + cov_d // 3, cov_y + cov_d // 3
        d.ellipse((nx, ny + u(6), nx + u(8), ny + u(14)), fill=(255, 255, 255, 240))
        d.line([(nx + u(7), ny + u(10)), (nx + u(7), ny - u(4))], fill=(255, 255, 255, 240), width=max(2, u(2.2)))

    if shape == "vinyl":
        cx, cy = cov_x + cov_d // 2, cov_y + cov_d // 2
        hr = max(3, cov_d // 9)
        d.ellipse((cx - hr, cy - hr, cx + hr, cy + hr), fill=(18, 19, 25, 245), outline=(255, 255, 255, 110), width=max(1, u(1)))
    if shape == "rounded":
        d.rounded_rectangle((cov_x, cov_y, cov_x + cov_d, cov_y + cov_d), radius=u(14), outline=(255, 255, 255, 80), width=max(1, u(1.2)))
    else:
        d.ellipse((cov_x, cov_y, cov_x + cov_d, cov_y + cov_d), outline=(255, 255, 255, 80), width=max(1, u(1.2)))


# =========================================================
# 2. SKEWED GLASS KEYSTROKES HUD
# =========================================================
def render_keystrokes(mask: int, lmb_cps: int, rmb_cps: int, cfg: dict, unlocked: bool = False) -> tuple:
    scale = max(0.60, min(1.65, float(cfg.get("scale", 1.0))))
    opacity = max(0.35, min(1.0, float(cfg.get("opacity", 0.90))))
    show_mouse = bool(cfg.get("show_mouse", False))
    show_cps = bool(cfg.get("show_cps", True))
    accent_rgb = hex_to_rgb(cfg.get("accent", "#9b7bff"))

    base_w, base_h, S = 326, (260 if show_mouse else 202), 2
    W, H = int(round(base_w * scale)), int(round(base_h * scale))
    cw, ch, sc = W * S, H * S, scale * S
    def u(v): return int(round(v * sc))

    shear = 0.24
    work = Image.new("RGBA", (cw + int(ch * shear) + u(16), ch), (0, 0, 0, 0))
    wd = ImageDraw.Draw(work, "RGBA")

    kw, kh, gap = 58, 56, 8
    c0 = 12
    c1 = c0 + kw + gap + 6
    c2 = c1 + kw + gap
    c3 = c2 + kw + gap
    r1, r2, r3, r4 = 10, 10 + kh + gap, 10 + (kh + gap) * 2, 10 + (kh + gap) * 3

    keys = [
        (9, "Q", c1, r1, kw, kh, False, 24),
        (0, "W", c2, r1, kw, kh, True, 24),
        (10, "E", c3, r1, kw, kh, False, 24),
        (5, "SHIFT", c0, r2, kw + 6, kh, False, 15),
        (1, "A", c1, r2, kw, kh, True, 24),
        (2, "S", c2, r2, kw, kh, True, 24),
        (3, "D", c3, r2, kw, kh, True, 24),
        (6, "CTRL", c0, r3, kw + 6, kh, False, 15),
        (4, "", c1, r3, kw * 3 + gap * 2, kh, False, 14),
    ]
    if show_mouse:
        mw = (kw * 4 + gap * 3 + 6 - gap) // 2
        keys.append((7, f"LMB {lmb_cps}" if show_cps else "LMB", c0, r4, mw, 48, False, 15))
        keys.append((8, f"RMB {rmb_cps}" if show_cps else "RMB", c0 + mw + gap, r4, mw, 48, False, 15))

    ox, rad = u(12), u(13)
    for bit, label, kx, ky, k_w, k_h, is_wasd, fsz in keys:
        pressed = bool(mask & (1 << bit))
        x0, y0, x1, y1 = ox + u(kx), u(ky), ox + u(kx + k_w), u(ky + k_h)
        if pressed:
            fill, outline, txt_col = (*accent_rgb, int(218 * opacity)), (255, 255, 255, 245), (255, 255, 255, 255)
        else:
            fill = (24, 29, 42, int(188 * opacity))
            outline = (*accent_rgb, int(235 * opacity)) if is_wasd else (218, 224, 236, int(205 * opacity))
            txt_col = (242, 246, 252, 245)
        wd.rounded_rectangle((x0, y0, x1, y1), radius=rad, fill=fill, outline=outline, width=max(2, u(2.4)))
        if label:
            f = get_font(u(fsz), bold=True, italic=False)
            bb = wd.textbbox((0, 0), label, font=f)
            wd.text(((x0 + x1) // 2 - (bb[2] - bb[0]) // 2, (y0 + y1) // 2 - (bb[3] - bb[1]) // 2 - u(1.5)), label, font=f, fill=txt_col)

    sheared = work.transform((cw, ch), Image.Transform.AFFINE, (1.0, shear, -shear * ch * 0.85, 0.0, 1.0, 0.0), resample=Image.Resampling.BICUBIC)
    hitboxes = {}
    if unlocked:
        _draw_resize_grip(ImageDraw.Draw(sheared, "RGBA"), cw - u(4), ch - u(4), S, col=(255, 255, 255, 165))
        hitboxes["resize"] = (int((cw - u(26)) / S), int((ch - u(26)) / S), W, H)
    return sheared.resize((W, H), Image.Resampling.LANCZOS), hitboxes


# =========================================================
# 3. SLEEK PILL MINI-HUD
# =========================================================
def render_mini_hud(parts: list, cfg: dict, unlocked: bool = False) -> tuple:
    scale = max(0.65, min(1.75, float(cfg.get("scale", 1.0))))
    opacity = max(0.35, min(1.0, float(cfg.get("opacity", 0.88))))
    items = [p for p in parts if p] or ["—"]
    S = 2
    sc = scale * S
    def u(v): return int(round(v * sc))

    f_txt = get_font(u(16), bold=True)
    td = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    dot_gap, dot_r = u(11), u(2.4)
    widths = [td.textbbox((0, 0), it, font=f_txt)[2] - td.textbbox((0, 0), it, font=f_txt)[0] for it in items]
    content_w = sum(widths) + (len(items) - 1) * (dot_gap * 2 + dot_r * 2)
    pill_h, pill_w, pad = u(40), content_w + u(38) + (u(14) if unlocked else 0), u(8)
    cw, ch = pill_w + pad * 2, pill_h + pad * 2
    W, H = max(20, cw // S), max(20, ch // S)

    img = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    sh = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    ImageDraw.Draw(sh, "RGBA").rounded_rectangle((pad, pad + u(2), pad + pill_w, pad + pill_h + u(2)), radius=pill_h // 2, fill=(0, 0, 0, int(125 * opacity)))
    img = Image.alpha_composite(img, sh.filter(ImageFilter.GaussianBlur(radius=u(4.5))))
    d = ImageDraw.Draw(img, "RGBA")
    d.rounded_rectangle((pad, pad, pad + pill_w, pad + pill_h), radius=pill_h // 2, fill=(14, 15, 19, int(224 * opacity)), outline=(255, 255, 255, int(30 * opacity)), width=max(1, u(1.1)))

    cur_x, mid_y = pad + u(19), pad + pill_h // 2
    for idx, (it, iw) in enumerate(zip(items, widths)):
        bb = d.textbbox((0, 0), it, font=f_txt)
        ty = mid_y - (bb[3] - bb[1]) // 2 - bb[1]
        d.text((cur_x, ty + u(1.2)), it, font=f_txt, fill=(0, 0, 0, 150))
        d.text((cur_x, ty), it, font=f_txt, fill=(242, 245, 250, 252))
        cur_x += iw
        if idx < len(items) - 1:
            dx = cur_x + dot_gap + dot_r
            d.ellipse((dx - dot_r, mid_y - dot_r, dx + dot_r, mid_y + dot_r), fill=(155, 162, 178, 195))
            cur_x += dot_gap * 2 + dot_r * 2

    hitboxes = {}
    if unlocked:
        _draw_resize_grip(d, pad + pill_w - u(8), pad + pill_h - u(4), S, col=(255, 255, 255, 165))
        hitboxes["resize"] = (W - int(26 * scale), 0, W, H)
    return img.resize((W, H), Image.Resampling.LANCZOS), hitboxes


# =========================================================
# 4. VOIDSTRAP-STYLE SERVER JOIN CARD (SupSpeedyStrap v4.0)
# =========================================================
def render_server_join_card(srv: dict, net_cfg: dict, is_blacklisted: bool = False) -> Image.Image:
    """
    Renders a clean dark card matching the Voidstrap notification reference, branded SupSpeedyStrap:
    Left: Rounded square game icon
    Right:
      [Подключён к публичному серверу]       [SupSpeedyStrap]
      The Strongest Battlegrounds
      Location: [flag] London, England, United Kingdom
      Uptime: 9h 59m 45s   (only shown if enabled & available)
    """
    S = 2
    show_icon = bool(net_cfg.get("toast_show_icon", True))
    show_type = bool(net_cfg.get("toast_show_type", True))
    show_loc = bool(net_cfg.get("toast_show_location", True))
    show_up = bool(net_cfg.get("toast_show_uptime", True))

    uptime_sec = int(srv.get("server_uptime_sec", -1))
    has_uptime = show_up and uptime_sec >= 0

    W = 446
    H = 112 if has_uptime else 94
    cw, ch = W * S, H * S
    def u(v): return int(round(v * S))

    img = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    pad, rad = u(6), u(15)

    # Soft shadow
    sh = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    ImageDraw.Draw(sh, "RGBA").rounded_rectangle((pad, pad + u(2), cw - pad, ch - pad + u(2)), radius=rad, fill=(0, 0, 0, 145))
    img = Image.alpha_composite(img, sh.filter(ImageFilter.GaussianBlur(radius=u(4))))

    d = ImageDraw.Draw(img, "RGBA")
    outline_col = (244, 63, 94, 210) if is_blacklisted else (255, 255, 255, 36)
    d.rounded_rectangle((pad, pad, cw - pad, ch - pad), radius=rad, fill=(24, 25, 30, 242), outline=outline_col, width=u(1.4))

    tx = pad + u(16)
    if show_icon:
        ico_sz = u(58)
        ix = pad + u(15)
        iy = (ch - ico_sz) // 2
        icon_drawn = False
        ipth = srv.get("game_icon_path") or ""
        if ipth and os.path.exists(ipth):
            try:
                ic = Image.open(ipth).convert("RGBA").resize((ico_sz, ico_sz), Image.Resampling.LANCZOS)
                imask = Image.new("L", (ico_sz, ico_sz), 0)
                ImageDraw.Draw(imask).rounded_rectangle((0, 0, ico_sz - 1, ico_sz - 1), radius=u(10), fill=255)
                img.paste(ic, (ix, iy), imask)
                icon_drawn = True
            except Exception:
                pass
        if not icon_drawn:
            d.rounded_rectangle((ix, iy, ix + ico_sz, iy + ico_sz), radius=u(10), fill=(38, 44, 60, 240), outline=(56, 189, 248, 120), width=u(1.2))
            f_ic = get_font(u(22), bold=True)
            bb = d.textbbox((0, 0), "SS", font=f_ic)
            d.text((ix + (ico_sz - (bb[2] - bb[0])) // 2, iy + (ico_sz - (bb[3] - bb[1])) // 2 - u(1)), "SS", font=f_ic, fill=(56, 189, 248, 250))
        tx = ix + ico_sz + u(14)

    max_w = (cw - pad - u(14)) - tx
    cur_y = pad + u(12)

    # Top row: Server Type subtitle + subtle SupSpeedyStrap pill
    f_sub = get_font(u(12.5), bold=False)
    f_brand = get_font(u(9.5), bold=True)
    brand_txt = "SupSpeedyStrap"
    bb_b = d.textbbox((0, 0), brand_txt, font=f_brand)
    bw = (bb_b[2] - bb_b[0]) + u(12)
    bx = cw - pad - u(12) - bw
    d.rounded_rectangle((bx, cur_y, bx + bw, cur_y + u(16)), radius=u(6), fill=(244, 63, 94, 48) if is_blacklisted else (56, 189, 248, 34))
    d.text((bx + u(6), cur_y + u(1.5)), brand_txt, font=f_brand, fill=(251, 113, 133, 240) if is_blacklisted else (125, 211, 252, 235))

    if show_type:
        stype = srv.get("server_type", "public")
        if is_blacklisted:
            sub_txt = "Чёрный список регионов!"
            sub_col = (251, 113, 133, 245)
        elif stype == "private":
            sub_txt = "Подключён к приватному серверу"
            sub_col = (196, 202, 214, 225)
        elif stype == "reserved":
            sub_txt = "Подключён к VIP-серверу"
            sub_col = (196, 202, 214, 225)
        else:
            sub_txt = "Подключён к публичному серверу"
            sub_col = (182, 188, 200, 225)
        d.text((tx, cur_y - u(1)), truncate_text(d, sub_txt, f_sub, max_w - bw - u(8)), font=f_sub, fill=sub_col)
        cur_y += u(18)

    # Game Name (Bold White)
    f_game = get_font(u(15.5), bold=True)
    gname = srv.get("game_name") or f"Place {srv.get('place_id', '')}"
    d.text((tx, cur_y), truncate_text(d, gname, f_game, max_w), font=f_game, fill=(255, 255, 255, 252))
    cur_y += u(22)

    # Location: [flag] City, Region, Country
    f_meta = get_font(u(12.5), bold=False)
    if show_loc:
        loc_prefix = "Location: "
        d.text((tx, cur_y), loc_prefix, font=f_meta, fill=(195, 200, 210, 230))
        px = tx + (d.textbbox((0, 0), loc_prefix, font=f_meta)[2] - d.textbbox((0, 0), loc_prefix, font=f_meta)[0])
        fp = srv.get("flag_path") or ""
        if fp and os.path.exists(fp):
            try:
                fl = Image.open(fp).convert("RGBA").resize((u(20), u(13)), Image.Resampling.LANCZOS)
                img.paste(fl, (px, cur_y + u(2)), fl)
                px += u(25)
            except Exception:
                pass
        loc_str = srv.get("full_location") or srv.get("region_label") or "Unknown"
        d.text((px, cur_y), truncate_text(d, loc_str, f_meta, (cw - pad - u(14)) - px), font=f_meta, fill=(218, 224, 236, 240))
        cur_y += u(19)

    # Uptime (if enabled and known)
    if has_uptime:
        up_str = f"Uptime: {fmt_uptime(uptime_sec)}"
        d.text((tx, cur_y), up_str, font=f_meta, fill=(195, 200, 210, 230))

    return img.resize((W, H), Image.Resampling.LANCZOS)


# =========================================================
# 5. GENERIC SMALL GLASS TOAST (OCR / Hotkey feedback)
# =========================================================
def render_toast_card(title: str, lines: list, accent_hex: str = "#38bdf8") -> Image.Image:
    S, W = 2, 350
    H = 86 + max(0, (len(lines) - 2) * 18)
    cw, ch = W * S, H * S
    def u(v): return int(round(v * S))
    img = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    d = ImageDraw.Draw(img, "RGBA")
    pad, rad, rgb = u(6), u(16), hex_to_rgb(accent_hex, (56, 189, 248))
    d.rounded_rectangle((pad, pad, cw - pad, ch - pad), radius=rad, fill=(16, 19, 28, 234), outline=(*rgb, 155), width=u(1.4))
    d.rounded_rectangle((pad + u(8), pad + u(12), pad + u(12), ch - pad - u(12)), radius=u(2), fill=(*rgb, 245))
    f_t, f_b, max_w = get_font(u(13.5), bold=True), get_font(u(11.5), bold=False), cw - pad * 2 - u(32)
    d.text((pad + u(22), pad + u(11)), truncate_text(d, title, f_t, max_w), font=f_t, fill=(255, 255, 255, 250))
    y = pad + u(34)
    for ln in lines[:4]:
        d.text((pad + u(22), y), truncate_text(d, ln, f_b, max_w), font=f_b, fill=(203, 213, 225, 235))
        y += u(18)
    return img.resize((W, H), Image.Resampling.LANCZOS)
