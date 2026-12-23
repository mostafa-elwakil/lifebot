"""Local HTTP API for live tiles, notifications, reminders and Rakez state.

Endpoints (JSON):
    GET    /health
    GET    /tiles                      -> {"tiles": [...]}
    POST   /tiles                      {"id", "title", "text"?, "color"?, "seconds"?}
    DELETE /tiles[/<id>]               clear all or one tile
    GET    /notifications              -> {"notifications": [...]}
    POST   /notify                     {"title", "body"?, "kind"?}
    DELETE /notifications              clear all
    GET    /reminders                  -> {"reminders": [...]}
    POST   /reminders                  {"text", "minutes"? | "when"?, "repeat"?}
    DELETE /reminders/<id>
    GET    /rakez/state                -> bridge snapshot
    POST   /rakez/tasks                {"title", "category"?}
    POST   /rakez/tasks/<id>/toggle    {"completed"?: bool}
    POST   /rakez/timer                {"action": "start"|"pause"|"toggle"|"reset"|"skip"}
    POST   /hud                        {"kind": "volume"|"brightness"|"battery", "value": 0-100}

Auth: optional ``NOTCH_API_TOKEN`` env var -> ``Authorization: Bearer <token>``.
"""
from __future__ import annotations

import hmac
import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlparse

from . import live, reminders

DEFAULT_PORT = 8773
MAX_BODY = 128 * 1024
APP_VERSION = "0.1.0"


def _expected_token() -> str:
    return (os.getenv("NOTCH_API_TOKEN", "") or "").strip()


class _ApiHandler(BaseHTTPRequestHandler):
    server_version = "RakezNotchAPI/0.1"

    def log_message(self, *args):
        pass

    @property
    def api(self) -> "NotchApiServer":
        return self.server.notch_api  # type: ignore[attr-defined]

    def _send(self, code: int, obj: dict):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _authorized(self) -> bool:
        expected = _expected_token()
        if not expected:
            return True
        got = self.headers.get("Authorization", "")
        return hmac.compare_digest(got, f"Bearer {expected}")

    def _read_json(self) -> dict:
        try:
            length = min(int(self.headers.get("Content-Length") or 0), MAX_BODY)
        except ValueError:
            length = 0
        if length <= 0:
            return {}
        try:
            raw = self.rfile.read(length).decode("utf-8") or "{}"
            data = json.loads(raw)
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def _parts(self) -> list[str]:
        return [unquote(p) for p in urlparse(self.path).path.split("/") if p]

    # -- routing --
    def do_GET(self):
        if not self._authorized():
            self._send(401, {"error": "unauthorized"})
            return
        parts = self._parts()
        api = self.api
        if parts == ["health"] or parts == []:
            self._send(200, {"ok": True, "app": "Rakez Notch", "version": APP_VERSION})
            return
        if parts == ["tiles"]:
            self._send(200, {"tiles": live.active_tiles(api.data_dir)})
            return
        if parts == ["notifications"]:
            self._send(200, {"notifications": live.read_notifications(api.data_dir)})
            return
        if parts == ["reminders"]:
            items = reminders.load_reminders(api.data_dir)
            for item in items:
                item["due"] = (not item.get("done")
                               and max(float(item.get("when", 0)),
                                       float(item.get("snoozed_until", 0))) <= time.time())
            self._send(200, {"reminders": items})
            return
        if parts == ["rakez", "state"]:
            if api.bridge is None:
                self._send(200, {"ok": False, "error": "Rakez bridge unavailable"})
            else:
                snap = api.bridge.snapshot()
                snap["ok"] = True
                self._send(200, snap)
            return
        self._send(404, {"error": "not found"})

    def do_HEAD(self):
        self.do_GET()

    def do_POST(self):
        if not self._authorized():
            self._send(401, {"error": "unauthorized"})
            return
        parts = self._parts()
        api = self.api
        data = self._read_json()
        if parts == ["tiles"]:
            try:
                entry = live.publish_tile(
                    api.data_dir,
                    str(data.get("id") or ""),
                    str(data.get("title") or ""),
                    str(data.get("text") or ""),
                    str(data.get("color") or "#7aa2f7"),
                    int(data.get("seconds") or 3600),
                )
            except Exception as exc:
                self._send(400, {"error": str(exc)})
                return
            api.changed("tiles")
            self._send(201, {"ok": True, "tile": entry})
            return
        if parts == ["notify"]:
            title = str(data.get("title") or "").strip()
            if not title:
                self._send(400, {"error": "title is required"})
                return
            kind = str(data.get("kind") or "info")
            entry = live.add_notification(api.data_dir, title, str(data.get("body") or ""),
                                          kind=kind, source=str(data.get("source") or "api"))
            api.changed("notifications", entry)
            self._send(201, {"ok": True, "notification": entry})
            return
        if parts == ["reminders"]:
            try:
                entry = reminders.add_reminder(
                    api.data_dir,
                    str(data.get("text") or ""),
                    when=data.get("when"),
                    repeat=str(data.get("repeat") or "once"),
                    minutes_from_now=data.get("minutes"),
                )
            except Exception as exc:
                self._send(400, {"error": str(exc)})
                return
            api.changed("reminders")
            self._send(201, {"ok": True, "reminder": entry})
            return
        if parts == ["rakez", "tasks"] and len(parts) == 2:
            if api.bridge is None:
                self._send(503, {"error": "Rakez bridge unavailable"})
                return
            try:
                todo = api.bridge.add_task(str(data.get("title") or ""),
                                           str(data.get("category") or "Deep Work"))
            except Exception as exc:
                self._send(400, {"error": str(exc)})
                return
            api.changed("rakez")
            self._send(201, {"ok": True, "task": todo})
            return
        if (len(parts) == 4 and parts[:2] == ["rakez", "tasks"]
                and parts[3] == "toggle"):
            if api.bridge is None:
                self._send(503, {"error": "Rakez bridge unavailable"})
                return
            completed = data.get("completed")
            if completed is None:
                todo = api.bridge.storage.get_todo(parts[2])
                completed = not bool(todo and todo.get("completed"))
            ok = api.bridge.toggle_task(parts[2], bool(completed))
            api.changed("rakez")
            self._send(200 if ok else 404, {"ok": ok})
            return
        if parts == ["rakez", "timer"]:
            if api.bridge is None:
                self._send(503, {"error": "Rakez bridge unavailable"})
                return
            action = str(data.get("action") or "")
            timer = api.bridge.timer
            if action == "start":
                timer.start()
            elif action == "pause":
                timer.pause()
            elif action == "toggle":
                timer.toggle()
            elif action == "reset":
                timer.reset()
            elif action == "skip":
                timer.skip()
            else:
                self._send(400, {"error": "unknown action"})
                return
            api.changed("timer")
            self._send(200, {"ok": True, "timer": timer.snapshot()})
            return
        if parts == ["hud"]:
            kind = str(data.get("kind") or "volume")
            if kind not in ("volume", "brightness", "battery"):
                self._send(400, {"error": "unknown kind"})
                return
            try:
                value = max(0, min(100, int(float(data.get("value") or 0))))
            except (TypeError, ValueError):
                value = 0
            api.changed("hud", {"kind": kind, "value": value})
            self._send(200, {"ok": True})
            return
        self._send(404, {"error": "not found"})

    def do_DELETE(self):
        if not self._authorized():
            self._send(401, {"error": "unauthorized"})
            return
        parts = self._parts()
        api = self.api
        if parts and parts[0] == "tiles":
            tile_id = parts[1] if len(parts) > 1 else None
            removed = live.clear_tile(api.data_dir, tile_id)
            api.changed("tiles")
            self._send(200, {"ok": True, "removed": removed})
            return
        if parts == ["notifications"]:
            live.clear_notifications(api.data_dir)
            api.changed("notifications")
            self._send(200, {"ok": True})
            return
        if len(parts) == 2 and parts[0] == "reminders":
            ok = reminders.delete_reminder(api.data_dir, parts[1])
            api.changed("reminders")
            self._send(200 if ok else 404, {"ok": ok})
            return
        self._send(404, {"error": "not found"})


