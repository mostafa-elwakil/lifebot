"""SQLite storage with JSON migration. Backward compatible API."""
from __future__ import annotations
import functools
import hashlib
import json
import sqlite3
import threading
import uuid
from pathlib import Path
from datetime import datetime, timedelta

from .models import Todo, FocusSession, utcnow


def _now() -> str:
    """UTC timestamp with microseconds - the ordering key for cloud sync."""
    return utcnow()


def _session_key(session: dict) -> str:
    """Stable id for a focus session so devices never duplicate history."""
    raw = "|".join(str(session.get(k, "")) for k in (
        "timestamp", "task", "kind", "duration_min", "category"))
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


def _locked(method):
    """Serialize DB access across threads (HTTP API shares one connection)."""
    @functools.wraps(method)
    def wrapper(self, *args, **kwargs):
        with self._lock:
            return method(self, *args, **kwargs)
    return wrapper

DEFAULT_TODOS = [
    {"title": "Core System Architecture", "category": "Deep Work"},
    {"title": "Automation Scripting", "category": "Scripting"},
    {"title": "Email & Inbox Zero", "category": "Admin"},
    {"title": "Database Ops", "category": "Ops"},
    {"title": "30 Min Cardio Workout", "category": "Exercise"},
]

CATEGORIES = ["Deep Work", "Scripting", "Admin", "Ops", "Exercise", "Project"]


