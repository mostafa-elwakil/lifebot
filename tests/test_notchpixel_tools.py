"""Tests for the NotchPixel-inspired tools: notch mode, clipboard history,
global hotkeys, the phone companion server and the status ticker."""
import json
import os
import urllib.error
import urllib.request

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QPoint  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

import run_lifebot as rl  # noqa: E402
from core import clipboard as clip_mod  # noqa: E402
from core import hotkeys  # noqa: E402
from core import i18n  # noqa: E402
from core.api import run_server  # noqa: E402
from core.clipboard import ClipboardStore, clipboard_is_sensitive  # noqa: E402
from core.share_server import ShareServer  # noqa: E402
from core.storage import SqliteStorage  # noqa: E402
from core.ticker import active_ticker, clear_ticker, publish_ticker, read_ticker  # noqa: E402
from gui.tools import ClipboardDialog, QuickCaptureDialog, ShareDialog  # noqa: E402

_app = None


def _app_instance():
    global _app
    if _app is None:
        _app = QApplication.instance() or QApplication([])
    return _app


def _free_port() -> int:
    import socket
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _request(url: str, method: str = "GET", payload=None):
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url, data=data, method=method,
        headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=5) as res:
            raw = res.read()
            ctype = res.headers.get("Content-Type", "")
            body = json.loads(raw.decode("utf-8") or "{}") if "json" in ctype else raw
            return res.status, body, ctype
    except urllib.error.HTTPError as err:
        raw = err.read()
        try:
            body = json.loads(raw.decode("utf-8") or "{}")
        except Exception:
            body = raw
        return err.code, body, err.headers.get("Content-Type", "")


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------
def test_new_settings_defaults_and_sanitize(tmp_path):
    from core.settings import DEFAULTS, load_settings, save_settings
    cfg = load_settings(tmp_path)
    assert cfg["notch_mode"] is False
    assert cfg["hotkeys_enabled"] is True
    assert cfg["clipboard_enabled"] is True
    assert cfg["hotkey_quick_add"] == "Ctrl+Alt+N"
    assert cfg["hotkey_clipboard"] == "Ctrl+Alt+V"
    assert cfg["clipboard_limit"] == 200
    assert cfg["share_port"] == 8770

    save_settings(tmp_path, {
        **DEFAULTS,
        "clipboard_limit": 1,
        "share_port": 80,
        "hotkey_quick_add": "",
        "hotkey_clipboard": "  ",
        "notch_mode": 1,
    })
    back = load_settings(tmp_path)
    assert back["clipboard_limit"] == 10
    assert back["share_port"] == 1024
    assert back["hotkey_quick_add"] == "Ctrl+Alt+N"
    assert back["hotkey_clipboard"] == "Ctrl+Alt+V"
    assert back["notch_mode"] is True


# ---------------------------------------------------------------------------
# Ticker
# ---------------------------------------------------------------------------
def test_ticker_publish_read_expire_and_clear(tmp_path):
    with pytest.raises(ValueError):
        publish_ticker(tmp_path, "   ")
    payload = publish_ticker(tmp_path, "  Build   passed  ", 5, source="ci")
    assert payload["text"] == "Build passed"
    assert payload["source"] == "ci"
    assert payload["seconds"] == 5
    assert read_ticker(tmp_path)["id"] == payload["id"]
    assert active_ticker(tmp_path, now=payload["ts"] + 1)["text"] == "Build passed"
    assert active_ticker(tmp_path, now=payload["ts"] + 6) is None

    clamped = publish_ticker(tmp_path, "x" * 500, 99999)
    assert clamped["seconds"] == 3600
    assert len(clamped["text"]) == 300
    assert publish_ticker(tmp_path, "zero", 0)["seconds"] == 1

    clear_ticker(tmp_path)
    assert read_ticker(tmp_path) is None
    clear_ticker(tmp_path)  # clearing twice is fine


