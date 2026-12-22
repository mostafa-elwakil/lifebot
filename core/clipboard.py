"""Clipboard history for Rakez, inspired by NotchPixel's clipboard shelf.

* Every copied text lands in a small SQLite database (``clipboard.db``).
* On Windows the text is encrypted at rest with the current user's DPAPI key
  (``CryptProtectData``), so another Windows account cannot read it.
* Copies flagged by password managers (the Windows clipboard exclusion /
  "do not include in history" formats) are skipped before they reach disk.
* Pinned lines are never trimmed; duplicates move to the top instead of
  piling up.

The store is pure stdlib; the optional Qt watcher at the bottom is imported
lazily so tests and the CLI can use the store without a QApplication.
"""
from __future__ import annotations
import ctypes
import hashlib
import os
import sqlite3
import threading
from datetime import datetime
from pathlib import Path

FILENAME = "clipboard.db"
MAX_TEXT_LEN = 100_000
DEFAULT_LIMIT = 200

#: Windows clipboard formats set by password managers / sensitive sources.
_SENSITIVE_MARKERS = (
    "ExcludeClipboardContentFromMonitorProcessing",
    "CanIncludeInClipboardHistory",
    "CanUploadToCloudClipboard",
)


# --------------------------------------------------------------------------
# DPAPI (Windows) with a portable plaintext fallback for other platforms
# --------------------------------------------------------------------------
class _DataBlob(ctypes.Structure):
    _fields_ = [
        ("cbData", ctypes.c_uint32),
        ("pbData", ctypes.POINTER(ctypes.c_char)),
    ]


def _protect(data: bytes) -> bytes:
    """Encrypt for the current Windows user; prefix records the scheme."""
    if os.name != "nt":
        return b"P:" + data
    try:
        crypt32 = ctypes.windll.crypt32
        kernel32 = ctypes.windll.kernel32
        blob_in = _DataBlob(len(data), ctypes.cast(
            ctypes.create_string_buffer(data, len(data)),
            ctypes.POINTER(ctypes.c_char)))
        blob_out = _DataBlob()
        ok = crypt32.CryptProtectData(
            ctypes.byref(blob_in), None, None, None, None, 0,
            ctypes.byref(blob_out))
        if not ok:
            return b"P:" + data
        try:
            out = ctypes.string_at(blob_out.pbData, blob_out.cbData)
        finally:
            kernel32.LocalFree(blob_out.pbData)
        return b"D:" + out
    except Exception:
        return b"P:" + data


def _unprotect(blob: bytes) -> bytes:
    """Decrypt a record written by :func:`_protect`; never raises."""
    if not blob:
        return b""
    if blob.startswith(b"P:"):
        return blob[2:]
    if blob.startswith(b"D:") and os.name == "nt":
        payload = blob[2:]
        try:
            crypt32 = ctypes.windll.crypt32
            kernel32 = ctypes.windll.kernel32
            blob_in = _DataBlob(len(payload), ctypes.cast(
                ctypes.create_string_buffer(payload, len(payload)),
                ctypes.POINTER(ctypes.c_char)))
            blob_out = _DataBlob()
            ok = crypt32.CryptUnprotectData(
                ctypes.byref(blob_in), None, None, None, None, 0,
                ctypes.byref(blob_out))
            if not ok:
                return b""
            try:
                return ctypes.string_at(blob_out.pbData, blob_out.cbData)
            finally:
                kernel32.LocalFree(blob_out.pbData)
        except Exception:
            return b""
    return blob


def _hash_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", errors="replace")).hexdigest()


