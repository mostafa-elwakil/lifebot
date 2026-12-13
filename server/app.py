"""Rakez Cloud HTTP server (stdlib only).

Flow: the desktop app calls POST /auth/start, opens the returned login URL in a
browser, and polls POST /auth/poll until the browser finishes the OAuth flow.
After that every request carries `Authorization: Bearer <token>`.

Endpoints
    GET  /                          simple status page
    GET  /health                    {"ok": true, "providers": [...]}
    GET  /auth/providers            {"providers": [...]}
    POST /auth/start                {"provider": "google"|"github"}
    GET  /auth/oauth/<p>/start      (browser) redirect to the provider
    GET  /auth/oauth/<p>/callback   (browser) provider redirect
    POST /auth/poll                 {"ticket": "...", "verifier": "..."}
    GET  /me                         signed-in profile
    POST /auth/logout                revoke the current token
    POST /sync                       merge + return tasks/projects/sessions
"""
from __future__ import annotations
import html
import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from . import __version__
from .config import Config
from .db import CloudDB
from . import oauth

MAX_BODY = 16 * 1024 * 1024  # 16 MB is plenty for a full snapshot
START_LIMIT = 30            # tickets per IP ...
START_WINDOW = 600          # ... per ten minutes

_CSP = ("default-src 'none'; style-src 'unsafe-inline'; "
        "img-src data: https:; form-action 'self'; base-uri 'none'")