def test_ticker_http_endpoint(tmp_path, monkeypatch):
    monkeypatch.delenv("API_TOKEN", raising=False)
    port = _free_port()
    server, _ = run_server(port=port, data_dir=tmp_path, block=False)
    base = f"http://127.0.0.1:{port}"
    try:
        code, body, _ = _request(base + "/ticker", "POST",
                                 {"text": "Tests passed", "seconds": 7})
        assert code == 201 and body["text"] == "Tests passed"
        code, body, _ = _request(base + "/ticker")
        assert code == 200 and body["ticker"]["id"]
        code, body, _ = _request(base + "/ticker", "POST", {"text": "  "})
        assert code == 400 and "error" in body
    finally:
        server.shutdown()
        server.server_close()
        try:
            server.store.close()
        except Exception:
            pass


def test_ticker_cli_command(tmp_path, monkeypatch):
    from typer.testing import CliRunner
    import dotenv
    # cli.app calls load_dotenv() on import; keep the test isolated from any
    # local .env tokens so later GUI tests never start real background sync.
    monkeypatch.setattr(dotenv, "load_dotenv", lambda *a, **k: False)
    import cli.app as cli_app
    monkeypatch.setattr(cli_app, "_data_dir", lambda: tmp_path)
    result = CliRunner().invoke(cli_app.app, ["ticker", "From CLI", "--seconds", "9"])
    assert result.exit_code == 0, result.output
    saved = active_ticker(tmp_path)
    assert saved and saved["text"] == "From CLI" and saved["seconds"] == 9
    assert saved["source"] == "cli"

    result = CliRunner().invoke(cli_app.app, ["ticker", "--clear"])
    assert result.exit_code == 0, result.output
    assert read_ticker(tmp_path) is None


# ---------------------------------------------------------------------------
# Clipboard history
# ---------------------------------------------------------------------------
def test_clipboard_store_dedupe_pin_trim_and_search(tmp_path):
    store = ClipboardStore(tmp_path, limit=10)
    try:
        first = store.add("Hello World")
        assert first and first["text"] == "Hello World"
        assert store.add("   ") is None
        assert store.add("x" * (clip_mod.MAX_TEXT_LEN + 1)) is None
        again = store.add("Hello World")
        assert again["id"] == first["id"]
        assert store.count() == 1

        for i in range(14):
            store.add(f"line {i}")
        entries = store.entries()
        assert len(entries) == 10  # limit enforced for unpinned entries
        assert entries[0]["text"] == "line 13"

        pinned = store.add("keep me")
        assert store.pin(pinned["id"], True) is True
        for i in range(12):
            store.add(f"more {i}")
        texts = [e["text"] for e in store.entries()]
        assert "keep me" in texts and texts[0] == "keep me"
        assert store.entries("KEEP")[0]["text"] == "keep me"
        assert store.entries("no-such-line") == []

        assert store.pin(pinned["id"], False) is True
        assert store.delete(pinned["id"]) is True
        assert store.delete(pinned["id"]) is False
        assert store.get(pinned["id"]) is None

        pinned2 = store.add("stay")
        store.pin(pinned2["id"], True)
        removed = store.clear(keep_pinned=True)
        assert removed >= 1
        assert [e["text"] for e in store.entries()] == ["stay"]
        store.clear(keep_pinned=False)
        assert store.count() == 0
    finally:
        store.close()


def test_clipboard_protect_roundtrip_and_no_plaintext_on_windows(tmp_path):
    assert clip_mod._unprotect(clip_mod._protect(b"secret text")) == b"secret text"
    assert clip_mod._unprotect(b"") == b""
    store = ClipboardStore(tmp_path)
    try:
        store.add("super secret token")
    finally:
        store.close()
    raw = (tmp_path / clip_mod.FILENAME).read_bytes()
    if os.name == "nt":
        assert b"super secret token" not in raw  # DPAPI encrypted at rest
    assert clip_mod._protect(b"x").startswith(b"D:" if os.name == "nt" else b"P:")


