"""Live tiles and local notification list for the notch."""
from __future__ import annotations

import json
import os
import time
import uuid
from pathlib import Path

TILES_FILENAME = "notch_tiles.json"
NOTIFICATIONS_FILENAME = "notch_notifications.json"
MAX_TILES = 12
MAX_NOTIFICATIONS = 60


def _atomic_write(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def _read_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


# ---------------------------------------------------------------------------
# Live tiles (scripts / API can publish short-lived tiles)
# ---------------------------------------------------------------------------
def publish_tile(data_dir, tile_id: str, title: str, text: str = "",
                 color: str = "#7aa2f7", seconds: int = 3600) -> dict:
    data_dir = Path(data_dir)
    tile_id = (tile_id or "").strip()[:48]
    if not tile_id:
        raise ValueError("tile id is required")
    title = (title or "").strip()[:80]
    text = (text or "").strip()[:240]
    if not title and not text:
        raise ValueError("title or text is required")
    try:
        seconds = max(1, min(86400, int(seconds)))
    except (TypeError, ValueError):
        seconds = 3600
    now = time.time()
    tiles = active_tiles(data_dir, now=now)
    entry = {
        "id": tile_id,
        "title": title or tile_id,
        "text": text,
        "color": color if isinstance(color, str) and color.startswith("#") else "#7aa2f7",
        "ts": now,
        "seconds": seconds,
        "expires": now + seconds,
    }
    tiles = [t for t in tiles if t.get("id") != tile_id]
    tiles.append(entry)
    tiles = tiles[-MAX_TILES:]
    _atomic_write(data_dir / TILES_FILENAME, {"tiles": tiles})
    return entry


def read_tiles(data_dir) -> list[dict]:
    data = _read_json(Path(data_dir) / TILES_FILENAME, {"tiles": []})
    tiles = data.get("tiles") if isinstance(data, dict) else []
    return [t for t in tiles if isinstance(t, dict)] if isinstance(tiles, list) else []


def active_tiles(data_dir, now: float | None = None) -> list[dict]:
    now = time.time() if now is None else now
    return [t for t in read_tiles(data_dir) if float(t.get("expires", 0)) > now]


def clear_tile(data_dir, tile_id: str | None = None) -> int:
    path = Path(data_dir) / TILES_FILENAME
    tiles = active_tiles(data_dir)
    if tile_id:
        kept = [t for t in tiles if t.get("id") != tile_id]
    else:
        kept = []
    removed = len(tiles) - len(kept)
    _atomic_write(path, {"tiles": kept})
    return removed


# ---------------------------------------------------------------------------
# Local notification centre
# ---------------------------------------------------------------------------
def add_notification(data_dir, title: str, body: str = "", kind: str = "info",
                     source: str = "local") -> dict:
    data_dir = Path(data_dir)
    now = time.time()
    entry = {
        "id": uuid.uuid4().hex[:12],
        "title": (title or "").strip()[:120] or "Notification",
        "body": (body or "").strip()[:600],
        "kind": kind if kind in ("info", "success", "warning", "error", "reminder", "ticker") else "info",
        "source": source[:40],
        "ts": now,
    }
    items = read_notifications(data_dir)
    items.insert(0, entry)
    _atomic_write(data_dir / NOTIFICATIONS_FILENAME, {"notifications": items[:MAX_NOTIFICATIONS]})
    return entry


def read_notifications(data_dir) -> list[dict]:
    data = _read_json(Path(data_dir) / NOTIFICATIONS_FILENAME, {"notifications": []})
    items = data.get("notifications") if isinstance(data, dict) else []
    return [n for n in items if isinstance(n, dict)] if isinstance(items, list) else []


def clear_notifications(data_dir) -> None:
    _atomic_write(Path(data_dir) / NOTIFICATIONS_FILENAME, {"notifications": []})
