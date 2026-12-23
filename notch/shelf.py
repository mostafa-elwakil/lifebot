"""File shelf + phone file transfer over the local Wi-Fi network."""
from __future__ import annotations

import hmac
import io
import json
import os
import re
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from .system import copy_to_clipboard, launch_path

try:
    from core.share_server import lan_ip
except Exception:
    def lan_ip() -> str:
        return "127.0.0.1"

DEFAULT_PORT = 8771
MAX_UPLOAD = 512 * 1024 * 1024
SHELF_FILENAME = "notch_shelf.json"


def human_size(num: float) -> str:
    num = float(num or 0)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if num < 1024 or unit == "TB":
            return f"{num:.0f} {unit}" if unit == "B" else f"{num:.1f} {unit}"
        num /= 1024
    return f"{num:.1f} TB"


class ShelfStore:
    """Ordered list of files waiting on the notch shelf."""

    def __init__(self, data_dir, incoming_dir=None):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.incoming_dir = Path(incoming_dir) if incoming_dir else (
            Path.home() / "Downloads" / "RakezNotch")
        self._lock = threading.Lock()
        self._files = self._load()

    @property
    def _path(self) -> Path:
        return self.data_dir / SHELF_FILENAME

    def _load(self) -> list[str]:
        try:
            raw = json.loads(self._path.read_text(encoding="utf-8"))
        except Exception:
            return []
        items = raw.get("files") if isinstance(raw, dict) else raw
        return [str(x) for x in items if isinstance(x, str)] if isinstance(items, list) else []

    def _save(self) -> None:
        try:
            tmp = self._path.with_suffix(".tmp")
            tmp.write_text(json.dumps({"files": self._files}, ensure_ascii=False, indent=2),
                           encoding="utf-8")
            os.replace(tmp, self._path)
        except Exception:
            pass

    def add(self, path: str | Path) -> bool:
        path = str(Path(path))
        if not Path(path).exists():
            return False
        with self._lock:
            if path in self._files:
                self._files.remove(path)
            self._files.append(path)
            self._save()
        return True

    def remove(self, path: str) -> bool:
        with self._lock:
            if path not in self._files:
                return False
            self._files.remove(path)
            self._save()
        return True

    def clear(self) -> None:
        with self._lock:
            self._files = []
            self._save()

    def entries(self) -> list[dict]:
        out = []
        with self._lock:
            files = list(self._files)
        for path in files:
            p = Path(path)
            if not p.exists():
                continue
            try:
                stat = p.stat()
                out.append({"path": path, "name": p.name, "size": stat.st_size,
                            "size_label": human_size(stat.st_size),
                            "modified": stat.st_mtime})
            except OSError:
                continue
        return out

    def get(self, index: int) -> dict | None:
        entries = self.entries()
        if 0 <= index < len(entries):
            return entries[index]
        return None


