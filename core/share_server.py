"""Phone companion page for Rakez over the local Wi-Fi network.

Inspired by NotchPixel's "files / PC Deck" flow: turn it on, scan a QR code
with the phone camera, and a mobile web page opens - no app, no account.
Both devices just need to be on the same Wi-Fi network.

The page can:
  * see the open tasks and tick one as done,
  * add a task (title + category),
  * see today's focus minutes and the streak,
  * watch and control the focus timer (start / pause / reset).

Security: every URL carries a random per-session token; without it the
server answers 404. The server only lives while the share dialog is open
and binds to the LAN interface on a configurable port (default 8770).
"""
from __future__ import annotations
import hmac
import io
import json
import secrets
import socket
import threading
import time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from .storage import CATEGORIES

DEFAULT_PORT = 8770
MAX_BODY = 64 * 1024

STRINGS = {
    "en": {
        "title": "Rakez",
        "tagline": "Your PC, in your pocket",
        "timer": "Focus timer",
        "focus": "Focus",
        "short_break": "Short break",
        "long_break": "Long break",
        "start": "Start",
        "pause": "Pause",
        "reset": "Reset",
        "tasks": "Open tasks",
        "add_ph": "What do you want to do?",
        "add_btn": "Add task",
        "done": "done",
        "empty": "No open tasks — enjoy!",
        "focus_today": "focus today",
        "min": "min",
        "streak": "day streak",
        "connecting": "Connecting...",
        "offline": "Connection lost — retrying...",
        "no_timer": "No timer yet",
        "running": "Running",
        "paused": "Paused",
    },
    "ar": {
        "title": "ركّز",
        "tagline": "جهازك في جيبك",
        "timer": "مؤقت التركيز",
        "focus": "تركيز",
        "short_break": "راحة قصيرة",
        "long_break": "راحة طويلة",
        "start": "ابدأ",
        "pause": "إيقاف مؤقت",
        "reset": "إعادة",
        "tasks": "المهام المفتوحة",
        "add_ph": "ماذا تريد أن تنجز؟",
        "add_btn": "إضافة مهمة",
        "done": "مكتملة",
        "empty": "لا توجد مهام مفتوحة — استمتع!",
        "focus_today": "تركيز اليوم",
        "min": "دقيقة",
        "streak": "أيام متتالية",
        "connecting": "جارٍ الاتصال...",
        "offline": "انقطع الاتصال — جارٍ إعادة المحاولة...",
        "no_timer": "لا يوجد مؤقت بعد",
        "running": "يعمل",
        "paused": "متوقف",
    },
}


def lan_ip() -> str:
    """Best-effort LAN IPv4 address of this computer."""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            sock.connect(("8.8.8.8", 80))
            ip = sock.getsockname()[0]
        finally:
            sock.close()
        if ip and not ip.startswith("127."):
            return ip
    except Exception:
        pass
    try:
        ip = socket.gethostbyname(socket.gethostname())
        if ip and not ip.startswith("127."):
            return ip
    except Exception:
        pass
    return "127.0.0.1"


