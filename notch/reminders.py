"""Local reminders with snooze and simple repeat rules."""
from __future__ import annotations

import json
import os
import time
import uuid
from datetime import datetime, timedelta
from pathlib import Path

FILENAME = "notch_reminders.json"
REPEATS = ("once", "daily", "weekdays", "weekly")


def _path(data_dir) -> Path:
    return Path(data_dir) / FILENAME


def load_reminders(data_dir) -> list[dict]:
    try:
        raw = json.loads(_path(data_dir).read_text(encoding="utf-8"))
    except Exception:
        return []
    items = raw.get("reminders") if isinstance(raw, dict) else raw
    return [r for r in items if isinstance(r, dict)] if isinstance(items, list) else []


def save_reminders(data_dir, reminders: list[dict]) -> None:
    path = _path(data_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"reminders": reminders}, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def _next_after(ts: float, repeat: str) -> float:
    dt = datetime.fromtimestamp(ts)
    if repeat == "daily":
        dt += timedelta(days=1)
    elif repeat == "weekdays":
        dt += timedelta(days=1)
        while dt.weekday() >= 5:
            dt += timedelta(days=1)
    elif repeat == "weekly":
        dt += timedelta(days=7)
    else:
        return 0.0
    return dt.timestamp()


def add_reminder(data_dir, text: str, when: float | None = None,
                 repeat: str = "once", minutes_from_now: int | None = None) -> dict:
    text = (text or "").strip()
    if not text:
        raise ValueError("reminder text is required")
    if repeat not in REPEATS:
        repeat = "once"
    if when is None:
        if minutes_from_now is not None:
            when = time.time() + max(1, int(minutes_from_now)) * 60
        else:
            when = time.time() + 10 * 60
    entry = {
        "id": uuid.uuid4().hex[:10],
        "text": text[:200],
        "when": float(when),
        "repeat": repeat,
        "done": False,
        "snoozed_until": 0.0,
        "created": time.time(),
    }
    items = load_reminders(data_dir)
    items.append(entry)
    save_reminders(data_dir, items)
    return entry


def due_reminders(data_dir, now: float | None = None) -> list[dict]:
    now = time.time() if now is None else now
    due = []
    for item in load_reminders(data_dir):
        if item.get("done"):
            continue
        when = float(item.get("when", 0))
        snoozed = float(item.get("snoozed_until", 0))
        if max(when, snoozed) <= now:
            due.append(item)
    return due


def complete_reminder(data_dir, reminder_id: str, now: float | None = None) -> bool:
    now = time.time() if now is None else now
    items = load_reminders(data_dir)
    changed = False
    for item in items:
        if item.get("id") != reminder_id or item.get("done"):
            continue
        repeat = item.get("repeat", "once")
        nxt = _next_after(float(item.get("when", now)), repeat)
        if nxt:
            item["when"] = nxt
            item["snoozed_until"] = 0.0
        else:
            item["done"] = True
        changed = True
    if changed:
        save_reminders(data_dir, items)
    return changed


def snooze_reminder(data_dir, reminder_id: str, minutes: int = 5,
                    now: float | None = None) -> bool:
    now = time.time() if now is None else now
    items = load_reminders(data_dir)
    changed = False
    for item in items:
        if item.get("id") == reminder_id and not item.get("done"):
            item["snoozed_until"] = now + max(1, int(minutes)) * 60
            changed = True
    if changed:
        save_reminders(data_dir, items)
    return changed


def delete_reminder(data_dir, reminder_id: str) -> bool:
    items = load_reminders(data_dir)
    kept = [r for r in items if r.get("id") != reminder_id]
    if len(kept) == len(items):
        return False
    save_reminders(data_dir, kept)
    return True


def format_reminder_time(item: dict) -> str:
    try:
        dt = datetime.fromtimestamp(float(item.get("when", 0)))
        return dt.strftime("%Y-%m-%d %H:%M")
    except Exception:
        return ""
