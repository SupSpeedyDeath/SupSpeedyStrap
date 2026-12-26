import os
import json
import time
import struct


class DiscordRPCClient:
    """
    Pure-Python Windows Named Pipe Discord Rich Presence (v4.0):
    - Uses user's own Discord Developer Portal Client ID (zero dead dummy IDs!)
    - Properly reads IPC handshake & SET_ACTIVITY responses to catch errors (Invalid Client ID, etc.)
    - Supports direct HTTPS game icon URLs for large_image
    - Reports exact live status for the Settings UI
    """

    def __init__(self, client_id: str = ""):
        self.client_id = (client_id or "").strip()
        self._pipe = None
        self._connected = False
        self._last_try = 0.0
        self._last_payload_key = ""
        self.status = {
            "connected": False,
            "code": "idle",
            "message": "Отключено",
            "user": "",
            "client_id": self.client_id,
        }

    def set_client_id(self, client_id: str):
        cid = (client_id or "").strip()
        if cid != self.client_id:
            self.close()
            self.client_id = cid
            self.status["client_id"] = cid
            self._last_try = 0.0

    def _send(self, opcode: int, payload: dict):
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self._pipe.write(struct.pack("<II", opcode, len(data)) + data)
        self._pipe.flush()

    def _read_packet(self):
        hdr = self._pipe.read(8)
        if not hdr or len(hdr) < 8:
            return None, None
        op, length = struct.unpack("<II", hdr)
        if length <= 0 or length > 262144:
            return op, None
        raw = b""
        while len(raw) < length:
            chunk = self._pipe.read(length - len(raw))
            if not chunk:
                break
            raw += chunk
        try:
            return op, json.loads(raw.decode("utf-8", errors="ignore"))
        except Exception:
            return op, None

    def connect(self, force: bool = False) -> bool:
        if os.name != "nt":
            self.status.update({"connected": False, "code": "unsupported", "message": "Только Windows"})
            return False
        if not self.client_id or not self.client_id.isdigit():
            self.status.update({
                "connected": False,
                "code": "no_client_id",
                "message": "Вставь свой Client ID из Discord Developer Portal",
            })
            return False
        if self._connected and self._pipe:
            return True

        now = time.time()
        if not force and (now - self._last_try < 8.0):
            return False
        self._last_try = now

        found_pipe = False
        for i in range(10):
            pipe_path = rf"\\.\pipe\discord-ipc-{i}"
            try:
                p = open(pipe_path, "r+b", buffering=0)
                found_pipe = True
                self._pipe = p
                self._send(0, {"v": 1, "client_id": self.client_id})
                op, resp = self._read_packet()
                if op == 2:  # CLOSE opcode -> usually 4000 Invalid Client ID
                    msg = (resp or {}).get("message", "Неверный Client ID")
                    code = (resp or {}).get("code", 4000)
                    self.close()
                    self.status.update({
                        "connected": False,
                        "code": "invalid_client_id",
                        "message": f"Discord отклонил Client ID ({code}: {msg})",
                    })
                    return False
                if isinstance(resp, dict) and resp.get("evt") == "READY":
                    u = (resp.get("data") or {}).get("user") or {}
                    uname = u.get("username") or ""
                    self._connected = True
                    self.status.update({
                        "connected": True,
                        "code": "connected",
                        "user": uname,
                        "message": f"Подключено к Discord{f' (@{uname})' if uname else ''}",
                    })
                    return True
                elif isinstance(resp, dict) and resp.get("evt") == "ERROR":
                    msg = (resp.get("data") or {}).get("message", "Ошибка IPC")
                    self.close()
                    self.status.update({"connected": False, "code": "error", "message": f"Ошибка Discord: {msg}"})
                    return False
                else:
                    self.close()
            except FileNotFoundError:
                continue
            except PermissionError:
                self.close()
                self.status.update({
                    "connected": False,
                    "code": "permission",
                    "message": "Нет доступа к Discord (проверь запуск от Админа)",
                })
                return False
            except Exception:
                self.close()

        if not found_pipe:
            self.status.update({
                "connected": False,
                "code": "not_running",
                "message": "Discord не запущен (десктоп-приложение не найдено)",
            })
        return False

    def update(self, details: str, state: str, start_ts: int = None, large_image: str = "", large_text: str = "SupSpeedyStrap v4.0", force: bool = False) -> bool:
        key = f"{self.client_id}|{details}|{state}|{start_ts}|{large_image}"
        if not force and key == self._last_payload_key and self._connected:
            return True
        if not self.connect(force=force):
            return False

        activity = {
            "details": (details or "SupSpeedyStrap")[:128],
            "state": (state or "В игре")[:128],
        }
        if large_image:
            activity["assets"] = {
                "large_image": large_image,
                "large_text": (large_text or "SupSpeedyStrap")[:128],
            }
        if start_ts:
            activity["timestamps"] = {"start": int(start_ts)}

        try:
            self._send(1, {
                "cmd": "SET_ACTIVITY",
                "args": {"pid": os.getpid(), "activity": activity},
                "nonce": str(int(time.time() * 1000)),
            })
            op, resp = self._read_packet()
            if op == 2 or (isinstance(resp, dict) and resp.get("evt") == "ERROR"):
                msg = ((resp or {}).get("data") or {}).get("message") or (resp or {}).get("message") or "Ошибка SET_ACTIVITY"
                self.status.update({"connected": False, "code": "error", "message": f"Ошибка RPC: {msg}"})
                self.close()
                return False
            self._last_payload_key = key
            self.status["connected"] = True
            self.status["code"] = "connected"
            return True
        except Exception as e:
            self.status.update({"connected": False, "code": "disconnected", "message": f"Связь с Discord прервана: {e}"})
            self.close()
            return False

    def clear(self):
        if not self._connected or not self._pipe:
            self.status.update({"connected": False, "code": "idle", "message": "Отключено"})
            return
        try:
            self._send(1, {
                "cmd": "SET_ACTIVITY",
                "args": {"pid": os.getpid(), "activity": None},
                "nonce": str(int(time.time() * 1000)),
            })
            self._read_packet()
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