class NotchApiServer:
    """Background local API server for scripts and the CLI."""

    def __init__(self, data_dir, port: int = DEFAULT_PORT, host: str = "127.0.0.1",
                 bridge=None, on_change=None):
        self.data_dir = data_dir
        self.port = int(port)
        self.host = host
        self.bridge = bridge
        self.on_change = on_change
        self.httpd = None
        self.thread = None
        self.started_at = 0.0

    @property
    def running(self) -> bool:
        return self.httpd is not None

    def changed(self, kind: str, payload=None):
        if self.on_change is not None:
            try:
                self.on_change(kind, payload)
            except Exception:
                pass

    def start(self) -> str:
        if self.httpd is not None:
            return self.url()
        last_err = None
        ports = [0] if self.port == 0 else list(range(self.port, self.port + 10))
        for candidate in ports:
            if candidate > 65535:
                break
            try:
                httpd = ThreadingHTTPServer((self.host, candidate), _ApiHandler)
                httpd.daemon_threads = True
                httpd.notch_api = self  # type: ignore[attr-defined]
            except OSError as err:
                last_err = err
                continue
            self.httpd = httpd
            self.port = int(httpd.server_address[1])
            self.started_at = time.time()
            self.thread = threading.Thread(target=httpd.serve_forever,
                                           kwargs={"poll_interval": 0.2}, daemon=True)
            self.thread.start()
            return self.url()
        raise last_err or OSError("no free port for the notch API")

    def stop(self) -> None:
        httpd, thread = self.httpd, self.thread
        self.httpd = None
        self.thread = None
        if httpd is not None:
            try:
                httpd.shutdown()
            except Exception:
                pass
            try:
                httpd.server_close()
            except Exception:
                pass
        if thread is not None:
            try:
                thread.join(timeout=2)
            except Exception:
                pass

    def url(self) -> str:
        return f"http://{self.host}:{self.port}/"


__all__ = ["NotchApiServer", "DEFAULT_PORT"]
