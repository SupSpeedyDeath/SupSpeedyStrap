import os, re, json, asyncio, urllib.request, urllib.parse
try:
    from PIL import ImageGrab
    HAS_IMAGEGRAB = True
except Exception:
    HAS_IMAGEGRAB = False
try:
    from winrt.windows.media.ocr import OcrEngine
    from winrt.windows.graphics.imaging import SoftwareBitmap, BitmapPixelFormat
    from winrt.windows.storage.streams import DataWriter
    HAS_WINRT_OCR = True
except Exception:
    HAS_WINRT_OCR = False

GAMER_SLANG_RU_EN = {
    "имба": "op", "имбовый": "overpowered", "соло": "solo", "чел": "bro", "чувак": "dude",
    "тим": "team", "тима": "team", "тиммейт": "teammate", "афк": "afk", "гг": "gg",
    "изи": "ez", "красава": "wp", "фармить": "farm", "фармлю": "farming", "слился": "folded",
    "кста": "btw", "хз": "idk", "пж": "pls", "пожалуйста": "pls", "спс": "thx", "го": "lets go",
    "лаги": "lag", "лагает": "lagging", "пинг": "ping", "читер": "cheater", "софт": "exploiter",
    "репорт": "report", "лол": "lol", "кек": "lmao", "жиза": "relatable", "кринж": "cringe",
    "рофл": "jk", "рофлю": "joking", "баг": "bug", "багнулся": "glitched", "респавн": "respawn",
    "ульта": "ult", "комбо": "combo", "спам": "spam", "раннер": "runner", "таргет": "targeter", "1 на 1": "1v1",
}

def apply_gamer_slang(text: str) -> str:
    if not text: return text
    out = text
    for ru, en in sorted(GAMER_SLANG_RU_EN.items(), key=lambda x: len(x[0]), reverse=True):
        out = re.sub(rf"(?i)(?<!\w){re.escape(ru)}(?!\w)", en, out)
    return out

def translate_text(text: str, target_lang: str = "en", source_lang: str = "auto", slang_mode: bool = True) -> dict:
    raw = (text or "").strip()
    if not raw: return {"ok": False, "error": "Пустой текст", "translated": ""}
    prepared = apply_gamer_slang(raw) if (slang_mode and target_lang.startswith("en")) else raw
    try:
        url = f"https://translate.googleapis.com/translate_a/single?client=gtx&sl={source_lang}&tl={target_lang}&dt=t&q={urllib.parse.quote(prepared)}"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=4.5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        translated = "".join(seg[0] for seg in (data[0] or []) if seg and seg[0]).strip()
        return {"ok": True, "original": raw, "translated": translated, "detected_lang": data[2] if len(data) > 2 else source_lang}
    except Exception as e:
        return {"ok": False, "error": str(e), "translated": prepared}

async def _ocr_image_winrt(pil_img) -> str:
    img = pil_img.convert("RGBA")
    w, h = img.size
    writer = DataWriter()
    writer.write_bytes(img.tobytes("raw", "BGRA"))
    sb = SoftwareBitmap.create_copy_from_buffer(writer.detach_buffer(), BitmapPixelFormat.BGRA8, w, h)
    engine = OcrEngine.try_create_from_user_profile_languages()
    if not engine: return ""
    result = await engine.recognize_async(sb)
    return "\n".join(ln.text for ln in result.lines).strip() if result and result.lines else ""

def ocr_and_translate_chat(region: dict, target_lang: str = "ru") -> dict:
    if not HAS_IMAGEGRAB: return {"ok": False, "error": "Pillow ImageGrab недоступен."}
    try:
        x, y = max(0, int(region.get("x", 10))), max(0, int(region.get("y", 40)))
        w, h = max(60, int(region.get("w", 460))), max(40, int(region.get("h", 280)))
        shot = ImageGrab.grab(bbox=(x, y, x + w, y + h))
    except Exception as e:
        return {"ok": False, "error": f"Ошибка захвата экрана: {e}"}
    if not HAS_WINRT_OCR or os.name != "nt":
        return {"ok": False, "error": "Windows OCR недоступен на этой системе."}
    try:
        extracted = asyncio.run(_ocr_image_winrt(shot))
        if not extracted: return {"ok": False, "error": "Текст чата в выбранной зоне не найден."}
        tr = translate_text(extracted, target_lang=target_lang, source_lang="auto", slang_mode=False)
        return {"ok": tr.get("ok", False), "extracted": extracted, "translated": tr.get("translated", ""), "error": tr.get("error", "")}
    except Exception as e:
        return {"ok": False, "error": f"OCR ошибка: {e}"}
