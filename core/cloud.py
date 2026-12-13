"""Client for an optional Rakez Cloud server (self-hosted).

Signing in is a browser flow: `start_login()` returns a URL to open, then
`poll_login()` is called until the server hands over a token. Local mode never
touches this module - the desktop app stays fully offline by default.
"""
from __future__ import annotations
import json
import os
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from datetime import datetime
from pathlib import Path

TIMEOUT = 20
SYNC_TIMEOUT = 90
USER_AGENT = "RakezDesktop/2.5 (+https://mostafa-elwakil.github.io/lifebot/)"
ACCOUNT_FILE = "cloud.json"


def normalize_url(url: str) -> str:
    """'example.com/' -> 'https://example.com' (localhost keeps http)."""
    url = (url or "").strip().rstrip("/")
    if not url:
        return ""
    if not urllib.parse.urlparse(url).scheme:
        host = url.split("/", 1)[0].split(":", 1)[0].lower()
        scheme = "http" if host in ("localhost", "127.0.0.1", "::1") else "https"
        url = f"{scheme}://{url}"
    return url


def account_path(data_dir: str | Path) -> Path:
    return Path(data_dir) / ACCOUNT_FILE


def load_account(data_dir: str | Path) -> dict:
    """Read the saved token; returns {} when nobody is signed in. Never raises."""
    try:
        p = account_path(data_dir)
        if not p.exists():
            return {}
        data = json.loads(p.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return {}
        data["url"] = normalize_url(data.get("url", ""))
        return data
    except Exception:
        return {}


def save_account(data_dir: str | Path, url: str, token: str, user: dict | None = None) -> bool:
    """Persist url/token/user in a private file (0600 on Linux)."""
    try:
        p = account_path(data_dir)
        p.parent.mkdir(parents=True, exist_ok=True)
        payload = {"url": normalize_url(url), "token": token or "",
                   "user": user or {}, "saved_at": datetime.now().isoformat()}
        p.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        try:
            os.chmod(p, 0o600)
        except OSError:
            pass
        return True
    except Exception:
        return False


def clear_account(data_dir: str | Path) -> None:
    try:
        account_path(data_dir).unlink(missing_ok=True)
    except Exception:
        pass


class CloudClient:
    def __init__(self, base_url: str, token: str = "", timeout: int = TIMEOUT):
        self.base_url = normalize_url(base_url)
        self.token = token or ""
        self.timeout = timeout

    # -- transport -------------------------------------------------------
    def _request(self, method: str, path: str, payload: dict | None = None,
                 auth: bool = True, timeout: int | None = None) -> dict:
        if not self.base_url:
            return {"ok": False, "error": "no server URL configured"}
        url = f"{self.base_url}{path}"
        data = None
        headers = {"Accept": "application/json", "User-Agent": USER_AGENT}
        if payload is not None:
            data = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"
        if auth and self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        req = urllib.request.Request(url, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout or self.timeout) as resp:
                raw = resp.read().decode("utf-8", "replace")
                body = json.loads(raw) if raw else {}
                if isinstance(body, dict):
                    body.setdefault("ok", True)
                    return body
                return {"ok": True, "data": body}
        except urllib.error.HTTPError as e:
            try:
                detail = json.loads(e.read().decode("utf-8", "replace"))
                message = detail.get("error") or f"HTTP {e.code}"
            except Exception:
                message = f"HTTP {e.code}"
            if e.code == 401:
                message = "not signed in (or the session expired)"
            return {"ok": False, "error": message, "status": e.code}
        except urllib.error.URLError as e:
            return {"ok": False, "error": f"cannot reach the server: {e.reason}"}
        except Exception as e:
            return {"ok": False, "error": str(e)[:200]}

    # -- API -------------------------------------------------------------
    def health(self) -> dict:
        return self._request("GET", "/health", auth=False)

    def providers(self) -> dict:
        res = self._request("GET", "/auth/providers", auth=False)
        if res.get("ok"):
            res["providers"] = [p for p in (res.get("providers") or [])
                                if p in ("google", "github")]
        return res

    def start_login(self, provider: str) -> dict:
        res = self._request("POST", "/auth/start", {"provider": provider}, auth=False)
        if res.get("ok") and res.get("login_url"):
            res["login_url"] = str(res["login_url"])
        return res

    def poll_login(self, ticket: str) -> dict:
        return self._request("POST", "/auth/poll", {"ticket": ticket}, auth=False)

    def me(self) -> dict:
        res = self._request("GET", "/me")
        if res.get("ok"):
            res["user"] = res.get("user") or {}
        return res

    def logout(self) -> dict:
        return self._request("POST", "/auth/logout", {}, auth=True)

    def sync(self, snapshot: dict) -> dict:
        return self._request("POST", "/sync", snapshot, auth=True,
                             timeout=SYNC_TIMEOUT)


def open_login_url(url: str) -> bool:
    try:
        return bool(webbrowser.open(url))
    except Exception:
        return False


def sync_with_storage(client: CloudClient, storage, include_sessions: bool = True) -> dict:
    """Push local changes, merge the server snapshot, mark sessions as sent.

    Returns {"ok": bool, ...counts..., "error": str}. Never raises.
    """
    try:
        state = storage.sync_state(include_sessions=include_sessions)
        res = client.sync(state)
        if not res.get("ok"):
            return {"ok": False, "error": res.get("error") or "sync failed"}
        changed = storage.apply_remote(res)
        if include_sessions:
            keys = [s.get("sync_key") for s in state.get("sessions") or []
                    if s.get("sync_key")]
            storage.mark_sessions_synced(keys)
        return {
            "ok": True,
            "pushed": {"todos": len(state.get("todos") or []),
                       "projects": len(state.get("projects") or []),
                       "sessions": len(state.get("sessions") or [])},
            "applied": changed,
            "remote": {"todos": len(res.get("todos") or []),
                       "projects": len(res.get("projects") or []),
                       "sessions": len(res.get("sessions") or [])},
        }
    except Exception as e:
        return {"ok": False, "error": str(e)[:200]}
