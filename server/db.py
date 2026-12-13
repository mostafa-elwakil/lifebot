"""SQLite persistence for the cloud server: users, tokens, tickets, records.

One database file, one connection guarded by a lock (the HTTP server handles
each request on its own thread). Records are stored as JSON payloads so the
desktop app can add fields without a server migration.
"""
from __future__ import annotations
import hashlib
import json
import secrets
import sqlite3
import threading
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path


def now_utc() -> str:
    return datetime.now(timezone.utc).replace(tzinfo=None).isoformat(timespec="microseconds")


def _session_key(session: dict) -> str:
    raw = "|".join(str(session.get(k, "")) for k in (
        "timestamp", "task", "kind", "duration_min", "category"))
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class CloudDB:
    def __init__(self, data_dir: str | Path):
        base = Path(data_dir)
        base.mkdir(parents=True, exist_ok=True)
        self.path = base / "cloud.db"
        self._conn = sqlite3.connect(str(self.path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._lock = threading.RLock()
        self._init_schema()

    def _init_schema(self):
        with self._lock, self._conn:
            self._conn.executescript("""
            CREATE TABLE IF NOT EXISTS users(
                id TEXT PRIMARY KEY,
                provider TEXT NOT NULL,
                subject TEXT NOT NULL,
                email TEXT DEFAULT '',
                name TEXT DEFAULT '',
                avatar TEXT DEFAULT '',
                created_at TEXT,
                last_login TEXT,
                UNIQUE(provider, subject)
            );
            CREATE TABLE IF NOT EXISTS login_tickets(
                ticket TEXT PRIMARY KEY,
                provider TEXT NOT NULL,
                created_at TEXT,
                user_id TEXT DEFAULT '',
                consumed INTEGER DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS auth_sessions(
                token_hash TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                created_at TEXT,
                last_used TEXT
            );
            CREATE TABLE IF NOT EXISTS todos(
                user_id TEXT NOT NULL, id TEXT NOT NULL,
                payload TEXT NOT NULL, updated_at TEXT DEFAULT '',
                deleted INTEGER DEFAULT 0,
                PRIMARY KEY(user_id, id)
            );
            CREATE TABLE IF NOT EXISTS projects(
                user_id TEXT NOT NULL, id TEXT NOT NULL,
                payload TEXT NOT NULL, updated_at TEXT DEFAULT '',
                deleted INTEGER DEFAULT 0,
                PRIMARY KEY(user_id, id)
            );
            CREATE TABLE IF NOT EXISTS focus_sessions(
                user_id TEXT NOT NULL, key TEXT NOT NULL,
                payload TEXT NOT NULL,
                PRIMARY KEY(user_id, key)
            );
            """)

    # --- users ---
    def upsert_user(self, profile: dict) -> dict:
        """Create or refresh the account behind an OAuth identity."""
        provider = str(profile.get("provider") or "")
        subject = str(profile.get("subject") or "")
        if not provider or not subject:
            raise ValueError("provider and subject are required")
        with self._lock, self._conn:
            row = self._conn.execute(
                "SELECT * FROM users WHERE provider=? AND subject=?",
                (provider, subject)).fetchone()
            stamp = now_utc()
            if row is None:
                uid = uuid.uuid4().hex
                self._conn.execute(
                    "INSERT INTO users(id,provider,subject,email,name,avatar,"
                    "created_at,last_login) VALUES(?,?,?,?,?,?,?,?)",
                    (uid, provider, subject, str(profile.get("email") or ""),
                     str(profile.get("name") or ""), str(profile.get("avatar") or ""),
                     stamp, stamp))
                row = self._conn.execute(
                    "SELECT * FROM users WHERE id=?", (uid,)).fetchone()
            else:
                self._conn.execute(
                    "UPDATE users SET email=COALESCE(NULLIF(?,''),email), "
                    "name=COALESCE(NULLIF(?,''),name), "
                    "avatar=COALESCE(NULLIF(?,''),avatar), last_login=? WHERE id=?",
                    (str(profile.get("email") or ""), str(profile.get("name") or ""),
                     str(profile.get("avatar") or ""), stamp, row["id"]))
                row = self._conn.execute(
                    "SELECT * FROM users WHERE id=?", (row["id"],)).fetchone()
        return self._public_user(row)

    @staticmethod
    def _public_user(row) -> dict:
        return {"id": row["id"], "email": row["email"], "name": row["name"],
                "avatar": row["avatar"], "provider": row["provider"],
                "created_at": row["created_at"]}

    def get_user(self, user_id: str) -> dict | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
        return self._public_user(row) if row else None

    # --- login tickets (one machine asks, the browser confirms) ---
    def create_ticket(self, provider: str) -> str:
        ticket = secrets.token_urlsafe(32)
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO login_tickets(ticket,provider,created_at) VALUES(?,?,?)",
                (ticket, provider, now_utc()))
        return ticket

    def get_ticket(self, ticket: str, ttl_seconds: int = 900) -> dict | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM login_tickets WHERE ticket=?", (ticket,)).fetchone()
        if row is None or row["consumed"]:
            return None
        try:
            created = datetime.fromisoformat(row["created_at"])
        except Exception:
            return None
        if datetime.now(timezone.utc).replace(tzinfo=None) - created > timedelta(seconds=ttl_seconds):
            return None
        return dict(row)

    def complete_ticket(self, ticket: str, user_id: str) -> bool:
        with self._lock, self._conn:
            cur = self._conn.execute(
                "UPDATE login_tickets SET user_id=? WHERE ticket=? AND consumed=0",
                (user_id, ticket))
        return cur.rowcount > 0

    def consume_ticket(self, ticket: str) -> dict | None:
        """Atomically read + burn a completed ticket (the polling client)."""
        with self._lock, self._conn:
            row = self._conn.execute(
                "SELECT * FROM login_tickets WHERE ticket=? AND consumed=0",
                (ticket,)).fetchone()
            if row is None or not row["user_id"]:
                return None
            self._conn.execute(
                "UPDATE login_tickets SET consumed=1 WHERE ticket=?", (ticket,))
        return dict(row)

    def prune_tickets(self, ttl_seconds: int = 900) -> None:
        cutoff = (datetime.now(timezone.utc).replace(tzinfo=None)
                  - timedelta(seconds=ttl_seconds)).isoformat(timespec="microseconds")
        with self._lock, self._conn:
            self._conn.execute(
                "DELETE FROM login_tickets WHERE created_at < ? OR consumed=1",
                (cutoff,))

    # --- bearer tokens ---
    def issue_token(self, user_id: str) -> str:
        token = secrets.token_urlsafe(32)
        stamp = now_utc()
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO auth_sessions(token_hash,user_id,created_at,last_used) "
                "VALUES(?,?,?,?)", (_hash_token(token), user_id, stamp, stamp))
        return token

    def user_for_token(self, token: str, max_age_days: int = 180) -> dict | None:
        if not token:
            return None
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM auth_sessions WHERE token_hash=?",
                (_hash_token(token),)).fetchone()
            if row is None:
                return None
            try:
                created = datetime.fromisoformat(row["created_at"])
            except Exception:
                created = None
            if created and (datetime.now(timezone.utc).replace(tzinfo=None)
                            - created > timedelta(days=max_age_days)):
                return None
            self._conn.execute(
                "UPDATE auth_sessions SET last_used=? WHERE token_hash=?",
                (now_utc(), row["token_hash"]))
            self._conn.commit()
        return self.get_user(row["user_id"])

    def revoke_token(self, token: str) -> bool:
        with self._lock, self._conn:
            cur = self._conn.execute(
                "DELETE FROM auth_sessions WHERE token_hash=?",
                (_hash_token(token),))
        return cur.rowcount > 0

    # --- record sync ---
    def merge(self, user_id: str, payload: dict) -> dict:
        """Apply a client snapshot with last-write-wins, then return the merge."""
        for table in ("todos", "projects"):
            for rec in payload.get(table) or []:
                if not isinstance(rec, dict):
                    continue
                rid = str(rec.get("id") or "")
                if not rid:
                    continue
                ts = str(rec.get("updated_at") or "") or now_utc()
                rec = dict(rec)
                rec["updated_at"] = ts
                self._upsert(table, user_id, rid, rec, ts, deleted=0)

        for tomb in payload.get("tombstones") or []:
            if not isinstance(tomb, dict):
                continue
            table = {"todo": "todos", "project": "projects"}.get(str(tomb.get("kind") or ""))
            rid = str(tomb.get("id") or "")
            if not table or not rid:
                continue
            ts = str(tomb.get("updated_at") or "") or now_utc()
            self._upsert(table, user_id, rid, {"id": rid, "updated_at": ts},
                         ts, deleted=1)

        for session in payload.get("sessions") or []:
            if not isinstance(session, dict):
                continue
            key = str(session.get("sync_key") or "") or _session_key(session)
            body = json.dumps(session, ensure_ascii=False)
            with self._lock, self._conn:
                self._conn.execute(
                    "INSERT OR IGNORE INTO focus_sessions(user_id,key,payload) "
                    "VALUES(?,?,?)", (user_id, key, body))
        return self.snapshot(user_id)

    def _upsert(self, table: str, user_id: str, rid: str, rec: dict,
                ts: str, deleted: int) -> None:
        body = json.dumps(rec, ensure_ascii=False)
        with self._lock, self._conn:
            row = self._conn.execute(
                f"SELECT updated_at, deleted FROM {table} WHERE user_id=? AND id=?",
                (user_id, rid)).fetchone()
            if row is not None:
                # never let an older snapshot overturn a newer record
                if (row["updated_at"] or "") > ts:
                    return
                if row["updated_at"] == ts and row["deleted"] and not deleted:
                    return
            self._conn.execute(
                f"INSERT OR REPLACE INTO {table}(user_id,id,payload,updated_at,deleted) "
                "VALUES(?,?,?,?,?)", (user_id, rid, body, ts, int(deleted)))

    def snapshot(self, user_id: str) -> dict:
        out = {"todos": [], "projects": [], "tombstones": [], "sessions": []}
        with self._lock:
            for table, key in (("todos", "todos"), ("projects", "projects")):
                for row in self._conn.execute(
                        f"SELECT payload,deleted FROM {table} WHERE user_id=?",
                        (user_id,)).fetchall():
                    try:
                        rec = json.loads(row["payload"])
                    except Exception:
                        continue
                    if row["deleted"]:
                        out["tombstones"].append({
                            "kind": "todo" if key == "todos" else "project",
                            "id": rec.get("id", ""),
                            "updated_at": rec.get("updated_at", ""),
                        })
                    else:
                        out[key].append(rec)
            for row in self._conn.execute(
                    "SELECT payload FROM focus_sessions WHERE user_id=?",
                    (user_id,)).fetchall():
                try:
                    out["sessions"].append(json.loads(row["payload"]))
                except Exception:
                    continue
        return out

    def stats(self) -> dict:
        with self._lock:
            users = self._conn.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"]
            todos = self._conn.execute("SELECT COUNT(*) AS c FROM todos").fetchone()["c"]
        return {"users": int(users), "tasks": int(todos)}

    def close(self) -> None:
        try:
            with self._lock:
                self._conn.commit()
                self._conn.close()
        except Exception:
            pass
