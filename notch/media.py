"""Now-playing bridge using the Windows SMTC API (via optional winrt)."""
from __future__ import annotations

import asyncio
import threading
import time

from .system import _run_async_timeout

_EMPTY = {
    "available": False,
    "title": "",
    "artist": "",
    "album": "",
    "source": "",
    "status": "closed",
    "playing": False,
    "position": 0.0,
    "duration": 0.0,
    "artwork": b"",
    "can_next": False,
    "can_prev": False,
}


def _map_status(value) -> tuple[str, bool]:
    try:
        n = int(value)
    except Exception:
        n = 0
    # GlobalSystemMediaTransportControlsSessionPlaybackStatus:
    # CLOSED=0 CHANGING=1 STOPPED=2 PLAYING=4 PAUSED=5 OPENED=6 (3 reserved)
    if n == 4:
        return "playing", True
    if n == 5:
        return "paused", False
    if n == 2:
        return "stopped", False
    if n == 1:
        return "changing", False
    if n == 0:
        return "closed", False
    return "opened", False


class MediaService:
    """Small synchronous facade over WinRT's media session manager."""

    def __init__(self):
        self._last = dict(_EMPTY)
        self._last_poll = 0.0
        self._art_key = ""
        self._art_bytes = b""
        self._available = None
        self._disabled = False

    def available(self) -> bool:
        if self._available is not None:
            return self._available
        try:
            import winrt.windows.media.control  # noqa: F401
            self._available = True
        except Exception:
            self._available = False
        return self._available

    async def _snapshot_async(self):
        from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager as Manager

        manager = await Manager.request_async()
        session = manager.get_current_session()
        if session is None:
            return dict(_EMPTY)
        props = await session.try_get_media_properties_async()
        playback = session.get_playback_info()
        status, playing = _map_status(playback.playback_status)
        controls = playback.controls
        timeline = session.get_timeline_properties()

        def seconds(td):
            try:
                return max(0.0, float(td.total_seconds()))
            except Exception:
                try:
                    return max(0.0, td.total_seconds())
                except Exception:
                    return 0.0

        position = seconds(timeline.position)
        duration = seconds(timeline.end_time)
        if duration <= 0:
            duration = 0.0
        artwork = b""
        key = f"{props.title}|{props.artist}|{props.album_title}"
        if key == self._art_key and self._art_bytes:
            artwork = self._art_bytes
        else:
            try:
                thumb = props.thumbnail
                if thumb is not None:
                    stream = await thumb.open_read_async()
                    from winrt.windows.storage.streams import DataReader
                    reader = DataReader(stream.get_input_stream_at(0))
                    size = int(stream.size)
                    if 0 < size <= 8 * 1024 * 1024:
                        await reader.load_async(size)
                        buf = bytearray(size)
                        reader.read_bytes(buf)
                        artwork = bytes(buf)
                        self._art_key = key
                        self._art_bytes = artwork
            except Exception:
                artwork = self._art_bytes if key == self._art_key else b""
        return {
            "available": True,
            "title": (props.title or "").strip(),
            "artist": (props.artist or "").strip(),
            "album": (props.album_title or "").strip(),
            "source": (session.source_app_user_model_id or "").strip(),
            "status": status,
            "playing": playing,
            "position": position,
            "duration": duration,
            "artwork": artwork,
            "can_next": bool(getattr(controls, "is_next_enabled", False)),
            "can_prev": bool(getattr(controls, "is_previous_enabled", False)),
        }

    def snapshot(self, min_interval: float = 0.0) -> dict:
        now = time.time()
        if min_interval and now - self._last_poll < min_interval:
            return dict(self._last)
        if self._disabled or not self.available():
            self._last = dict(_EMPTY)
            self._last_poll = now
            return dict(self._last)
        snap, err = _run_async_timeout(self._snapshot_async, 3.0)
        if err == "timeout":
            # Never let a stalled WinRT media session freeze the UI thread.
            self._disabled = True
            snap = dict(_EMPTY)
        elif err is not None or not isinstance(snap, dict):
            snap = dict(_EMPTY)
        self._last = snap
        self._last_poll = now
        return dict(snap)

    async def _control_async(self, method: str, *args):
        from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager as Manager

        manager = await Manager.request_async()
        session = manager.get_current_session()
        if session is None:
            return False
        fn = getattr(session, method, None)
        if fn is None:
            return False
        result = await fn(*args)
        return bool(result) if result is not None else True

    def _control(self, method: str, *args) -> bool:
        if self._disabled or not self.available():
            return False
        value, err = _run_async_timeout(lambda: self._control_async(method, *args), 3.0)
        if err == "timeout":
            self._disabled = True
            return False
        return bool(value) if err is None else False

    def play_pause(self) -> bool:
        return self._control("try_toggle_play_pause_async")

    def next(self) -> bool:
        return self._control("try_skip_next_async")

    def previous(self) -> bool:
        return self._control("try_skip_previous_async")

    def seek(self, seconds: float) -> bool:
        try:
            from datetime import timedelta
            return self._control("try_change_playback_position_async",
                                 timedelta(seconds=max(0.0, float(seconds))))
        except Exception:
            return False
