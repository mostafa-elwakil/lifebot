"""PC Deck - phone as trackpad, keyboard, media remote and app launcher."""
from __future__ import annotations

import hmac
import io
import json
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from . import system

try:
    from core.share_server import lan_ip
except Exception:
    def lan_ip() -> str:
        return "127.0.0.1"

DEFAULT_PORT = 8772
MODES = {
    "desktop": 1.35,
    "games": 1.0,
    "slides": 0.75,
    "movies": 1.15,
}

PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no">
<title>Rakez Deck</title><style>
:root{color-scheme:dark}*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
body{margin:0;font-family:system-ui,Segoe UI,sans-serif;background:#07080c;color:#eef2ff;padding:14px;
overscroll-behavior:none;touch-action:none}.wrap{max-width:560px;margin:0 auto}
h1{font-size:19px;margin:0 0 2px}p{color:#8b93a7;font-size:13px;margin:0 0 12px}
.track{height:44vh;min-height:240px;background:linear-gradient(160deg,#151b27,#0d1117);border:1px solid #2d3850;
border-radius:22px;display:flex;align-items:center;justify-content:center;color:#56627e;font-size:15px;
touch-action:none;user-select:none;margin-bottom:10px}.row{display:flex;gap:8px;margin-bottom:8px}
button,select,input{font:inherit;color:#eef2ff;background:#1b2130;border:1px solid #303a50;border-radius:12px;
padding:11px 10px;flex:1;min-width:0}button:active{background:#2c3852}button.primary{background:#7aa2f7;color:#07080c;
border-color:#7aa2f7;font-weight:700}.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-bottom:8px}
.grid button{padding:12px 6px;font-size:13px}.label{font-size:12px;color:#8b93a7;margin:12px 0 6px;text-transform:uppercase;
letter-spacing:.08em}.mode{display:flex;gap:6px}.mode button{font-size:12px;padding:8px 4px}
.mode button.on{background:#7aa2f7;color:#07080c;border-color:#7aa2f7}.msg{min-height:18px;color:#7dd3fc;font-size:12px;margin-top:6px}
</style></head><body><div class="wrap"><h1>Rakez Deck</h1><p id="status">Connected - drag to move, tap to click</p>
<div id="pad" class="track">Trackpad</div>
<div class="row"><button onclick="click('left')">Left click</button><button onclick="click('right')">Right click</button>
<button onclick="click('left',true)">Double</button></div>
<div class="row"><button onclick="scroll(240)">Scroll up</button><button onclick="scroll(-240)">Scroll down</button></div>
<div class="label">Media</div><div class="grid"><button onclick="media('prev')">Prev</button>
<button class="primary" onclick="media('play_pause')">Play / Pause</button><button onclick="media('next')">Next</button>
<button onclick="media('voldown')">Vol -</button><button onclick="media('mute')">Mute</button>
<button onclick="media('volup')">Vol +</button></div>
<div class="label">Keyboard</div><div class="row"><input id="txt" placeholder="Type text..." autocomplete="off">
<button class="primary" style="flex:0 0 84px" onclick="sendText()">Send</button></div>
<div class="row"><button onclick="key('enter')">Enter</button><button onclick="key('esc')">Esc</button>
<button onclick="key('backspace')">Backspace</button><button onclick="key('win')">Start</button></div>
<div class="label">Mode</div><div class="mode" id="modes"></div>
<div class="label">Apps</div><div class="grid" id="apps"></div><div id="msg" class="msg"></div></div>
<script>const BASE=location.pathname;const $=id=>document.getElementById(id);let mode="desktop";
const MODES=[["desktop","Desktop"],["games","Games"],["slides","Slides"],["movies","Movies"]];
function renderModes(){ $("modes").innerHTML=MODES.map(m=>`<button class="${m[0]===mode?"on":""}" onclick="setMode('${m[0]}')">${m[1]}</button>`).join("");}
async function setMode(m){mode=m;renderModes();await post("api/mode",{mode:m});}
async function post(path,data){try{const r=await fetch(BASE+path,{method:"POST",headers:{"Content-Type":"application/json"},
body:JSON.stringify(data||{})});return await r.json();}catch(e){$("msg").textContent="Connection lost";return null;}}
async function click(button,double){await post("api/mouse",{button,double:!!double});}
async function scroll(delta){await post("api/mouse",{scroll:delta});}
async function key(k){await post("api/key",{key:k});}
async function media(action){await post("api/media",{action});$("msg").textContent="Media: "+action;}
async function sendText(){const el=$("txt");const text=el.value;if(!text)return;await post("api/text",{text});el.value="";}
const pad=$("pad");let last=null;let moved=0;let start=0;
function point(e){const t=e.touches?e.touches[0]:e;return{x:t.clientX,y:t.clientY};}
function start(e){e.preventDefault();last=point(e);moved=0;start=Date.now();}
function move(e){e.preventDefault();if(!last)return;const p=point(e);const dx=p.x-last.x,dy=p.y-last.y;last=p;
moved+=Math.abs(dx)+Math.abs(dy);if(moved>3)post("api/mouse",{dx,dy});}
function end(e){e.preventDefault();if(last&&moved<6&&Date.now()-start<500)click("left");last=null;}
pad.addEventListener("touchstart",start,{passive:false});pad.addEventListener("touchmove",move,{passive:false});
pad.addEventListener("touchend",end,{passive:false});pad.addEventListener("mousedown",start);
window.addEventListener("mousemove",e=>{if(last)move(e);});window.addEventListener("mouseup",end);
async function refresh(){try{const r=await fetch(BASE+"api/state",{cache:"no-store"});const d=await r.json();
mode=d.mode||mode;renderModes();$("apps").innerHTML=(d.apps||[]).map((a,i)=>`<button onclick="launch(${i})">${esc(a.name)}</button>`).join("")
||'<span style="color:#8b93a7;font-size:12px">No favourite apps yet</span>';$("status").textContent="Connected - "+mode+" mode";
}catch(e){$("status").textContent="Offline - retrying...";}}
function esc(s){return String(s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));}
async function launch(i){await post("api/launch",{index:i});}
renderModes();refresh();setInterval(refresh,5000);</script></body></html>"""


class _DeckHandler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    @property
    def deck(self) -> "DeckServer":
        return self.server.deck_server  # type: ignore[attr-defined]

    def _send(self, code: int, body: bytes, ctype: str):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, code: int, obj: dict):
        self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"),
                   "application/json; charset=utf-8")

    def _auth(self, parts: list[str]) -> bool:
        return len(parts) >= 3 and parts[0] == "s" and hmac.compare_digest(parts[1], self.deck.token)

    def _read_json(self) -> dict:
        try:
            length = min(int(self.headers.get("Content-Length", "0")), 256 * 1024)
            return json.loads(self.rfile.read(length).decode("utf-8") or "{}")
        except Exception:
            return {}

    def do_GET(self):
        parsed = urlparse(self.path)
        parts = [p for p in parsed.path.split("/") if p]
        if not self._auth(parts):
            self._json(404, {"error": "not found"})
            return
        rest = parts[2:]
        server = self.deck
        if not rest:
            self._send(200, PAGE.encode("utf-8"), "text/html; charset=utf-8")
            return
        if rest == ["api", "state"]:
            self._json(200, {"ok": True, "mode": server.mode,
                             "apps": server.apps()})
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
        if not self._auth(parts):
            self._json(404, {"error": "not found"})
            return
        rest = parts[2:]
        server = self.deck
        data = self._read_json()
        if rest == ["api", "mouse"]:
            scale = MODES.get(server.mode, 1.0)
            dx = float(data.get("dx") or 0)
            dy = float(data.get("dy") or 0)
            if dx or dy:
                system.send_mouse_move(dx * scale, dy * scale)
            scroll = data.get("scroll")
            if scroll:
                system.mouse_scroll(int(float(scroll)))
            button = data.get("button")
            if button in ("left", "right"):
                system.mouse_click(button, bool(data.get("double")))
            self._json(200, {"ok": True})
            return
        if rest == ["api", "key"]:
            system.press_key(str(data.get("key") or ""))
            self._json(200, {"ok": True})
            return
        if rest == ["api", "text"]:
            text = str(data.get("text") or "")
            if len(text) > 200:
                self._json(400, {"error": "text too long"})
                return
            system.type_text(text)
            self._json(200, {"ok": True})
            return
        if rest == ["api", "media"]:
            action = str(data.get("action") or "")
            if action not in ("play_pause", "next", "prev", "volup", "voldown", "mute"):
                self._json(400, {"error": "unknown action"})
                return
            if server.on_media is not None:
                try:
                    server.on_media(action)
                except Exception:
                    pass
            self._json(200, {"ok": True})
            return
        if rest == ["api", "launch"]:
            try:
                index = int(data.get("index", -1))
            except (TypeError, ValueError):
                index = -1
            ok = server.launch(index)
            self._json(200 if ok else 404, {"ok": ok})
            return
        if rest == ["api", "mode"]:
            mode = str(data.get("mode") or "")
            if mode not in MODES:
                self._json(400, {"error": "unknown mode"})
                return
            server.mode = mode
            self._json(200, {"ok": True, "mode": mode})
            return
        self._json(404, {"error": "not found"})


class DeckServer:
    def __init__(self, port: int = DEFAULT_PORT, host: str = "0.0.0.0",
                 mode: str = "desktop", get_apps=None, on_launch=None,
                 on_media=None):
        self.port = int(port)
        self.host = host
        self.mode = mode if mode in MODES else "desktop"
        self.get_apps = get_apps
        self.on_launch = on_launch
        self.on_media = on_media
        self.token = secrets.token_urlsafe(9)
        self.httpd = None
        self.thread = None
        self.started_at = 0.0

    @property
    def running(self) -> bool:
        return self.httpd is not None

    def apps(self) -> list[dict]:
        if self.get_apps is None:
            return []
        try:
            raw = self.get_apps() or []
        except Exception:
            return []
        out = []
        for item in raw:
            if isinstance(item, dict) and item.get("name"):
                out.append({"name": str(item["name"])[:40], "path": str(item.get("path", ""))})
            elif isinstance(item, str) and item:
                out.append({"name": Path(item).stem[:40], "path": item})
        return out[:12]

    def launch(self, index: int) -> bool:
        apps = self.apps()
        if not (0 <= index < len(apps)):
            return False
        app = apps[index]
        if self.on_launch is not None:
            try:
                return bool(self.on_launch(app))
            except Exception:
                return False
        return system.launch_path(app.get("path", "")) if app.get("path") else False

    def start(self) -> str:
        if self.httpd is not None:
            return self.url()
        last_err = None
        ports = [0] if self.port == 0 else list(range(self.port, self.port + 10))
        for candidate in ports:
            if candidate > 65535:
                break
            try:
                httpd = ThreadingHTTPServer((self.host, candidate), _DeckHandler)
                httpd.daemon_threads = True
                httpd.deck_server = self  # type: ignore[attr-defined]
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
        raise last_err or OSError("no free port for deck server")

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


__all__ = ["DeckServer", "MODES", "DEFAULT_PORT"]
