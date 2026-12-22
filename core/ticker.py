"""Tiny file-backed ticker so scripts, CI jobs and coding agents can put a
one-line status message at the top of the screen.

``python -m cli.app ticker "Build finished" --seconds 12`` or
``POST /ticker {"text": "tests passed", "seconds": 10}`` writes a JSON file
in the app data folder; the desktop app polls it once a second and shows the
message on the floating widget / notch, then lets it expire on its own.

Pure stdlib so the CLI, the local API and the GUI can all use it without Qt.
"""
from __future__ import annotations
import json
import os
import time
import uuid
from pathlib import Path

FILENAME = "ticker.json"
MAX_TEXT = 300
DEFAULT_SECONDS = 10


def ticker_path(data_dir: str | Path) -> Path:
    return Path(data_dir) / FILENAME


def publish_ticker(data_dir: str | Path, text: str, seconds: int = DEFAULT_SECONDS,
                   source: str = "") -> dict:
    """Write a new ticker message. Raises ValueError for empty text."""
    text = " ".join(str(text or "").split()).strip()
    if not text:
        raise ValueError("ticker text must not be empty")
    try:
        seconds = int(seconds)
    except (TypeError, ValueError):
        seconds = DEFAULT_SECONDS
    seconds = max(1, min(3600, seconds))
    payload = {
        "id": uuid.uuid4().hex[:12],
        "text": text[:MAX_TEXT],
        "seconds": seconds,
        "source": str(source or "")[:40],
        "ts": time.time(),
    }
    path = ticker_path(data_dir)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, path)
    except Exception:
        # a read-only or odd data folder must never break the caller
        pass
    return payload


def read_ticker(data_dir: str | Path) -> dict | None:
    """Return the stored ticker payload even if it has expired."""
    try:
        raw = json.loads(ticker_path(data_dir).read_text(encoding="utf-8"))
    except Exception:
        return None
    if not isinstance(raw, dict) or not str(raw.get("text") or "").strip():
        return None
    return raw


def active_ticker(data_dir: str | Path, now: float | None = None) -> dict | None:
    """Return the ticker only while it is still inside its display window."""
    payload = read_ticker(data_dir)
    if not payload:
        return None
    now = time.time() if now is None else now
    try:
        expires = float(payload.get("ts", 0)) + float(payload.get("seconds", 0))
    except (TypeError, ValueError):
        return None
    return payload if now < expires else None


def clear_ticker(data_dir: str | Path) -> None:
    try:
        ticker_path(data_dir).unlink()
    except FileNotFoundError:
        pass
    except Exception:
        pass