_PAGE = """<!doctype html>
<html lang="__LANG__" dir="__DIR__">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="theme-color" content="#1a1b26">
<title>__TITLE__</title>
<style>
  :root { color-scheme: dark; --bg:#1a1b26; --card:#24283b; --line:#3b4261;
          --text:#c0caf5; --muted:#8f9bc4; --accent:#7aa2f7; --green:#9ece6a;
          --red:#f7768e; --amber:#e0af68; }
  * { box-sizing: border-box; -webkit-tap-highlight-color: transparent; }
  body { margin:0; padding:18px 14px 40px; background:var(--bg); color:var(--text);
         font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,"Noto Sans Arabic",Tahoma,sans-serif;
         max-width:560px; margin-inline:auto; }
  header { display:flex; align-items:baseline; justify-content:space-between; gap:10px; margin-bottom:14px; }
  h1 { font-size:22px; margin:0; color:var(--accent); }
  header small { color:var(--muted); font-size:12px; }
  .card { background:var(--card); border:1px solid var(--line); border-radius:16px;
          padding:14px; margin-bottom:12px; }
  .timer-time { font-size:46px; font-weight:800; letter-spacing:1px; font-variant-numeric:tabular-nums;
                font-family:Consolas,ui-monospace,monospace; color:var(--green); }
  .timer-top { display:flex; align-items:center; justify-content:space-between; gap:8px; }
  .pill { font-size:11px; font-weight:700; padding:3px 9px; border-radius:999px;
          background:rgba(122,162,247,.15); color:var(--accent); }
  .muted { color:var(--muted); font-size:13px; }
  .row { display:flex; gap:8px; align-items:center; }
  .grow { flex:1; min-width:0; }
  button { font:inherit; border:0; border-radius:10px; padding:10px 14px; font-weight:700;
           background:var(--card); color:var(--accent); border:1px solid var(--line); cursor:pointer; }
  button.primary { background:var(--accent); color:#1a1b26; border-color:var(--accent); }
  button.green { background:var(--green); color:#1a1b26; border-color:var(--green); }
  button:active { transform:scale(.97); }
  .timer-btns { display:flex; gap:8px; margin-top:12px; }
  .timer-btns button { flex:1; }
  input, select { font:inherit; width:100%; padding:11px 12px; border-radius:10px;
                  border:1px solid var(--line); background:var(--bg); color:var(--text); }
  form.add { display:flex; gap:8px; margin-bottom:12px; }
  form.add input { flex:2; }
  form.add select { flex:1; max-width:130px; }
  ul.tasks { list-style:none; margin:0; padding:0; }
  ul.tasks li { display:flex; align-items:center; gap:10px; padding:10px 2px;
                border-bottom:1px solid var(--line); }
  ul.tasks li:last-child { border-bottom:0; }
  .check { width:24px; height:24px; flex:none; border-radius:7px; border:2px solid var(--line);
           background:transparent; padding:0; color:transparent; font-size:13px; line-height:20px; }
  .check:active { border-color:var(--green); }
  .task-title { font-size:15px; word-break:break-word; }
  .task-meta { display:flex; gap:6px; flex-wrap:wrap; margin-top:3px; }
  .chip { font-size:10px; color:var(--muted); border:1px solid var(--line);
          border-radius:999px; padding:1px 7px; }
  h2 { font-size:13px; text-transform:uppercase; letter-spacing:.06em; color:var(--muted);
       margin:0 0 8px; }
  .stats { display:flex; gap:8px; margin-top:12px; }
  .stat { flex:1; background:var(--bg); border:1px solid var(--line); border-radius:12px;
          padding:9px 6px; text-align:center; }
  .stat strong { display:block; font-size:19px; color:var(--accent); }
  .stat span { font-size:10px; color:var(--muted); }
  #status { text-align:center; font-size:12px; color:var(--muted); min-height:16px; margin-top:8px; }
</style>
</head>
<body>
<header>
  <h1 id="appTitle"></h1>
  <small id="tagline"></small>
</header>

<section class="card">
  <div class="timer-top">
    <h2 id="timerHeading" style="margin:0"></h2>
    <span class="pill" id="timerMode"></span>
  </div>
  <div class="timer-time" id="timerTime">--:--</div>
  <div class="muted" id="timerTask"></div>
  <div class="timer-btns">
    <button class="green" id="btnToggle" onclick="timerAction('toggle')"></button>
    <button id="btnReset" onclick="timerAction('reset')"></button>
  </div>
</section>

<section class="card">
  <div class="stats">
    <div class="stat"><strong id="stFocus">0</strong><span id="stFocusLabel"></span></div>
    <div class="stat"><strong id="stStreak">0</strong><span id="stStreakLabel"></span></div>
    <div class="stat"><strong id="stDone">0</strong><span id="stDoneLabel"></span></div>
  </div>
</section>

<section class="card">
  <h2 id="tasksHeading"></h2>
  <form class="add" onsubmit="addTask(event)">
    <input id="newTitle" autocomplete="off" maxlength="200" required>
    <select id="newCat"></select>
    <button class="primary" type="submit" id="addBtn"></button>
  </form>
  <ul class="tasks" id="taskList"></ul>
  <div class="muted" id="emptyMsg" style="display:none"></div>
</section>
<div id="status"></div>

<script>
const S = __STRINGS__;
const CATEGORIES = __CATEGORIES__;
const BASE = __BASE__;
const $ = (id) => document.getElementById(id);
let state = null;
let localRemaining = 0;
let localRunning = false;

$("appTitle").textContent = S.title;
$("tagline").textContent = S.tagline;
$("timerHeading").textContent = S.timer;
$("stFocusLabel").textContent = S.focus_today;
$("stStreakLabel").textContent = S.streak;
$("stDoneLabel").textContent = S.done;
$("tasksHeading").textContent = S.tasks;
$("newTitle").placeholder = S.add_ph;
$("addBtn").textContent = S.add_btn;
$("btnReset").textContent = S.reset;
$("btnToggle").textContent = S.start;
for (const c of CATEGORIES) {
  const o = document.createElement("option");
  o.value = c; o.textContent = c; $("newCat").appendChild(o);
}

function esc(v) {
  return String(v == null ? "" : v).replace(/[&<>"']/g, (ch) => ({
    "&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"
  }[ch]));
}
function fmt(sec) {
  sec = Math.max(0, Math.floor(sec));
  const m = String(Math.floor(sec / 60)).padStart(2, "0");
  const s = String(sec % 60).padStart(2, "0");
  return m + ":" + s;
}
function modeLabel(mode) {
  if (mode === "short_break") return S.short_break;
  if (mode === "long_break") return S.long_break;
  return S.focus;
}
function renderTimer() {
  const tm = state && state.timer;
  if (!tm) {
    $("timerTime").textContent = "--:--";
    $("timerTask").textContent = S.no_timer;
    $("timerMode").textContent = "";
    return;
  }
  $("timerTime").textContent = fmt(localRemaining);
  $("timerTask").textContent = tm.task || "";
  $("timerMode").textContent = modeLabel(tm.mode);
  $("btnToggle").textContent = localRunning ? S.pause : S.start;
  $("timerTime").style.color = localRunning ? "var(--green)" : "var(--amber)";
}
function render() {
  if (!state) return;
  $("stFocus").textContent = (state.stats.focus_today || 0) + " " + S.min;
  $("stStreak").textContent = state.stats.streak_days || 0;
  $("stDone").textContent = state.stats.done_tasks || 0;
  const list = $("taskList");
  list.innerHTML = "";
  const tasks = state.tasks || [];
  $("emptyMsg").style.display = tasks.length ? "none" : "block";
  $("emptyMsg").textContent = S.empty;
  for (const task of tasks) {
    const li = document.createElement("li");
    const btn = document.createElement("button");
    btn.className = "check";
    btn.textContent = "✓";
    btn.setAttribute("aria-label", S.done);
    btn.onclick = () => completeTask(task.id);
    const body = document.createElement("div");
    body.className = "grow";
    const title = document.createElement("div");
    title.className = "task-title";
    title.textContent = task.title;
    const meta = document.createElement("div");
    meta.className = "task-meta";
    const chip = document.createElement("span");
    chip.className = "chip";
    chip.textContent = task.category || "";
    meta.appendChild(chip);
    body.appendChild(title);
    body.appendChild(meta);
    li.appendChild(btn);
    li.appendChild(body);
    list.appendChild(li);
  }
  renderTimer();
}
async function refresh() {
  try {
    const res = await fetch(BASE + "api/state", {cache: "no-store"});
    if (!res.ok) throw new Error("bad status");
    state = await res.json();
    const tm = state.timer;
    if (tm) {
      localRemaining = tm.remaining;
      localRunning = !!tm.running;
    }
    $("status").textContent = "";
    render();
  } catch (err) {
    $("status").textContent = S.offline;
  }
}
async function post(path, body) {
  const res = await fetch(BASE + path, {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify(body || {})
  });
  return res.json();
}
async function addTask(ev) {
  ev.preventDefault();
  const title = $("newTitle").value.trim();
  if (!title) return;
  $("newTitle").disabled = true;
  try {
    await post("api/tasks", {title: title, category: $("newCat").value});
    $("newTitle").value = "";
    await refresh();
  } finally {
    $("newTitle").disabled = false;
    $("newTitle").focus();
  }
}
async function completeTask(id) {
  try {
    await post("api/tasks/" + encodeURIComponent(id) + "/toggle", {completed: true});
    await refresh();
  } catch (err) {}
}
async function timerAction(action) {
  try {
    await post("api/timer", {action: action});
    await refresh();
  } catch (err) {}
}
setInterval(() => {
  if (localRunning && localRemaining > 0) {
    localRemaining -= 1;
    renderTimer();
  }
}, 1000);
setInterval(refresh, 3000);
refresh();
</script>
</body>
</html>
"""


