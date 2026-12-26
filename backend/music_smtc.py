import os, re, io, json, time, asyncio, threading, urllib.request, urllib.parse
try:
    from PIL import Image
except Exception:
    Image = None
try:
    from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager as MediaManager
    from winrt.windows.storage.streams import DataReader, Buffer, InputStreamOptions
    HAS_WINRT_SMTC = True
except Exception:
    HAS_WINRT_SMTC = False

def parse_lrc(lrc_text: str) -> list:
    lines = []
    if not lrc_text: return lines
    pat = re.compile(r"\[(\d+):(\d+(?:\.\d+)?)\](.*)")
    for raw in lrc_text.splitlines():
        m = pat.match(raw.strip())
        if m:
            text = m.group(3).strip()
            if text: lines.append((int(m.group(1)) * 60.0 + float(m.group(2)), text))
    lines.sort(key=lambda x: x[0])
    return lines

def extract_dominant_hex(img_bytes: bytes, fallback: str = "#9b7bff") -> str:
    if not Image or not img_bytes: return fallback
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
    def __init__(self):
        self.state = {
            "active": False, "playing": False, "title": "", "artist": "", "source": "",
            "position_sec": 0.0, "duration_sec": 0.0, "last_poll_ts": 0.0,
            "cover_bytes": b"", "accent_hex": "#9b7bff",
            "lyric_prev": "", "lyric_curr": "", "lyric_next": "", "has_lyrics": False,
        }
        self._last_track_key = ""
        self._lyrics_cache = {}
        self._lock = threading.Lock()
        self._cmd_queue = []

    def send_command(self, cmd: str):
        with self._lock:
            self._cmd_queue.append(cmd)

    def get_live_position(self) -> float:
        pos = float(self.state.get("position_sec", 0.0))
        dur = float(self.state.get("duration_sec", 0.0))
        if self.state.get("playing") and self.state.get("last_poll_ts", 0.0) > 0:
            pos += max(0.0, min(time.time() - float(self.state["last_poll_ts"]), 2.5))
        if dur > 0: pos = min(pos, dur)
        return max(0.0, pos)

    def get_live_lyrics_triplet(self) -> tuple:
        if not self._last_track_key:
            return ("", "", "", False)
        return self._pick_lyrics_triplet(self._last_track_key, self.get_live_position())

    def _fetch_lyrics_bg(self, track_key: str, artist: str, title: str):
        if track_key in self._lyrics_cache: return
        try:
            url = f"https://lrclib.net/api/get?artist_name={urllib.parse.quote(artist or '')}&track_name={urllib.parse.quote(title or '')}"
            req = urllib.request.Request(url, headers={"User-Agent": "SupSpeedyStrap/3.0"})
            with urllib.request.urlopen(req, timeout=4.5) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            self._lyrics_cache[track_key] = (
                parse_lrc(data.get("syncedLyrics") or ""),
                [ln.strip() for ln in (data.get("plainLyrics") or "").splitlines() if ln.strip()],
            )
            return
        except Exception:
            pass
        try:
            url = f"https://lrclib.net/api/search?q={urllib.parse.quote(f'{artist} {title}'.strip())}"
            req = urllib.request.Request(url, headers={"User-Agent": "SupSpeedyStrap/3.0"})
            with urllib.request.urlopen(req, timeout=4.5) as resp:
                arr = json.loads(resp.read().decode("utf-8"))
            if isinstance(arr, list) and arr:
                best = next((x for x in arr if x.get("syncedLyrics")), arr[0])
                self._lyrics_cache[track_key] = (
                    parse_lrc(best.get("syncedLyrics") or ""),
                    [ln.strip() for ln in (best.get("plainLyrics") or "").splitlines() if ln.strip()],
                )
                return
        except Exception:
            pass
        self._lyrics_cache[track_key] = ([], [])

    def _pick_lyrics_triplet(self, track_key: str, pos_sec: float) -> tuple:
        entry = self._lyrics_cache.get(track_key)
        if not entry: return ("", "", "", False)
        synced, plain = entry
        if synced:
            idx = 0
            for i, (ts, _txt) in enumerate(synced):
                if ts <= pos_sec + 0.35: idx = i
                else: break
            return (synced[idx - 1][1] if idx > 0 else "", synced[idx][1], synced[idx + 1][1] if idx + 1 < len(synced) else "", True)
        if plain:
            idx = int(pos_sec // 4) % len(plain)
            return (plain[idx - 1] if idx > 0 else "", plain[idx], plain[idx + 1] if idx + 1 < len(plain) else "", True)
        return ("", "", "", False)

    async def _poll_winrt_once(self):
        mgr = await MediaManager.request_async()
        session = mgr.get_current_session()
        if not session: return None
        with self._lock:
            cmds = list(self._cmd_queue)
            self._cmd_queue.clear()
        for c in cmds:
            try:
                if c == "toggle": await session.try_toggle_play_pause_async()
                elif c == "next": await session.try_skip_next_async()
                elif c == "prev": await session.try_skip_previous_async()
            except Exception:
                pass
        info = await session.try_get_media_properties_async()
        pb = session.get_playback_info()
        tl = session.get_timeline_properties()
        title = (info.title or "").strip() if info else ""
        artist = (info.artist or "").strip() if info else ""
        src_app = (session.source_app_user_model_id or "").lower()
        if "spotify" in src_app: source = "Spotify"
        elif "yandex" in src_app: source = "Яндекс Музыка"
        elif "zen" in src_app or "firefox" in src_app: source = "Zen Browser"
        elif "chrome" in src_app or "edge" in src_app: source = "Browser"
        else: source = "Media"
        playing = int(pb.playback_status) == 4 if pb else False
        pos_sec = tl.position.total_seconds() if tl and tl.position else 0.0
        dur_sec = tl.end_time.total_seconds() if tl and tl.end_time else 0.0
        track_key = f"{artist}||{title}"
        cover_bytes, accent = self.state["cover_bytes"], self.state["accent_hex"]

        if track_key != self._last_track_key and title:
            cover_bytes = b""
            try:
                if info and info.thumbnail:
                    stream = await info.thumbnail.open_read_async()
                    size = int(stream.size)
                    if 0 < size < 3_000_000:
                        buf = Buffer(size)
                        await stream.read_async(buf, size, InputStreamOptions.READ_AHEAD)
                        reader = DataReader.from_buffer(buf)
                        arr = bytearray(size)
                        reader.read_bytes(arr)
                        cover_bytes = bytes(arr)
                        accent = extract_dominant_hex(cover_bytes, "#9b7bff")
            except Exception:
                pass
            self._last_track_key = track_key
            threading.Thread(target=self._fetch_lyrics_bg, args=(track_key, artist, title), daemon=True).start()

        prev_l, curr_l, next_l, has_l = self._pick_lyrics_triplet(track_key, pos_sec)
        return {
            "active": bool(title), "playing": playing, "title": title, "artist": artist or source, "source": source,
            "position_sec": pos_sec, "duration_sec": dur_sec, "last_poll_ts": time.time(),
            "cover_bytes": cover_bytes, "accent_hex": accent,
            "lyric_prev": prev_l, "lyric_curr": curr_l, "lyric_next": next_l, "has_lyrics": has_l,
        }

    def poll(self) -> dict:
        if HAS_WINRT_SMTC and os.name == "nt":
            try:
                res = asyncio.run(self._poll_winrt_once())
                if res: self.state.update(res)
                else: self.state["active"] = False
                return self.state
            except Exception:
                pass
        return self.state
