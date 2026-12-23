"""Upcoming events: local ICS calendar files plus Rakez reminders."""
from __future__ import annotations

import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path

from . import reminders as reminders_mod

EVENTS_FILENAME = "notch_events.json"


def _unfold_ics(text: str) -> list[str]:
    lines: list[str] = []
    for raw in (text or "").splitlines():
        if raw[:1] in (" ", "\t") and lines:
            lines[-1] += raw[1:]
        else:
            lines.append(raw.rstrip("\r\n"))
    return lines


def _parse_dt(value: str) -> tuple[float | None, bool]:
    value = (value or "").strip()
    if not value:
        return None, False
    # DTSTART;TZID=...:20250101T090000  -> caller already split on ':'
    all_day = "T" not in value
    m = re.match(r"^(\d{4})(\d{2})(\d{2})(?:T(\d{2})(\d{2})(\d{2}))?(Z)?$", value)
    if not m:
        # ISO fallback
        try:
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
            if dt.tzinfo is not None:
                dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
            return dt.timestamp(), all_day
        except Exception:
            return None, False
    year, month, day = int(m.group(1)), int(m.group(2)), int(m.group(3))
    hour = int(m.group(4) or 0)
    minute = int(m.group(5) or 0)
    second = int(m.group(6) or 0)
    try:
        if m.group(7):  # UTC
            dt = datetime(year, month, day, hour, minute, second, tzinfo=timezone.utc)
            return dt.timestamp(), all_day
        dt = datetime(year, month, day, hour, minute, second)
        return dt.timestamp(), all_day
    except Exception:
        return None, False


def parse_ics(text: str) -> list[dict]:
    """Extract VEVENT start/summary pairs from an iCalendar string."""
    events: list[dict] = []
    current: dict | None = None
    for line in _unfold_ics(text):
        upper = line.upper()
        if upper == "BEGIN:VEVENT":
            current = {}
            continue
        if upper == "END:VEVENT":
            if current and current.get("start") is not None and current.get("summary"):
                events.append({
                    "start": float(current["start"]),
                    "summary": str(current["summary"])[:160],
                    "all_day": bool(current.get("all_day")),
                })
            current = None
            continue
        if current is None or ":" not in line:
            continue
        key, value = line.split(":", 1)
        name = key.split(";", 1)[0].upper()
        if name == "DTSTART":
            ts, all_day = _parse_dt(value)
            if ts is not None:
                current["start"] = ts
                current["all_day"] = all_day
        elif name == "SUMMARY":
            current["summary"] = value.replace("\\,", ",").replace("\\n", " ").strip()
    return events


def _load_events_file(data_dir) -> list[dict]:
    try:
        raw = json.loads((Path(data_dir) / EVENTS_FILENAME).read_text(encoding="utf-8"))
    except Exception:
        return []
    items = raw.get("events") if isinstance(raw, dict) else raw
    out = []
    if isinstance(items, list):
        for item in items:
            if not isinstance(item, dict):
                continue
            title = str(item.get("title") or item.get("summary") or "").strip()
            try:
                when = float(item.get("when") or item.get("start") or 0)
            except (TypeError, ValueError):
                when = 0.0
            if title and when > 0:
                out.append({"start": when, "summary": title[:160], "all_day": bool(item.get("all_day"))})
    return out


def upcoming_events(data_dir, ics_path: str = "", limit: int = 5,
                    now: float | None = None, include_reminders: bool = True) -> list[dict]:
    now = time.time() if now is None else now
    raw: list[dict] = []
    if ics_path:
        try:
            raw += parse_ics(Path(ics_path).read_text(encoding="utf-8", errors="replace"))
        except Exception:
            pass
    raw += _load_events_file(data_dir)
    items: list[dict] = []
    seen = set()
    for ev in raw:
        if ev["start"] < now - 12 * 3600:
            continue
        key = (ev["summary"], int(ev["start"]))
        if key in seen:
            continue
        seen.add(key)
        items.append({
            "title": ev["summary"],
            "when": ev["start"],
            "all_day": bool(ev.get("all_day")),
            "source": "calendar",
            "label": _format_when(ev["start"], bool(ev.get("all_day")), now),
        })
    if include_reminders:
        try:
            for rem in reminders_mod.load_reminders(data_dir):
                if rem.get("done"):
                    continue
                when = max(float(rem.get("when", 0)), float(rem.get("snoozed_until", 0)))
                if when <= 0 or when < now - 3600:
                    continue
                items.append({
                    "title": str(rem.get("text") or "Reminder"),
                    "when": when,
                    "all_day": False,
                    "source": "reminder",
                    "label": _format_when(when, False, now),
                })
        except Exception:
            pass
    items.sort(key=lambda item: item["when"])
    return items[:max(0, int(limit))]


def _format_when(ts: float, all_day: bool, now: float) -> str:
    try:
        dt = datetime.fromtimestamp(ts)
    except Exception:
        return ""
    today = datetime.fromtimestamp(now).date()
    delta_days = (dt.date() - today).days
    if delta_days == 0:
        day = "Today"
    elif delta_days == 1:
        day = "Tomorrow"
    else:
        day = dt.strftime("%a %d %b")
    if all_day:
        return day
    return f"{day} {dt.strftime('%H:%M')}"


__all__ = ["parse_ics", "upcoming_events", "EVENTS_FILENAME"]