class _FakeMime:
    def __init__(self, formats, data):
        self._formats = formats
        self._data = data

    def formats(self):
        return list(self._formats)

    def data(self, fmt):
        return self._data.get(fmt, b"")


def test_clipboard_sensitive_formats():
    assert clipboard_is_sensitive(None) is False
    assert clipboard_is_sensitive(_FakeMime(["text/plain"], {})) is False
    excluded = 'application/x-qt-windows-mime;value="ExcludeClipboardContentFromMonitorProcessing"'
    assert clipboard_is_sensitive(_FakeMime([excluded], {excluded: b"\x01"})) is True
    history = 'application/x-qt-windows-mime;value="CanIncludeInClipboardHistory"'
    assert clipboard_is_sensitive(_FakeMime([history], {history: b"\x00\x00\x00\x00"})) is True
    assert clipboard_is_sensitive(_FakeMime([history], {history: b"\x01\x00\x00\x00"})) is False
    cloud = 'application/x-qt-windows-mime;value="CanUploadToCloudClipboard"'
    assert clipboard_is_sensitive(_FakeMime([cloud], {cloud: b"\x00"})) is True


def test_clipboard_watcher_records_text_and_respects_switches(tmp_path):
    app = _app_instance()
    store = ClipboardStore(tmp_path)
    watcher = clip_mod.make_clipboard_watcher(store, enabled=True)
    try:
        board = app.clipboard()
        board.setText("watched one")
        app.processEvents()
        assert any(e["text"] == "watched one" for e in store.entries())

        watcher.set_enabled(False)
        board.setText("watched two")
        app.processEvents()
        assert not any(e["text"] == "watched two" for e in store.entries())

        watcher.set_enabled(True)
        watcher.pause()
        board.setText("watched three")
        app.processEvents()
        assert not any(e["text"] == "watched three" for e in store.entries())
        watcher.resume()
        board.setText("watched four")
        app.processEvents()
        assert any(e["text"] == "watched four" for e in store.entries())
    finally:
        watcher.set_enabled(False)
        store.close()


# ---------------------------------------------------------------------------
# Hotkeys
# ---------------------------------------------------------------------------
def test_hotkey_parser_and_formatter():
    parsed = hotkeys.parse_hotkey("ctrl+alt+n")
    assert parsed == (hotkeys.MOD_CONTROL | hotkeys.MOD_ALT, ord("N"))
    assert hotkeys.parse_hotkey("Ctrl+Shift+F5") == (
        hotkeys.MOD_CONTROL | hotkeys.MOD_SHIFT, 0x70 + 4)
    assert hotkeys.parse_hotkey("Win+Space") == (hotkeys.MOD_WIN, 0x20)
    assert hotkeys.parse_hotkey("Ctrl+Alt") is None
    assert hotkeys.parse_hotkey("N") is None
    assert hotkeys.parse_hotkey("Ctrl+Alt+AB") is None
    assert hotkeys.parse_hotkey("Ctrl+Alt+?") is None
    assert hotkeys.parse_hotkey("") is None
    assert hotkeys.parse_hotkey(None) is None

    assert hotkeys.format_hotkey("ctrl+alt+n") == "Ctrl+Alt+N"
    assert hotkeys.format_hotkey("super+shift+f12") == "Shift+Win+F12"
    assert hotkeys.format_hotkey("not a key") == "not a key"


def test_global_hotkeys_fallback_and_invalid_spec(monkeypatch):
    _app_instance()
    manager = hotkeys.make_global_hotkeys()
    try:
        assert manager.register("bad", "Ctrl+Alt") is False
        monkeypatch.setattr(hotkeys.os, "name", "posix")
        assert manager.register("quick_add", "Ctrl+Alt+N") is False
        assert manager.registered() == {}
        manager.unregister_all()
    finally:
        manager.unregister_all()


