"""Minimal OBS Studio WebSocket v5 client (record/stream pill)."""
from __future__ import annotations

import base64
import hashlib
import json
import queue
import threading
import time
import uuid


def obs_auth(password: str, salt: str, challenge: str) -> str:
    secret = base64.b64encode(
        hashlib.sha256((password + salt).encode("utf-8")).digest()).decode("ascii")
    return base64.b64encode(
        hashlib.sha256((secret + challenge).encode("utf-8")).digest()).decode("ascii")


class OBSClient:
    """Background OBS WebSocket client.

    ``on_event(state)`` is called whenever connection/recording/streaming/scene
    state changes.  Callbacks run on the client thread; GUI code should emit a
    Qt signal from them.
    """

    def __init__(self, host: str = "127.0.0.1", port: int = 4455,
                 password: str = "", on_event=None):
        self.host = host or "127.0.0.1"
        self.port = int(port or 4455)
        self.password = password or ""
        self.on_event = on_event
        self.state = {
            "connected": False,
            "recording": False,
            "streaming": False,
            "record_started_at": 0.0,
            "stream_started_at": 0.0,
            "scene": "",
            "error": "",
        }
        self._ws = None
        self._stop = threading.Event()
        self._thread = None
        self._send_q: queue.Queue = queue.Queue()
        self._identified = threading.Event()
        self._lock = threading.Lock()

    # -- state helpers --
    def _emit(self):
        if self.on_event is not None:
            try:
                self.on_event(dict(self.state))
            except Exception:
                pass

    def _update(self, **kwargs):
        with self._lock:
            self.state.update(kwargs)
        self._emit()

    # -- lifecycle --
    def start(self):
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()
        self._identified.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        ws = self._ws
        if ws is not None:
            try:
                ws.close()
            except Exception:
                pass
        if self._thread is not None:
            try:
                self._thread.join(timeout=2.5)
            except Exception:
                pass
        self._thread = None
        self._ws = None
        self._update(connected=False, recording=False, streaming=False, error="")

    def send_request(self, request_type: str, request_data: dict | None = None) -> str:
        request_id = uuid.uuid4().hex[:16]
        payload = {"op": 6, "d": {"requestType": request_type, "requestId": request_id}}
        if request_data:
            payload["d"]["requestData"] = request_data
        if self._identified.is_set():
            self._send_q.put(payload)
        return request_id

    def start_record(self):
        return self.send_request("StartRecord")

    def stop_record(self):
        return self.send_request("StopRecord")

    def start_stream(self):
        return self.send_request("StartStream")

    def stop_stream(self):
        return self.send_request("StopStream")

    # -- internals --
    def _run(self):
        try:
            import websocket
        except Exception as exc:
            self._update(connected=False, error=f"websocket-client missing: {exc}")
            return
        url = f"ws://{self.host}:{self.port}"
        try:
            ws = websocket.create_connection(url, timeout=2.0, suppress_origin=True)
        except Exception as exc:
            self._update(connected=False, error=f"OBS not reachable: {exc}")
            return
        self._ws = ws
        try:
            ws.settimeout(0.4)
            while not self._stop.is_set():
                try:
                    raw = ws.recv()
                except Exception as exc:
                    name = type(exc).__name__.lower()
                    if "timeout" in name:
                        raw = ""
                    else:
                        if not self._stop.is_set():
                            self._update(connected=False, error=str(exc) or "disconnected")
                        break
                if raw:
                    try:
                        self._handle(json.loads(raw))
                    except Exception:
                        pass
                # flush outgoing requests
                while True:
                    try:
                        msg = self._send_q.get_nowait()
                    except queue.Empty:
                        break
                    try:
                        ws.send(json.dumps(msg))
                    except Exception:
                        pass
        finally:
            try:
                ws.close()
            except Exception:
                pass
            self._ws = None
            if not self._stop.is_set():
                self._update(connected=False)

    def _handle(self, msg: dict):
        op = msg.get("op")
        data = msg.get("d") or {}
        if op == 0:  # Hello
            auth = data.get("authentication")
            identify = {"rpcVersion": 1, "eventSubscriptions": 0x7FF}
            if isinstance(auth, dict):
                identify["authentication"] = obs_auth(
                    self.password, auth.get("salt", ""), auth.get("challenge", ""))
            try:
                self._ws.send(json.dumps({"op": 1, "d": identify}))
            except Exception as exc:
                self._update(error=str(exc))
        elif op == 2:  # Identified
            self._identified.set()
            self._update(connected=True, error="")
            self.send_request("GetRecordStatus")
            self.send_request("GetStreamStatus")
            self.send_request("GetCurrentProgramScene")
        elif op == 5:  # Event
            event = data.get("eventType")
            ed = data.get("eventData") or {}
            if event == "RecordStateChanged":
                active = bool(ed.get("outputActive"))
                self._update(recording=active,
                             record_started_at=time.time() if active else 0.0)
            elif event == "StreamStateChanged":
                active = bool(ed.get("outputActive"))
                self._update(streaming=active,
                             stream_started_at=time.time() if active else 0.0)
            elif event in ("CurrentProgramSceneChanged", "CurrentProgramSceneNameChanged"):
                self._update(scene=str(ed.get("sceneName") or ""))
        elif op == 7:  # RequestResponse
            rd = data.get("responseData") or {}
            rtype = data.get("requestType")
            if rtype == "GetRecordStatus":
                active = bool(rd.get("outputActive"))
                self._update(recording=active,
                             record_started_at=time.time() if active else 0.0)
            elif rtype == "GetStreamStatus":
                active = bool(rd.get("outputActive"))
                self._update(streaming=active,
                             stream_started_at=time.time() if active else 0.0)
            elif rtype == "GetCurrentProgramScene":
                self._update(scene=str(rd.get("currentProgramSceneName") or ""))


__all__ = ["OBSClient", "obs_auth"]
