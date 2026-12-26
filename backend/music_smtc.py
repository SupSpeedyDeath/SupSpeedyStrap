import os
import re
import io
import json
import time
import asyncio
import threading
import urllib.request
import urllib.parse

try:
    from PIL import Image
except Exception:
    Image = None

# Optional native Windows SMTC WinRT bindings (bundled in GitHub Actions build)
try:
    from winrt.windows.media.control import (
        GlobalSystemMediaTransportControlsSessionManager as MediaManager,
    )
    from winrt.windows.storage.streams import DataReader, Buffer, InputStreamOptions
    HAS_WINRT_SMTC = True
except Exception:
    HAS_WINRT_SMTC = False


def parse_lrc(lrc_text: str) -> list:
    """Parse LRC timestamped lyrics into sorted [(seconds, line), ...]."""
    lines = []
    if not lrc_text:
        return lines
    pat = re.compile(r"\[(\d+):(\d+(?:\.\d+)?)\](.*)")
    for raw in lrc_text.splitlines():
        m = pat.match(raw.strip())
        if m:
            mins = int(m.group(1))
            secs = float(m.group(2))
            text = m.group(3).strip()
            if text:
                lines.append((mins * 60.0 + secs, text))
    lines.sort(key=lambda x: x[0])
    return lines


def extract_dominant_hex(img_bytes: bytes, fallback: str = "#38bdf8") -> str:
    if not Image or not img_bytes:
        return fallback
    try:
        im = Image.open(io.BytesIO(img_bytes)).convert("RGB").resize((24, 24))
        pixels = list(im.getdata())
        # Pick the most vibrant non-dark pixel average
        best = None
        best_score = -1
        for r, g, b in pixels:
            mx, mn = max(r, g, b), min(r, g, b)
            sat = mx - mn
            if mx < 55:
                continue
            score = sat * 1.6 + mx * 0.4
            if score > best_score:
                best_score = score
                best = (r, g, b)
        if best:
            # Ensure bright enough to look neon on dark glass
            r, g, b = best
            boost = max(1.0, 175.0 / max(r, g, b, 1))
            r, g, b = min(255, int(r * boost)), min(255, int(g * boost)), min(255, int(b * boost))
            return f"#{r:02x}{g:02x}{b:02x}"
    except Exception:
        pass
    return fallback


