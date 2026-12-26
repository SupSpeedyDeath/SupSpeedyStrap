"""
Interactive screen-region OCR selector & mini translation popup (Stage 5.1).
Zero memory injection: uses a semi-transparent topmost Tkinter overlay to let
the user drag a box over Roblox chat, saves the region, runs Windows OCR +
translation, and displays a sleek mini popup right next to the selected area.
"""

import threading
import tkinter as tk
from .translator import ocr_and_translate_chat


def open_ocr_region_selector(root: tk.Tk, screen_w: int, screen_h: int,
                             target_lang: str, on_region_saved=None, on_result=None):
    """Opens a fullscreen crosshair drag-selector. Esc or right-click cancels."""
    sel_win = tk.Toplevel(root)
    sel_win.overrideredirect(True)
    sel_win.attributes("-topmost", True)
    sel_win.geometry(f"{screen_w}x{screen_h}+0+0")
    try:
        sel_win.attributes("-alpha", 0.28)
    except Exception:
        pass
    sel_win.configure(bg="#090d16", cursor="crosshair")

    canvas = tk.Canvas(sel_win, width=screen_w, height=screen_h, bg="#090d16", highlightthickness=0)
    canvas.pack(fill="both", expand=True)

    hint = canvas.create_text(
        screen_w // 2, 42,
        text="Выдели область чата мышкой  •  Esc / ПКМ — отмена",
        fill="#f8fafc",
        font=("Segoe UI", 14, "bold"),
    )
    state = {"x0": 0, "y0": 0, "rect": None, "active": False}

    def close_sel(_ev=None):
        try:
            sel_win.destroy()
        except Exception:
            pass

    def on_down(ev):
        state["x0"], state["y0"] = ev.x_root, ev.y_root
        state["active"] = True
        if state["rect"]:
            canvas.delete(state["rect"])
        state["rect"] = canvas.create_rectangle(
            ev.x_root, ev.y_root, ev.x_root, ev.y_root,
            outline="#38bdf8", width=2, fill="#1e293b", stipple="gray25",
        )

    def on_move(ev):
        if not state["active"] or not state["rect"]:
            return
        canvas.coords(state["rect"], state["x0"], state["y0"], ev.x_root, ev.y_root)

    def on_up(ev):
        if not state["active"]:
            return
        state["active"] = False
        x1, y1 = min(state["x0"], ev.x_root), min(state["y0"], ev.y_root)
        x2, y2 = max(state["x0"], ev.x_root), max(state["y0"], ev.y_root)
        w, h = x2 - x1, y2 - y1
        close_sel()
        if w < 18 or h < 12:
            return
        region = {"x": int(x1), "y": int(y1), "w": int(w), "h": int(h)}
        if on_region_saved:
            on_region_saved(region)

        def worker():
            res = ocr_and_translate_chat(region, target_lang)
            if on_result:
                on_result(region, res)

        threading.Thread(target=worker, daemon=True).start()

    canvas.bind("<ButtonPress-1>", on_down)
    canvas.bind("<B1-Motion>", on_move)
    canvas.bind("<ButtonRelease-1>", on_up)
    canvas.bind("<ButtonPress-3>", close_sel)
    sel_win.bind("<Escape>", close_sel)
    sel_win.focus_force()


def show_mini_translation_popup(root: tk.Tk, screen_w: int, screen_h: int,
                                region: dict, orig_text: str, translated_text: str,
                                error_msg: str = "", timeout_ms: int = 9000):
    """Compact dark glass popup next to the selected OCR area. Click or wait to close."""
    pop = tk.Toplevel(root)
    pop.overrideredirect(True)
    pop.attributes("-topmost", True)
    pop.configure(bg="#0f172a")
    try:
        pop.attributes("-alpha", 0.94)
    except Exception:
        pass

    rx = int(region.get("x", 40))
    ry = int(region.get("y", 40))
    rh = int(region.get("h", 80))

    pw = 360
    frame = tk.Frame(pop, bg="#0f172a", highlightbackground="#38bdf8", highlightthickness=1, padx=12, pady=10)
    frame.pack(fill="both", expand=True)

    header = tk.Frame(frame, bg="#0f172a")
    header.pack(fill="x")
    tk.Label(header, text="👁️ OCR Перевод", fg="#38bdf8", bg="#0f172a", font=("Segoe UI", 10, "bold")).pack(side="left")
    close_lbl = tk.Label(header, text="✕", fg="#94a3b8", bg="#0f172a", font=("Segoe UI", 10, "bold"), cursor="hand2")
    close_lbl.pack(side="right")

    if error_msg and not translated_text:
        tk.Label(frame, text=error_msg, fg="#fb7185", bg="#0f172a", font=("Segoe UI", 9), wraplength=pw - 26, justify="left").pack(anchor="w", pady=(6, 2))
    else:
        if orig_text:
            tk.Label(frame, text=orig_text.strip()[:260], fg="#94a3b8", bg="#0f172a", font=("Segoe UI", 8), wraplength=pw - 26, justify="left").pack(anchor="w", pady=(6, 2))
        tk.Label(frame, text=(translated_text or "").strip()[:420], fg="#f8fafc", bg="#0f172a", font=("Segoe UI", 10, "bold"), wraplength=pw - 26, justify="left").pack(anchor="w", pady=(2, 2))

    pop.update_idletasks()
    ph = max(84, pop.winfo_reqheight())
    px = max(10, min(screen_w - pw - 10, rx))
    py = ry + rh + 8 if (ry + rh + ph + 16 < screen_h) else max(10, ry - ph - 8)
    pop.geometry(f"{pw}x{ph}+{px}+{py}")

    def close_pop(_ev=None):
        try:
            pop.destroy()
        except Exception:
            pass

    close_lbl.bind("<Button-1>", close_pop)
    frame.bind("<Button-1>", close_pop)
    pop.after(timeout_ms, close_pop)