class SqliteStorage:
    def __init__(self, data_dir: str | Path = "data"):
        # resolve relative to project root (parent of data_dir caller) or cwd
        base = Path(data_dir)
        if not base.is_absolute():
            # if run from project root, data/ works; else try file-adjacent
            here_project = Path(__file__).resolve().parent.parent / "data"
            base = here_project if here_project.parent.exists() else Path.cwd() / "data"
        self.data_dir = base
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = self.data_dir / "lifebot.db"
        # check_same_thread=False + RLock: the HTTP API serves each request
        # on its own thread sharing this connection.
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._lock = threading.RLock()
        # integration sync listeners: fn(event, todo_dict) — kept simple so the
        # storage layer stays free of network code (see core/sync.py)
        self._listeners: list = []
        self._init_schema()
        self._migrate_json_once()

    # --- schema ---
    def _init_schema(self):
        cur = self._conn.cursor()
        cur.execute("""
        CREATE TABLE IF NOT EXISTS todos(
            id TEXT PRIMARY KEY, title TEXT NOT NULL, category TEXT DEFAULT 'Deep Work',
            completed INTEGER DEFAULT 0, priority TEXT DEFAULT 'medium',
            estimate_pomodoros INTEGER DEFAULT 1, done_pomodoros INTEGER DEFAULT 0,
            project_id TEXT DEFAULT '', created_at TEXT, completed_at TEXT DEFAULT '',
            google_id TEXT DEFAULT '', joplin_id TEXT DEFAULT '', notion_id TEXT DEFAULT '',
            updated_at TEXT DEFAULT ''
        )""")
        cur.execute("""
        CREATE TABLE IF NOT EXISTS sessions(
            id INTEGER PRIMARY KEY AUTOINCREMENT, task TEXT, category TEXT,
            duration_min INTEGER, kind TEXT DEFAULT 'focus', timestamp TEXT,
            sync_key TEXT DEFAULT '', cloud_synced INTEGER DEFAULT 0
        )""")
        cur.execute("""
        CREATE TABLE IF NOT EXISTS projects(
            id TEXT PRIMARY KEY, name TEXT NOT NULL UNIQUE, created_at TEXT,
            updated_at TEXT DEFAULT ''
        )""")
        # deleted records travel to other devices so deletes are not undone
        cur.execute("""
        CREATE TABLE IF NOT EXISTS tombstones(
            kind TEXT NOT NULL, id TEXT NOT NULL, updated_at TEXT DEFAULT '',
            PRIMARY KEY(kind, id)
        )""")
        self._conn.commit()
        # old DBs: add the project_id column if missing
        try:
            self._conn.execute("ALTER TABLE todos ADD COLUMN project_id TEXT DEFAULT ''")
            self._conn.commit()
        except sqlite3.OperationalError:
            pass  # column already exists
        # old DBs: add completed_at (powers "done today" in the Telegram report)
        try:
            self._conn.execute("ALTER TABLE todos ADD COLUMN completed_at TEXT DEFAULT ''")
            self._conn.commit()
        except sqlite3.OperationalError:
            pass  # column already exists
        # old DBs: external ids for auto-sync (Google Tasks / Joplin / Notion)
        for column in ("google_id", "joplin_id", "notion_id"):
            try:
                self._conn.execute(f"ALTER TABLE todos ADD COLUMN {column} TEXT DEFAULT ''")
                self._conn.commit()
            except sqlite3.OperationalError:
                pass  # column already exists
        # cloud sync: change timestamps + session keys (added in 2.5.0)
        for table, columns in (
            ("todos", ("updated_at",)),
            ("projects", ("updated_at",)),
            ("sessions", ("sync_key", "cloud_synced")),
        ):
            for column in columns:
                if column == "cloud_synced":
                    ddl = f"ALTER TABLE {table} ADD COLUMN {column} INTEGER DEFAULT 0"
                else:
                    ddl = f"ALTER TABLE {table} ADD COLUMN {column} TEXT DEFAULT ''"
                try:
                    self._conn.execute(ddl)
                    self._conn.commit()
                except sqlite3.OperationalError:
                    pass  # column already exists
        # backfill: rows created before cloud sync get their last known timestamp
        self._conn.execute(
            "UPDATE todos SET updated_at=COALESCE(NULLIF(updated_at,''), created_at) "
            "WHERE updated_at IS NULL OR updated_at=''")
        self._conn.execute(
            "UPDATE projects SET updated_at=COALESCE(NULLIF(updated_at,''), created_at) "
            "WHERE updated_at IS NULL OR updated_at=''")
        self._conn.execute(
            "UPDATE sessions SET sync_key=hex(randomblob(20)) "
            "WHERE sync_key IS NULL OR sync_key=''")
        self._conn.commit()

    def _migrate_json_once(self):
        cur = self._conn.cursor()
        cur.execute("SELECT COUNT(*) AS c FROM todos")
        if cur.fetchone()["c"] > 0:
            return
        todos_json = self.data_dir / "todos.json"
        legacy: list[dict] = []
        if todos_json.exists():
            try:
                legacy = json.loads(todos_json.read_text(encoding="utf-8"))
            except Exception:
                legacy = []
        if not legacy:
            legacy = DEFAULT_TODOS
        for t in legacy:
            try:
                if not isinstance(t, dict) or not (t.get("title") or "").strip():
                    continue
                self._insert_todo(Todo.from_dict(t))
            except Exception:
                continue  # one corrupt entry must not abort migration
        # migrate sessions.json if present
        sess_json = self.data_dir / "sessions.json"
        if sess_json.exists():
            try:
                for s in json.loads(sess_json.read_text(encoding="utf-8")):
                    self.log_session(s)
            except Exception:
                pass

    _INSERT_SQL = (
        "INSERT OR REPLACE INTO todos(id,title,category,completed,priority,"
        "estimate_pomodoros,done_pomodoros,project_id,created_at,completed_at,"
        "google_id,joplin_id,notion_id,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)"
    )

    @_locked
    def _insert_todo(self, todo: Todo, commit: bool = True):
        self._conn.execute(
            self._INSERT_SQL,
            (todo.id, todo.title, todo.category, int(todo.completed), todo.priority,
             todo.estimate_pomodoros, todo.done_pomodoros, todo.project_id,
             todo.created_at, todo.completed_at, todo.google_id, todo.joplin_id,
             todo.notion_id, todo.updated_at or _now()),
        )
        if commit:
            self._conn.commit()

    # --- backward-compatible API (dicts) ---
    @_locked
    def get_todos(self) -> list[dict]:
        cur = self._conn.cursor()
        cur.execute("SELECT * FROM todos ORDER BY completed, created_at")
        return [dict(r) | {"completed": bool(r["completed"])} for r in cur.fetchall()]

    @_locked
    def save_todos(self, todos: list[dict]):
        # single transaction: a mid-loop failure must not leave an empty table
        with self._conn:
            self._conn.execute("DELETE FROM todos")
            for t in todos:
                todo = Todo.from_dict(t)
                self._conn.execute(
                    self._INSERT_SQL,
                    (todo.id, todo.title, todo.category, int(todo.completed),
                     todo.priority, todo.estimate_pomodoros, todo.done_pomodoros,
                     todo.project_id, todo.created_at, todo.completed_at,
                     todo.google_id, todo.joplin_id, todo.notion_id,
                     todo.updated_at),
                )

    # --- integration events ---
    def add_listener(self, fn) -> None:
        """Register fn(event, todo_dict) for created/updated/completed/
        reopened/deleted. Listeners must be quick and never raise."""
        if fn not in self._listeners:
            self._listeners.append(fn)

    def _emit(self, event: str, todo: dict | None) -> None:
        if not todo or not self._listeners:
            return
        for fn in list(self._listeners):
            try:
                fn(event, dict(todo))
            except Exception:
                pass  # a broken integration must never break task storage

    @_locked
    def add_todo(self, title: str, category: str = "Deep Work", priority: str = "medium",
                 estimate: int = 1, project_id: str = "") -> dict:
        title = (title or "").strip()
        if not title:
            raise ValueError("task title must not be empty")
        todo = Todo(title=title, category=category, priority=priority,
                    estimate_pomodoros=estimate, project_id=project_id)
        self._insert_todo(todo)
        created = todo.to_dict()
        self._emit("created", created)
        return created

    @_locked
    def log_session(self, session: dict):
        payload = {
            "task": session.get("task", ""),
            "category": session.get("category", "Deep Work"),
            "duration_min": int(session.get("duration_min", 25)),
            "kind": session.get("kind", "focus"),
            "timestamp": session.get("timestamp") or datetime.now().isoformat(),
        }
        key = _session_key(payload)
        exists = self._conn.execute(
            "SELECT 1 FROM sessions WHERE sync_key=? LIMIT 1", (key,)).fetchone()
        if exists:
            return  # already logged (e.g. pulled from the cloud)
        self._conn.execute(
            "INSERT INTO sessions(task,category,duration_min,kind,timestamp,sync_key,cloud_synced) "
            "VALUES(?,?,?,?,?,?,0)",
            (payload["task"], payload["category"], payload["duration_min"],
             payload["kind"], payload["timestamp"], key),
        )
        self._conn.commit()
        # auto-increment done_pomodoros for matching open task
        if payload["kind"] == "focus":
            self._conn.execute(
                "UPDATE todos SET done_pomodoros = done_pomodoros + 1, updated_at = ? "
                "WHERE title = ? AND completed = 0",
                (_now(), payload["task"]),
            )
            self._conn.commit()

    @_locked
    def get_sessions(self) -> list[dict]:
        cur = self._conn.cursor()
        cur.execute("SELECT task,category,duration_min,kind,timestamp FROM sessions ORDER BY timestamp")
        return [dict(r) for r in cur.fetchall()]

    # --- new CRUD ---
    @_locked
    def set_completed(self, todo_id_or_title: str, completed: bool = True) -> bool:
        cur = self._conn.cursor()
        cur.execute(
            "UPDATE todos SET completed=?, completed_at=?, updated_at=? "
            "WHERE id=? OR title=?",
            (int(completed),
             datetime.now().isoformat() if completed else "",
             _now(),
             todo_id_or_title, todo_id_or_title),
        )
        self._conn.commit()
        if cur.rowcount <= 0:
            return False
        todo = self.get_todo(todo_id_or_title)
        self._emit("completed" if completed else "reopened", todo)
        return True

    @_locked
    def delete_todo(self, todo_id_or_title: str) -> bool:
        todo = self.get_todo(todo_id_or_title)
        if todo is None:
            return False
        now = _now()
        cur = self._conn.cursor()
        cur.execute("DELETE FROM todos WHERE id=?", (todo["id"],))
        self._conn.execute(
            "INSERT OR REPLACE INTO tombstones(kind,id,updated_at) VALUES('todo',?,?)",
            (todo["id"], now))
        self._conn.commit()
        if cur.rowcount > 0:
            self._emit("deleted", todo)
            return True
        return False

    @_locked
    def clear_completed(self) -> int:
        cur = self._conn.cursor()
        cur.execute("SELECT * FROM todos WHERE completed=1")
        removed = [dict(r) | {"completed": True} for r in cur.fetchall()]
        now = _now()
        for todo in removed:
            self._conn.execute(
                "INSERT OR REPLACE INTO tombstones(kind,id,updated_at) VALUES('todo',?,?)",
                (todo["id"], now))
        cur.execute("DELETE FROM todos WHERE completed=1")
        self._conn.commit()
        for todo in removed:
            self._emit("deleted", todo)
        return cur.rowcount

    @_locked
    def get_todo(self, todo_id_or_title: str) -> dict | None:
        """Fetch one todo by id or exact title. Thread-safe (for the API)."""
        cur = self._conn.cursor()
        cur.execute("SELECT * FROM todos WHERE id=? OR title=?",
                    (todo_id_or_title, todo_id_or_title))
        row = cur.fetchone()
        return (dict(row) | {"completed": bool(row["completed"])}) if row else None

    @_locked
    def update_todo(self, todo_id_or_title: str, fields: dict) -> dict | None:
        """Update whitelisted fields; returns the updated todo or None."""
        allowed = {"title", "category", "priority", "completed", "project_id",
                   "estimate_pomodoros"}
        row = self.get_todo(todo_id_or_title)
        if row is None:
            return None
        sets, vals = ["updated_at=?"], [_now()]
        for k, v in fields.items():
            if k not in allowed:
                continue
            if k == "estimate_pomodoros":
                try:
                    v = max(1, int(v))
                except (TypeError, ValueError):
                    continue
            if k == "project_id":
                v = str(v or "").strip()
                if v and self.get_project(v) is None:
                    # also accept a project name
                    by_name = self.get_project_by_name(v)
                    if by_name is None:
                        raise ValueError(f"project '{v}' not found")
                    v = by_name["id"]
            if k == "completed":
                sets.append("completed=?")
                vals.append(int(bool(v)))
                # keep completed_at in sync for the "done today" report
                sets.append("completed_at=?")
                vals.append(datetime.now().isoformat() if v else "")
                continue
            sets.append(f"{k}=?")
            vals.append(v)
        if sets:
            self._conn.execute(
                f"UPDATE todos SET {', '.join(sets)} WHERE id=?", (*vals, row["id"]))
            self._conn.commit()
            updated = self.get_todo(row["id"])
            if updated is not None:
                if "completed" in fields and bool(updated["completed"]) != bool(row["completed"]):
                    self._emit("completed" if updated["completed"] else "reopened", updated)
                else:
                    self._emit("updated", updated)
            return updated
        return self.get_todo(row["id"])

    @_locked
    def set_sync_ids(self, todo_id: str, **ids) -> bool:
        """Store external ids (google_id/joplin_id/notion_id) without events."""
        allowed = {k: str(v or "") for k, v in ids.items()
                   if k in ("google_id", "joplin_id", "notion_id")}
        if not allowed:
            return False
        sets = ", ".join(f"{k}=?" for k in allowed)
        cur = self._conn.execute(
            f"UPDATE todos SET {sets} WHERE id=?", (*allowed.values(), todo_id))
        self._conn.commit()
        return cur.rowcount > 0

    @_locked
    def import_todos(self, todos: list[dict]) -> dict:
        """Merge external todos (e.g. from Joplin) skipping existing titles.

        Returns {"added": int, "skipped": int}. Never raises.
        """
        try:
            existing = {(t.get("title") or "").strip().lower()
                        for t in self.get_todos()}
            added, skipped = 0, 0
            for t in todos:
                title = (t.get("title") or "").strip()
                if not title or title.lower() in existing:
                    skipped += 1
                    continue
                cat = t.get("category") or "Deep Work"
                if cat not in CATEGORIES:
                    cat = "Deep Work"
                pri = (t.get("priority") or "medium").lower()
                if pri not in ("low", "medium", "high"):
                    pri = "medium"
                todo = Todo(title=title, category=cat,
                            completed=bool(t.get("completed", False)),
                            priority=pri,
                            google_id=str(t.get("google_id") or ""),
                            joplin_id=str(t.get("joplin_id") or ""),
                            notion_id=str(t.get("notion_id") or ""))
                self._insert_todo(todo)
                existing.add(title.lower())
                added += 1
            return {"added": added, "skipped": skipped}
        except Exception:
            return {"added": 0, "skipped": 0}

    # --- projects (grouping of tasks with progress %) ---
    @_locked
    def create_project(self, name: str) -> dict:
        name = (name or "").strip()
        if not name:
            raise ValueError("project name must not be empty")
        if self.get_project_by_name(name):
            raise ValueError(f"project '{name}' already exists")
        pid = uuid.uuid4().hex[:8]
        created = {"id": pid, "name": name, "created_at": datetime.now().isoformat()}
        self._conn.execute(
            "INSERT INTO projects(id,name,created_at,updated_at) VALUES(?,?,?,?)",
            (pid, name, created["created_at"], _now()))
        self._conn.commit()
        created.update(total=0, done=0, pct=0)
        return created

    @_locked
    def get_project_by_name(self, name: str) -> dict | None:
        name = (name or "").strip().lower()
        if not name:
            return None
        cur = self._conn.cursor()
        cur.execute("SELECT id FROM projects WHERE lower(name)=?", (name,))
        row = cur.fetchone()
        return self.get_project(row["id"]) if row else None

    @_locked
    def get_project(self, project_id: str) -> dict | None:
        cur = self._conn.cursor()
        cur.execute("SELECT * FROM projects WHERE id=?", (project_id,))
        row = cur.fetchone()
        if row is None:
            return None
        p = dict(row)
        cur.execute(
            "SELECT COUNT(*) AS total, SUM(completed) AS done "
            "FROM todos WHERE project_id=?", (project_id,))
        s = cur.fetchone()
        total = int(s["total"] or 0)
        done = int(s["done"] or 0)
        p.update(total=total, done=done,
                 pct=round(done / total * 100) if total else 0)
        return p

    @_locked
    def get_projects(self) -> list[dict]:
        cur = self._conn.cursor()
        cur.execute("SELECT id FROM projects ORDER BY created_at")
        return [self.get_project(r["id"]) for r in cur.fetchall()]

    @_locked
    def delete_project(self, project_id_or_name: str) -> bool:
        """Delete a project; its tasks stay but become unassigned."""
        cur = self._conn.cursor()
        cur.execute("SELECT id FROM projects WHERE id=? OR name=?",
                    (project_id_or_name, project_id_or_name))
        row = cur.fetchone()
        if row is None:
            return False
        now = _now()
        self._conn.execute(
            "UPDATE todos SET project_id='', updated_at=? WHERE project_id=?",
            (now, row["id"]))
        self._conn.execute("DELETE FROM projects WHERE id=?", (row["id"],))
        self._conn.execute(
            "INSERT OR REPLACE INTO tombstones(kind,id,updated_at) VALUES('project',?,?)",
            (row["id"], now))
        self._conn.commit()
        return True

    @_locked
    def get_project_todos(self, project_id: str) -> list[dict]:
        """Tasks of one project, open first then oldest."""
        cur = self._conn.cursor()
        cur.execute("SELECT * FROM todos WHERE project_id=? ORDER BY completed, created_at",
                    (project_id,))
        return [dict(r) | {"completed": bool(r["completed"])} for r in cur.fetchall()]

    # --- cloud sync (Rakez Cloud or a self-hosted server) ---
    @_locked
    def sync_state(self, include_sessions: bool = True) -> dict:
        """Everything a sync client needs to push + merge (never raises)."""
        todo_rows = [dict(r) | {"completed": bool(r["completed"])}
                     for r in self._conn.execute("SELECT * FROM todos").fetchall()]
        project_rows = [dict(r) for r in
                        self._conn.execute("SELECT * FROM projects").fetchall()]
        tombs = [dict(r) for r in
                 self._conn.execute("SELECT * FROM tombstones").fetchall()]
        sessions: list[dict] = []
        if include_sessions:
            for r in self._conn.execute(
                    "SELECT * FROM sessions WHERE cloud_synced=0").fetchall():
                sessions.append({
                    "sync_key": r["sync_key"], "task": r["task"],
                    "category": r["category"], "duration_min": r["duration_min"],
                    "kind": r["kind"], "timestamp": r["timestamp"],
                })
        return {"todos": todo_rows, "projects": project_rows,
                "tombstones": tombs, "sessions": sessions}

    @_locked
    def mark_sessions_synced(self, keys: list[str]) -> int:
        """Mark pushed sessions so they are not sent again."""
        if not keys:
            return 0
        total = 0
        for key in keys:
            cur = self._conn.execute(
                "UPDATE sessions SET cloud_synced=1 WHERE sync_key=?", (key,))
            total += max(0, cur.rowcount)
        self._conn.commit()
        return total

    @_locked
    def apply_remote(self, payload: dict) -> dict:
        """Merge a server snapshot into the local DB (last write wins).

        The server returns the full picture, so this also imports tasks created
        on another device and removes ones deleted there. Integration events
        are emitted only for visible changes (new / completed / deleted).
        """
        changed = {"todos": 0, "projects": 0, "sessions": 0, "deleted": 0}
        events: list[tuple[str, dict]] = []
        try:
            for tomb in payload.get("tombstones") or []:
                kind = str(tomb.get("kind") or "")
                rid = str(tomb.get("id") or "")
                ts = str(tomb.get("updated_at") or "")
                if not rid:
                    continue
                applied_delete = False
                if kind == "todo":
                    local = self.get_todo(rid)
                    if local and (local.get("updated_at") or "") <= ts:
                        self._conn.execute("DELETE FROM todos WHERE id=?", (rid,))
                        changed["deleted"] += 1
                        events.append(("deleted", local))
                        applied_delete = True
                elif kind == "project":
                    row = self._conn.execute(
                        "SELECT * FROM projects WHERE id=?", (rid,)).fetchone()
                    if row and (row["updated_at"] or "") <= ts:
                        self._conn.execute("DELETE FROM projects WHERE id=?", (rid,))
                        changed["deleted"] += 1
                        applied_delete = True
                # keep the tombstone only when it actually won; a newer local
                # edit must not be shadowed by a stale remote delete
                if ts and applied_delete:
                    self._conn.execute(
                        "INSERT OR REPLACE INTO tombstones(kind,id,updated_at) "
                        "VALUES(?,?,?)", (kind, rid, ts))

            for p in payload.get("projects") or []:
                pid = str(p.get("id") or "")
                name = (p.get("name") or "").strip()
                if not pid or not name:
                    continue
                ts = str(p.get("updated_at") or "")
                tomb = self._conn.execute(
                    "SELECT updated_at FROM tombstones WHERE kind='project' AND id=?",
                    (pid,)).fetchone()
                if tomb is not None and (tomb["updated_at"] or "") >= ts:
                    continue  # deleted here more recently than this snapshot
                row = self._conn.execute(
                    "SELECT * FROM projects WHERE id=?", (pid,)).fetchone()
                if row is not None and (row["updated_at"] or "") >= ts:
                    continue  # same snapshot (already pushed) or newer locally
                self._conn.execute(
                    "INSERT OR REPLACE INTO projects(id,name,created_at,updated_at) "
                    "VALUES(?,?,?,?)",
                    (pid, name, p.get("created_at") or datetime.now().isoformat(),
                     ts or _now()))
                changed["projects"] += 1

            for t in payload.get("todos") or []:
                tid = str(t.get("id") or "")
                if not tid or not (t.get("title") or "").strip():
                    continue
                ts = str(t.get("updated_at") or "")
                local = self.get_todo(tid)
                tomb = self._conn.execute(
                    "SELECT updated_at FROM tombstones WHERE kind='todo' AND id=?",
                    (tid,)).fetchone()
                if tomb is not None and (tomb["updated_at"] or "") >= ts:
                    continue  # deleted here more recently than this snapshot
                if local is not None and (local.get("updated_at") or "") >= ts:
                    continue  # same snapshot (already pushed) or newer locally
                todo = Todo.from_dict(t)
                self._insert_todo(todo, commit=False)
                changed["todos"] += 1
                if local is None:
                    events.append(("completed" if todo.completed else "created",
                                   todo.to_dict()))
                elif bool(local["completed"]) != bool(todo.completed):
                    events.append(("completed" if todo.completed else "reopened",
                                   todo.to_dict()))
                elif any(local.get(k) != todo.to_dict().get(k) for k in
                         ("title", "category", "priority", "project_id")):
                    events.append(("updated", todo.to_dict()))

            for s in payload.get("sessions") or []:
                key = str(s.get("sync_key") or "") or _session_key(s)
                exists = self._conn.execute(
                    "SELECT 1 FROM sessions WHERE sync_key=? LIMIT 1",
                    (key,)).fetchone()
                if exists:
                    continue
                self._conn.execute(
                    "INSERT INTO sessions(task,category,duration_min,kind,timestamp,"
                    "sync_key,cloud_synced) VALUES(?,?,?,?,?,?,1)",
                    (s.get("task", ""), s.get("category", "Deep Work"),
                     int(s.get("duration_min", 25) or 25), s.get("kind", "focus"),
                     s.get("timestamp") or datetime.now().isoformat(), key))
                changed["sessions"] += 1
            self._conn.commit()
        except Exception:
            try:
                self._conn.rollback()
            except Exception:
                pass
        for event, todo in events:
            self._emit(event, todo)
        return changed

    # --- stats ---
    @_locked
    def stats(self, days: int = 7) -> dict:
        sessions = self.get_sessions()
        todos = self.get_todos()
        cutoff = (datetime.now() - timedelta(days=days)).isoformat()
        recent = [s for s in sessions if s.get("timestamp", "") >= cutoff and s.get("kind", "focus") == "focus"]
        mins = sum(int(s.get("duration_min", 0)) for s in recent)
        by_cat: dict[str, int] = {}
        for s in recent:
            by_cat[s.get("category", "?")] = by_cat.get(s.get("category", "?"), 0) + int(s.get("duration_min", 0))
        # streak: consecutive days with >=1 focus session
        days_with = sorted({s.get("timestamp", "")[:10] for s in sessions if s.get("kind", "focus") == "focus"})
        streak = 0
        day = datetime.now().date()
        dayset = set(days_with)
        while day.isoformat() in dayset:
            streak += 1
            day -= timedelta(days=1)
        return {
            "total_logged_sessions": len(sessions),
            "recent_sessions": len(recent),
            "recent_focus_minutes": mins,
            "total_tasks_count": len(todos),
            "open_tasks": sum(1 for t in todos if not t.get("completed")),
            "done_tasks": sum(1 for t in todos if t.get("completed")),
            "by_category_min": by_cat,
            "streak_days": streak,
        }

    @_locked
    def close(self):
        try:
            self._conn.commit()
            self._conn.close()
        except Exception:
            pass


# Keep old name working for run_lifebot.py
SimpleStorage = SqliteStorage
