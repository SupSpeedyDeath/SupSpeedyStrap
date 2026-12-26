import os, json, time, struct

DISCORD_CLIENT_ID = "1248982341561712640"

class DiscordRPCClient:
    def __init__(self, client_id: str = DISCORD_CLIENT_ID):
        self.client_id = client_id
        self._pipe = None
        self._connected = False
        self._last_try = 0.0
        self._last_payload_key = ""

    def _send(self, opcode: int, payload: dict):
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self._pipe.write(struct.pack("<II", opcode, len(data)) + data)
        self._pipe.flush()

    def _read_once(self):
        hdr = self._pipe.read(8)
        if len(hdr) < 8: return None
        _op, length = struct.unpack("<II", hdr)
        return self._pipe.read(length) if 0 < length < 65536 else None

    def connect(self) -> bool:
        if os.name != "nt": return False
        if self._connected and self._pipe: return True
        now = time.time()
        if now - self._last_try < 12.0: return False
        self._last_try = now
        for i in range(10):
            try:
                p = open(rf"\\.\pipe\discord-ipc-{i}", "r+b", buffering=0)
                self._pipe = p
                self._send(0, {"v": 1, "client_id": self.client_id})
                self._read_once()
                self._connected = True
                return True
            except Exception:
                self.close()
        return False

    def update(self, details: str, state: str, start_ts: int = None):
        key = f"{details}|{state}|{start_ts}"
        if key == self._last_payload_key or not self.connect(): return
        activity = {"details": details[:120], "state": state[:120], "assets": {"large_image": "roblox", "large_text": "SupSpeedyStrap v3.0"}}
        if start_ts: activity["timestamps"] = {"start": int(start_ts)}
        try:
            self._send(1, {"cmd": "SET_ACTIVITY", "args": {"pid": os.getpid(), "activity": activity}, "nonce": str(int(time.time() * 1000))})
            self._last_payload_key = key
        except Exception:
            self.close()

    def clear(self):
        if not self._connected or not self._pipe: return
        try:
            self._send(1, {"cmd": "SET_ACTIVITY", "args": {"pid": os.getpid(), "activity": None}, "nonce": str(int(time.time() * 1000))})
            self._last_payload_key = ""
        except Exception:
            self.close()

    def close(self):
        self._connected = False
        self._last_payload_key = ""
        if self._pipe:
            try: self._pipe.close()
            except Exception: pass
            self._pipe = None