def render_page(lang: str = "en", base: str = "./") -> str:
    """Build the self-contained mobile page (``base`` is the token URL tail)."""
    lang = "ar" if lang == "ar" else "en"
    strings = STRINGS[lang]
    safe_strings = json.dumps(strings, ensure_ascii=False).replace("</", "<\\/")
    safe_cats = json.dumps(list(CATEGORIES), ensure_ascii=False).replace("</", "<\\/")
    safe_base = json.dumps(base).replace("</", "<\\/")
    page = _PAGE
    page = page.replace("__LANG__", lang)
    page = page.replace("__DIR__", "rtl" if lang == "ar" else "ltr")
    page = page.replace("__TITLE__", strings["title"])
    page = page.replace("__STRINGS__", safe_strings)
    page = page.replace("__CATEGORIES__", safe_cats)
    page = page.replace("__BASE__", safe_base)
    return page


class _ShareHandler(BaseHTTPRequestHandler):
    server_version = "RakezShare/1.0"
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):  # keep the console quiet
        pass

    @property
    def share(self) -> "ShareServer":
        return self.server.share  # type: ignore[attr-defined]

    # -- helpers --
    def _send(self, code: int, body: bytes, ctype: str):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        if self.command != "HEAD":
            try:
                self.wfile.write(body)
            except Exception:
                pass

    def _json(self, code: int, obj: dict):
        self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"),
                   "application/json; charset=utf-8")

    def _html(self, code: int, html: str):
        self._send(code, html.encode("utf-8"), "text/html; charset=utf-8")

    def _read_json(self) -> dict:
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

    def _authorized(self, parts: list[str]) -> bool:
        return (len(parts) >= 2 and parts[0] == "s"
                and hmac.compare_digest(parts[1], self.share.token))

    # -- routing --
    def _handle(self, method: str):
        parsed = urlparse(self.path)
        parts = [p for p in parsed.path.strip("/").split("/") if p]
        if not parts or parts[0] != "s" or len(parts) < 2 or not self._authorized(parts):
            self._json(404, {"error": "not found"})
            return
        rest = parts[2:]
        try:
            if method == "GET" and not rest:
                self._html(200, render_page(self.share.lang, "./"))
                return
            if method == "GET" and rest == ["api", "state"]:
                self._json(200, self.share.state())
                return
            if method == "POST" and rest == ["api", "tasks"]:
                data = self._read_json()
                title = str(data.get("title") or "").strip()
                if not title:
                    self._json(400, {"error": "title is required"})
                    return
                category = str(data.get("category") or "Deep Work").strip()
                if category not in CATEGORIES:
                    category = "Deep Work"
                try:
                    todo = self.share.store.add_todo(title[:200], category)
                except ValueError as err:
                    self._json(400, {"error": str(err)[:200]})
                    return
                self._json(201, {"ok": True, "task": todo})
                return
            if (method == "POST" and len(rest) == 4 and rest[0] == "api"
                    and rest[1] == "tasks" and rest[3] == "toggle"):
                data = self._read_json()
                current = self.share.store.get_todo(rest[2])
                if current is None:
                    self._json(404, {"error": "not found"})
                    return
                done = bool(data.get("completed", not current.get("completed")))
                self.share.store.set_completed(current["id"], done)
                updated = self.share.store.get_todo(current["id"])
                self._json(200, {"ok": True, "task": updated})
                return
            if method == "POST" and rest == ["api", "timer"]:
                data = self._read_json()
                action = str(data.get("action") or "").strip().lower()
                if action not in ("start", "pause", "toggle", "reset"):
                    self._json(400, {"error": "unknown action"})
                    return
                if self.share.control_timer is not None:
                    try:
                        self.share.control_timer(action)
                    except Exception:
                        pass
                self._json(200, {"ok": True, "timer": self.share.timer_snapshot()})
                return
            self._json(404, {"error": "not found"})
        except Exception as err:
            self._json(500, {"error": str(err)[:200]})

    def do_GET(self):
        self._handle("GET")

    def do_HEAD(self):
        self._handle("GET")

    def do_POST(self):
        self._handle("POST")


