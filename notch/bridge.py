"""Rakez integration for the notch shell.

``RakezBridge`` shares the same SQLite storage / encrypted clipboard store as
the Rakez desktop app (``%APPDATA%/Rakez/data`` when frozen, ``data/`` when
running from source) and exposes a synchronous API used by the GUI, the local
HTTP API and the CLI.  It covers every Rakez feature: tasks, projects, the
focus timer, focus sessions/stats, reminders, the Hermes coach, app settings
and the optional sync integrations (Joplin, Notion, Google Tasks, Telegram,
Rakez Cloud and Gemini).  ``FocusTimer`` is pure logic so it can be
unit-tested without Qt.
"""
from __future__ import annotations

import json
import os
import threading
import time
from datetime import date, datetime, timedelta
from pathlib import Path

from core import settings as core_settings
from core.clipboard import ClipboardStore
from core.storage import CATEGORIES, SqliteStorage

from . import reminders as reminders_mod
from . import system

PRIORITIES = ("low", "medium", "high")
_STATE_FILENAME = "notch_bridge_state.json"


def _fmt_clock(seconds: float) -> str:
    seconds = max(0, int(round(seconds)))
    minutes, sec = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours:d}:{minutes:02d}:{sec:02d}"
    return f"{minutes:02d}:{sec:02d}"


def _applied_any(applied) -> bool:
    """True when a Cloud ``applied`` summary actually changed something."""
    if isinstance(applied, dict):
        for value in applied.values():
            try:
                if int(value or 0) > 0:
                    return True
            except (TypeError, ValueError):
                if value:
                    return True
        return False
    return bool(applied)


def _friendly_cloud_error(error: str) -> str:
    """Turn raw CloudClient errors into something a person can act on."""
    text = str(error or "").strip()[:160]
    low = text.lower()
    if "502" in low or "bad gateway" in low:
        return "server temporarily unavailable (HTTP 502 Bad Gateway)"
    if "cannot reach the server" in low or "timed out" in low or "timeout" in low:
        return text or "server unreachable"
    return text or "sync failed"


class FocusTimer:
    """Pomodoro-style focus timer: focus -> short break -> ... -> long break."""

    def __init__(self, focus_min: int = 25, short_min: int = 5,
                 long_min: int = 15, long_every: int = 4):
        self.focus_min = max(1, int(focus_min))
        self.short_min = max(1, int(short_min))
        self.long_min = max(1, int(long_min))
        self.long_every = max(1, int(long_every))
        self.mode = "focus"              # focus | short | long
        self.running = False
        self.remaining = float(self.focus_min * 60)
        self.total = float(self.focus_min * 60)
        self.completed_focus = 0
        self._last = 0.0
        self.task = ""

    # -- helpers --
    def _duration(self, mode: str) -> float:
        if mode == "short":
            return float(self.short_min * 60)
        if mode == "long":
            return float(self.long_min * 60)
        return float(self.focus_min * 60)

    def _consume(self, now: float):
        if not self.running:
            self._last = now
            return
        elapsed = max(0.0, now - self._last)
        self._last = now
        self.remaining = max(0.0, self.remaining - elapsed)

    def _set_mode(self, mode: str):
        self.mode = mode
        self.total = self._duration(mode)
        self.remaining = self.total

    def set_durations(self, focus_min: int, short_min: int, long_min: int):
        self.focus_min = max(1, int(focus_min))
        self.short_min = max(1, int(short_min))
        self.long_min = max(1, int(long_min))
        if not self.running:
            self._set_mode(self.mode)

    # -- controls --
    def start(self, now: float | None = None):
        now = time.time() if now is None else float(now)
        if not self.running:
            self._last = now
            self.running = True

    def pause(self, now: float | None = None):
        now = time.time() if now is None else float(now)
        self._consume(now)
        self.running = False

    def toggle(self, now: float | None = None):
        if self.running:
            self.pause(now)
        else:
            self.start(now)

    def reset(self, now: float | None = None):
        self.running = False
        self._last = time.time() if now is None else float(now)
        self._set_mode(self.mode)

    def skip(self, now: float | None = None):
        now = time.time() if now is None else float(now)
        self.running = False
        self._last = now
        self._set_mode("short" if self.mode == "focus" else "focus")

    def tick(self, now: float | None = None) -> dict | None:
        """Advance the timer; return a completion event when a phase ends."""
        now = time.time() if now is None else float(now)
        if not self.running:
            return None
        self._consume(now)
        if self.remaining > 0:
            return None
        finished = self.mode
        if finished == "focus":
            self.completed_focus += 1
            nxt = "long" if self.completed_focus % self.long_every == 0 else "short"
            self._set_mode(nxt)
            self._last = now
        else:
            self._set_mode("focus")
            self._last = now
        return {
            "completed": finished,
            "next": self.mode,
            "duration_min": int(round(self._duration(finished) / 60)),
        }

    def snapshot(self, now: float | None = None) -> dict:
        now = time.time() if now is None else float(now)
        remaining = self.remaining
        if self.running:
            remaining = max(0.0, self.remaining - max(0.0, now - self._last))
        return {
            "running": self.running,
            "mode": self.mode,
            "remaining": remaining,
            "total": self.total,
            "label": _fmt_clock(remaining),
            "progress": 0.0 if self.total <= 0 else max(0.0, min(1.0, 1.0 - remaining / self.total)),
            "completed_focus": self.completed_focus,
            "task": self.task,
        }