# ---------------------------------------------------------------------------
# Phone page
# ---------------------------------------------------------------------------
PAGE_EN = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Rakez Shelf</title><style>
:root{color-scheme:dark}*{box-sizing:border-box}body{margin:0;font-family:system-ui,Segoe UI,sans-serif;
background:#07080c;color:#eef2ff;padding:18px}.wrap{max-width:680px;margin:0 auto}h1{font-size:20px;margin:0 0 4px}
p{color:#8b93a7;margin:0 0 18px}.card{background:#11131a;border:1px solid #252a38;border-radius:16px;padding:14px;margin:0 0 12px}
.row{display:flex;align-items:center;gap:10px;justify-content:space-between}.name{font-weight:600;word-break:break-all}
.size{color:#8b93a7;font-size:12px}.btn{display:inline-block;background:#7aa2f7;color:#07080c;border:0;border-radius:10px;
padding:10px 14px;font-weight:700;text-decoration:none;cursor:pointer}.btn.alt{background:#22242b;color:#eef2ff}
input[type=file]{width:100%;margin:8px 0;color:#eef2ff}textarea{width:100%;min-height:70px;background:#0b0d13;color:#eef2ff;
border:1px solid #252a38;border-radius:10px;padding:10px}.msg{margin-top:10px;color:#7dd3fc;font-size:13px}
</style></head><body><div class="wrap"><h1>Rakez Shelf</h1><p>Send files or text to your PC over the same Wi-Fi.</p>
<div class="card"><div style="font-weight:700;margin-bottom:6px">Send a file</div>
<input id="f" type="file" multiple><button class="btn" onclick="upload()">Upload</button></div>
<div class="card"><div style="font-weight:700;margin-bottom:6px">Send text</div>
<textarea id="t" placeholder="Paste text or a link..."></textarea><button class="btn" onclick="sendText()">Send</button></div>
<h1 style="margin-top:18px">On your PC</h1><div id="list"><div class="card">Loading...</div></div><div id="msg" class="msg"></div></div>
<script>const BASE=location.pathname;const $=id=>document.getElementById(id);
async function load(){try{const r=await fetch(BASE+"api/state",{cache:"no-store"});const d=await r.json();
$("list").innerHTML=d.files.length?d.files.map((f,i)=>`<div class="card"><div class="row"><div><div class="name">${esc(f.name)}</div>
<div class="size">${f.size_label}</div></div><a class="btn alt" href="${BASE}file/${i}">Download</a></div></div>`).join(""):
`<div class="card">No files on the shelf yet.</div>`;}catch(e){$("list").innerHTML=`<div class="card">Offline</div>`;}}
function esc(s){return s.replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));}
async function upload(){const files=$("f").files;if(!files.length)return;for(const f of files){$("msg").textContent="Uploading "+f.name+"...";
await fetch(BASE+"api/upload?name="+encodeURIComponent(f.name),{method:"POST",body:f});}$("msg").textContent="Uploaded.";load();}
async function sendText(){const text=$("t").value.trim();if(!text)return;await fetch(BASE+"api/text",{method:"POST",
headers:{"Content-Type":"application/json"},body:JSON.stringify({text})});$("t").value="";$("msg").textContent="Text sent.";load();}
load();setInterval(load,5000);</script></body></html>"""

PAGE_AR = """<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>رف ركّز</title><style>
:root{color-scheme:dark}*{box-sizing:border-box}body{margin:0;font-family:system-ui,Segoe UI,Tahoma,sans-serif;
background:#07080c;color:#eef2ff;padding:18px}.wrap{max-width:680px;margin:0 auto}h1{font-size:20px;margin:0 0 4px}
p{color:#8b93a7;margin:0 0 18px}.card{background:#11131a;border:1px solid #252a38;border-radius:16px;padding:14px;margin:0 0 12px}
.row{display:flex;align-items:center;gap:10px;justify-content:space-between}.name{font-weight:600;word-break:break-all}
.size{color:#8b93a7;font-size:12px}.btn{display:inline-block;background:#7aa2f7;color:#07080c;border:0;border-radius:10px;
padding:10px 14px;font-weight:700;text-decoration:none;cursor:pointer}.btn.alt{background:#22242b;color:#eef2ff}
input[type=file]{width:100%;margin:8px 0;color:#eef2ff}textarea{width:100%;min-height:70px;background:#0b0d13;color:#eef2ff;
border:1px solid #252a38;border-radius:10px;padding:10px}.msg{margin-top:10px;color:#7dd3fc;font-size:13px}
</style></head><body><div class="wrap"><h1>رف ركّز</h1><p>أرسل ملفات أو نصًا إلى حاسوبك عبر نفس شبكة الواي فاي.</p>
<div class="card"><div style="font-weight:700;margin-bottom:6px">إرسال ملف</div>
<input id="f" type="file" multiple><button class="btn" onclick="upload()">رفع</button></div>
<div class="card"><div style="font-weight:700;margin-bottom:6px">إرسال نص</div>
<textarea id="t" placeholder="الصق نصًا أو رابطًا..."></textarea><button class="btn" onclick="sendText()">إرسال</button></div>
<h1 style="margin-top:18px">الملفات على الحاسوب</h1><div id="list"><div class="card">جاري التحميل...</div></div><div id="msg" class="msg"></div></div>
<script>const BASE=location.pathname;const $=id=>document.getElementById(id);
async function load(){try{const r=await fetch(BASE+"api/state",{cache:"no-store"});const d=await r.json();
$("list").innerHTML=d.files.length?d.files.map((f,i)=>`<div class="card"><div class="row"><div><div class="name">${esc(f.name)}</div>
<div class="size">${f.size_label}</div></div><a class="btn alt" href="${BASE}file/${i}">تنزيل</a></div></div>`).join(""):
`<div class="card">لا توجد ملفات على الرف بعد.</div>`;}catch(e){$("list").innerHTML=`<div class="card">غير متصل</div>`;}}
function esc(s){return s.replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));}
async function upload(){const files=$("f").files;if(!files.length)return;for(const f of files){$("msg").textContent="جاري رفع "+f.name+"...";
await fetch(BASE+"api/upload?name="+encodeURIComponent(f.name),{method:"POST",body:f});}$("msg").textContent="تم الرفع.";load();}
async function sendText(){const text=$("t").value.trim();if(!text)return;await fetch(BASE+"api/text",{method:"POST",
headers:{"Content-Type":"application/json"},body:JSON.stringify({text})});$("t").value="";$("msg").textContent="تم إرسال النص.";load();}
load();setInterval(load,5000);</script></body></html>"""


def _safe_name(name: str) -> str:
    name = Path(unquote(name or "file")).name
    name = re.sub(r"[^\w.\- ()\u0600-\u06FF]+", "_", name, flags=re.UNICODE).strip(" .")
    return name[:120] or "file"


class _ShelfHandler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    @property
    def shelf(self) -> "ShelfServer":
        return self.server.shelf_server  # type: ignore[attr-defined]

    def _send(self, code: int, body: bytes, ctype: str, extra: dict | None = None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for key, value in (extra or {}).items():
            self.send_header(key, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, code: int, obj: dict):
        self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"),
                   "application/json; charset=utf-8")

    def _authorized(self, parts: list[str]) -> bool:
        return len(parts) >= 3 and parts[0] == "s" and hmac.compare_digest(parts[1], self.shelf.token)

    def do_GET(self):
        parsed = urlparse(self.path)
        parts = [p for p in parsed.path.split("/") if p]
        if not self._authorized(parts):
            self._json(404, {"error": "not found"})
            return
        rest = parts[2:]
        server = self.shelf
        if not rest:
            page = PAGE_AR if server.lang == "ar" else PAGE_EN
            self._send(200, page.encode("utf-8"), "text/html; charset=utf-8")
            return
        if rest == ["api", "state"]:
            files = []
            for entry in server.store.entries():
                files.append({"name": entry["name"], "size": entry["size"],
                              "size_label": entry["size_label"]})
            self._json(200, {"ok": True, "files": files, "lang": server.lang})
            return
        if rest[0] == "file" and len(rest) == 2:
            try:
                idx = int(rest[1])
            except ValueError:
                self._json(404, {"error": "not found"})
                return
            entry = server.store.get(idx)
            if not entry:
                self._json(404, {"error": "not found"})
                return
            try:
                data = Path(entry["path"]).read_bytes()
            except OSError:
                self._json(404, {"error": "not found"})
                return
            from urllib.parse import quote
            fname = quote(entry["name"])
            self._send(200, data, "application/octet-stream",
                       {"Content-Disposition": f"attachment; filename*=UTF-8''{fname}"})
            return
        if rest == ["qr.png"]:
            png = server.qr_png()
            if png:
                self._send(200, png, "image/png")
            else:
                self._json(404, {"error": "qr unavailable"})
            return
        self._json(404, {"error": "not found"})

    def do_HEAD(self):
        self.do_GET()

    def do_POST(self):
        parsed = urlparse(self.path)
        parts = [p for p in parsed.path.split("/") if p]
        if not self._authorized(parts):
            self._json(404, {"error": "not found"})
            return
        rest = parts[2:]
        server = self.shelf
        if rest == ["api", "upload"]:
            qs = parse_qs(parsed.query)
            name = _safe_name((qs.get("name") or ["file"])[0])
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                length = 0
            if length <= 0 or length > MAX_UPLOAD:
                self._json(400, {"error": "invalid size"})
                return
            incoming = server.incoming_dir
            incoming.mkdir(parents=True, exist_ok=True)
            target = incoming / name
            if target.exists():
                stem, suffix = target.stem, target.suffix
                target = incoming / f"{stem}-{int(time.time())}{suffix}"
            try:
                remaining = length
                with open(target, "wb") as fh:
                    while remaining > 0:
                        chunk = self.rfile.read(min(65536, remaining))
                        if not chunk:
                            break
                        fh.write(chunk)
                        remaining -= len(chunk)
            except OSError as exc:
                self._json(500, {"error": str(exc)})
                return
            server.store.add(target)
            server.notify_upload(target)
            self._json(201, {"ok": True, "name": target.name, "size": target.stat().st_size})
            return
        if rest == ["api", "text"]:
            try:
                length = min(int(self.headers.get("Content-Length", "0")), 1024 * 1024)
                payload = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
            except Exception:
                self._json(400, {"error": "bad json"})
                return
            text = str(payload.get("text") or "").strip()
            if not text:
                self._json(400, {"error": "empty"})
                return
            incoming = server.incoming_dir
            incoming.mkdir(parents=True, exist_ok=True)
            target = incoming / f"note-{time.strftime('%Y%m%d-%H%M%S')}.txt"
            target.write_text(text, encoding="utf-8")
            server.store.add(target)
            server.notify_upload(target)
            self._json(201, {"ok": True, "name": target.name})
            return
        self._json(404, {"error": "not found"})


class ShelfServer:
    def __init__(self, store: ShelfStore, data_dir, port: int = DEFAULT_PORT,
                 lang: str = "en", host: str = "0.0.0.0",
                 incoming_dir=None, on_upload=None):
        self.store = store
        self.data_dir = Path(data_dir)
        self.port = int(port)
        self.lang = "ar" if lang == "ar" else "en"
        self.host = host
        self.incoming_dir = Path(incoming_dir) if incoming_dir else store.incoming_dir
        self.on_upload = on_upload
        self.token = secrets.token_urlsafe(9)
        self.httpd = None
        self.thread = None
        self.started_at = 0.0

    @property
    def running(self) -> bool:
        return self.httpd is not None

    def set_lang(self, lang: str):
        self.lang = "ar" if lang == "ar" else "en"

    def notify_upload(self, path: Path):
        if self.on_upload is not None:
            try:
                self.on_upload(str(path))
            except Exception:
                pass

    def start(self) -> str:
        if self.httpd is not None:
            return self.url()
        last_err = None
        ports = [0] if self.port == 0 else list(range(self.port, self.port + 10))
        for candidate in ports:
            if candidate > 65535:
                break
            try:
                httpd = ThreadingHTTPServer((self.host, candidate), _ShelfHandler)
                httpd.daemon_threads = True
                httpd.shelf_server = self  # type: ignore[attr-defined]
            except OSError as err:
                last_err = err
                continue
            self.httpd = httpd
            self.port = int(httpd.server_address[1])
            self.started_at = time.time()
            self.thread = threading.Thread(target=httpd.serve_forever,
                                           kwargs={"poll_interval": 0.2}, daemon=True)
            self.thread.start()
            return self.url()
        raise last_err or OSError("no free port for shelf server")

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

    def qr_png(self, scale: int = 6) -> bytes | None:
        try:
            import segno
        except Exception:
            return None
        try:
            buf = io.BytesIO()
            segno.make(self.url(), error="m").save(buf, kind="png", scale=scale, border=2)
            return buf.getvalue()
        except Exception:
            return None


__all__ = ["ShelfStore", "ShelfServer", "human_size", "DEFAULT_PORT",
           "launch_path", "copy_to_clipboard"]