class ShareServer:
    """Owns the LAN HTTP server for one sharing session (random token)."""

    def __init__(self, store, data_dir=None, port: int = DEFAULT_PORT,
                 lang: str = "en", get_timer=None, control_timer=None,
                 host: str = "0.0.0.0"):
        self.store = store
        self.data_dir = data_dir
        self.port = int(port)
        self.lang = "ar" if lang == "ar" else "en"
        self.get_timer = get_timer
        self.control_timer = control_timer
        self.host = host
        self.token = secrets.token_urlsafe(9)
        self.httpd = None
        self.thread = None
        self.started_at = 0.0

    @property
    def running(self) -> bool:
        return self.httpd is not None

    def set_lang(self, lang: str):
        self.lang = "ar" if lang == "ar" else "en"

    def start(self) -> str:
        """Start listening; returns the phone URL. Raises OSError if no port."""
        if self.httpd is not None:
            return self.url()
        last_err: Exception | None = None
        ports = [0] if self.port == 0 else list(range(self.port, self.port + 10))
        for candidate in ports:
            if candidate > 65535:
                break
            try:
                httpd = ThreadingHTTPServer((self.host, candidate), _ShareHandler)
                httpd.daemon_threads = True
                httpd.share = self  # type: ignore[attr-defined]
            except OSError as err:
                last_err = err
                continue
            self.httpd = httpd
            self.port = int(httpd.server_address[1])
            self.started_at = time.time()
            self.thread = threading.Thread(target=httpd.serve_forever,
                                           kwargs={"poll_interval": 0.2},
                                           daemon=True)
            self.thread.start()
            return self.url()
        raise last_err or OSError("no free port for the share server")

    def stop(self) -> None:
        httpd, thread = self.httpd, self.thread
        self.httpd = None
        self.thread = None
        if httpd is not None:
            try:
                httpd.shutdown()
            except Exception:
                pass
            try:
                httpd.server_close()
            except Exception:
                pass
        if thread is not None:
            try:
                thread.join(timeout=2)
            except Exception:
                pass

    def url(self) -> str:
        return f"http://{lan_ip()}:{self.port}/s/{self.token}/"

    def timer_snapshot(self):
        if self.get_timer is None:
            return None
        try:
            snap = self.get_timer()
            return dict(snap) if isinstance(snap, dict) else None
        except Exception:
            return None

    def state(self) -> dict:
        todos = self.store.get_todos()
        open_tasks = [t for t in todos if not t.get("completed")]
        today = datetime.now().date().isoformat()
        try:
            sessions = self.store.get_sessions()
            stats = self.store.stats(days=7)
        except Exception:
            sessions, stats = [], {}
        focus_today = sum(
            int(s.get("duration_min", 0)) for s in sessions
            if s.get("kind", "focus") == "focus"
            and str(s.get("timestamp", ""))[:10] == today)
        return {
            "ok": True,
            "app": "Rakez",
            "lang": self.lang,
            "tasks": [
                {"id": t.get("id"), "title": t.get("title"),
                 "category": t.get("category", "Deep Work"),
                 "priority": t.get("priority", "medium")}
                for t in open_tasks[:300]
            ],
            "done_count": sum(1 for t in todos if t.get("completed")),
            "total_count": len(todos),
            "stats": {
                "focus_today": focus_today,
                "streak_days": int(stats.get("streak_days", 0)),
                "done_tasks": int(stats.get("done_tasks", 0)),
                "open_tasks": int(stats.get("open_tasks", len(open_tasks))),
            },
            "timer": self.timer_snapshot(),
            "categories": list(CATEGORIES),
        }

    def qr_png(self, scale: int = 6) -> bytes | None:
        """QR code PNG for the phone URL, or None when segno is unavailable."""
        try:
            import segno
        except Exception:
            return None
        try:
            buf = io.BytesIO()
            segno.make(self.url(), error="m").save(
                buf, kind="png", scale=scale, border=2)
            return buf.getvalue()
        except Exception:
            return None