class CloudHandler(BaseHTTPRequestHandler):
    server_version = f"RakezCloud/{__version__}"

    # -- helpers ---------------------------------------------------------
    @property
    def cfg(self) -> Config:
        return self.server.cfg  # type: ignore[attr-defined]

    @property
    def db(self) -> CloudDB:
        return self.server.db  # type: ignore[attr-defined]

    def log_message(self, fmt, *args):  # keep container logs quiet but useful
        if os.getenv("RAKEZ_CLOUD_LOG", "").lower() in ("1", "true", "yes"):
            super().log_message(fmt, *args)

    def _json(self, code: int, obj: dict | list, extra: dict | None = None):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self._cors()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for key, value in (extra or {}).items():
            self.send_header(key, value)
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _html(self, code: int, markup: str):
        body = markup.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Content-Security-Policy", _CSP)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _redirect(self, url: str):
        self.send_response(302)
        self.send_header("Location", url)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()

    def _cors(self):
        origin = self.headers.get("Origin", "")
        allowed = [o.strip() for o in (self.cfg.cors_origins or "").split(",") if o.strip()]
        if origin and (origin in allowed or "*" in allowed):
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
            self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")

    def _body(self) -> dict:
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        if length <= 0 or length > MAX_BODY:
            return {}
        try:
            data = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def _bearer(self) -> str:
        header = self.headers.get("Authorization", "")
        return header[7:].strip() if header.startswith("Bearer ") else ""

    def _auth_user(self) -> dict | None:
        user = self.db.user_for_token(self._bearer(), self.cfg.session_days)
        if user is None:
            self._json(401, {"error": "unauthorized"})
        return user

    def _route(self):
        parsed = urlparse(self.path)
        parts = [unquote(p) for p in parsed.path.strip("/").split("/") if p]
        return self.command, parts, parse_qs(parsed.query)

    # -- rate limiting (per IP, in memory) -------------------------------
    def _allow_start(self) -> bool:
        now = time.monotonic()
        bucket = self.server.start_buckets  # type: ignore[attr-defined]
        ip = self.client_address[0] if self.client_address else "?"
        hits = [t for t in bucket.get(ip, []) if now - t < START_WINDOW]
        if len(hits) >= START_LIMIT:
            bucket[ip] = hits
            return False
        hits.append(now)
        bucket[ip] = hits
        return True

    # -- pages -----------------------------------------------------------
    def _page(self, title: str, body_html: str, status: int = 200):
        self._html(status, f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>{html.escape(title)}</title>
<style>
  :root {{ color-scheme: dark; }}
  body {{ margin:0; min-height:100vh; display:grid; place-items:center;
         background:#1a1b26; color:#c0caf5;
         font-family:system-ui, "Segoe UI", Tahoma, sans-serif; }}
  main {{ max-width: 520px; padding: 40px 32px; text-align:center; }}
  h1 {{ color:#7aa2f7; font-size:1.4rem; margin:0 0 14px; }}
  p {{ line-height:1.7; color:#a9b1d6; margin:10px 0; }}
  .ar {{ direction:rtl; font-size:1.02rem; }}
  .muted {{ color:#565f89; font-size:.85rem; }}
  code {{ background:#24283b; padding:2px 6px; border-radius:5px; }}
</style></head><body><main>{body_html}</main></body></html>""")

    # -- verbs -----------------------------------------------------------
    def do_OPTIONS(self):
        self.send_response(204)
        self._cors()
        self.end_headers()

    def do_GET(self):
        method, parts, query = self._route()
        try:
            if parts == ["health"]:
                self._json(200, {"ok": True, "app": "Rakez Cloud",
                                 "version": __version__,
                                 "providers": self.cfg.provider_ids()})
            elif parts == ["auth", "providers"]:
                self._json(200, {"providers": self.cfg.provider_ids()})
            elif len(parts) == 4 and parts[:2] == ["auth", "oauth"] and parts[3] == "start":
                self._oauth_start(parts[2], query)
            elif len(parts) == 4 and parts[:2] == ["auth", "oauth"] and parts[3] == "callback":
                self._oauth_callback(parts[2], query)
            elif parts == ["me"]:
                user = self._auth_user()
                if user is not None:
                    self._json(200, {"user": user})
            elif parts == []:
                self._page("Rakez Cloud", """
                  <h1>Rakez Cloud is running</h1>
                  <p>Sign in from the Rakez desktop app:
                     <strong>Settings → Cloud</strong>.</p>
                  <p class="ar">خدمة ركّز السحابية تعمل. سجّل الدخول من التطبيق:
                     <strong>الإعدادات ← السحابة</strong>.</p>
                  <p class="muted">Self-hosted · your data stays on your server.</p>
                """)
            else:
                self._json(404, {"error": "not found"})
        except Exception as e:
            self._json(500, {"error": str(e)[:200]})

    def do_POST(self):
        method, parts, query = self._route()
        try:
            if parts == ["auth", "start"]:
                self._auth_start()
            elif parts == ["auth", "poll"]:
                self._auth_poll()
            elif parts == ["auth", "logout"]:
                user = self._auth_user()
                if user is not None:
                    self.db.revoke_token(self._bearer())
                    self._json(200, {"ok": True})
            elif parts == ["sync"]:
                user = self._auth_user()
                if user is None:
                    return
                payload = self._body()
                if not isinstance(payload, dict):
                    self._json(400, {"error": "expected a JSON object"})
                    return
                snapshot = self.db.merge(user["id"], payload)
                snapshot.update(ok=True, user=user)
                self._json(200, snapshot)
            else:
                self._json(404, {"error": "not found"})
        except Exception as e:
            self._json(500, {"error": str(e)[:200]})

    # -- auth flow -------------------------------------------------------
    def _auth_start(self):
        if not self._allow_start():
            self._json(429, {"error": "too many sign-in attempts, try again later"})
            return
        data = self._body()
        provider = str(data.get("provider") or "").strip().lower()
        if provider not in oauth.PROVIDERS:
            self._json(400, {"error": "unknown provider"})
            return
        if not oauth.provider_available(self.cfg, provider):
            self._json(400, {"error": f"{provider} sign-in is not configured on this server"})
            return
        ticket = self.db.create_ticket(provider)
        login_url = f"{self.cfg.base_url()}/auth/oauth/{provider}/start?ticket={ticket}"
        self._json(200, {"ticket": ticket, "login_url": login_url,
                         "expires_in": self.cfg.ticket_ttl})

    def _oauth_start(self, provider: str, query: dict):
        ticket = (query.get("ticket") or [""])[0]
        row = self.db.get_ticket(ticket, self.cfg.ticket_ttl)
        if row is None or row["provider"] != provider:
            self._page("Rakez Cloud", "<h1>This sign-in link expired</h1>"
                       "<p>Go back to Rakez and press Sign in again.</p>"
                       "<p class='ar'>انتهت صلاحية رابط الدخول. ارجع إلى ركّز واضغط تسجيل الدخول مرة أخرى.</p>",
                       status=400)
            return
        if not oauth.provider_available(self.cfg, provider):
            self._page("Rakez Cloud", "<h1>Provider not configured</h1>", status=400)
            return
        self._redirect(oauth.authorize_url(self.cfg, provider, state=ticket))

    def _oauth_callback(self, provider: str, query: dict):
        error = (query.get("error") or [""])[0]
        state = (query.get("state") or [""])[0]
        code = (query.get("code") or [""])[0]
        row = self.db.get_ticket(state, self.cfg.ticket_ttl)
        if row is None or row["provider"] != provider:
            self._page("Rakez Cloud", "<h1>This sign-in link expired</h1>"
                       "<p>Return to Rakez and try again.</p>", status=400)
            return
        if error:
            self._page("Rakez Cloud",
                       f"<h1>Sign-in cancelled</h1><p>{html.escape(error)}</p>", status=400)
            return
        if not code:
            self._page("Rakez Cloud", "<h1>Missing authorization code</h1>", status=400)
            return
        try:
            profile = oauth.exchange(self.cfg, provider, code)
        except oauth.OAuthError as e:
            self._page("Rakez Cloud", f"<h1>Sign-in failed</h1><p>{html.escape(str(e))}</p>",
                       status=400)
            return
        if not profile.get("subject"):
            self._page("Rakez Cloud", "<h1>Sign-in failed</h1><p>No account id returned.</p>",
                       status=400)
            return
        user = self.db.upsert_user(profile)
        self.db.complete_ticket(state, user["id"])
        who = html.escape(user.get("email") or user.get("name") or "your account")
        self._page("Rakez Cloud", f"""
          <h1>✓ Signed in</h1>
          <p>Connected as <strong>{who}</strong>.</p>
          <p>You can close this tab and return to Rakez - it will finish on its own.</p>
          <p class="ar">تم تسجيل الدخول بنجاح باسم <strong>{who}</strong>.
             يمكنك إغلاق هذه الصفحة والعودة إلى ركّز.</p>
          <p class="muted">Didn't start this from Rakez? Close the tab and revoke access there.</p>
        """)

    def _auth_poll(self):
        data = self._body()
        ticket = str(data.get("ticket") or "")
        row = self.db.get_ticket(ticket, self.cfg.ticket_ttl)
        if row is None:
            self._json(200, {"status": "expired"})
            return
        if not row["user_id"]:
            self._json(200, {"status": "pending"})
            return
        consumed = self.db.consume_ticket(ticket)
        if consumed is None:
            self._json(200, {"status": "pending"})
            return
        user = self.db.get_user(consumed["user_id"])
        if user is None:
            self._json(200, {"status": "expired"})
            return
        token = self.db.issue_token(user["id"])
        self.db.prune_tickets(self.cfg.ticket_ttl)
        self._json(200, {"status": "ready", "token": token, "user": user})


class CloudServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address, cfg: Config, db: CloudDB):
        super().__init__(address, CloudHandler)
        self.cfg = cfg
        self.db = db
        self.start_buckets: dict[str, list[float]] = {}


def run_server(host: str | None = None, port: int | None = None,
               data_dir: str | Path | None = None,
               block: bool = True, cfg: Config | None = None):
    """Start the cloud server. Returns (server, thread) when block=False."""
    cfg = cfg or Config()
    if host:
        cfg.host = host
    if port:
        cfg.port = port
    if data_dir:
        cfg.data_dir = Path(data_dir)
    db = CloudDB(cfg.data_dir)
    server = CloudServer((cfg.host, cfg.port), cfg, db)
    if block:
        server.serve_forever()
        return server, None
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, thread
