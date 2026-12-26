import os, re, json, time, urllib.request
from pathlib import Path

def _http_get_json(url: str, timeout: float = 4.5):
    req = urllib.request.Request(url, headers={"User-Agent": "SupSpeedyStrap/3.0", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="ignore"))

class RobloxNetworkHub:
    RE_PLACE_JOB = re.compile(r"Joining game '([0-9a-fA-F\-]{36})' place (\d+) at ([0-9\.]+)", re.IGNORECASE)
    RE_UDMUX = re.compile(r"UDMUX Address = ([0-9\.]+)", re.IGNORECASE)
    RE_DISCONNECT = re.compile(r"ErrorCode\s*[:=]\s*(\d+)|Connection lost|Disconnected.*code\s*(\d+)", re.IGNORECASE)

    def __init__(self):
        self._ip_cache = {}
        self._place_name_cache = {}
        self.current = {
            "in_game": False, "place_id": 0, "job_id": "", "server_ip": "",
            "game_name": "", "country": "", "country_code": "", "city": "",
            "region_label": "Не в игре", "joined_ts": 0.0,
            "last_disconnect_code": 0, "last_disconnect_ts": 0.0,
        }
        self._last_log_file = ""
        self._last_log_pos = 0

    def _get_latest_log(self):
        if os.name != "nt": return None
        local = os.environ.get("LOCALAPPDATA")
        if not local: return None
        log_dir = Path(local) / "Roblox" / "logs"
        if not log_dir.exists(): return None
        logs = sorted((p for p in log_dir.glob("*.log") if p.is_file()), key=lambda p: p.stat().st_mtime, reverse=True)
        return logs[0] if logs else None

    def resolve_ip_region(self, ip: str) -> dict:
        if not ip or ip.startswith("127.") or ip.startswith("192.168."):
            return {"country": "", "country_code": "", "city": "", "region_label": "Local"}
        if ip in self._ip_cache: return self._ip_cache[ip]
        try:
            data = _http_get_json(f"http://ip-api.com/json/{ip}?fields=status,country,countryCode,city,isp&lang=ru", timeout=3.5)
            if data.get("status") == "success":
                cc, city, country = data.get("countryCode", ""), data.get("city", ""), data.get("country", "")
                lbl = f"{city} ({cc})" if city and cc else (country or cc or ip)
                res = {"country": country, "country_code": cc, "city": city, "region_label": lbl}
                self._ip_cache[ip] = res
                return res
        except Exception:
            pass
        return {"country": "", "country_code": "", "city": "", "region_label": ip}

    def fetch_game_name(self, place_id: int) -> str:
        if not place_id: return ""
        if place_id in self._place_name_cache: return self._place_name_cache[place_id]
        try:
            uid = _http_get_json(f"https://apis.roblox.com/universes/v1/places/{place_id}/universe", timeout=3.5).get("universeId")
            if uid:
                arr = _http_get_json(f"https://games.roblox.com/v1/games?universeIds={uid}", timeout=3.5).get("data") or []
                if arr:
                    name = arr[0].get("name") or f"Place {place_id}"
                    self._place_name_cache[place_id] = name
                    return name
        except Exception:
            pass
        return f"Place {place_id}"

    def poll_log(self) -> tuple:
        log_path = self._get_latest_log()
        if not log_path: return (False, 0, self.current)
        changed_server, disconnect_code = False, 0
        try:
            lp_str, size = str(log_path), log_path.stat().st_size
            if lp_str != self._last_log_file:
                self._last_log_file = lp_str
                self._last_log_pos = max(0, size - 131072)
            if size < self._last_log_pos: self._last_log_pos = 0
            with open(log_path, "r", encoding="utf-8", errors="ignore") as f:
                f.seek(self._last_log_pos)
                chunk = f.read()
                self._last_log_pos = f.tell()
            if chunk:
                for m in self.RE_PLACE_JOB.finditer(chunk):
                    job_id, place_id, ip = m.group(1), int(m.group(2)), m.group(3)
                    if job_id != self.current["job_id"] or place_id != self.current["place_id"]:
                        changed_server = True
                        self.current.update({
                            "in_game": True, "place_id": place_id, "job_id": job_id,
                            "server_ip": ip, "joined_ts": time.time(),
                            "game_name": self.fetch_game_name(place_id),
                        })
                        self.current.update(self.resolve_ip_region(ip))
                for m in self.RE_UDMUX.finditer(chunk):
                    ip = m.group(1)
                    if ip and ip != self.current["server_ip"]:
                        self.current["server_ip"] = ip
                        self.current.update(self.resolve_ip_region(ip))
                for m in self.RE_DISCONNECT.finditer(chunk):
                    try: disconnect_code = int(m.group(1) or m.group(2) or "277")
                    except Exception: disconnect_code = 277
                    self.current["last_disconnect_code"] = disconnect_code
                    self.current["last_disconnect_ts"] = time.time()
        except Exception:
            pass
        return (changed_server, disconnect_code, self.current)

    def get_invite_links(self, place_id: int = None, job_id: str = None) -> dict:
        pid = place_id or self.current.get("place_id", 0)
        jid = job_id if job_id is not None else self.current.get("job_id", "")
        if not pid: return {"ok": False, "error": "Нет активного сервера Roblox."}
        deep = f"roblox://experiences/start?placeId={pid}" + (f"&gameInstanceId={jid}" if jid else "")
        web = f"https://www.roblox.com/games/start?placeId={pid}" + (f"&gameInstanceId={jid}" if jid else "")
        return {"ok": True, "place_id": pid, "job_id": jid, "deeplink": deep, "web_url": web}

    def find_servers(self, place_id: int, sort_order: str = "Asc", limit: int = 25) -> dict:
        try:
            pid = int(place_id)
            url = f"https://games.roblox.com/v1/games/{pid}/servers/Public?sortOrder={sort_order}&limit={limit}&excludeFullGames=true"
            data = _http_get_json(url, timeout=5.0)
            servers = [{
                "id": s.get("id", ""), "playing": int(s.get("playing", 0)),
                "maxPlayers": int(s.get("maxPlayers", 0)), "ping": int(s.get("ping", 0) or 0),
                "fps": round(float(s.get("fps", 60.0) or 60.0), 1),
            } for s in (data.get("data") or [])]
            return {"ok": True, "place_id": pid, "servers": servers}
        except Exception as e:
            return {"ok": False, "error": f"Не удалось загрузить серверы: {e}", "servers": []}