class RakezBridge:
    """Thin facade over Rakez storage + clipboard + coach + sync for the notch app."""

    def __init__(self, data_dir, clipboard_enabled: bool = True,
                 durations: tuple[int, int, int] | None = None):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.storage = SqliteStorage(data_dir=self.data_dir)
        self.clipboard = ClipboardStore(data_dir=self.data_dir)
        f, s, l = durations or (25, 5, 15)
        self.timer = FocusTimer(f, s, l)
        self.current_task = ""
        self.watcher = None
        self._clipboard_enabled = bool(clipboard_enabled)
        self._listeners: list = []
        self._state_path = self.data_dir / _STATE_FILENAME
        self._sync_lock = threading.RLock()
        self._sync_clients: dict = {}
        self._sync_hub = None
        self._telegram_last_daily = ""
        self._last_sync_result: dict | None = None
        self._load_state()
        self.timer.task = self.current_task
        # Persistent sync hub: subscribes to storage events once so every task
        # created/updated/completed in the notch is pushed to the configured
        # integrations (Google Tasks / Joplin / Notion) and Telegram reports
        # fire on completion, exactly like the desktop app.
        self._setup_sync_hub()

    # -- persisted small state (current task) --
    def _load_state(self) -> None:
        try:
            raw = json.loads(self._state_path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                self.current_task = str(raw.get("current_task") or "").strip()
        except Exception:
            self.current_task = ""

    def _save_state(self) -> None:
        try:
            self._state_path.write_text(
                json.dumps({"current_task": self.current_task}, ensure_ascii=False),
                encoding="utf-8")
        except Exception:
            pass

    def _set_current(self, title: str) -> bool:
        title = (title or "").strip()
        changed = title != self.current_task
        self.current_task = title
        self.timer.task = title
        if changed:
            self._save_state()
        return changed

    def _advance_current(self, previous: str = "") -> None:
        """Make sure the current task is still open; otherwise pick the next one."""
        if self.current_task:
            current = self.storage.get_todo(self.current_task)
            if current is not None and not current.get("completed"):
                self.timer.task = self.current_task
                return
        if previous and self.current_task != previous:
            pass
        remaining = self.open_tasks()
        self._set_current(remaining[0]["title"] if remaining else "")

    # -- events (used by the GUI to refresh) --
    def add_listener(self, fn) -> None:
        self._listeners.append(fn)

    def _emit(self, kind: str) -> None:
        for fn in list(self._listeners):
            try:
                fn(kind)
            except Exception:
                pass

    # -- tasks --
    def open_tasks(self) -> list[dict]:
        return [t for t in self.storage.get_todos() if not t.get("completed")]

    def done_tasks(self) -> list[dict]:
        return [t for t in self.storage.get_todos() if t.get("completed")]

    def all_tasks(self) -> list[dict]:
        return self.storage.get_todos()

    def get_task(self, todo_id_or_title: str) -> dict | None:
        try:
            return self.storage.get_todo(todo_id_or_title)
        except Exception:
            return None

    def add_task(self, title: str, category: str = "Deep Work",
                 priority: str = "medium", estimate: int = 1,
                 project_id: str = "") -> dict:
        title = (title or "").strip()
        if not title:
            raise ValueError("task title must not be empty")
        if category not in CATEGORIES:
            category = "Deep Work"
        priority = str(priority or "medium").lower()
        if priority not in PRIORITIES:
            priority = "medium"
        try:
            estimate = max(1, int(estimate))
        except (TypeError, ValueError):
            estimate = 1
        pid = str(project_id or "").strip()
        if pid:
            project = self.storage.get_project(pid) or self.storage.get_project_by_name(pid)
            pid = project["id"] if project else ""
        todo = self.storage.add_todo(title=title, category=category, priority=priority,
                                     estimate=estimate, project_id=pid)
        if not self.current_task:
            self._set_current(todo["title"])
        self._emit("tasks")
        return todo

    def update_task(self, todo_id_or_title: str, fields: dict) -> dict | None:
        """Update whitelisted fields of a task (title/category/priority/project/...)."""
        old = self.storage.get_todo(todo_id_or_title)
        if old is None:
            return None
        clean: dict = {}
        for key, value in (fields or {}).items():
            if key in ("title", "category", "priority", "completed", "project_id",
                       "estimate_pomodoros"):
                if key == "category" and value not in CATEGORIES:
                    value = old.get("category") or "Deep Work"
                if key == "priority":
                    value = str(value or "medium").lower()
                    if value not in PRIORITIES:
                        value = "medium"
                if key == "title":
                    value = str(value or "").strip()
                    if not value:
                        continue
                clean[key] = value
        if not clean:
            return old
        updated = self.storage.update_todo(old["id"], clean)
        if updated is None:
            return None
        old_title = str(old.get("title") or "")
        new_title = str(updated.get("title") or "")
        if self.current_task and self.current_task == old_title and old_title != new_title:
            self._set_current(new_title)
        if updated.get("completed"):
            if self.current_task == new_title:
                self._advance_current(previous=new_title)
        elif not self.current_task:
            self._set_current(new_title)
        self._emit("tasks")
        return updated

    def toggle_task(self, todo_id_or_title: str, completed: bool = True) -> bool:
        todo = self.storage.get_todo(todo_id_or_title)
        title = str((todo or {}).get("title") or todo_id_or_title)
        ok = self.storage.set_completed(todo_id_or_title, completed)
        if ok:
            if completed and self.current_task == title:
                self._advance_current(previous=title)
            elif not completed and not self.current_task:
                self._set_current(title)
            self._emit("tasks")
        return ok

    def delete_task(self, todo_id_or_title: str) -> bool:
        todo = self.storage.get_todo(todo_id_or_title)
        title = str((todo or {}).get("title") or todo_id_or_title)
        ok = self.storage.delete_todo(todo_id_or_title)
        if ok:
            if self.current_task == title:
                self.current_task = ""
                self._advance_current(previous=title)
            self._emit("tasks")
        return ok

    def clear_completed(self) -> int:
        count = self.storage.clear_completed()
        if count:
            self._emit("tasks")
        return count

    def set_current_task(self, title: str):
        self._set_current(title)
        self._emit("tasks")

    # -- projects --
    def projects(self) -> list[dict]:
        try:
            return self.storage.get_projects()
        except Exception:
            return []

    def create_project(self, name: str) -> dict:
        project = self.storage.create_project(name)
        self._emit("tasks")
        return project

    def delete_project(self, project_id_or_name: str) -> bool:
        ok = self.storage.delete_project(project_id_or_name)
        if ok:
            self._emit("tasks")
        return ok

    def project_todos(self, project_id: str) -> list[dict]:
        try:
            return self.storage.get_project_todos(project_id)
        except Exception:
            return []

    # -- stats --
    def stats(self, days: int = 7) -> dict:
        return self.storage.stats(days=days)

    def today_stats(self) -> dict:
        today = time.strftime("%Y-%m-%d")
        sessions = self.storage.get_sessions()
        focus_today = [s for s in sessions
                       if s.get("kind", "focus") == "focus"
                       and str(s.get("timestamp", "")).startswith(today)]
        minutes = sum(int(s.get("duration_min", 0)) for s in focus_today)
        todos = self.storage.get_todos()
        done_today = 0
        for todo in todos:
            if not todo.get("completed"):
                continue
            stamp = str(todo.get("completed_at") or todo.get("updated_at") or "")
            if stamp.startswith(today):
                done_today += 1
        stats = self.storage.stats(days=7)
        return {
            "focus_minutes": minutes,
            "sessions": len(focus_today),
            "tasks_done_today": done_today,
            "open_tasks": sum(1 for t in todos if not t.get("completed")),
            "done_tasks": sum(1 for t in todos if t.get("completed")),
            "total_tasks": len(todos),
            "streak_days": stats.get("streak_days", 0),
            "recent_focus_minutes": stats.get("recent_focus_minutes", 0),
            "recent_sessions": stats.get("recent_sessions", 0),
            "by_category_min": stats.get("by_category_min", {}),
        }

    # -- focus sessions --
    def sessions(self, limit: int = 30) -> list[dict]:
        """Recent sessions, newest first."""
        try:
            items = self.storage.get_sessions()
        except Exception:
            items = []
        return list(reversed(items))[:max(1, int(limit))]

    def daily_focus(self, days: int = 7) -> list[dict]:
        """Focus minutes per local day, oldest first (zero-filled)."""
        days = max(1, int(days))
        today = date.today()
        buckets: dict[str, dict] = {}
        for offset in range(days - 1, -1, -1):
            day_key = (today - timedelta(days=offset)).isoformat()
            buckets[day_key] = {"date": day_key, "minutes": 0, "sessions": 0}
        for session in self.storage.get_sessions():
            if session.get("kind", "focus") != "focus":
                continue
            day_key = str(session.get("timestamp", ""))[:10]
            if day_key in buckets:
                buckets[day_key]["minutes"] += int(session.get("duration_min", 0) or 0)
                buckets[day_key]["sessions"] += 1
        return list(buckets.values())

    def category_breakdown(self, days: int = 7) -> list[dict]:
        cutoff = (datetime.now() - timedelta(days=days)).isoformat()
        totals: dict[str, int] = {}
        for session in self.storage.get_sessions():
            if session.get("kind", "focus") != "focus":
                continue
            if str(session.get("timestamp", "")) < cutoff:
                continue
            cat = str(session.get("category") or "Deep Work")
            totals[cat] = totals.get(cat, 0) + int(session.get("duration_min", 0) or 0)
        return [{"category": k, "minutes": v}
                for k, v in sorted(totals.items(), key=lambda kv: -kv[1])]

    def log_focus(self, task: str = "", category: str = "Deep Work",
                  minutes: int = 25, kind: str = "focus") -> None:
        self.storage.log_session({
            "task": task or self.current_task or "Focus",
            "category": category or "Deep Work",
            "duration_min": max(1, int(minutes)),
            "kind": kind,
        })
        self._emit("sessions")

    def tick_timer(self, now: float | None = None) -> dict | None:
        event = self.timer.tick(now)
        if event:
            if event["completed"] == "focus":
                category = "Deep Work"
                if self.current_task:
                    todo = self.storage.get_todo(self.current_task)
                    if todo is not None:
                        category = str(todo.get("category") or "Deep Work")
                self.log_focus(self.current_task, category, event["duration_min"])
            self._emit("timer")
        return event

    # -- timer controls --
    def timer_toggle(self, now: float | None = None) -> dict:
        self.timer.task = self.current_task or self.timer.task
        self.timer.toggle(now)
        self._emit("timer")
        return self.timer.snapshot(now)

    def timer_start(self, now: float | None = None) -> dict:
        self.timer.task = self.current_task or self.timer.task
        self.timer.start(now)
        self._emit("timer")
        return self.timer.snapshot(now)

    def timer_pause(self, now: float | None = None) -> dict:
        self.timer.pause(now)
        self._emit("timer")
        return self.timer.snapshot(now)

    def timer_reset(self, now: float | None = None) -> dict:
        self.timer.reset(now)
        self._emit("timer")
        return self.timer.snapshot(now)

    def timer_skip(self, now: float | None = None) -> dict:
        self.timer.skip(now)
        self._emit("timer")
        return self.timer.snapshot(now)

    # -- reminders --
    def reminders(self) -> list[dict]:
        try:
            items = reminders_mod.load_reminders(self.data_dir)
        except Exception:
            items = []
        return sorted(items, key=lambda item: (
            1 if item.get("done") else 0,
            max(float(item.get("when", 0) or 0), float(item.get("snoozed_until", 0) or 0)),
        ))

    def add_reminder(self, text: str, minutes_from_now: int = 10,
                     repeat: str = "once", when: float | None = None) -> dict:
        entry = reminders_mod.add_reminder(
            self.data_dir, text, when=when, repeat=repeat,
            minutes_from_now=minutes_from_now)
        self._emit("reminders")
        return entry

    def complete_reminder(self, reminder_id: str, now: float | None = None) -> bool:
        ok = reminders_mod.complete_reminder(self.data_dir, reminder_id, now)
        if ok:
            self._emit("reminders")
        return ok

    def snooze_reminder(self, reminder_id: str, minutes: int = 5,
                        now: float | None = None) -> bool:
        ok = reminders_mod.snooze_reminder(self.data_dir, reminder_id, minutes, now)
        if ok:
            self._emit("reminders")
        return ok

    def delete_reminder(self, reminder_id: str) -> bool:
        ok = reminders_mod.delete_reminder(self.data_dir, reminder_id)
        if ok:
            self._emit("reminders")
        return ok

    # -- coach --
    def coach_online(self) -> bool:
        settings = self.app_settings()
        return bool(settings.get("gemini_key") or os.getenv("GEMINI_API_KEY")
                    or os.getenv("GOOGLE_API_KEY"))

    def coach(self, kind: str = "plan", excuse: str = "") -> str:
        settings = self.app_settings()
        key = str(settings.get("gemini_key") or "").strip()
        previous = os.environ.get("GEMINI_API_KEY")
        if key:
            os.environ["GEMINI_API_KEY"] = key
        try:
            from core.coach import HermesCoach
            coach = HermesCoach()
            if kind == "snag":
                text = coach.resolve_snag((excuse or "").strip() or "I feel stuck",
                                          self.open_tasks())
            elif kind == "review":
                text = coach.daily_review(self.storage.get_sessions(), self.all_tasks())
            else:
                text = coach.morning_plan(self.open_tasks())
            return str(text or "")
        finally:
            if key:
                if previous is None:
                    os.environ.pop("GEMINI_API_KEY", None)
                else:
                    os.environ["GEMINI_API_KEY"] = previous

    # -- Rakez app settings (shared settings.json) --
    def app_settings(self) -> dict:
        try:
            return core_settings.load_settings(self.data_dir)
        except Exception:
            return dict(core_settings.DEFAULTS)

    def update_app_settings(self, fields: dict) -> dict:
        cfg = self.app_settings()
        for key, value in (fields or {}).items():
            if key not in core_settings.DEFAULTS:
                continue
            default = core_settings.DEFAULTS[key]
            if isinstance(default, bool):
                cfg[key] = bool(value)
            elif isinstance(default, int) and not isinstance(default, bool):
                try:
                    cfg[key] = int(value)
                except (TypeError, ValueError):
                    pass
            else:
                cfg[key] = str(value or "")
        core_settings.save_settings(self.data_dir, cfg)
        # Apply credentials / flags to the live clients right away.
        self._refresh_sync_hub(cfg)
        self._emit("settings")
        return self.app_settings()

    # -- integrations / sync --
    def _joplin_config(self, s: dict) -> tuple[str, str]:
        base = (s.get("joplin_base") or os.getenv("JOPLIN_BASE_URL")
                or "http://127.0.0.1:41184")
        token = s.get("joplin_token") or os.getenv("JOPLIN_TOKEN") or ""
        return str(base).rstrip("/"), str(token)

    def _setup_sync_hub(self, s: dict | None = None):
        """Build (once) and refresh the persistent IntegrationHub."""
        with self._sync_lock:
            s = s if s is not None else self.app_settings()
            try:
                from core.google_sync import GoogleSync
                from core.joplin import JoplinClient
                from core.notion import NotionClient
                from core.telegram import TelegramBot
                from core.sync import IntegrationHub
            except Exception:
                return self._sync_hub
            c = self._sync_clients
            base, token = self._joplin_config(s)
            if c.get("joplin") is None:
                try:
                    c["joplin"] = JoplinClient(base_url=base, token=token)
                except Exception:
                    c["joplin"] = None
            if c.get("google") is None:
                try:
                    c["google"] = GoogleSync(
                        data_dir=self.data_dir,
                        client_id=s.get("google_client_id") or os.getenv("GOOGLE_CLIENT_ID") or "",
                        client_secret=s.get("google_client_secret") or os.getenv("GOOGLE_CLIENT_SECRET") or "")
                except Exception:
                    c["google"] = None
            if c.get("notion") is None:
                try:
                    c["notion"] = NotionClient(
                        token=s.get("notion_token") or os.getenv("NOTION_TOKEN") or "",
                        database_id=s.get("notion_database_id") or os.getenv("NOTION_DATABASE_ID") or "")
                except Exception:
                    c["notion"] = None
            if c.get("telegram") is None:
                try:
                    c["telegram"] = TelegramBot(storage=self.storage)
                except Exception:
                    c["telegram"] = None
            self._refresh_sync_hub(s)
            if self._sync_hub is None:
                self._sync_hub = IntegrationHub(
                    self.storage, joplin=c.get("joplin"), google=c.get("google"),
                    notion=c.get("notion"),
                    enabled=lambda: bool(self.app_settings().get("auto_sync", True)),
                    notify_done=self._telegram_notify_done,
                    project_lookup=lambda pid: (self.storage.get_project(pid) or {}).get("name", ""),
                    joplin_folder=s.get("joplin_folder") or "Projects/Lifebot/Tasks",
                    joplin_tags=s.get("joplin_tags") or "task,lifebot")
                try:
                    self._sync_hub.attach()
                except Exception:
                    pass
            return self._sync_hub

    def _refresh_sync_hub(self, s: dict | None = None) -> None:
        """Mutate the live clients in place so settings changes apply instantly."""
        with self._sync_lock:
            s = s if s is not None else self.app_settings()
            c = self._sync_clients
            joplin = c.get("joplin")
            if joplin is not None:
                base, token = self._joplin_config(s)
                joplin.base_url = base
                joplin.token = token
            google = c.get("google")
            if google is not None:
                cid = s.get("google_client_id") or os.getenv("GOOGLE_CLIENT_ID") or ""
                secret = s.get("google_client_secret") or os.getenv("GOOGLE_CLIENT_SECRET") or ""
                if cid != getattr(google, "client_id", "") or secret != getattr(google, "client_secret", ""):
                    google.client_id = cid
                    google.client_secret = secret
                    google._cal = None
                    google._tasks = None
            notion = c.get("notion")
            if notion is not None:
                notion.token = s.get("notion_token") or os.getenv("NOTION_TOKEN") or ""
                notion.database_id = (s.get("notion_database_id")
                                      or os.getenv("NOTION_DATABASE_ID") or "")
            telegram = c.get("telegram")
            if telegram is not None:
                new_token = s.get("telegram_token") or os.getenv("TELEGRAM_BOT_TOKEN") or ""
                new_chat = s.get("telegram_chat_id") or os.getenv("TELEGRAM_CHAT_ID") or ""
                if (new_token != getattr(telegram, "token", "")
                        or str(new_chat) != str(getattr(telegram, "chat_id", ""))):
                    telegram.configure(token=new_token, chat_id=new_chat)
                    self._telegram_last_daily = ""
            hub = self._sync_hub
            if hub is not None:
                hub.joplin_folder = s.get("joplin_folder") or "Projects/Lifebot/Tasks"
                hub.joplin_tags = s.get("joplin_tags") or "task,lifebot"

    def _telegram_notify_done(self, title: str) -> None:
        """Send the 'task done' Telegram message (background, never blocks)."""
        title = (title or "").strip()
        if not title:
            return
        s = self.app_settings()
        if not s.get("telegram_reports", True):
            return
        telegram = self._sync_clients.get("telegram")
        if telegram is None:
            self._setup_sync_hub(s)
            telegram = self._sync_clients.get("telegram")
        try:
            if telegram is None or not telegram.configured:
                return
        except Exception:
            return
        try:
            remaining = len([x for x in self.storage.get_todos() if not x.get("completed")])
        except Exception:
            remaining = 0
        try:
            from core.i18n import tf as core_tf
            msg = core_tf("✅ Done: {name}\n📋 {n} task(s) left.", name=title, n=remaining)
        except Exception:
            msg = f"✅ Done: {title}\n📋 {remaining} task(s) left."
        threading.Thread(target=telegram.send, args=(msg,), daemon=True).start()

    def integration_status(self) -> list[dict]:
        s = self.app_settings()
        out: list[dict] = []

        gemini = bool(str(s.get("gemini_key") or "").strip()
                      or os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY"))
        out.append({"key": "coach", "name": "Gemini coach", "configured": gemini,
                    "status": "connected" if gemini else "offline"})

        joplin_ok = False
        try:
            from core.joplin import JoplinClient
            client = JoplinClient(base_url=s.get("joplin_base") or "http://127.0.0.1:41184",
                                  token=s.get("joplin_token") or "")
            avail = getattr(client, "available", False)
            joplin_ok = bool(avail() if callable(avail) else avail)
        except Exception:
            joplin_ok = False
        out.append({"key": "joplin", "name": "Joplin", "configured": joplin_ok,
                    "status": "configured" if joplin_ok else "not configured"})

        notion_ok = bool(str(s.get("notion_token") or "").strip()
                         and str(s.get("notion_database_id") or "").strip())
        out.append({"key": "notion", "name": "Notion", "configured": notion_ok,
                    "status": "configured" if notion_ok else "not configured"})

        telegram_ok = bool(str(s.get("telegram_token") or "").strip()
                           and str(s.get("telegram_chat_id") or "").strip())
        out.append({"key": "telegram", "name": "Telegram", "configured": telegram_ok,
                    "status": "configured" if telegram_ok else "not configured"})

        google_ok = False
        google_status = "not configured"
        try:
            from core.google_sync import GoogleSync
            gsync = GoogleSync(data_dir=self.data_dir,
                               client_id=s.get("google_client_id") or "",
                               client_secret=s.get("google_client_secret") or "")
            google_ok = bool(gsync.authorized)
            if google_ok:
                google_status = "connected"
            elif gsync.configured:
                google_status = "needs authorization"
        except Exception:
            google_ok = False
        out.append({"key": "google", "name": "Google Tasks", "configured": google_ok,
                    "status": google_status})

        cloud_label = "not signed in"
        cloud_ok = False
        try:
            from core.cloud import load_account
            acct = load_account(self.data_dir)
            user = acct.get("user") if isinstance(acct.get("user"), dict) else {}
            if acct.get("token") and acct.get("url"):
                cloud_ok = True
                cloud_label = str(user.get("email") or user.get("name")
                                  or acct.get("url") or "connected")
        except Exception:
            pass
        out.append({"key": "cloud", "name": "Rakez Cloud", "configured": cloud_ok,
                    "status": cloud_label})
        return out

    def sync_now(self, pull: bool = True) -> dict:
        """Manual full sync across every configured service; never raises.

        Always pushes/pulls the integrations the user configured (an explicit
        "Sync now" wins over ``auto_sync``) and syncs Rakez Cloud only while
        ``cloud_enabled`` is on.  Any per-service failure makes ``ok`` False so
        partial failures are never reported as success.
        """
        s = self.app_settings()
        result = {"ok": True, "pulled": 0, "joplin": {}, "google": {},
                  "notion": {}, "errors": [], "cloud": {}, "skipped": [],
                  "at": time.time()}
        hub = self._setup_sync_hub(s)
        targets = False
        if hub is not None:
            try:
                targets = bool(
                    (hub.joplin is not None and getattr(hub.joplin, "available", False))
                    or (hub.google is not None and getattr(hub.google, "authorized", False))
                    or (hub.notion is not None and getattr(hub.notion, "available", False)))
            except Exception:
                targets = False
        if targets:
            try:
                res = hub.sync_all(pull=pull) or {}
                result["pulled"] = int(res.get("pulled") or 0)
                result["joplin"] = res.get("joplin") or {}
                result["google"] = res.get("google") or {}
                result["notion"] = res.get("notion") or {}
                for err in res.get("errors") or []:
                    msg = str(err or "").strip()
                    if msg and msg not in result["errors"]:
                        result["errors"].append(msg[:200])
            except Exception as exc:
                result["errors"].append(str(exc)[:160])
        else:
            result["skipped"].append("integrations")
        try:
            from core.cloud import CloudClient, load_account, sync_with_storage
            acct = load_account(self.data_dir)
        except Exception:
            acct = {}
        if acct.get("token") and acct.get("url"):
            if bool(s.get("cloud_enabled", False)):
                try:
                    cres = sync_with_storage(
                        CloudClient(acct["url"], acct.get("token", "")), self.storage) or {}
                    result["cloud"] = cres
                    if not cres.get("ok"):
                        result["errors"].append(
                            "Rakez Cloud: " + _friendly_cloud_error(cres.get("error") or "sync failed"))
                except Exception as exc:
                    result["errors"].append(
                        "Rakez Cloud: " + _friendly_cloud_error(str(exc)[:120]))
            else:
                result["skipped"].append("cloud")
        cres = result.get("cloud") or {}
        if cres.get("ok"):
            try:
                fresh = self.app_settings()
                fresh["cloud_last_sync"] = datetime.now().strftime("%Y-%m-%d %H:%M")
                core_settings.save_settings(self.data_dir, fresh)
            except Exception:
                pass
        result["ok"] = not result["errors"]
        self._last_sync_result = dict(result)
        changed = bool(result["pulled"] or _applied_any(cres.get("applied")))
        if changed:
            self._emit("tasks")
        self._emit("sync")
        return result

    def auto_pull(self) -> dict | None:
        """Background pull of remote completions; respects auto_sync."""
        s = self.app_settings()
        if not bool(s.get("auto_sync", True)):
            return None
        hub = self._setup_sync_hub(s)
        if hub is None or not hub._has_targets():
            return None
        try:
            res = hub.pull() or {}
        except Exception as exc:
            return {"completed": 0, "errors": [str(exc)[:160]]}
        if int(res.get("completed") or 0) > 0:
            self._emit("tasks")
        return res

    def auto_cloud_sync(self) -> dict | None:
        """Background Rakez Cloud sync; only runs while cloud_enabled is on."""
        s = self.app_settings()
        if not bool(s.get("cloud_enabled", False)):
            return None
        try:
            from core.cloud import CloudClient, load_account, sync_with_storage
            acct = load_account(self.data_dir)
        except Exception:
            return None
        if not acct.get("token") or not acct.get("url"):
            return None
        try:
            res = sync_with_storage(
                CloudClient(acct["url"], acct.get("token", "")), self.storage) or {}
        except Exception as exc:
            res = {"ok": False, "error": _friendly_cloud_error(str(exc)[:120])}
        if res.get("ok"):
            try:
                fresh = self.app_settings()
                fresh["cloud_last_sync"] = datetime.now().strftime("%Y-%m-%d %H:%M")
                core_settings.save_settings(self.data_dir, fresh)
            except Exception:
                pass
            if _applied_any(res.get("applied")):
                self._emit("tasks")
        self._emit("sync")
        return res

    def check_telegram_daily(self, now: datetime | None = None) -> bool:
        """Send the daily report once when the configured hour arrives."""
        s = self.app_settings()
        if not bool(s.get("telegram_daily", False)):
            return False
        if self._sync_clients.get("telegram") is None:
            self._setup_sync_hub(s)
        else:
            self._refresh_sync_hub(s)
        telegram = self._sync_clients.get("telegram")
        try:
            if telegram is None or not telegram.configured:
                return False
        except Exception:
            return False
        now = now or datetime.now()
        try:
            hour = int(s.get("telegram_daily_hour", 20))
        except (TypeError, ValueError):
            hour = 20
        if now.hour != hour:
            return False
        today = now.date().isoformat()
        if self._telegram_last_daily == today:
            return False
        self._telegram_last_daily = today
        try:
            report = telegram.report_text(self.storage)
        except Exception:
            return False
        threading.Thread(target=telegram.send, args=(report,), daemon=True).start()
        return True

    # -- clipboard --
    def start_clipboard_watcher(self):
        if not self._clipboard_enabled or self.watcher is not None:
            return
        try:
            from core.clipboard import make_clipboard_watcher
            self.watcher = make_clipboard_watcher(self.clipboard, enabled=True)
            self.watcher.added.connect(lambda _entry: self._emit("clipboard"))
        except Exception:
            self.watcher = None

    def stop_clipboard_watcher(self):
        watcher, self.watcher = self.watcher, None
        if watcher is not None:
            try:
                watcher.stop()
            except Exception:
                pass

    def clip_entries(self, query: str = "", limit: int = 40) -> list[dict]:
        try:
            return self.clipboard.entries(query)[:max(1, int(limit))]
        except Exception:
            return []

    def add_clip(self, text: str) -> dict | None:
        entry = self.clipboard.add(text)
        if entry:
            self._emit("clipboard")
        return entry

    def copy_clip(self, clip_id: int) -> str:
        entry = self.clipboard.get(clip_id)
        if not entry:
            return ""
        system.copy_to_clipboard(entry["text"])
        return entry["text"]

    def pin_clip(self, clip_id: int, pinned: bool) -> bool:
        ok = self.clipboard.pin(clip_id, pinned)
        if ok:
            self._emit("clipboard")
        return ok

    def delete_clip(self, clip_id: int) -> bool:
        ok = self.clipboard.delete(clip_id)
        if ok:
            self._emit("clipboard")
        return ok

    def clear_clips(self, keep_pinned: bool = True) -> int:
        count = self.clipboard.clear(keep_pinned=keep_pinned)
        self._emit("clipboard")
        return count

    # -- summary --
    def snapshot(self) -> dict:
        open_tasks = self.open_tasks()
        return {
            "current_task": self.current_task,
            "open_tasks": [{
                "id": t.get("id"), "title": t.get("title"),
                "category": t.get("category"), "priority": t.get("priority", "medium"),
                "project_id": t.get("project_id", ""),
                "estimate_pomodoros": t.get("estimate_pomodoros", 1),
                "done_pomodoros": t.get("done_pomodoros", 0),
            } for t in open_tasks[:30]],
            "projects": [{"id": p.get("id"), "name": p.get("name"),
                          "total": p.get("total", 0), "done": p.get("done", 0),
                          "pct": p.get("pct", 0)} for p in self.projects()],
            "timer": self.timer.snapshot(),
            "stats": self.today_stats(),
            "reminders": [{"id": r.get("id"), "text": r.get("text"),
                           "when": r.get("when"), "repeat": r.get("repeat", "once")}
                          for r in self.reminders() if not r.get("done")][:10],
        }

    def close(self):
        self.stop_clipboard_watcher()
        hub, self._sync_hub = self._sync_hub, None
        if hub is not None:
            try:
                hub.flush(timeout=1.0)
            except Exception:
                pass
        for obj in (self.clipboard, self.storage):
            try:
                obj.close()
            except Exception:
                pass


__all__ = ["FocusTimer", "RakezBridge", "CATEGORIES", "PRIORITIES"]