# ---------------------------------------------------------------------------
# Phone companion server
# ---------------------------------------------------------------------------
def test_share_server_endpoints_and_security(tmp_path):
    store = SqliteStorage(data_dir=tmp_path)
    for todo in store.get_todos():
        store.delete_todo(todo["id"])
    store.add_todo("Phone visible task", "Ops")
    actions = []
    timer_state = {"mode": "focus", "task": "Deep Work", "running": False,
                   "remaining": 1500, "total": 1500, "pct": 0, "cycles": 0,
                   "ticker": ""}
    server = ShareServer(store, tmp_path, port=0, lang="en",
                         get_timer=lambda: dict(timer_state),
                         control_timer=actions.append, host="127.0.0.1")
    try:
        url = server.start()
        assert server.running is True
        assert server.token in url and f":{server.port}/" in url
        assert server.start() == url  # idempotent while running
        base = f"http://127.0.0.1:{server.port}/s/{server.token}/"

        code, body, ctype = _request(base)
        assert code == 200 and "text/html" in ctype
        assert b"Rakez" in body and b'id="appTitle"' in body
        code, body, _ = _request(base + "api/state")
        assert code == 200 and body["ok"] is True
        assert [t["title"] for t in body["tasks"]] == ["Phone visible task"]
        assert body["timer"]["task"] == "Deep Work"
        assert body["categories"]

        code, body, _ = _request(base + "api/tasks", "POST",
                                 {"title": "From phone", "category": "Ops"})
        assert code == 201 and body["task"]["title"] == "From phone"
        task_id = body["task"]["id"]
        code, body, _ = _request(base + "api/tasks", "POST",
                                 {"title": "Unknown category", "category": "Nope"})
        assert code == 201 and body["task"]["category"] == "Deep Work"
        code, body, _ = _request(base + "api/tasks", "POST", {"title": "  "})
        assert code == 400

        code, body, _ = _request(base + f"api/tasks/{task_id}/toggle", "POST",
                                 {"completed": True})
        assert code == 200 and body["task"]["completed"] is True
        assert store.get_todo(task_id)["completed"] is True
        code, _, _ = _request(base + "api/tasks/missing-id/toggle", "POST", {})
        assert code == 404

        for action in ("start", "pause", "toggle", "reset"):
            code, body, _ = _request(base + "api/timer", "POST", {"action": action})
            assert code == 200 and body["ok"] is True
        assert actions == ["start", "pause", "toggle", "reset"]
        code, _, _ = _request(base + "api/timer", "POST", {"action": "explode"})
        assert code == 400

        # wrong / missing token is a 404
        code, _, _ = _request(f"http://127.0.0.1:{server.port}/s/wrong/api/state")
        assert code == 404
        code, _, _ = _request(f"http://127.0.0.1:{server.port}/")
        assert code == 404

        # Arabic page is RTL
        server.set_lang("ar")
        code, body, ctype = _request(base)
        assert code == 200 and b'dir="rtl"' in body
        assert "ركّز".encode("utf-8") in body

        png = server.qr_png()
        if png is not None:
            assert png.startswith(b"\x89PNG\r\n\x1a\n")
    finally:
        server.stop()
        assert server.running is False
        store.close()


