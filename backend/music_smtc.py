import os
import re
import io
import json
import time
import queue
import asyncio
import hashlib
import datetime
import threading
import urllib.request
import urllib.parse
from dataclasses import dataclass
from typing import Optional

from .config import get_data_dir

try:
    from PIL import Image
except Exception:
    Image = None

SMTC_BACKEND = None
try:
    from winrt.windows.media.control import (
        GlobalSystemMediaTransportControlsSessionManager as MediaManager,
        GlobalSystemMediaTransportControlsSessionPlaybackStatus as PlaybackStatus,
    )
    from winrt.windows.storage.streams import Buffer, DataReader, InputStreamOptions
    SMTC_BACKEND = "winrt"
except Exception:
    try:
        from winsdk.windows.media.control import (
            GlobalSystemMediaTransportControlsSessionManager as MediaManager,
            GlobalSystemMediaTransportControlsSessionPlaybackStatus as PlaybackStatus,
        )
        from winsdk.windows.storage.streams import Buffer, DataReader, InputStreamOptions
        SMTC_BACKEND = "winsdk"
    except Exception:
        MediaManager = None
        PlaybackStatus = None
        Buffer = None
        DataReader = None
        InputStreamOptions = None

LRC_TIMESTAMP_RE = re.compile(r"\[(\d{1,2}):(\d{2})(?:[.:](\d{1,3}))?\]")
CLEAN_BRACKETS_RE = re.compile(r"\s*[\(\[\{].*?[\)\]\}]")
CLEAN_FEAT_RE = re.compile(r"\s*(?:feat\.?|ft\.?|featuring|prod\.?|при уч\.?)\s+.*$", re.IGNORECASE)


@dataclass
class LyricLine:
    time_sec: float
    text: str


@dataclass
class LyricsResult:
    track_key: str
    synced: bool
    lines: list
    source: str = ""
    not_found: bool = False