def clipboard_is_sensitive(mime) -> bool:
    """True when the clipboard data asks to stay out of history/monitors.

    Password managers on Windows set ``ExcludeClipboardContentFromMonitorProcessing``
    or a zero-valued ``CanIncludeInClipboardHistory``. Qt surfaces those as
    ``application/x-qt-windows-mime;value="..."`` formats, so we match on a
    substring and treat the "can include" flags as sensitive only when zero.
    """
    if mime is None:
        return False
    try:
        formats = [str(f) for f in mime.formats()]
    except Exception:
        return False
    lowered = [f.lower() for f in formats]
    for fmt, low in zip(formats, lowered):
        if "excludeclipboardcontentfrommonitorprocessing" in low:
            return True
        if "canincludeinclipboardhistory" in low or "canuploadtocloudclipboard" in low:
            try:
                value = bytes(mime.data(fmt))
            except Exception:
                value = b""
            if value[:1] == b"\x00":
                return True
    return False


class ClipboardStore:
    """SQLite-backed clipboard history with optional DPAPI encryption."""

    def __init__(self, data_dir: str | Path = "data", limit: int = DEFAULT_LIMIT):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = self.data_dir / FILENAME
        self._lock = threading.RLock()
        try:
            self.limit = max(10, min(2000, int(limit)))
        except (TypeError, ValueError):
            self.limit = DEFAULT_LIMIT
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self):
        self._conn.execute(
            """CREATE TABLE IF NOT EXISTS clips(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                hash TEXT NOT NULL,
                body BLOB NOT NULL,
                pinned INTEGER DEFAULT 0,
                created_at TEXT NOT NULL
            )""")
        self._conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_clips_created ON clips(created_at DESC)")
        self._conn.commit()

    def set_limit(self, limit: int) -> None:
        try:
            self.limit = max(10, min(2000, int(limit)))
        except (TypeError, ValueError):
            return
        self.trim()

    def trim(self) -> None:
        """Drop the oldest unpinned lines beyond the configured limit."""
        with self._lock:
            self._trim_locked()

    def _row_to_entry(self, row) -> dict | None:
        try:
            text = _unprotect(bytes(row["body"])).decode("utf-8", errors="replace")
        except Exception:
            return None
        if not text:
            return None
        return {
            "id": int(row["id"]),
            "text": text,
            "pinned": bool(row["pinned"]),
            "created_at": row["created_at"],
        }

    def add(self, text: str) -> dict | None:
        """Store a copied string. Returns the entry, or None when skipped."""
        if not isinstance(text, str):
            return None
        if not text.strip() or len(text) > MAX_TEXT_LEN:
            return None
        digest = _hash_text(text)
        now = datetime.now().isoformat(timespec="microseconds")
        with self._lock:
            cur = self._conn.cursor()
            # the same line copied again moves to the top instead of duplicating
            cur.execute("SELECT id FROM clips WHERE hash=? ORDER BY pinned DESC, id DESC LIMIT 1",
                        (digest,))
            existing = cur.fetchone()
            if existing is not None:
                cur.execute("UPDATE clips SET created_at=? WHERE id=?",
                            (now, existing["id"]))
                self._conn.commit()
                cur.execute("SELECT * FROM clips WHERE id=?", (existing["id"],))
                entry = self._row_to_entry(cur.fetchone())
                self._trim_locked()
                return entry
            cur.execute(
                "INSERT INTO clips(hash, body, pinned, created_at) VALUES(?,?,0,?)",
                (digest, sqlite3.Binary(_protect(text.encode("utf-8"))), now))
            new_id = cur.lastrowid
            self._conn.commit()
            self._trim_locked()
            cur.execute("SELECT * FROM clips WHERE id=?", (new_id,))
            row = cur.fetchone()
            return self._row_to_entry(row) if row else None

    def _trim_locked(self):
        """Drop the oldest unpinned lines beyond the configured limit."""
        cur = self._conn.cursor()
        cur.execute("SELECT id FROM clips WHERE pinned=0 ORDER BY created_at DESC, id DESC")
        rows = cur.fetchall()
        excess = [r["id"] for r in rows[self.limit:]]
        if excess:
            cur.executemany("DELETE FROM clips WHERE id=?", [(i,) for i in excess])
            self._conn.commit()

    def entries(self, query: str = "") -> list[dict]:
        """Newest pinned-first list, optionally filtered by a substring."""
        needle = (query or "").strip().casefold()
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM clips ORDER BY pinned DESC, created_at DESC, id DESC"
            ).fetchall()
        out = []
        for row in rows:
            entry = self._row_to_entry(row)
            if entry is None:
                continue
            if needle and needle not in entry["text"].casefold():
                continue
            out.append(entry)
        return out

    def get(self, clip_id: int) -> dict | None:
        with self._lock:
            row = self._conn.execute("SELECT * FROM clips WHERE id=?", (int(clip_id),)).fetchone()
        return self._row_to_entry(row) if row else None

    def pin(self, clip_id: int, pinned: bool = True) -> bool:
        with self._lock:
            cur = self._conn.execute(
                "UPDATE clips SET pinned=? WHERE id=?", (int(bool(pinned)), int(clip_id)))
            self._conn.commit()
            return cur.rowcount > 0

    def delete(self, clip_id: int) -> bool:
        with self._lock:
            cur = self._conn.execute("DELETE FROM clips WHERE id=?", (int(clip_id),))
            self._conn.commit()
            return cur.rowcount > 0

    def clear(self, keep_pinned: bool = True) -> int:
        with self._lock:
            cur = self._conn.cursor()
            if keep_pinned:
                cur.execute("DELETE FROM clips WHERE pinned=0")
            else:
                cur.execute("DELETE FROM clips")
            self._conn.commit()
            return cur.rowcount

    def count(self) -> int:
        with self._lock:
            row = self._conn.execute("SELECT COUNT(*) AS c FROM clips").fetchone()
        return int(row["c"]) if row else 0

    def close(self) -> None:
        with self._lock:
            try:
                self._conn.commit()
                self._conn.close()
            except Exception:
                pass


