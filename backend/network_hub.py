import os
import re
import json
import time
import datetime
import urllib.request
from pathlib import Path
from .config import get_data_dir


def _http_get_json(url: str, timeout: float = 4.5):
    req = urllib.request.Request(url, headers={"User-Agent": "SupSpeedyStrap/4.0", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="ignore"))


def _http_get_bytes(url: str, timeout: float = 4.0) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "SupSpeedyStrap/4.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


class RobloxNetworkHub:
    RE_LINE_TS = re.compile(r"^(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(?:\.\d+)?Z")
    RE_PLACE_JOB = re.compile(r"Joining game '([0-9a-fA-F\-]{36})' place (\d+) at ([0-9\.]+)", re.IGNORECASE)
    RE_UDMUX = re.compile(r"UDMUX Address = ([0-9\.]+)", re.IGNORECASE)
    RE_PRIVATE = re.compile(r"PrivateServer|accessCode|VIPServer|ReservedServer", re.IGNORECASE)
    RE_LEAVE = re.compile(
        r"NetworkClient:Remove|leaveGame|Disconnect from|Connection lost|ErrorCode\s*[:=]\s*(\d+)|ClientReplicator::Destroy|Shutting down",
        re.IGNORECASE,
    )
    RE_DISCONNECT_CODE = re.compile(r"ErrorCode\s*[:=]\s*(\d+)|Disconnected.*code\s*(\d+)", re.IGNORECASE)

    def __init__(self):
        self._ip_cache = {}
        self._place_meta_cache = {}
        self._cache_dir = get_data_dir() / "cache"
        self._cache_dir.mkdir(parents=True, exist_ok=True)
        self.current = self._empty_state()
        self._last_log_file = ""
        self._last_log_pos = 0

    def _empty_state(self) -> dict:
        return {
            "in_game": False,
            "place_id": 0,
            "job_id": "",
            "server_ip": "",
            "game_name": "",
            "game_icon_url": "",
            "game_icon_path": "",
            "server_type": "public",  # public | private | reserved
            "country": "",
            "country_code": "",
            "region_name": "",
            "city": "",
            "region_label": "Не в игре",
            "full_location": "",
            "flag_path": "",
            "joined_ts": 0.0,
            "server_uptime_sec": -1,
            "last_disconnect_code": 0,
            "last_disconnect_ts": 0.0,
        }

    def mark_not_in_game(self):
        if self.current.get("in_game"):
            self.current["in_game"] = False
            self.current["joined_ts"] = 0.0
            self.current["region_label"] = "Не в игре"

    def _get_latest_log(self):
        if os.name != "nt":
            return None
        local = os.environ.get("LOCALAPPDATA")
        if not local:
            return None
        log_dir = Path(local) / "Roblox" / "logs"
        if not log_dir.exists():
            return None
        logs = sorted((p for p in log_dir.glob("*.log") if p.is_file()), key=lambda p: p.stat().st_mtime, reverse=True)
        return logs[0] if logs else None

    def _parse_log_line_ts(self, line: str) -> float:
        m = self.RE_LINE_TS.match(line.strip())
        if m:
            try:
                dt = datetime.datetime.strptime(m.group(1), "%Y-%m-%dT%H:%M:%S").replace(tzinfo=datetime.timezone.utc)
                return dt.timestamp()
            except Exception:
                pass
        return time.time()

    def _ensure_flag_png(self, cc: str) -> str:
        code = (cc or "").strip().lower()
        if len(code) != 2 or not code.isalpha():
            return ""
        fpath = self._cache_dir / f"flag_{code}.png"
        if fpath.exists() and fpath.stat().st_size > 100:
            return str(fpath)
        try:
            data = _http_get_bytes(f"https://flagcdn.com/w40/{code}.png", timeout=3.5)
            if data and len(data) > 100:
                fpath.write_bytes(data)
                return str(fpath)
        except Exception:
            pass
        return ""

    def resolve_ip_region(self, ip: str) -> dict:
        if not ip or ip.startswith("127.") or ip.startswith("192.168."):
            return {
                "country": "", "country_code": "", "region_name": "", "city": "",
                "region_label": "Local", "full_location": "Localhost", "flag_path": "",
            }
        if ip in self._ip_cache:
            return self._ip_cache[ip]
        try:
            data = _http_get_json(f"http://ip-api.com/json/{ip}?fields=status,country,countryCode,regionName,city", timeout=3.5)
            if data.get("status") == "success":
                cc = data.get("countryCode", "")
                city = data.get("city", "")
                reg = data.get("regionName", "")
                country = data.get("country", "")
                parts = []
                for p in (city, reg, country):
                    if p and p not in parts:
                        parts.append(p)
                full_loc = ", ".join(parts) or ip
                lbl = f"{city} ({cc})" if city and cc else (country or cc or ip)
                flag_path = self._ensure_flag_png(cc)
                res = {
                    "country": country, "country_code": cc, "region_name": reg, "city": city,
                    "region_label": lbl, "full_location": full_loc, "flag_path": flag_path,
                }
                self._ip_cache[ip] = res
                return res
        except Exception:
            pass
        return {
            "country": "", "country_code": "", "region_name": "", "city": "",
            "region_label": ip, "full_location": ip, "flag_path": "",
        }

    def fetch_place_meta(self, place_id: int) -> dict:
        if not place_id:
            return {"name": "", "icon_url": "", "icon_path": ""}
        if place_id in self._place_meta_cache:
            return self._place_meta_cache[place_id]
        name = f"Place {place_id}"
        icon_url = ""
        icon_path = ""
        try:
            uid = _http_get_json(f"https://apis.roblox.com/universes/v1/places/{place_id}/universe", timeout=3.5).get("universeId")
            if uid:
                arr = _http_get_json(f"https://games.roblox.com/v1/games?universeIds={uid}", timeout=3.5).get("data") or []
                if arr and arr[0].get("name"):
                    name = arr[0]["name"]
                th = _http_get_json(f"https://thumbnails.roblox.com/v1/games/icons?universeIds={uid}&returnPolicy=PlaceHolder&size=150x150&format=Png&isCircular=false", timeout=3.5)
                icon_url = ((th.get("data") or [{}])[0]).get("imageUrl", "")
                if icon_url:
                    ipth = self._cache_dir / f"place_{place_id}.png"
                    if not ipth.exists() or ipth.stat().st_size < 100:
                        raw = _http_get_bytes(icon_url, timeout=4.0)
                        if raw:
                            ipth.write_bytes(raw)
                    if ipth.exists():
                        icon_path = str(ipth)
        except Exception:
            pass
        meta = {"name": name, "icon_url": icon_url, "icon_path": icon_path}
        self._place_meta_cache[place_id] = meta
        return meta

    def fetch_server_uptime_sec(self, place_id: int, job_id: str) -> int:
        """Best-effort server uptime query via public RoValra API (returns -1 if unavailable)."""
        if not place_id or not job_id:
            return -1
        try:
            data = _http_get_json(f"https://apis.rovalra.com/v1/server_details?place_id={int(place_id)}&server_ids={job_id}", timeout=2.5)
            if isinstance(data, dict):
                servers = data.get("servers") or data.get("data") or []
                if isinstance(servers, list) and servers:
                    first = servers[0]
                    for k in ("uptime", "uptime_seconds", "age_seconds"):
                        if first.get(k) is not None:
                            return max(0, int(first[k]))
                    created = first.get("first_seen") or first.get("created_at")
                    if isinstance(created, (int, float)) and created > 1_600_000_000:
                        return max(0, int(time.time() - created))
        except Exception:
            pass
        return -1

    def poll_log(self, roblox_running: bool = True) -> tuple:
        """
        Tails the latest Roblox log line-by-line so Join -> Leave order is exact!
        Returns (changed_server: bool, disconnect_code: int, current_state: dict).
        """
        if not roblox_running:
            self.mark_not_in_game()
            return (False, 0, self.current)

        log_path = self._get_latest_log()
        if not log_path:
            return (False, 0, self.current)

        changed_server = False
        disconnect_code = 0

        try:
            lp_str, size = str(log_path), log_path.stat().st_size
            if lp_str != self._last_log_file:
                self._last_log_file = lp_str
                self._last_log_pos = max(0, size - 196608)
                self.mark_not_in_game()
            if size < self._last_log_pos:
                self._last_log_pos = 0

            with open(log_path, "r", encoding="utf-8", errors="ignore") as f:
                f.seek(self._last_log_pos)
                chunk = f.read()
                self._last_log_pos = f.tell()

            if chunk:
                pending_server_type = self.current.get("server_type", "public")
                for line in chunk.splitlines():
                    if self.RE_PRIVATE.search(line):
                        pending_server_type = "reserved" if "reserved" in line.lower() else "private"

                    mj = self.RE_PLACE_JOB.search(line)
                    if mj:
                        job_id, place_id, ip = mj.group(1), int(mj.group(2)), mj.group(3)
                        join_ts = self._parse_log_line_ts(line)
                        if job_id != self.current["job_id"] or place_id != self.current["place_id"] or not self.current["in_game"]:
                            changed_server = True
                            meta = self.fetch_place_meta(place_id)
                            geo = self.resolve_ip_region(ip)
                            uptime = self.fetch_server_uptime_sec(place_id, job_id)
                            self.current.update({
                                "in_game": True,
                                "place_id": place_id,
                                "job_id": job_id,
                                "server_ip": ip,
                                "game_name": meta["name"],
                                "game_icon_url": meta["icon_url"],
                                "game_icon_path": meta["icon_path"],
                                "server_type": pending_server_type,
                                "joined_ts": join_ts,
                                "server_uptime_sec": uptime,
                            })
                            self.current.update(geo)
                        pending_server_type = "public"
                        continue

                    mu = self.RE_UDMUX.search(line)
                    if mu:
                        ip = mu.group(1)
                        if ip and ip != self.current["server_ip"]:
                            self.current["server_ip"] = ip
                            self.current.update(self.resolve_ip_region(ip))
                        continue

                    if self.RE_LEAVE.search(line):
                        self.mark_not_in_game()
                        md = self.RE_DISCONNECT_CODE.search(line)
                        if md:
                            try:
                                disconnect_code = int(md.group(1) or md.group(2) or "277")
                            except Exception:
                                disconnect_code = 277
                            self.current["last_disconnect_code"] = disconnect_code
                            self.current["last_disconnect_ts"] = time.time()
        except Exception:
            pass

        return (changed_server, disconnect_code, self.current)

    def get_invite_links(self, place_id: int = None, job_id: str = None) -> dict:
        pid = place_id or self.current.get("place_id", 0)
        jid = job_id if job_id is not None else self.current.get("job_id", "")
        if not pid:
            return {"ok": False, "error": "Нет активного сервера Roblox."}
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