class MusicSMTCWatcher:
    """
    Zero-overhead music tracker for Spotify, Yandex Music, Browser players, etc.
    - Reads active track, artist, playback status, position & cover art via Windows SMTC
    - Fetches synced/plain lyrics asynchronously from free LRCLIB API (no key needed)
    - Computes adaptive neon accent color from album cover
    """

    def __init__(self):
        self.state = {
            "active": False,
            "playing": False,
            "title": "",
            "artist": "",
            "source": "",
            "position_sec": 0.0,
            "duration_sec": 0.0,
            "cover_bytes": b"",
            "accent_hex": "#38bdf8",
            "lyric_line": "",
            "has_lyrics": False,
        }
        self._last_track_key = ""
        self._lyrics_cache = {}
        self._current_lrc = []
        self._plain_lines = []
        self._lock = threading.Lock()
        self._cmd_queue = []

    def send_command(self, cmd: str):
        """Queue media transport command: 'toggle', 'next', 'prev'."""
        with self._lock:
            self._cmd_queue.append(cmd)

    def _fetch_lyrics_bg(self, track_key: str, artist: str, title: str):
        if track_key in self._lyrics_cache:
            return
        try:
            q_artist = urllib.parse.quote(artist or "")
            q_title = urllib.parse.quote(title or "")
            url = f"https://lrclib.net/api/get?artist_name={q_artist}&track_name={q_title}"
            req = urllib.request.Request(url, headers={"User-Agent": "SupSpeedyStrap/2.0"})
            with urllib.request.urlopen(req, timeout=4.0) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            synced = parse_lrc(data.get("syncedLyrics") or "")
            plain = [ln.strip() for ln in (data.get("plainLyrics") or "").splitlines() if ln.strip()]
            self._lyrics_cache[track_key] = (synced, plain)
        except Exception:
            self._lyrics_cache[track_key] = ([], [])

    def _pick_lyric_line(self, track_key: str, pos_sec: float) -> tuple:
        entry = self._lyrics_cache.get(track_key)
        if not entry:
            return ("", False)
        synced, plain = entry
        if synced:
            active_line = ""
            for ts, text in synced:
                if ts <= pos_sec + 0.35:
                    active_line = text
                else:
                    break
            return (active_line or synced[0][1], True)
        if plain:
            idx = int(pos_sec // 4) % len(plain)
            return (plain[idx], True)
        return ("", False)

    async def _poll_winrt_once(self):
        mgr = await MediaManager.request_async()
        session = mgr.get_current_session()
        if not session:
            return None

        # Execute queued media control commands
        cmds = []
        with self._lock:
            if self._cmd_queue:
                cmds = list(self._cmd_queue)
                self._cmd_queue.clear()
        for c in cmds:
            try:
                if c == "toggle":
                    await session.try_toggle_play_pause_async()
                elif c == "next":
                    await session.try_skip_next_async()
                elif c == "prev":
                    await session.try_skip_previous_async()
            except Exception:
                pass

        info = await session.try_get_media_properties_async()
        pb = session.get_playback_info()
        tl = session.get_timeline_properties()

        title = (info.title or "").strip() if info else ""
        artist = (info.artist or "").strip() if info else ""
        src_app = (session.source_app_user_model_id or "").lower()
        if "spotify" in src_app:
            source = "Spotify"
        elif "yandex" in src_app:
            source = "Яндекс.Музыка"
        elif "zen" in src_app or "firefox" in src_app:
            source = "Zen Browser"
        elif "chrome" in src_app or "edge" in src_app:
            source = "Browser"
        else:
            source = "Media"

        # PlaybackStatus: 4 == PLAYING
        playing = int(pb.playback_status) == 4 if pb else False
        pos_sec = tl.position.total_seconds() if tl and tl.position else 0.0
        dur_sec = tl.end_time.total_seconds() if tl and tl.end_time else 0.0

        track_key = f"{artist}||{title}"
        cover_bytes = self.state["cover_bytes"]
        accent = self.state["accent_hex"]

        if track_key != self._last_track_key and title:
            cover_bytes = b""
            try:
                if info and info.thumbnail:
                    stream = await info.thumbnail.open_read_async()
                    size = int(stream.size)
                    if 0 < size < 2_500_000:
                        buf = Buffer(size)
                        await stream.read_async(buf, size, InputStreamOptions.READ_AHEAD)
                        reader = DataReader.from_buffer(buf)
                        arr = bytearray(size)
                        reader.read_bytes(arr)
                        cover_bytes = bytes(arr)
                        accent = extract_dominant_hex(cover_bytes, "#38bdf8")
            except Exception:
                pass

            self._last_track_key = track_key
            threading.Thread(
                target=self._fetch_lyrics_bg,
                args=(track_key, artist, title),
                daemon=True,
            ).start()

        lyric_line, has_lyrics = self._pick_lyric_line(track_key, pos_sec)

        return {
            "active": bool(title),
            "playing": playing,
            "title": title,
            "artist": artist or source,
            "source": source,
            "position_sec": pos_sec,
            "duration_sec": dur_sec,
            "cover_bytes": cover_bytes,
            "accent_hex": accent,
            "lyric_line": lyric_line,
            "has_lyrics": has_lyrics,
        }

    def poll(self) -> dict:
        if HAS_WINRT_SMTC and os.name == "nt":
            try:
                res = asyncio.run(self._poll_winrt_once())
                if res:
                    self.state.update(res)
                else:
                    self.state["active"] = False
                return self.state
            except Exception:
                pass
        return self.state