# ---------------------------------------------------------------------------
# Floating widget notch mode
# ---------------------------------------------------------------------------
def test_notch_mode_expands_collapses_and_restores(tmp_path, monkeypatch):
    app = _app_instance()
    store = SqliteStorage(data_dir=tmp_path)
    try:
        w = rl.FloatingTimerWidget(store)
        w.show()
        app.processEvents()
        normal_size = (w.width(), w.height())
        w.set_task("Write report", "Deep Work", 25)
        w.set_notch_mode(True)
        app.processEvents()
        assert w.notch_mode is True and w._notch_expanded is False
        assert (w.width(), w.height()) == (400, 38)
        assert w.pos().y() == 0
        assert w._notch_hover_timer.isActive() is True
        assert w.notch_dot is not None

        # hover expands, leaving collapses after the short grace period
        class _FakeCursor:
            pos_value = QPoint(0, 0)

            @staticmethod
            def pos():
                return _FakeCursor.pos_value

        monkeypatch.setattr(rl, "QCursor", _FakeCursor)
        _FakeCursor.pos_value = w.frameGeometry().center()
        real_monotonic = rl.time.monotonic
        times = iter([100.0])
        monkeypatch.setattr(rl.time, "monotonic", lambda: next(times))
        w._poll_notch_hover()
        app.processEvents()
        assert w._notch_expanded is True
        assert w.width() == 440 and w.height() >= 190

        _FakeCursor.pos_value = QPoint(-9999, -9999)
        times = iter([101.0, 102.0])
        monkeypatch.setattr(rl.time, "monotonic", lambda: next(times))
        w._poll_notch_hover()
        assert w._notch_expanded is True  # grace period still running
        w._poll_notch_hover()
        app.processEvents()
        assert w._notch_expanded is False
        assert (w.width(), w.height()) == (400, 38)
        monkeypatch.setattr(rl.time, "monotonic", real_monotonic)

        # inline quick-add grows the expanded notch and restores afterwards
        w.show_form()
        app.processEvents()
        assert w._notch_expanded is True and w.inline_panel.isVisible()
        w.inline_title.setText("Notch task")
        w._submit_inline_task()
        app.processEvents()
        assert w.current_task == "Notch task"
        assert w._notch_expanded is True and w.height() >= 190

        # ticker shows in the notch and keeps it open
        w.show_ticker("Build passed", 5)
        app.processEvents()
        assert w._notch_expanded is True
        assert w._ticker_text == "Build passed"
        assert w.ticker_label is not None and "Build passed" in w.ticker_label.text()
        w._clear_ticker()
        w._set_notch_expanded(False)
        app.processEvents()
        assert (w.width(), w.height()) == (400, 38)

        # leaving notch mode restores the normal size and design switching
        w.set_notch_mode(False)
        app.processEvents()
        assert w.notch_mode is False
        assert w._notch_hover_timer.isActive() is False
        assert (w.width(), w.height()) == normal_size
        w.set_design("retro")
        app.processEvents()
        assert w.design == "retro" and w.time_label is not None
        w.close()
    finally:
        store.close()


# ---------------------------------------------------------------------------
# Dialogs
# ---------------------------------------------------------------------------
def test_quick_capture_and_clipboard_dialogs(tmp_path):
    app = _app_instance()
    store = SqliteStorage(data_dir=tmp_path)
    try:
        quick = QuickCaptureDialog(store)
        added = []
        quick.task_added.connect(added.append)
        quick.popup()
        quick.title_edit.setText("Quick from dialog")
        quick.submit()
        app.processEvents()
        assert added and added[0]["title"] == "Quick from dialog"
        assert store.get_todo("Quick from dialog") is not None
        assert not quick.isVisible()
        quick.close()

        clips = ClipboardStore(tmp_path)
        clip = ClipboardDialog(clips)
        clips.add("alpha line")
        clips.add("beta line")
        clip.open_dialog()
        app.processEvents()
        assert clip.list_widget.count() == 2
        clip.search_edit.setText("alpha")
        app.processEvents()
        assert clip.list_widget.count() == 1
        clip.toggle_pin_selected()
        assert clips.entries()[0]["pinned"] is True
        clip.search_edit.setText("")
        app.processEvents()
        clip.delete_selected()
        assert not any(e["text"] == "alpha line" for e in clips.entries())
        clip.clear_unpinned()
        assert [e["text"] for e in clips.entries()] == []
        clip.close()
        clips.close()
    finally:
        store.close()


