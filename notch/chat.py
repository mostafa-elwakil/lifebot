"""Twitch (anonymous IRC-over-WebSocket) and YouTube live chat readers."""
from __future__ import annotations

import json
import random
import re
import threading
import time


class ChatClient:
    """Background chat reader; callbacks run on the worker thread."""

    def __init__(self, platform: str = "twitch", target: str = "",
                 on_message=None, on_status=None):
        self.platform = (platform or "twitch").lower()
        self.target = (target or "").strip()
        self.on_message = on_message
        self.on_status = on_status
        self._stop = threading.Event()
        self._thread = None
        self._ws = None

    def _status(self, text: str):
        if self.on_status is not None:
            try:
                self.on_status(text)
            except Exception:
                pass

    def _message(self, author: str, text: str):
        if self.on_message is not None:
            try:
                self.on_message(author, text)
            except Exception:
                pass

    def start(self):
        if self._thread is not None and self._thread.is_alive():
            return
        if not self.target:
            self._status("Enter a channel or video id first")
            return
        self._stop.clear()
        target = self._run_twitch if self.platform == "twitch" else self._run_youtube
        self._thread = threading.Thread(target=target, daemon=True)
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

    @property
    def running(self) -> bool:
        return bool(self._thread and self._thread.is_alive())

    # ------------------------------------------------------------------
    # Twitch
    # ------------------------------------------------------------------
    def _run_twitch(self):
        try:
            import websocket
        except Exception as exc:
            self._status(f"websocket-client missing: {exc}")
            return
        channel = re.sub(r"[^a-zA-Z0-9_]", "", self.target.lower().lstrip("#"))
        if not channel:
            self._status("Invalid Twitch channel")
            return
        self._status(f"Connecting to Twitch #{channel}...")
        try:
            ws = websocket.create_connection(
                "wss://irc-ws.chat.twitch.tv:443", timeout=3.0)
        except Exception as exc:
            self._status(f"Twitch connection failed: {exc}")
            return
        self._ws = ws
        try:
            ws.settimeout(0.5)
            nick = f"justinfan{random.randint(10000, 99999)}"
            for line in (
                "CAP REQ :twitch.tv/tags twitch.tv/commands",
                "PASS SCHMOOPIIE",
                f"NICK {nick}",
                f"JOIN #{channel}",
            ):
                ws.send(line)
            self._status(f"Connected to Twitch #{channel}")
            buffer = ""
            while not self._stop.is_set():
                try:
                    raw = ws.recv()
                except Exception as exc:
                    if "timeout" in type(exc).__name__.lower():
                        continue
                    if not self._stop.is_set():
                        self._status(f"Twitch disconnected: {exc}")
                    break
                if not raw:
                    continue
                buffer += raw
                while "\r\n" in buffer:
                    line, buffer = buffer.split("\r\n", 1)
                    self._handle_twitch_line(line, ws)
        finally:
            try:
                ws.close()
            except Exception:
                pass
            self._ws = None
            if not self._stop.is_set():
                self._status("Disconnected")

    def _handle_twitch_line(self, line: str, ws):
        if not line:
            return
        if line.startswith("PING"):
            try:
                ws.send("PONG :tmi.twitch.tv")
            except Exception:
                pass
            return
        # optional tags prefix
        rest = line
        if rest.startswith("@"):
            if " " in rest:
                rest = rest.split(" ", 1)[1]
            else:
                return
        if rest.startswith(":"):
            rest = rest[1:]
        if " PRIVMSG " not in rest:
            return
        try:
            prefix, payload = rest.split(" PRIVMSG ", 1)
            author = prefix.split("!", 1)[0].strip()
            if " :" not in payload:
                return
            text = payload.split(" :", 1)[1]
            self._message(author, text)
        except Exception:
            pass

    # ------------------------------------------------------------------
    # YouTube
    # ------------------------------------------------------------------
    @staticmethod
    def _yt_initial(html: str) -> dict | None:
        marker = "ytInitialData"
        idx = html.find(marker)
        if idx < 0:
            return None
        brace = html.find("{", idx)
        if brace < 0:
            return None
        depth = 0
        in_str = False
        escape = False
        for i in range(brace, len(html)):
            ch = html[i]
            if in_str:
                if escape:
                    escape = False
                elif ch == "\\":
                    escape = True
                elif ch == '"':
                    in_str = False
                continue
            if ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    try:
                        return json.loads(html[brace:i + 1])
                    except Exception:
                        return None
        return None

    @staticmethod
    def _yt_find_continuation(data: dict) -> str:
        found = []

        def walk(node):
            if isinstance(node, dict):
                for key in ("reloadContinuationData", "invalidationContinuationData",
                            "timedContinuationData"):
                    sub = node.get(key)
                    if isinstance(sub, dict) and sub.get("continuation"):
                        found.append(str(sub["continuation"]))
                for value in node.values():
                    walk(value)
            elif isinstance(node, list):
                for value in node:
                    walk(value)

        walk(data)
        return found[0] if found else ""

    @staticmethod
    def _yt_messages(data: dict) -> list[tuple[str, str]]:
        out = []

        def walk(node):
            if isinstance(node, dict):
                if "addChatItemAction" in node:
                    item = (node.get("addChatItemAction") or {}).get("item") or {}
                    for key in ("liveChatTextMessageRenderer", "liveChatPaidMessageRenderer",
                                "liveChatPaidStickerRenderer", "liveChatMembershipItemRenderer"):
                        renderer = item.get(key)
                        if not isinstance(renderer, dict):
                            continue
                        author = ((renderer.get("authorName") or {}).get("simpleText")
                                  or renderer.get("authorName", {}).get("runs", [{}])[0].get("text", ""))
                        msg = renderer.get("message") or {}
                        text = msg.get("simpleText") or "".join(
                            run.get("text", "") for run in (msg.get("runs") or []))
                        if text:
                            out.append((author or "YouTube", text))
                for value in node.values():
                    walk(value)
            elif isinstance(node, list):
                for value in node:
                    walk(value)

        walk(data)
        return out

    def _run_youtube(self):
        try:
            import requests
        except Exception as exc:
            self._status(f"requests missing: {exc}")
            return
        video_id = self.target
        match = re.search(r"(?:v=|youtu\.be/|live/)([A-Za-z0-9_-]{11})", self.target)
        if match:
            video_id = match.group(1)
        video_id = re.sub(r"[^A-Za-z0-9_-]", "", video_id)
        if not video_id:
            self._status("Invalid YouTube video id")
            return
        self._status(f"Connecting to YouTube live chat {video_id}...")
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/124.0 Safari/537.36",
            "Accept-Language": "en-US,en;q=0.8",
        }
        try:
            res = requests.get(f"https://www.youtube.com/live_chat?is_popout=1&v={video_id}",
                               headers=headers, timeout=8)
            html = res.text
            key_match = re.search(r'"INNERTUBE_API_KEY":"([^"]+)"', html)
            api_key = key_match.group(1) if key_match else ""
            data = self._yt_initial(html)
            continuation = self._yt_find_continuation(data or {})
            if not continuation:
                self._status("No live chat found for this video")
                return
        except Exception as exc:
            self._status(f"YouTube connection failed: {exc}")
            return
        self._status(f"Connected to YouTube live chat {video_id}")
        seen = set()
        while not self._stop.is_set():
            try:
                body = {
                    "context": {"client": {"clientName": "WEB",
                                           "clientVersion": "2.20240101.00.00",
                                           "hl": "en", "gl": "US"}},
                    "continuation": continuation,
                }
                url = "https://www.youtube.com/youtubei/v1/live_chat/get_live_chat"
                if api_key:
                    url += f"?key={api_key}"
                res = requests.post(url, json=body, headers=headers, timeout=8)
                payload = res.json()
                for author, text in self._yt_messages(payload):
                    sig = (author, text)
                    if sig not in seen:
                        seen.add(sig)
                        self._message(author, text)
                if len(seen) > 500:
                    seen = set(list(seen)[-250:])
                nxt = self._yt_find_continuation(payload)
                if not nxt:
                    self._status("Chat stream ended")
                    break
                continuation = nxt
            except Exception as exc:
                if not self._stop.is_set():
                    self._status(f"YouTube error: {exc}")
                break
            # wait a little while still reacting to stop quickly
            for _ in range(20):
                if self._stop.is_set():
                    break
                time.sleep(0.1)
        if not self._stop.is_set():
            self._status("Disconnected")


__all__ = ["ChatClient"]