# --------------------------------------------------------------------------
# Qt watcher (optional; needs PyQt6)
# --------------------------------------------------------------------------
def make_clipboard_watcher(store: ClipboardStore, enabled: bool = True, parent=None):
    """Build a QObject that mirrors QClipboard text into ``store``."""
    from PyQt6.QtCore import QObject, pyqtSignal
    from PyQt6.QtWidgets import QApplication

    class ClipboardWatcher(QObject):
        added = pyqtSignal(dict)

        def __init__(self):
            super().__init__(parent)
            self.store = store
            self.enabled = bool(enabled)
            self._paused = False
            self._last_hash = ""
            app = QApplication.instance()
            self._clipboard = app.clipboard() if app is not None else None
            if self._clipboard is not None:
                self._clipboard.dataChanged.connect(self._on_changed)

        def set_enabled(self, enabled: bool):
            self.enabled = bool(enabled)

        def pause(self):
            self._paused = True

        def resume(self):
            self._paused = False

        def stop(self):
            """Disconnect from the clipboard; safe to call more than once."""
            self.enabled = False
            if self._clipboard is not None:
                try:
                    self._clipboard.dataChanged.disconnect(self._on_changed)
                except Exception:
                    pass
                self._clipboard = None

        def _on_changed(self):
            if not self.enabled or self._paused or self._clipboard is None:
                return
            try:
                mime = self._clipboard.mimeData()
            except Exception:
                return
            if mime is None or not mime.hasText() or clipboard_is_sensitive(mime):
                return
            try:
                text = mime.text()
            except Exception:
                return
            if not text or not text.strip():
                return
            digest = _hash_text(text)
            if digest == self._last_hash:
                return
            self._last_hash = digest
            try:
                entry = self.store.add(text)
            except Exception:
                entry = None  # store may already be closed during shutdown
            if entry is not None:
                try:
                    self.added.emit(entry)
                except Exception:
                    pass

    return ClipboardWatcher()