def test_share_dialog_starts_and_stops_server(tmp_path):
    app = _app_instance()
    store = SqliteStorage(data_dir=tmp_path)
    session = ShareServer(store, tmp_path, port=0, host="127.0.0.1")
    dialog = ShareDialog(session)
    try:
        dialog.show()
        app.processEvents()
        assert session.running is True
        assert session.token in dialog.url_edit.text()
        assert dialog.toggle_btn.text() == i18n.t("Stop sharing")
        dialog.copy_url()
        assert session.token in app.clipboard().text()
        dialog.toggle_btn.click()
        app.processEvents()
        assert session.running is False
        assert dialog.toggle_btn.text() == i18n.t("Start sharing")
        dialog.toggle_btn.click()
        app.processEvents()
        assert session.running is True
    finally:
        dialog.close()
        assert session.running is False
        store.close()


# ---------------------------------------------------------------------------
# Main window integration
# ---------------------------------------------------------------------------
def test_main_window_tools_wiring(tmp_path, monkeypatch):
    app = _app_instance()
    monkeypatch.setattr(rl, "DATA_DIR", tmp_path)
    monkeypatch.delenv("API_TOKEN", raising=False)
    monkeypatch.delenv("JOPLIN_TOKEN", raising=False)
    store = SqliteStorage(data_dir=tmp_path)
    win = rl.RakezMainWindow(store)
    try:
        win._jump_to_settings("general")
        for name in ("clipboard_check", "hotkeys_check", "hotkey_add_edit",
                     "hotkey_clip_edit", "hotkey_status_label"):
            assert hasattr(win, name), name
        win._jump_to_settings("widget")
        assert hasattr(win, "notch_check")

        # notch toggle applies immediately and persists
        win.notch_check.setChecked(True)
        app.processEvents()
        assert win.floating_widget.notch_mode is True
        assert win.app_settings["notch_mode"] is True

        # invalid shortcut is rejected and replaced by the previous value
        win._jump_to_settings("general")
        win.hotkey_add_edit.setText("Ctrl+Alt")
        win._save_settings()
        app.processEvents()
        assert "Invalid shortcut" in win.settings_status.text()
        assert win.hotkey_add_edit.text() == "Ctrl+Alt+N"
        assert win._quick_shortcut.key().toString() == "Ctrl+Alt+N"

        # custom valid shortcut updates the in-app shortcut as well
        win.hotkey_add_edit.setText("ctrl+alt+shift+n")
        win._save_settings()
        app.processEvents()
        assert win.hotkey_add_edit.text() == "Ctrl+Alt+Shift+N"
        assert win.app_settings["hotkey_quick_add"] == "Ctrl+Alt+Shift+N"
        assert win._quick_shortcut.key().toString() == "Ctrl+Alt+Shift+N"

        # quick capture adds a task and refreshes the dashboard
        win.show_quick_capture()
        app.processEvents()
        assert win._quick_capture is not None
        win._quick_capture.title_edit.setText("From main window")
        win._quick_capture.submit()
        app.processEvents()
        assert store.get_todo("From main window") is not None

        # clipboard dialog opens from the header/tray action
        win._clipboard_store.add("clip from test")
        win.show_clipboard_history()
        app.processEvents()
        assert win._clipboard_dialog is not None
        assert win._clipboard_dialog.list_widget.count() >= 1
        win._clipboard_dialog.close()

        # phone share dialog starts a server on the configured port
        win.app_settings["share_port"] = 0
        win.show_phone_share()
        app.processEvents()
        assert win._share_server is not None and win._share_server.running is True
        win._share_dialog.close()
        app.processEvents()
        assert win._share_server.running is False

        # ticker polling shows the message on the widget once
        win.floating_widget.set_notch_mode(False)
        publish_ticker(tmp_path, "API ticker", 5, source="test")
        win._poll_ticker()
        app.processEvents()
        assert win.floating_widget._ticker_text == "API ticker"
        assert win._last_ticker_id
    finally:
        try:
            win._hotkeys.unregister_all()
        except Exception:
            pass
        try:
            win._ticker_timer.stop()
        except Exception:
            pass
        try:
            win._stop_share_server()
        except Exception:
            pass
        try:
            win._clipboard_store.close()
        except Exception:
            pass
        win.floating_widget.close()
        win.close()
        store.close()