def clean_query_text(text: str) -> str:
    if not text:
        return ""
    cleaned = CLEAN_BRACKETS_RE.sub("", text)
    cleaned = CLEAN_FEAT_RE.sub("", cleaned)
    cleaned = re.sub(r"\s+-\s*(Remaster|Remix|Acoustic|Live|Speed Up|Slowed|Explicit).*$", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned or text.strip()


def parse_lrc(lrc_text: str) -> list:
    if not lrc_text:
        return []
    parsed = []
    for raw_line in lrc_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        matches = list(LRC_TIMESTAMP_RE.finditer(line))
        if not matches:
            continue
        text = LRC_TIMESTAMP_RE.sub("", line).strip() or "♪"
        for m in matches:
            mins = int(m.group(1))
            secs = int(m.group(2))
            frac = m.group(3) or "0"
            if len(frac) == 1:
                ms = int(frac) * 100
            elif len(frac) == 2:
                ms = int(frac) * 10
            else:
                ms = int(frac[:3])
            parsed.append(LyricLine(time_sec=mins * 60.0 + secs + ms / 1000.0, text=text))
    parsed.sort(key=lambda item: item.time_sec)
    return parsed


def parse_plain_lyrics(plain_text: str) -> list:
    if not plain_text:
        return []
    return [LyricLine(time_sec=-1.0, text=r.strip()) for r in plain_text.splitlines() if r.strip()]


class LyricsCache:
    def __init__(self):
        self.path = str(get_data_dir() / "cache" / "lyrics_cache.json")
        self._data = {}
        self._lock = threading.Lock()
        self._load()

    def _load(self):
        if os.path.exists(self.path):
            try:
                with open(self.path, "r", encoding="utf-8") as f:
                    obj = json.load(f)
                if isinstance(obj, dict):
                    self._data = obj
            except Exception:
                self._data = {}

    def _save(self):
        try:
            if len(self._data) > 150:
                keys = list(self._data.keys())[-150:]
                self._data = {k: self._data[k] for k in keys}
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(self._data, f, ensure_ascii=False)
        except Exception:
            pass

    def get(self, key: str) -> Optional[LyricsResult]:
        with self._lock:
            entry = self._data.get(key)
        if not entry:
            return None
        lines = [LyricLine(time_sec=x["t"], text=x["s"]) for x in entry.get("lines", [])]
        return LyricsResult(
            track_key=key,
            synced=bool(entry.get("synced", False)),
            lines=lines,
            source=entry.get("source", "cache"),
            not_found=bool(entry.get("not_found", False)),
        )

    def put(self, res: LyricsResult):
        with self._lock:
            self._data[res.track_key] = {
                "synced": res.synced,
                "source": res.source,
                "not_found": res.not_found,
                "lines": [{"t": x.time_sec, "s": x.text} for x in res.lines],
            }
            self._save()


def _http_get_json_params(base_url: str, params: dict, timeout: float = 5.0):
    qs = urllib.parse.urlencode(params)
    url = f"{base_url}?{qs}"
    req = urllib.request.Request(url, headers={"User-Agent": "SupSpeedyStrap/4.0 (AuraHUD Music Engine)"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        if resp.status != 200:
            return None
        return json.loads(resp.read().decode("utf-8", errors="ignore"))


def fetch_lyrics(title: str, artist: str, album: str = "", duration: float = 0.0, cache: Optional[LyricsCache] = None) -> LyricsResult:
    track_key = f"{(artist or '').strip().lower()} — {(title or '').strip().lower()}"
    if not (title or "").strip():
        return LyricsResult(track_key=track_key, synced=False, lines=[], not_found=True)

    if cache:
        cached = cache.get(track_key)
        if cached is not None:
            return cached

    primary_artist = re.split(r"[,;&/]", artist)[0].strip() if artist else ""
    clean_title = clean_query_text(title)
    clean_artist = clean_query_text(primary_artist or artist)

    def _extract(item):
        if not isinstance(item, dict):
            return None
        synced_raw = (item.get("syncedLyrics") or "").strip()
        plain_raw = (item.get("plainLyrics") or "").strip()
        if synced_raw:
            lines = parse_lrc(synced_raw)
            if lines:
                return LyricsResult(track_key=track_key, synced=True, lines=lines, source="LRCLIB")
        if plain_raw:
            lines = parse_plain_lyrics(plain_raw)
            if lines:
                return LyricsResult(track_key=track_key, synced=False, lines=lines, source="LRCLIB")
        return None

    # 1. Exact LRCLIB /api/get
    try:
        params = {"track_name": title.strip(), "artist_name": (primary_artist or artist).strip()}
        if album.strip():
            params["album_name"] = album.strip()
        if duration and duration > 10:
            params["duration"] = int(round(duration))
        data = _http_get_json_params("https://lrclib.net/api/get", params, timeout=5.0)
        res = _extract(data)
        if res:
            if cache: cache.put(res)
            return res
    except Exception:
        pass

    # 2. Cleaned LRCLIB /api/search with duration ranking
    queries = []
    if clean_artist and clean_title:
        queries.append({"track_name": clean_title, "artist_name": clean_artist})
        queries.append({"q": f"{clean_artist} {clean_title}"})
    elif clean_title:
        queries.append({"q": clean_title})

    for qp in queries:
        try:
            items = _http_get_json_params("https://lrclib.net/api/search", qp, timeout=5.0)
            if isinstance(items, list) and items:
                def _rank(it: dict):
                    has_sync = 1 if (it.get("syncedLyrics") or "").strip() else 0
                    it_dur = float(it.get("duration") or 0)
                    dur_diff = abs(it_dur - duration) if (duration > 10 and it_dur > 10) else 0.0
                    return (-has_sync, dur_diff)
                items.sort(key=_rank)
                for it in items[:5]:
                    res = _extract(it)
                    if res:
                        if cache: cache.put(res)
                        return res
        except Exception:
            pass

    res = LyricsResult(track_key=track_key, synced=False, lines=[], source="LRCLIB", not_found=True)
    if cache:
        cache.put(res)
    return res


def _timedelta_to_seconds(val) -> float:
    if val is None:
        return 0.0
    if isinstance(val, datetime.timedelta):
        return max(0.0, val.total_seconds())
    dur = getattr(val, "duration", None)
    if dur is not None:
        return max(0.0, float(dur) / 10_000_000.0)
    try:
        return max(0.0, float(val))
    except Exception:
        return 0.0


def _classify_source(app_id: str) -> tuple:
    low = (app_id or "").lower()
    if "spotify" in low: return "spotify", "Spotify"
    if "yandex" in low or "music.yandex" in low: return "yandex", "Яндекс Музыка"
    if "zen" in low: return "browser", "Zen Browser"
    if "chrome" in low: return "browser", "Chrome"
    if "msedge" in low or "edge" in low: return "browser", "Edge"
    if "firefox" in low: return "browser", "Firefox"
    if "opera" in low: return "browser", "Opera"
    if "brave" in low: return "browser", "Brave"
    if "vk" in low: return "vk", "VK Музыка"
    if "aimp" in low: return "player", "AIMP"
    if "foobar" in low: return "player", "foobar2000"
    if "vlc" in low: return "player", "VLC"
    if "applemusic" in low or "itunes" in low: return "apple", "Apple Music"
    cleaned = (app_id or "").split("!")[0].split(".")[-1].replace(".exe", "").strip()
    return "other", (cleaned[:16] if cleaned else "Медиа")


async def _read_thumbnail_bytes(thumb_ref) -> Optional[bytes]:
    if not thumb_ref:
        return None
    stream = None
    try:
        stream = await thumb_ref.open_read_async()
        size = int(stream.size)
        if size <= 0 or size > 20 * 1024 * 1024:
            return None
        buf = Buffer(size)
        res_buf = await stream.read_async(buf, size, InputStreamOptions.READ_AHEAD)
        length = int(getattr(res_buf, "length", size))
        if length <= 0:
            return None
        try:
            data = bytes(res_buf)
            if data: return data
        except Exception:
            pass
        try:
            data = bytes(memoryview(buf)[:length])
            if data: return data
        except Exception:
            pass
        try:
            reader = DataReader.from_buffer(res_buf)
            arr = bytearray(length)
            reader.read_bytes(arr)
            return bytes(arr)
        except Exception:
            pass
    except Exception:
        return None
    finally:
        if stream is not None:
            close_fn = getattr(stream, "close", None)
            if callable(close_fn):
                try: close_fn()
                except Exception: pass
    return None


def extract_dominant_hex(img_bytes: bytes, fallback: str = "#9b7bff") -> str:
    if not Image or not img_bytes:
        return fallback
    try:
        im = Image.open(io.BytesIO(img_bytes)).convert("RGB").resize((24, 24))
        best, best_score = None, -1
        for r, g, b in im.getdata():
            mx, mn = max(r, g, b), min(r, g, b)
            if mx < 55: continue
            score = (mx - mn) * 1.6 + mx * 0.4
            if score > best_score:
                best_score, best = score, (r, g, b)
        if best:
            r, g, b = best
            boost = max(1.0, 175.0 / max(r, g, b, 1))
            return f"#{min(255, int(r*boost)):02x}{min(255, int(g*boost)):02x}{min(255, int(b*boost)):02x}"
    except Exception:
        pass
    return fallback


class MusicSMTCWatcher:
    """
    Persistent Windows SMTC Watcher (ported directly from working AuraHUD):
    - Single long-lived asyncio event loop in its own thread (never dies from repeated asyncio.run())
    - Smart session picker across all sessions with source_filter (all / spotify / yandex)
    - Accurate timeline drift compensation via last_updated_time
    - 3-method thumbnail reader with delayed retry
    - Async LRCLIB lyrics fetcher with persistent disk cache & offset support
    """

    def __init__(self):
        self.state = {
            "active": False, "playing": False, "title": "", "artist": "", "album": "",
            "source_key": "", "source": "", "position_sec": 0.0, "duration_sec": 0.0,
            "last_poll_mono": 0.0, "cover_bytes": b"", "cover_hash": "",
            "accent_hex": "#9b7bff", "status_error": "",
        }
        self._running = False
        self._enabled = False
        self._source_filter = "all"
        self._cmd_queue = queue.Queue()
        self._lock = threading.Lock()
        self._last_track_sig = ""
        self._last_thumb_hash = ""
        self._last_thumb_bytes = b""
        self._lyrics_cache = LyricsCache()
        self._lyrics_result: Optional[LyricsResult] = None
        self._lyrics_track_sig = ""
        self._thread = None

    def set_options(self, enabled: bool, source_filter: str = "all"):
        self._enabled = bool(enabled)
        self._source_filter = (source_filter or "all").lower()
        if self._enabled and not self._running:
            self.start()

    def start(self):
        if self._running or os.name != "nt":
            return
        self._running = True
        self._thread = threading.Thread(target=self._thread_main, daemon=True)
        self._thread.start()

    def stop(self):
        self._running = False

    def send_command(self, cmd: str):
        mapping = {"toggle": "play_pause", "play_pause": "play_pause", "next": "next", "prev": "prev"}
        c = mapping.get(cmd)
        if c:
            self._cmd_queue.put(c)

    def get_snapshot(self) -> dict:
        with self._lock:
            return dict(self.state)

    def get_live_position(self) -> float:
        with self._lock:
            pos = float(self.state.get("position_sec", 0.0))
            dur = float(self.state.get("duration_sec", 0.0))
            playing = bool(self.state.get("playing", False))
            mono = float(self.state.get("last_poll_mono", 0.0))
        if playing and mono > 0:
            elapsed = time.monotonic() - mono
            if 0.0 < elapsed < 3.0:
                pos += elapsed
        if dur > 0:
            pos = min(pos, dur)
        return max(0.0, pos)

    def get_live_lyrics_triplet(self, offset_sec: float = 0.0) -> tuple:
        res = self._lyrics_result
        if not res or not res.lines:
            return ("", "", "", False)
        pos = self.get_live_position() + float(offset_sec or 0.0)
        dur = float(self.state.get("duration_sec", 0.0))
        if res.synced:
            idx = -1
            for i, ln in enumerate(res.lines):
                if ln.time_sec <= pos + 0.25:
                    idx = i
                else:
                    break
            if idx < 0:
                return ("", res.lines[0].text, res.lines[1].text if len(res.lines) > 1 else "", True)
            prev_l = res.lines[idx - 1].text if idx > 0 else ""
            curr_l = res.lines[idx].text
            next_l = res.lines[idx + 1].text if idx + 1 < len(res.lines) else ""
            return (prev_l, curr_l, next_l, True)
        # Approximate auto-scroll for unsynced lyrics
        if dur > 1.0:
            idx = int(max(0.0, min(0.999, pos / dur)) * len(res.lines))
        else:
            idx = int(max(0.0, pos) // 4) % len(res.lines)
        prev_l = res.lines[idx - 1].text if idx > 0 else ""
        curr_l = res.lines[idx].text
        next_l = res.lines[idx + 1].text if idx + 1 < len(res.lines) else ""
        return (prev_l, curr_l, next_l, True)

    def _fetch_lyrics_async(self, sig: str, title: str, artist: str, album: str, duration: float):
        def worker():
            res = fetch_lyrics(title, artist, album, duration, cache=self._lyrics_cache)
            if self._lyrics_track_sig == sig:
                self._lyrics_result = res
        threading.Thread(target=worker, daemon=True).start()

    def _pick_session(self, manager):
        sessions = []
        try:
            raw = manager.get_sessions()
            if raw:
                sessions = list(raw)
        except Exception:
            pass
        current = None
        try:
            current = manager.get_current_session()
        except Exception:
            pass
        if current and not sessions:
            sessions = [current]
        if not sessions:
            return None

        filtered = []
        for s in sessions:
            try:
                app_id = s.source_app_user_model_id or ""
                src_key, _ = _classify_source(app_id)
                if self._source_filter == "all":
                    filtered.append((s, src_key))
                elif self._source_filter == "spotify" and src_key == "spotify":
                    filtered.append((s, src_key))
                elif self._source_filter == "yandex" and (src_key == "yandex" or "yandex" in app_id.lower()):
                    filtered.append((s, src_key))
            except Exception:
                continue

        if not filtered:
            return None

        def _score(item):
            sess, src_key = item
            playing = 0
            try:
                pinfo = sess.get_playback_info()
                if pinfo and PlaybackStatus is not None and pinfo.playback_status == PlaybackStatus.PLAYING:
                    playing = 10
                elif pinfo and int(pinfo.playback_status) == 4:
                    playing = 10
            except Exception:
                pass
            prio_app = 3 if src_key in ("spotify", "yandex") else 0
            is_curr = 2 if (current is not None and sess.source_app_user_model_id == current.source_app_user_model_id) else 0
            return playing + prio_app + is_curr

        filtered.sort(key=_score, reverse=True)
        return filtered[0][0]

    def _thread_main(self):
        if MediaManager is None:
            with self._lock:
                self.state["status_error"] = "winrt SMTC не установлен"
            return
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            loop.run_until_complete(self._poll_loop())
        finally:
            try: loop.close()
            except Exception: pass

    async def _poll_loop(self):
        manager = None
        last_thumb_check = 0.0

        while self._running:
            if not self._enabled:
                await asyncio.sleep(0.5)
                continue
            try:
                if manager is None:
                    manager = await MediaManager.request_async()

                session = self._pick_session(manager)

                while not self._cmd_queue.empty():
                    cmd = self._cmd_queue.get_nowait()
                    if session is not None:
                        try:
                            if cmd == "play_pause": await session.try_toggle_play_pause_async()
                            elif cmd == "next": await session.try_skip_next_async()
                            elif cmd == "prev": await session.try_skip_previous_async()
                        except Exception:
                            pass

                if session is None:
                    with self._lock:
                        self.state.update({"active": False, "playing": False, "title": "", "artist": "", "source": "", "position_sec": 0.0, "duration_sec": 0.0})
                    await asyncio.sleep(0.55)
                    continue

                props = await session.try_get_media_properties_async()
                title = (getattr(props, "title", "") or "").strip()
                artist = (getattr(props, "artist", "") or "").strip()
                album = (getattr(props, "album_title", "") or "").strip()

                pinfo = session.get_playback_info()
                is_playing = False
                if pinfo:
                    if PlaybackStatus is not None:
                        is_playing = (pinfo.playback_status == PlaybackStatus.PLAYING)
                    else:
                        is_playing = (int(pinfo.playback_status) == 4)

                timeline = session.get_timeline_properties()
                pos_sec = _timedelta_to_seconds(getattr(timeline, "position", None))
                dur_sec = _timedelta_to_seconds(getattr(timeline, "end_time", None))

                if is_playing and timeline is not None:
                    last_upd = getattr(timeline, "last_updated_time", None)
                    if isinstance(last_upd, datetime.datetime):
                        now_dt = datetime.datetime.now(last_upd.tzinfo) if last_upd.tzinfo else datetime.datetime.now()
                        delta = (now_dt - last_upd).total_seconds()
                        if 0.0 < delta < 600.0:
                            pos_sec += delta
                            if dur_sec > 0:
                                pos_sec = min(pos_sec, dur_sec)

                app_id = session.source_app_user_model_id or ""
                src_key, src_label = _classify_source(app_id)
                track_sig = f"{src_key}|{artist}|{title}|{album}"
                now_mono = time.monotonic()

                need_thumb = (
                    (track_sig != self._last_track_sig)
                    or (not self._last_thumb_bytes and now_mono - last_thumb_check > 1.8)
                    or (now_mono - last_thumb_check > 4.0)
                )
                if track_sig != self._last_track_sig:
                    self._last_track_sig = track_sig
                    self._last_thumb_bytes = b""
                    self._last_thumb_hash = ""
                    self._lyrics_track_sig = track_sig
                    self._lyrics_result = None
                    if title:
                        self._fetch_lyrics_async(track_sig, title, artist, album, dur_sec)

                accent = self.state["accent_hex"]
                if need_thumb:
                    last_thumb_check = now_mono
                    raw_img = await _read_thumbnail_bytes(getattr(props, "thumbnail", None))
                    if raw_img:
                        h = hashlib.md5(raw_img).hexdigest()
                        if h != self._last_thumb_hash:
                            self._last_thumb_hash = h
                            self._last_thumb_bytes = raw_img
                            accent = extract_dominant_hex(raw_img, "#9b7bff")

                with self._lock:
                    self.state.update({
                        "active": bool(title or artist),
                        "playing": is_playing,
                        "title": title,
                        "artist": artist or src_label,
                        "album": album,
                        "source_key": src_key,
                        "source": src_label,
                        "position_sec": pos_sec,
                        "duration_sec": dur_sec,
                        "last_poll_mono": now_mono,
                        "cover_bytes": self._last_thumb_bytes,
                        "cover_hash": self._last_thumb_hash,
                        "accent_hex": accent,
                        "status_error": "",
                    })
            except Exception as e:
                manager = None
                with self._lock:
                    self.state["status_error"] = str(e)
                await asyncio.sleep(0.8)
                continue

            await asyncio.sleep(0.32)
