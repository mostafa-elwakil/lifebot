"""Tests for the standalone Rakez Notch app (settings, services, servers, GUI, CLI)."""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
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


def _path_token(url: str) -> str:
    # http://ip:port/s/<token>/
    return [p for p in url.split("/") if p][-1]


def _make_controller(tmp_path, **cfg_overrides):
    from notch.gui.app import NotchApp
    from notch.settings import DEFAULTS
    cfg = dict(DEFAULTS)
    cfg.update(cfg_overrides)
    return NotchApp(data_dir=tmp_path, cfg=cfg, enable_timers=False,
                    enable_hotkeys=False, enable_tray=False)


def _cleanup_controller(ctrl):
    try:
        ctrl.shutdown()
    except Exception:
        pass
    for widget in (ctrl.notch, ctrl.hud, ctrl.toast, ctrl.reminder_popup,
                   ctrl.color_popup, ctrl.taskbar):
        try:
            widget.hide()
            widget.deleteLater()
        except Exception:
            pass
    try:
        from PyQt6.QtWidgets import QApplication
        app = QApplication.instance()
        if app is not None:
            app.processEvents()
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Settings / paths / i18n / theme
# ---------------------------------------------------------------------------
def test_settings_defaults_and_normalization(tmp_path):
    from notch import paths
    from notch.settings import (DEFAULTS, THEMES, format_app_rules, load_settings,
                                normalize_settings, parse_app_rules, save_settings)

    assert len(THEMES) == 6
    data_dir = paths.ensure_data_dir(tmp_path / "data")
    assert data_dir.exists()
    cfg = load_settings(data_dir)
    assert cfg["theme"] == "black"
    assert cfg["style"] == "notch"
    assert cfg["hidden_until_hover"] is True
    assert cfg["focus_min"] == 25
    assert len(cfg["favorite_apps"]) == 6
    assert cfg["shelf_port"] == 8771 and cfg["deck_port"] == 8772 and cfg["api_port"] == 8773

    dirty = {
        "theme": "neon",
        "style": "bogus",
        "game_mode": "bogus",
        "language": "fr",
        "deck_mode": "bogus",
        "opacity": 0.1,
        "notch_width": 10,
        "expanded_height": 99999,
        "favorite_apps": ["a.exe", 3],
        "app_rules": [{"exe": "  GAME.EXE ", "theme": "ocean", "hidden": True},
                      {"exe": ""}, "junk"],
        "shelf_files": ["a", "a", "", 5],
        "hotkeys_enabled": "false",
    }
    clean = normalize_settings(dirty)
    assert clean["theme"] == "black"
    assert clean["style"] == "notch"
    assert clean["game_mode"] == "strip"
    assert clean["language"] == "en"
    assert clean["deck_mode"] == "desktop"
    assert clean["opacity"] == 0.55
    assert clean["notch_width"] == 260
    assert clean["expanded_height"] == 1100
    assert clean["favorite_apps"] == ["a.exe", "", "", "", "", ""]
    assert clean["app_rules"] == [{"exe": "game.exe", "theme": "ocean", "hidden": True}]
    assert clean["shelf_files"] == ["a"]
    assert clean["hotkeys_enabled"] is False

    save_settings(data_dir, clean)
    assert load_settings(data_dir)["app_rules"][0]["exe"] == "game.exe"

    rules = parse_app_rules("chrome.exe=!black\n# comment\nbad line\ncode.exe=ocean\n=rose")
    assert rules == [
        {"exe": "chrome.exe", "hidden": True, "theme": "black"},
        {"exe": "code.exe", "hidden": False, "theme": "ocean"},
    ]
    text = format_app_rules(rules)
    assert parse_app_rules(text) == rules
    assert normalize_settings(None)["theme"] == "black"


def test_theme_stylesheets_and_i18n():
    from core import i18n as core_i18n
    from notch import i18n
    from notch.gui import theme
    from notch.settings import THEMES

    for name, colors in THEMES.items():
        qss = theme.build_stylesheet(name, 0.9, radius=12, style="island")
        assert colors["accent"] in qss
        assert colors["bg"] in qss
        assert "QWidget#shell" in qss
    assert theme.palette("black")["bg"] == THEMES["black"]["bg"]
    assert theme.mix("#000000", "#ffffff", 0.5) == "#808080"

    for key in i18n.EXTRA_AR:
        assert key in core_i18n.AR

    i18n.set_language("ar")
    assert i18n.is_arabic() is True
    assert i18n.t("Settings") != "Settings"
    assert i18n.t("Rakez Notch") != "Rakez Notch"
    assert i18n.tf("Great work - {n} minutes of focus logged.", n=25).find("25") >= 0
    i18n.set_language("en")
    assert i18n.t("Settings") == "Settings"


def test_tools_and_weather_helpers(tmp_path):
    from notch import tools
    from notch.weather import describe_code

    assert tools.format_elapsed(0) == "00:00"
    assert tools.format_elapsed(75) == "01:15"
    assert tools.format_elapsed(3661) == "1:01:01"
    assert tools.default_folder("screenshot", {"screenshot_dir": str(tmp_path)}) == tmp_path
    assert "Screenshots" in str(tools.default_folder("screenshot", {}))
    assert describe_code(0)[0].startswith("Clear")
    assert describe_code(95)[0] == "Thunderstorm"
    assert describe_code("bad")[0] == "Weather"


# ---------------------------------------------------------------------------
# Events / live tiles / reminders / capture
# ---------------------------------------------------------------------------
def test_events_ics_and_events_file(tmp_path):
    from notch.events import parse_ics, upcoming_events

    now = time.time()
    start = datetime.fromtimestamp(now + 2 * 86400, tz=timezone.utc)
    end = start + timedelta(hours=1)
    stamp = lambda dt: dt.strftime("%Y%m%dT%H%M%SZ")
    ics = "\n".join([
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "BEGIN:VEVENT",
        "SUMMARY:Team sync",
        f"DTSTART:{stamp(start)}",
        f"DTEND:{stamp(end)}",
        "END:VEVENT",
        "BEGIN:VEVENT",
        "SUMMARY:Old event",
        "DTSTART:20200101T100000Z",
        "DTEND:20200101T110000Z",
        "END:VEVENT",
        "END:VCALENDAR",
    ])
    parsed = parse_ics(ics)
    assert [e["summary"] for e in parsed] == ["Team sync", "Old event"]

    ics_file = tmp_path / "cal.ics"
    ics_file.write_text(ics, encoding="utf-8")
    (tmp_path / "notch_events.json").write_text(json.dumps({
        "events": [{"title": "Release cut", "when": now + 3600}],
    }), encoding="utf-8")
    upcoming = upcoming_events(tmp_path, str(ics_file), limit=5)
    titles = [e["title"] for e in upcoming]
    assert titles[0] == "Release cut"
    assert "Team sync" in titles
    assert "Old event" not in titles


def test_live_tiles_and_notifications(tmp_path):
    from notch import live

    with pytest.raises(ValueError):
        live.publish_tile(tmp_path, "", "x")
    tile = live.publish_tile(tmp_path, "build", "Build", "green", color="#34d399", seconds=30)
    assert live.active_tiles(tmp_path, now=tile["ts"] + 1)[0]["id"] == "build"
    assert live.active_tiles(tmp_path, now=tile["ts"] + 31) == []
    live.publish_tile(tmp_path, "build", "Build", "red", seconds=30)
    assert len(live.read_tiles(tmp_path)) == 1
    assert live.clear_tile(tmp_path, "build") == 1

    note = live.add_notification(tmp_path, "Hello", "World", kind="success", source="test")
    assert live.read_notifications(tmp_path)[0]["id"] == note["id"]
    live.add_notification(tmp_path, "Second", "")
    assert len(live.read_notifications(tmp_path)) == 2
    live.clear_notifications(tmp_path)
    assert live.read_notifications(tmp_path) == []


def test_reminders_lifecycle(tmp_path):
    from notch import reminders

    entry = reminders.add_reminder(tmp_path, "Stretch", minutes_from_now=5)
    assert entry["repeat"] == "once"
    assert reminders.due_reminders(tmp_path, now=time.time()) == []
    due = reminders.due_reminders(tmp_path, now=entry["when"] + 1)
    assert due and due[0]["id"] == entry["id"]
    assert reminders.snooze_reminder(tmp_path, entry["id"], 5, now=entry["when"] + 1)
    assert reminders.due_reminders(tmp_path, now=entry["when"] + 10) == []
    assert reminders.complete_reminder(tmp_path, entry["id"], now=entry["when"] + 500)
    assert reminders.load_reminders(tmp_path)[0]["done"] is True

    daily = reminders.add_reminder(tmp_path, "Daily standup", minutes_from_now=1, repeat="daily")
    assert reminders.complete_reminder(tmp_path, daily["id"], now=daily["when"] + 1)
    saved = [r for r in reminders.load_reminders(tmp_path) if r["id"] == daily["id"]][0]
    assert saved["done"] is False and saved["when"] > daily["when"]
    assert reminders.delete_reminder(tmp_path, daily["id"]) is True
    assert reminders.format_reminder_time(saved)
    with pytest.raises(ValueError):
        reminders.add_reminder(tmp_path, "   ")


def test_render_watcher_reports_progress_and_done(tmp_path):
    from notch.capture import RenderWatcher

    folder = tmp_path / "renders"
    folder.mkdir()
    watcher = RenderWatcher(folder)
    first = watcher.poll(now=1000.0)
    assert first["active"] is False and first["done"] is False
    target = folder / "movie.mp4"
    target.write_bytes(b"x" * 2048)
    started = watcher.poll(now=1001.0)
    assert started["active"] is True and started["name"] == "movie.mp4"
    target.write_bytes(b"x" * 4096)
    growing = watcher.poll(now=1002.0)
    assert growing["active"] is True and growing["size"] == 4096
    done = watcher.poll(now=1020.0)
    assert done["done"] is True
    assert done["size_label"]
    assert watcher.poll(now=1021.0)["done"] is False
    watcher.set_folder("")
    assert watcher.poll(now=1022.0)["active"] is False


# ---------------------------------------------------------------------------
# Focus timer + Rakez bridge
# ---------------------------------------------------------------------------
def test_focus_timer_and_rakez_bridge(tmp_path):
    from notch.bridge import FocusTimer, RakezBridge

    timer = FocusTimer(25, 5, 15)
    snap = timer.snapshot(now=0.0)
    assert snap["mode"] == "focus" and snap["running"] is False
    assert snap["label"] == "25:00"
    timer.start(now=0.0)
    assert timer.tick(now=10.0) is None
    event = timer.tick(now=25 * 60 + 1)
    assert event and event["completed"] == "focus" and event["duration_min"] == 25
    assert timer.mode == "short"
    timer.skip(now=25 * 60 + 2)
    assert timer.mode == "focus"
    timer.set_durations(10, 3, 8)
    assert timer.snapshot(now=0.0)["label"] == "10:00"
    timer.start(now=0.0)
    timer.pause(now=5.0)
    assert timer.running is False
    timer.reset(now=6.0)
    assert timer.remaining == 10 * 60
    assert timer.snapshot(now=6.0)["progress"] == 0.0

    bridge = RakezBridge(tmp_path, clipboard_enabled=False, durations=(1, 1, 1))
    events = []
    bridge.add_listener(events.append)
    for existing in list(bridge.all_tasks()):
        bridge.delete_task(existing["id"])
    todo = bridge.add_task("Write tests", "Deep Work")
    assert bridge.current_task == "Write tests"
    assert [t["title"] for t in bridge.open_tasks()] == ["Write tests"]
    bridge.set_current_task("Write tests")
    bridge.toggle_task(todo["id"], True)
    assert bridge.open_tasks() == []
    assert bridge.today_stats()["tasks_done_today"] == 1

    bridge.timer.set_durations(1, 1, 1)
    bridge.timer.start(now=0.0)
    done = bridge.tick_timer(now=61.0)
    assert done and done["completed"] == "focus"
    stats = bridge.today_stats()
    assert stats["focus_minutes"] == 1 and stats["sessions"] == 1
    assert stats["streak_days"] >= 1

    clip = bridge.add_clip("hello world")
    assert clip is not None
    assert bridge.clip_entries("hello")[0]["text"] == "hello world"
    assert bridge.copy_clip(clip["id"]) == "hello world"
    assert bridge.pin_clip(clip["id"], True) is True
    assert bridge.clear_clips(keep_pinned=True) == 0
    assert bridge.delete_clip(clip["id"]) is True
    snap = bridge.snapshot()
    assert snap["stats"]["sessions"] == 1 and "timer" in snap
    assert "tasks" in events
    bridge.close()


# ---------------------------------------------------------------------------
# Servers: shelf, deck, local API
# ---------------------------------------------------------------------------
def test_shelf_store_and_server(tmp_path):
    from notch.shelf import ShelfServer, ShelfStore

    sample = tmp_path / "hello.txt"
    sample.write_text("hello shelf", encoding="utf-8")
    store = ShelfStore(tmp_path, incoming_dir=tmp_path / "incoming")
    assert store.add(sample) is True
    assert store.add(sample) is True  # re-adding moves it to the end, no duplicate
    assert len(store.entries()) == 1
    assert store.add(tmp_path / "missing.txt") is False
    entries = store.entries()
    assert entries[0]["name"] == "hello.txt" and entries[0]["size"] == 11

    uploads = []
    server = ShelfServer(store, tmp_path, port=0, lang="en",
                         incoming_dir=tmp_path / "incoming",
                         on_upload=uploads.append)
    url = server.start()
    token = _path_token(url)
    base = url.replace("http://", "http://127.0.0.1:")
    base = f"http://127.0.0.1:{server.port}/s/{token}"
    try:
        code, body, ctype = _request(base + "/api/state")
        assert code == 200 and body["files"][0]["name"] == "hello.txt"
        assert "json" in ctype
        code, body, _ = _request(base + "/file/0")
        assert code == 200 and body == b"hello shelf"
        code, body, _ = _request(base + "/api/text", "POST", {"text": "from phone"})
        assert code == 201 and body["ok"] is True
        assert uploads and os.path.exists(uploads[0])
        assert store.entries()[-1]["name"].startswith("note-")
        code, body, _ = _request(f"http://127.0.0.1:{server.port}/s/wrong/api/state")
        assert code == 404
        png = server.qr_png()
        assert png is None or png[:8] == b"\x89PNG\r\n\x1a\n"
        server.set_lang("ar")
        assert server.lang == "ar"
        assert store.remove(str(sample)) is True
        store.clear()
        assert store.entries() == []
    finally:
        server.stop()
    assert server.running is False


def test_deck_server_and_api(tmp_path, monkeypatch):
    from notch.api import NotchApiServer
    from notch.bridge import RakezBridge
    from notch.deck import DeckServer

    monkeypatch.delenv("API_TOKEN", raising=False)
    launched, media_actions = [], []
    deck = DeckServer(port=0, mode="desktop",
                      get_apps=lambda: [{"name": "Notepad", "path": "C:/notepad.exe"}],
                      on_launch=lambda app: launched.append(app) or True,
                      on_media=media_actions.append)
    url = deck.start()
    token = _path_token(url)
    base = f"http://127.0.0.1:{deck.port}/s/{token}"
    try:
        code, body, _ = _request(base + "/api/state")
        assert code == 200 and body["mode"] == "desktop"
        assert body["apps"][0]["name"] == "Notepad"
        code, body, _ = _request(base + "/api/mode", "POST", {"mode": "games"})
        assert code == 200 and deck.mode == "games"
        code, body, _ = _request(base + "/api/media", "POST", {"action": "play_pause"})
        assert code == 200 and media_actions == ["play_pause"]
        code, body, _ = _request(base + "/api/launch", "POST", {"index": 0})
        assert code == 200 and launched and launched[0]["name"] == "Notepad"
        code, _, _ = _request(base + "/api/media", "POST", {"action": "bogus"})
        assert code == 400
        code, _, _ = _request(f"http://127.0.0.1:{deck.port}/s/nope/api/state")
        assert code == 404
        assert deck.qr_png() is None or deck.qr_png()[:4] == b"\x89PNG"
    finally:
        deck.stop()

    bridge = RakezBridge(tmp_path, clipboard_enabled=False)
    changes = []
    api = NotchApiServer(tmp_path, port=0, bridge=bridge,
                         on_change=lambda kind, payload=None: changes.append((kind, payload)))
    api.start()
    base = f"http://127.0.0.1:{api.port}"
    try:
        code, body, _ = _request(base + "/health")
        assert code == 200 and body["ok"] is True and body["app"] == "Rakez Notch"
        code, body, _ = _request(base + "/tiles", "POST",
                                 {"id": "ci", "title": "CI", "text": "green", "seconds": 60})
        assert code == 201 and body["tile"]["id"] == "ci"
        code, body, _ = _request(base + "/tiles")
        assert code == 200 and body["tiles"][0]["title"] == "CI"
        code, body, _ = _request(base + "/notify", "POST", {"title": "Hi", "body": "There"})
        assert code == 201 and body["notification"]["title"] == "Hi"
        code, body, _ = _request(base + "/reminders", "POST",
                                 {"text": "Check CI", "minutes": 5})
        assert code == 201 and body["reminder"]["text"] == "Check CI"
        code, body, _ = _request(base + "/rakez/tasks", "POST", {"title": "Ship notch"})
        assert code == 201 and body["task"]["title"] == "Ship notch"
        code, body, _ = _request(base + "/rakez/state")
        assert code == 200 and body["ok"] is True and body["current_task"] == "Ship notch"
        code, body, _ = _request(base + "/rakez/timer", "POST", {"action": "start"})
        assert code == 200 and body["timer"]["running"] is True
        code, body, _ = _request(base + "/hud", "POST", {"kind": "volume", "value": 42})
        assert code == 200
        code, body, _ = _request(base + "/tiles", "DELETE")
        assert code == 200 and body["removed"] == 1
        assert any(kind == "hud" for kind, _ in changes)
        assert any(kind == "rakez" for kind, _ in changes)
    finally:
        api.stop()
        bridge.close()


# ---------------------------------------------------------------------------
# GUI (offscreen)
# ---------------------------------------------------------------------------
def test_notch_gui_smoke_all_tabs_and_actions(tmp_path, monkeypatch):
    from PyQt6.QtWidgets import QApplication
    from notch import live
    from notch.gui.overlay import TAB_SPECS, TAB_HEIGHTS

    app = QApplication.instance() or QApplication([])
    ctrl = _make_controller(tmp_path)
    try:
        # start from a clean task list (a fresh DB seeds sample tasks)
        for todo in list(ctrl.bridge.all_tasks()):
            ctrl.bridge.delete_task(todo["id"])
        ctrl.notch.show()
        ctrl.start()
        ctrl.notch.expand(pin=True)
        assert ctrl.notch.expanded is True
        assert ctrl.notch.body.isVisible() is True
        assert [key for key, _label, _cls in TAB_SPECS] == [
            "music", "web", "notifications", "shelf", "clipboard", "widgets",
            "rakez", "controls", "launcher", "deck", "call"]
        assert set(TAB_HEIGHTS) == {key for key, _l, _c in TAB_SPECS}

        for key, _label, _cls in TAB_SPECS:
            ctrl.notch.select_tab(key)
            assert ctrl.notch.current_tab_key() == key
            tab = ctrl.notch.current_tab()
            tab.on_tick()
            tab.refresh()
            app.processEvents()

        # Music tab: media snapshot, tick and volume label
        ctrl.notch.select_tab("music")
        music = ctrl.notch._tabs["music"]
        music._on_media_changed({"title": "Track", "artist": "Band", "playing": True,
                                 "duration": 200, "position": 10})
        music.on_tick()
        assert music.title.text() == "Track"
        assert music.seek.value() >= 0
        music._on_volume_changed(0.5)
        assert music.vol_label.text() == "50%"

        # Web tab: quick sites from settings and Rakez shortcut (now embedded)
        ctrl.notch.select_tab("web")
        web = ctrl.notch._tabs["web"]
        web.refresh()
        assert len(web.chips) >= 1
        opened = []
        monkeypatch.setattr(ctrl, "open_dashboard", lambda: opened.append(True))
        web.url_edit.setText("rakez")
        web._go()
        assert opened == []
        assert ctrl.notch.current_tab_key() == "rakez"
        web.url_edit.setText("rakez://dashboard")
        web._go()
        assert opened == [] and ctrl.notch.current_tab_key() == "rakez"

        # Notifications tab reads and clears live notifications
        ctrl.notify("Toast title", "Toast body", toast=False)
        ctrl.notch.select_tab("notifications")
        notes = ctrl.notch._tabs["notifications"]
        notes.refresh()
        assert len(live.read_notifications(tmp_path)) == 1
        assert "1" in notes.count_label.text()
        assert notes.list_layout.count() >= 2
        notes._clear_all()
        assert live.read_notifications(tmp_path) == []
        assert notes.empty_label.isVisible() is True

        # Widgets: focus timer, calendar, weather and system stats
        ctrl.notch.select_tab("widgets")
        widgets = ctrl.notch._tabs["widgets"]
        widgets.focus_tile._toggle()
        assert ctrl.bridge.timer.running is True
        widgets.on_tick()
        widgets.focus_tile._bump(1)
        assert ctrl.cfg["focus_min"] == 26
        widgets.focus_tile._bump(-1)
        widgets.focus_tile._toggle()
        assert ctrl.bridge.timer.running is False
        widgets.stats_tile.set_stats({"cpu": 12, "gpu": 3, "ram": 40,
                                      "net_down": 2048, "net_up": 512})
        assert widgets.stats_tile.cpu == 12
        widgets.calendar_tile.update()
        widgets.weather_tile.refresh()

        # Controls: vertical pill sliders, tiles and power segmented control
        ctrl.notch.select_tab("controls")
        controls = ctrl.notch._tabs["controls"]
        controls.refresh()
        assert controls.vol_slider.width() > 0 and controls.bright_slider.width() > 0
        assert controls.power_seg.value() in ("balanced", "ultimate", "performance", "saver")
        assert controls.wifi_tile.title == "Wi-Fi" and controls.battery_tile.icon_name == "battery"

        # Launcher: capture buttons + six favourite app slots
        ctrl.notch.select_tab("launcher")
        launcher = ctrl.notch._tabs["launcher"]
        launcher.refresh()
        assert len(launcher.slots) == 6
        assert launcher.slot_labels[0].text() in ("Add", "إضافة")
        assert launcher.shot_btn.text() != "" and launcher.record_btn.text() != ""

        # Deck tab: start server, URL shown, stop
        ctrl.notch.select_tab("deck")
        deck_tab = ctrl.notch._tabs["deck"]
        ctrl.start_deck(show_qr=False)
        deck_tab.refresh()
        assert "http://" in deck_tab.url_edit.text()
        assert deck_tab.url_edit.isVisible() is True
        ctrl.stop_deck()
        deck_tab.refresh()
        assert deck_tab.url_edit.text() == ""

        # Shelf tab: adding files updates the list, server URL is available
        ctrl.notch.select_tab("shelf")
        shelf_tab = ctrl.notch._tabs["shelf"]
        sample = tmp_path / "doc.txt"
        sample.write_text("doc", encoding="utf-8")
        assert shelf_tab._add_paths([str(sample)]) == 1
        assert shelf_tab.list.count() == 1
        ctrl.start_shelf(show_qr=False)
        shelf_tab.refresh()
        assert "http://" in shelf_tab.url_edit.text()
        ctrl.stop_shelf()
        shelf_tab.refresh()

        # Clipboard tab: history entries and snippets filter
        clip = ctrl.bridge.add_clip("hello clipboard")
        assert clip is not None
        ctrl.notch.select_tab("clipboard")
        clip_tab = ctrl.notch._tabs["clipboard"]
        clip_tab.refresh()
        assert clip_tab.list.count() >= 1
        clip_tab.seg.set_value("snippets")
        clip_tab._on_mode("snippets")
        clip_tab.seg.set_value("all")
        clip_tab._on_mode("all")

        # Call tab: mic status sync + device selectors
        ctrl.notch.select_tab("call")
        call_tab = ctrl.notch._tabs["call"]
        call_tab.on_tick()
        assert call_tab.mic_status.text() in ("Muted", "Unmuted")
        call_tab._sync_mic()
        assert call_tab.output_combo.count() >= 1 and call_tab.input_combo.count() >= 1
        assert ctrl.camera_preview_on() is False

        # Theme switch + language via apply_cfg
        ctrl.apply_cfg({**ctrl.cfg, "theme": "ocean", "style": "island",
                        "language": "ar", "notch_width": 600})
        assert ctrl.cfg["theme"] == "ocean" and ctrl.cfg["style"] == "island"
        assert ctrl.cfg["language"] == "ar"
        ctrl.apply_cfg({**ctrl.cfg, "theme": "black", "style": "notch",
                        "language": "en"})

        # Settings window: 16 pages (incl. Rakez), live preview, search, snippets
        from notch.gui.np_settings import PAGES
        win = ctrl.open_settings()
        assert win is not None
        assert win.list.count() == len(PAGES) == 16
        assert "rakez" in {key for key, _title, _icon in PAGES}
        assert win.width() == 800 and win.height() == 740
        assert ctrl.has_open_dialog() is True
        assert ctrl.open_settings() is win
        for key, _title, _icon in PAGES:
            assert win.select_page(key) is True
            app.processEvents()
            assert win.current_page_key() == key
        win.preview.set_mode("resting")
        assert win.preview.mode == "resting"
        win.preview.set_mode("open")
        win.select_page("general")
        theme_combo = win.controls["theme"]
        theme_combo.setCurrentIndex(theme_combo.findData("rose"))
        assert ctrl.cfg["theme"] == "rose"
        win.controls["language"].setCurrentIndex(win.controls["language"].findData("ar"))
        assert ctrl.cfg["language"] == "ar"
        win.controls["language"].setCurrentIndex(win.controls["language"].findData("en"))
        assert ctrl.cfg["language"] == "en"
        win.select_page("tools")
        win.snippet_edit.setText("reusable snippet")
        win._add_snippet()
        assert "reusable snippet" in ctrl.cfg["snippets"]
        win.search_edit.setText("night light")
        app.processEvents()
        assert sum(1 for row in range(win.list.count())
                   if not win.list.item(row).isHidden()) >= 1
        win.search_edit.setText("")
        app.processEvents()
        assert ctrl.has_open_dialog() is True
        win.close()
        app.processEvents()
        assert ctrl.has_open_dialog() is False
        ctrl.apply_cfg({**ctrl.cfg, "theme": "black", "style": "notch",
                        "language": "en"})

        # HUD / toast / color popups
        ctrl.hud.show_hud("volume", 55)
        assert ctrl.hud.isVisible()
        ctrl.hud.hide()
        ctrl.color_popup.show_color("#112233")
        assert ctrl.color_popup.hex_label.text() == "#112233"
        ctrl.color_popup.hide()
        ctrl.toast.push({"title": "Hello", "body": "Body", "kind": "info"})
        assert ctrl.toast.isVisible()
        ctrl.toast._queue.clear()
        ctrl.toast.hide()

        # collapse + expand via toggle
        ctrl.notch.collapse()
        assert ctrl.notch.expanded is False
        ctrl.notch.toggle()
        assert ctrl.notch.expanded is True and ctrl.notch._pinned is True

        app.processEvents()
    finally:
        _cleanup_controller(ctrl)


def test_notch_window_hidden_mode_environment_and_rules(tmp_path, monkeypatch):
    from PyQt6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    ctrl = _make_controller(tmp_path, hidden_until_hover=True, style="island",
                            always_on_top=False, auto_collapse=True)
    try:
        ctrl.notch.show()
        app.processEvents()
        assert ctrl.notch.height() == 4
        assert ctrl.notch.bar.isHidden() is True

        monkeypatch.setattr(ctrl.notch, "_pointer_inside", lambda: True)
        ctrl.notch._hover_open()
        assert ctrl.notch.expanded is True
        assert ctrl.notch.bar.isVisible() is True
        ctrl.notch.collapse()
        assert ctrl.notch.expanded is False

        # hide rule
        ctrl.notch.set_environment(hidden=True)
        assert ctrl.notch.isHidden() is True
        assert ctrl.notch._hidden_by_rule is True
        ctrl.notch.expand(pin=True)
        assert ctrl.notch.expanded is False

        # fullscreen game strip
        ctrl.notch.set_environment(hidden=False, strip=True)
        assert ctrl.notch.in_strip_mode is True
        assert ctrl.notch.isVisible() is True
        ctrl.notch.refresh_bar()
        assert "CPU" in ctrl.notch.title_label.text()
        ctrl.notch.set_environment(hidden=False, strip=False)
        assert ctrl.notch.in_strip_mode is False

        # per-app rule resolution via _poll_foreground
        from notch import system
        monkeypatch.setattr(system, "foreground_info", lambda: {
            "exe": "game.exe", "fullscreen": False, "title": "Game"})
        ctrl.cfg["app_rules"] = [{"exe": "game.exe", "theme": "ocean", "hidden": True}]
        ctrl._poll_foreground()
        assert ctrl.effective_theme() == "ocean"
        assert ctrl.notch._hidden_by_rule is True
        monkeypatch.setattr(system, "foreground_info", lambda: {
            "exe": "code.exe", "fullscreen": False, "title": "Code"})
        ctrl._poll_foreground()
        assert ctrl.effective_theme() == "black"
        assert ctrl.notch._hidden_by_rule is False
        app.processEvents()
    finally:
        _cleanup_controller(ctrl)


def test_notch_window_collapse_restores_collapsed_geometry(tmp_path):
    """Regression: after expanding, collapsing must shrink the window back to
    the compact bar instead of leaving an oversized empty shell with the bar
    floating in the middle."""
    from PyQt6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    ctrl = _make_controller(tmp_path)
    try:
        win = ctrl.notch
        win.show()
        app.processEvents()
        collapsed_w, collapsed_h = win.width(), win.height()
        assert win.body.isHidden() is True

        for _ in range(2):
            win.expand(pin=True)
            app.processEvents()
            assert win.expanded is True
            assert win.body.isVisible() is True
            assert win.width() > collapsed_w and win.height() > collapsed_h

            win.collapse()
            app.processEvents()
            assert win.expanded is False
            assert win.body.isHidden() is True
            assert (win.width(), win.height()) == (collapsed_w, collapsed_h)
            assert win.bar.geometry().top() <= 1
    finally:
        _cleanup_controller(ctrl)


def test_notch_hidden_mode_proximity_reveal(tmp_path, monkeypatch):
    from PyQt6.QtCore import QPoint
    from PyQt6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    ctrl = _make_controller(tmp_path)
    try:
        win = ctrl.notch
        screen = app.primaryScreen().geometry()
        win.show()
        app.processEvents()

        # Hidden by default: invisible, click-through hotspot, nothing painted.
        assert ctrl.cfg["hidden_until_hover"] is True
        assert win._is_hidden_mode() is True
        assert win.height() == 4
        assert win.shell.isHidden() is True
        assert win.bar.isHidden() is True
        assert win._click_through is True

        # The trigger zone is a tiny strip at the very top edge under the
        # webcam, so browser tabs / address bars behind the notch are not hit.
        center_x = screen.center().x()
        zone = win._proximity_zone()
        assert zone is not None
        assert zone.width() <= 200
        assert zone.height() <= 10
        assert zone.contains(QPoint(center_x, screen.y() + 2)) is True
        assert zone.contains(QPoint(center_x, screen.y() + 20)) is False
        assert zone.contains(QPoint(zone.left() - 40, screen.y() + 2)) is False

        far = QPoint(screen.x() + 5, screen.y() + screen.height() - 5)
        near = QPoint(center_x, screen.y() + 2)
        pos = [far]
        monkeypatch.setattr(win, "_pointer_pos", lambda: pos[0])

        # Merely passing over the top edge is not enough...
        pos[0] = near
        win._poll_proximity()
        assert win._revealed is False
        assert win._hotspot_since is not None
        # ...the cursor must rest on the hotspot for the dwell time.
        win._hotspot_since = time.monotonic() - 1.0
        win._poll_proximity()
        app.processEvents()
        assert win._revealed is True
        assert win.expanded is False
        assert win.height() == int(ctrl.cfg["collapsed_height"])
        assert win.shell.isVisible() is True
        assert win.bar.isVisible() is True
        assert win._click_through is False

        # Resting on the hotspot keeps the compact pill up; it does not
        # auto-open the card until the cursor moves down onto the pill.
        win._hover_open()
        app.processEvents()
        assert win.expanded is False
        # Hovering the bar expands the panel; leaving collapses and re-hides.
        pos[0] = QPoint(center_x, screen.y() + 20)
        win._poll_proximity()
        assert win.expanded is False and win._open_timer.isActive() is True
        win._hover_open()
        app.processEvents()
        assert win.expanded is True
        assert win._open_timer.isActive() is False
        pos[0] = far
        win._hover_close()
        app.processEvents()
        assert win.expanded is False
        assert win._is_hidden_mode() is True
        assert win.height() == 4
        assert win.shell.isHidden() is True
        assert win._click_through is True

        # While the cursor stays in the hotspot it does not pop back up.
        pos[0] = near
        win._poll_proximity()
        assert win._revealed is False

        # Leaving re-arms; resting on the hotspot again reveals the bar.
        pos[0] = far
        win._poll_proximity()
        assert win._armed is True
        pos[0] = near
        win._poll_proximity()
        assert win._revealed is False
        win._hotspot_since = time.monotonic() - 1.0
        win._poll_proximity()
        app.processEvents()
        assert win._revealed is True
        assert win.height() == int(ctrl.cfg["collapsed_height"])

        # Tray-style reveal holds the bar briefly, then it can be collapsed.
        win._hide_to_hidden()
        win.reveal(hold_ms=2500)
        app.processEvents()
        assert win._revealed is True and win.bar.isVisible() is True
        assert win._hide_timer.isActive() is True
        win.collapse()
        app.processEvents()
        assert win._is_hidden_mode() is True
    finally:
        _cleanup_controller(ctrl)


def test_notch_app_hotkeys_and_taskbar_toggle(tmp_path, monkeypatch):
    from PyQt6.QtWidgets import QApplication
    from notch.gui.app import NotchApp

    app = QApplication.instance() or QApplication([])
    ctrl = NotchApp(data_dir=tmp_path, enable_timers=False, enable_hotkeys=False,
                    enable_tray=False)
    try:
        # hotkey mapping is exercised without touching the OS
        class FakeHotkeys:
            def __init__(self):
                self.registered = {}

            def register(self, name, spec):
                self.registered[name] = spec
                return True

            def unregister_all(self):
                self.registered.clear()

        fake = FakeHotkeys()
        ctrl.hotkeys = fake
        ctrl.cfg["favorite_apps"] = ["C:/apps/a.exe", "", "", "", "", ""]
        mapping = ctrl.apply_hotkeys()
        assert mapping["mic_mute"] == "Ctrl+Alt+M"
        assert mapping["fav_0"] == "Ctrl+Alt+1"
        assert "fav_1" not in mapping
        ctrl.cfg["hotkeys_enabled"] = False
        assert ctrl.apply_hotkeys() == {}
        ctrl.hotkeys = None

        # taskbar visibility (do not hide the real Windows taskbar in tests)
        ctrl.cfg["taskbar_enabled"] = True
        ctrl.cfg["hide_windows_taskbar"] = False
        ctrl.apply_taskbar()
        assert ctrl.taskbar.isVisible() is True
        ctrl.cfg["taskbar_enabled"] = False
        ctrl.apply_taskbar()
        assert ctrl.taskbar.isVisible() is False

        # dashboard failure is reported, not raised
        monkeypatch.setattr(ctrl, "notify", lambda *a, **k: {})
        import run_lifebot
        def boom(*_a, **_k):
            raise RuntimeError("boom")
        monkeypatch.setattr(run_lifebot, "RakezMainWindow", boom)
        assert ctrl.open_dashboard() is None
        app.processEvents()
    finally:
        ctrl.hotkeys = None
        _cleanup_controller(ctrl)


# ---------------------------------------------------------------------------
# CLI / launcher
# ---------------------------------------------------------------------------
def test_notch_cli_commands(tmp_path):
    from typer.testing import CliRunner
    from notch import live, reminders
    from notch.cli import notch_app

    runner = CliRunner()
    data = ["--data-dir", str(tmp_path)]

    res = runner.invoke(notch_app, ["tile", "build", "Build", "green", "--seconds", "60"] + data)
    assert res.exit_code == 0, res.output
    assert live.active_tiles(tmp_path)[0]["id"] == "build"

    res = runner.invoke(notch_app, ["notify", "Heads up", "Body", "--kind", "success"] + data)
    assert res.exit_code == 0, res.output
    assert live.read_notifications(tmp_path)[0]["title"] == "Heads up"

    res = runner.invoke(notch_app, ["ticker", "Build passed", "--seconds", "5"] + data)
    assert res.exit_code == 0, res.output
    from core.ticker import active_ticker
    assert active_ticker(tmp_path)["text"] == "Build passed"

    res = runner.invoke(notch_app, ["remind", "Stand up", "--minutes", "15"] + data)
    assert res.exit_code == 0, res.output
    assert [r["text"] for r in reminders.load_reminders(tmp_path)] == ["Stand up"]

    res = runner.invoke(notch_app, ["reminders"] + data)
    assert res.exit_code == 0 and "Stand up" in res.output

    res = runner.invoke(notch_app, ["status"] + data)
    assert res.exit_code == 0
    payload = json.loads(res.output)
    assert payload["app"] == "Rakez Notch"
    assert payload["active_tiles"] == 1
    assert payload["pending_reminders"] == 1

    res = runner.invoke(notch_app, ["clear-tiles"] + data)
    assert res.exit_code == 0 and live.active_tiles(tmp_path) == []


def test_notch_cli_mounted_in_main_cli():
    import cli.app as cli_app
    assert "notch" in {group.name for group in cli_app.app.registered_groups}


def test_run_rakez_notch_version_flag(capsys):
    import run_rakez_notch

    assert run_rakez_notch.main(["--version"]) == 0
    out = capsys.readouterr().out
    assert "Rakez Notch" in out
    args = run_rakez_notch._parse_args(["--expanded", "--tab", "rakez", "--api", "--no-tray"])
    assert args.expanded is True and args.tab == "rakez" and args.api is True
    assert args.no_tray is True and args.no_hotkeys is False


# ---------------------------------------------------------------------------
# Embedded Rakez tab (full Rakez inside the notch)
# ---------------------------------------------------------------------------
def _wait_until(app, predicate, timeout: float = 6.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        app.processEvents()
        if predicate():
            return True
        time.sleep(0.02)
    app.processEvents()
    return bool(predicate())


def test_rakez_embedded_tab_full_flow(tmp_path, monkeypatch):
    from PyQt6.QtCore import Qt
    from PyQt6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    ctrl = _make_controller(tmp_path, hidden_until_hover=False)
    try:
        for todo in list(ctrl.bridge.all_tasks()):
            ctrl.bridge.delete_task(todo["id"])
        ctrl.notch.show()
        ctrl.notch.expand(pin=True)
        ctrl.notch.select_tab("rakez")
        tab = ctrl.notch._tabs["rakez"]
        assert tab.section_key() == "tasks"

        # Every Rakez area lives inside the island as its own section.
        for key in ("tasks", "projects", "focus", "coach", "stats",
                    "reminders", "sync"):
            tab.select_section(key)
            app.processEvents()
            assert tab.section_key() == key
            assert tab.stack.currentWidget() is tab._pages[key]

        # ---- Projects: add via the inline form, delete via the row action
        tab.select_section("projects")
        assert tab.project_empty.isVisible() is True
        tab.project_edit.setText("Notch launch")
        tab._add_project()
        projects = ctrl.bridge.projects()
        assert [p["name"] for p in projects] == ["Notch launch"]
        assert tab.project_list.count() == 1
        project_id = projects[0]["id"]

        # ---- Tasks: quick add with category, priority and project
        tab.select_section("tasks")
        assert tab.task_empty.isVisible() is True
        tab.task_edit.setText("Ship embedded Rakez")
        tab.cat_combo.setCurrentIndex(tab.cat_combo.findData("Scripting"))
        tab.prio_combo.setCurrentIndex(tab.prio_combo.findData("high"))
        assert tab.project_combo.findData(project_id) >= 0
        tab.project_combo.setCurrentIndex(tab.project_combo.findData(project_id))
        tab._add_task()
        assert tab.task_list.count() == 1
        assert tab.task_rows[0]["title"] == "Ship embedded Rakez"
        assert tab.task_rows[0]["current"] is True
        todo = ctrl.bridge.open_tasks()[0]
        assert todo["category"] == "Scripting"
        assert todo["priority"] == "high"
        assert todo["project_id"] == project_id
        assert ctrl.bridge.current_task == "Ship embedded Rakez"
        assert "Ship embedded Rakez" in tab.current_label.text()
        assert tab.clear_done_btn.isVisible() is False

        # Events from the bridge (e.g. CLI / API / dashboard) refresh the tab.
        ctrl.bridge.add_task("Second temp task", category="Admin", priority="low")
        app.processEvents()
        assert tab.task_list.count() == 2
        assert tab.project_combo.findData(project_id) >= 0

        # Open tasks without a chosen current task get their own footer hint.
        ctrl.bridge.set_current_task("")
        app.processEvents()
        assert tab.current_label.text() in ("No current task", "لا توجد مهمة حالية")

        # Make another task current and verify project progress.
        tab._make_current("Second temp task")
        assert ctrl.bridge.current_task == "Second temp task"
        assert "Second temp task" in tab.current_label.text()
        proj = ctrl.bridge.projects()[0]
        assert proj["total"] == 1 and proj["done"] == 0

        # Complete the first task via its inline button.
        tab._complete_task(todo["id"])
        app.processEvents()
        assert tab.task_list.count() == 1
        assert tab.clear_done_btn.isVisible() is True
        assert "(1)" in tab.clear_done_btn.text()
        assert ctrl.bridge.today_stats()["tasks_done_today"] == 1

        # Bridge-side completion refreshes too; current advances to empty.
        ctrl.bridge.toggle_task("Second temp task", True)
        app.processEvents()
        assert ctrl.bridge.open_tasks() == []
        assert tab.task_list.count() == 0
        assert tab.task_empty.isVisible() is True
        assert ctrl.bridge.current_task == ""

        # Clear completed via UI.
        tab._clear_done()
        assert ctrl.bridge.done_tasks() == []
        assert tab.clear_done_btn.isVisible() is False
        # Delete a task through the row handler, and the project.
        fresh = ctrl.bridge.add_task("Delete me")
        app.processEvents()
        assert tab.task_list.count() == 1
        tab._delete_task(fresh["id"])
        assert ctrl.bridge.open_tasks() == []
        tab._delete_project(project_id)
        assert ctrl.bridge.projects() == []
        assert tab.project_empty.isHidden() is False

        # ---- Focus: duration steppers, controls and session logging
        tab.select_section("focus")
        before_focus = int(ctrl.cfg["focus_min"])
        tab._bump_duration("focus_min", 1)
        assert ctrl.cfg["focus_min"] == before_focus + 1
        assert ctrl.bridge.timer.focus_min == before_focus + 1
        assert tab.duration_widgets["focus_min"]["value"].text() == str(before_focus + 1)
        tab._bump_duration("focus_min", -1)
        assert ctrl.cfg["focus_min"] == before_focus
        assert tab.duration_widgets["focus_min"]["value"].text() == str(before_focus)

        tab._toggle_timer()
        assert ctrl.bridge.timer.running is True
        assert tab.focus_play_btn.icon().isNull() is False
        tab.on_tick()
        assert tab.focus_ring._text.startswith(("24:", "25:"))
        tab._timer_action("skip")
        assert ctrl.bridge.timer.running is False
        assert ctrl.bridge.timer.mode == "short"
        tab._timer_action("reset")
        assert ctrl.bridge.timer.mode == "short"

        # Short duration -> complete a focus phase and log the session.
        ctrl.cfg.update({"focus_min": 1, "short_break_min": 1, "long_break_min": 1})
        ctrl.bridge.timer.set_durations(1, 1, 1)
        ctrl.bridge.timer_reset()
        ctrl.bridge.timer.skip()  # back to focus mode
        ctrl.bridge.timer_start(now=0.0)
        done = ctrl.bridge.tick_timer(now=61.0)
        app.processEvents()
        assert done and done["completed"] == "focus"
        assert ctrl.bridge.timer.mode == "short"
        assert tab.stat_values["focus_minutes"].text() == "1"
        assert tab.stat_values["sessions"].text() == "1"
        assert tab.focus_meta.text() != ""

        # ---- Stats: chips, 7-day bars, category line and session list
        tab.select_section("stats")
        app.processEvents()
        assert len(tab.week_bars._days) == 7
        assert tab.week_bars._days[-1]["minutes"] == 1
        assert tab.session_list.count() == 1
        assert "Deep Work" in tab.cat_label.text() or "العمل العميق" in tab.cat_label.text()
        bars_img = tab.week_bars.grab()
        assert bars_img.isNull() is False and bars_img.width() > 0
        assert tab.week_bars.toolTip() != ""

        # ---- Coach: plans, reviews and getting unstuck (offline fallback path)
        tab.select_section("coach")
        calls = []

        def fake_coach(kind="plan", excuse=""):
            calls.append((kind, excuse))
            return f"Coach says {kind}: {excuse}"

        monkeypatch.setattr(ctrl.bridge, "coach", fake_coach)
        tab.snag_edit.setText("too many tabs")
        tab._run_coach("snag")
        assert tab.coach_status.text() in ("Thinking...", "جارٍ التفكير...")
        assert _wait_until(app, lambda: tab._pending_coach is None)
        assert calls[-1] == ("snag", "too many tabs")
        assert "Coach says snag: too many tabs" in tab.coach_text.toPlainText()
        assert tab.coach_status.text() != ""
        tab._run_coach("plan")
        assert _wait_until(app, lambda: tab._pending_coach is None)
        assert calls[-1] == ("plan", "")
        assert "Coach says plan" in tab.coach_text.toPlainText()
        tab._run_coach("review")
        assert _wait_until(app, lambda: tab._pending_coach is None)
        assert calls[-1] == ("review", "")

        # ---- Reminders: add, snooze, complete and delete
        tab.select_section("reminders")
        assert tab.reminder_empty.isVisible() is True
        tab.reminder_edit.setText("Stand up and stretch")
        tab.reminder_minutes.setCurrentIndex(tab.reminder_minutes.findData(10))
        tab._add_reminder()
        assert tab.reminder_list.count() == 1
        rid = tab.reminder_rows[0]["id"]
        assert tab.reminder_empty.isVisible() is False
        tab._reminder_snooze(rid)
        assert tab.reminder_list.count() == 1
        stored = ctrl.bridge.reminders()[0]
        assert stored["snoozed_until"] > 0
        tab._reminder_done(rid)
        assert tab.reminder_list.count() == 0
        assert tab.reminder_empty.isVisible() is True
        extra = ctrl.bridge.add_reminder("Temp reminder", minutes_from_now=5)
        app.processEvents()
        assert tab.reminder_list.count() == 1
        tab._reminder_delete(extra["id"])
        assert tab.reminder_list.count() == 0

        # ---- Sync: status list, manual sync success + failure feedback
        tab.select_section("sync")
        assert tab.sync_list.count() == 6
        assert {"coach", "joplin", "notion", "telegram", "google",
                "cloud"} <= set(tab.sync_rows)
        assert tab.sync_status.text() != ""
        monkeypatch.setattr(ctrl.bridge, "sync_now",
                            lambda pull=True: {"ok": True, "pulled": 3, "errors": []})
        tab._sync_now()
        assert _wait_until(app, lambda: tab._last_sync is not None
                           and tab._syncing is False)
        assert _wait_until(app, lambda: "3" in tab.sync_status.text())
        monkeypatch.setattr(ctrl.bridge, "sync_now",
                            lambda pull=True: {"ok": False, "pulled": 0,
                                               "errors": ["offline"]})
        tab._sync_now()
        assert _wait_until(app, lambda: tab.sync_status.text() == "offline"
                           or tab._last_sync == {"ok": False, "pulled": 0,
                                                 "errors": ["offline"]})
        app.processEvents()

        # The Dashboard / Settings buttons route to the real windows.
        opened = []
        monkeypatch.setattr(ctrl, "open_dashboard", lambda: opened.append("dash"))
        tab.dashboard_btn.click()
        assert opened == ["dash"]

        # ---- Resting pill: current task rotation + focus countdown
        ctrl.notch.collapse()
        app.processEvents()
        bar = ctrl.notch.bar
        ctrl.cfg["resting_show_focus"] = False
        ctrl.cfg["resting_show_task"] = False
        ctrl.bridge.timer.skip()  # short break -> focus
        ctrl.bridge.timer.reset()  # idle focus phase, full duration -> no countdown
        for leftover in list(ctrl.bridge.all_tasks()):
            ctrl.bridge.delete_task(leftover["id"])
        assert bar.pill_focus_text() == ""
        assert bar.pill_task_text() == ""
        ctrl.last_media = {}
        assert bar.pill_width() == 84
        ctrl.last_media = {"title": "Track", "artist": "Band"}
        assert bar.pill_width() == 176
        ctrl.last_media = {"title": "Track", "artwork": b"not-an-image"}
        assert bar.pill_width() == 206
        ctrl.last_media = {}

        # Tasks appear in the pill and rotate.
        first = ctrl.bridge.add_task("First temp task")
        ctrl.bridge.add_task("Second temp task")
        ctrl.bridge.set_current_task(first["title"])
        ctrl.cfg["resting_show_task"] = True
        ctrl.notch._pill_rotate_index = 0
        assert bar.pill_task_text() == "First temp task"
        assert bar.pill_width() > 84
        ctrl.notch._pill_rotate_ts = time.monotonic() - 30
        ctrl.notch._rotate_pill_task()
        assert ctrl.notch._pill_rotate_index == 1
        assert bar.pill_task_text() == "Second temp task"
        ctrl.notch._pill_rotate_ts = time.monotonic() - 30
        ctrl.notch._rotate_pill_task()
        assert bar.pill_task_text() == "First temp task"
        # One task -> stays put no matter how often it rotates.
        ctrl.bridge.delete_task(first["id"])
        ctrl.bridge.delete_task("Second temp task")
        single = ctrl.bridge.add_task("Only task")
        ctrl.notch._pill_rotate_index = 5
        assert bar.pill_task_text() == "Only task"

        # Timer countdown when running and when paused mid-session.
        ctrl.cfg["resting_show_task"] = False
        ctrl.cfg["resting_show_focus"] = True
        ctrl.bridge.timer.set_durations(25, 5, 15)
        ctrl.bridge.timer_reset()
        assert bar.pill_focus_text() == ""
        assert bar.pill_width() == 84
        t0 = time.time()
        ctrl.bridge.timer_start(now=t0)
        assert bar.pill_focus_text() == "25:00"
        assert bar.pill_width() >= 84
        focus_only_w = bar.pill_width()
        assert ctrl.bridge.timer.snapshot(now=t0)["running"] is True
        ctrl.bridge.timer.pause(now=t0 + 30.0)
        assert bar.pill_focus_text() == "24:30"
        assert bar.pill_width() == focus_only_w
        ctrl.bridge.timer.reset()
        assert bar.pill_focus_text() == ""

        # Toggles switch the pill extras off and restore the baseline width.
        ctrl.bridge.timer_start(now=time.time())
        ctrl.cfg["resting_show_task"] = True
        ctrl.cfg["resting_show_focus"] = True
        ctrl.notch.refresh_bar()
        app.processEvents()
        combined_w = bar.pill_width()
        assert combined_w > focus_only_w
        img = bar.grab()
        assert img.isNull() is False and img.width() == bar.width()
        assert "Focus timer" in bar.toolTip() or "مؤقت" in bar.toolTip()
        ctrl.cfg["resting_show_focus"] = False
        assert bar.pill_focus_text() == ""
        only_task_w = bar.pill_width()
        assert 84 <= only_task_w < combined_w
        ctrl.cfg["resting_show_task"] = False
        assert bar.pill_task_text() == ""
        assert bar.pill_width() == 84
        ctrl.bridge.timer_pause()
        ctrl.bridge.timer_reset()

        # ---- Arabic retranslation of the inline tab
        ctrl.apply_cfg({**ctrl.cfg, "language": "ar"})
        app.processEvents()
        tab.refresh()
        options = dict(tab.sections._options)
        assert options["tasks"] == "المهام"
        assert options["projects"] == "المشاريع"
        assert options["focus"] == "التركيز" or options["focus"] != "Focus"
        assert tab.task_add_btn.text() != "Add"
        assert tab.reminder_add_btn.text() != "Add"
        assert tab.sync_now_btn.text() != "Sync now"
        assert tab.focus_play_btn.toolTip() != "Start / pause focus timer"
        ar_img = bar.grab()
        assert ar_img.isNull() is False
        ctrl.apply_cfg({**ctrl.cfg, "language": "en"})
        tab.refresh()
        assert dict(tab.sections._options)["tasks"] == "Tasks"
        app.processEvents()
    finally:
        _cleanup_controller(ctrl)


def test_rakez_settings_page(tmp_path, monkeypatch):
    from PyQt6.QtCore import Qt
    from PyQt6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    ctrl = _make_controller(tmp_path)
    try:
        win = ctrl.open_settings("rakez")
        assert win is not None
        assert win.current_page_key() == "rakez"
        for key in ("resting_show_focus", "resting_show_task",
                    "resting_rotate_seconds", "focus_min", "short_break_min",
                    "long_break_min", "long_break_every", "rkz_gemini_key",
                    "rkz_auto_sync", "rkz_joplin_base", "rkz_joplin_token",
                    "rkz_joplin_folder", "rkz_joplin_tags", "rkz_notion_token",
                    "rkz_notion_database_id", "rkz_google_client_id",
                    "rkz_google_client_secret", "rkz_telegram_token",
                    "rkz_telegram_chat_id"):
            assert key in win.controls, key

        # Notch-side switches/sliders update the live config and are saved.
        sw = win.controls["resting_show_task"]
        assert sw.isChecked() is True
        sw.click()
        assert ctrl.cfg["resting_show_task"] is False
        sw.click()
        assert ctrl.cfg["resting_show_task"] is True
        win.controls["resting_show_focus"].click()
        assert ctrl.cfg["resting_show_focus"] is False
        win.controls["resting_show_focus"].click()
        assert ctrl.cfg["resting_show_focus"] is True

        rotate = win.controls["resting_rotate_seconds"]
        rotate.setValue(12)
        win.flush_pending()
        assert ctrl.cfg["resting_rotate_seconds"] == 12
        focus_slider = win.controls["focus_min"]
        focus_slider.setValue(30)
        win.flush_pending()
        assert ctrl.cfg["focus_min"] == 30
        assert ctrl.bridge.timer.focus_min == 30
        from notch.settings import load_settings
        assert load_settings(tmp_path)["resting_rotate_seconds"] == 12
        assert load_settings(tmp_path)["focus_min"] == 30

        # Rakez-side settings go through the shared Rakez settings store.
        key_edit = win.controls["rkz_gemini_key"]
        assert key_edit.echoMode() == key_edit.EchoMode.Password
        key_edit.setText("test-gemini-key")
        key_edit.editingFinished.emit()
        assert ctrl.bridge.app_settings()["gemini_key"] == "test-gemini-key"
        assert ctrl.bridge.coach_online() is True
        assert "Gemini" in win._rakez_status.text()
        auto = win.controls["rkz_auto_sync"]
        auto.click()
        assert ctrl.bridge.app_settings()["auto_sync"] is False
        auto.click()
        assert ctrl.bridge.app_settings()["auto_sync"] is True
        col_edit = win.controls["rkz_joplin_base"]
        col_edit.setText("http://127.0.0.1:49999")
        col_edit.editingFinished.emit()
        assert ctrl.bridge.app_settings()["joplin_base"] == "http://127.0.0.1:49999"

        # Integration status refresh + manual sync feedback.
        win._refresh_rakez_status()
        assert "Integration status" in win._rakez_status.text()
        monkeypatch.setattr(ctrl.bridge, "sync_now",
                            lambda pull=True: {"ok": True, "pulled": 4, "errors": []})
        win._rakez_sync_now()
        assert _wait_until(app, lambda: win._rakez_syncing is False)
        assert _wait_until(app, lambda: win._rakez_status.text() != "Syncing..."
                           and win._rakez_status.text() != "جارٍ المزامنة...")
        assert "4" in win._rakez_status.text()
        assert "Last sync" in win._rakez_status.text() or "انتهت" in win._rakez_status.text()

        # The new page is searchable and Arabic-ready.
        win.search_edit.setText("Gemini API key")
        app.processEvents()
        rakez_row = None
        for row in range(win.list.count()):
            item = win.list.item(row)
            if item.data(Qt.ItemDataRole.UserRole) == "rakez":
                rakez_row = item
        assert rakez_row is not None and rakez_row.isHidden() is False
        win.search_edit.setText("")
        app.processEvents()
        win.close()
        app.processEvents()

        # Re-open directly in Arabic: page title and controls are translated.
        ctrl.apply_cfg({**ctrl.cfg, "language": "ar"})
        win_ar = ctrl.open_settings("rakez")
        assert win_ar.current_page_key() == "rakez"
        joined = " ".join(str(x) for x in win_ar.pages["rakez"].texts)
        assert "إظهار المهمة الحالية في الكبسولة" in joined
        assert "مفتاح Gemini API" in joined
        win_ar.close()
        app.processEvents()
        ctrl.apply_cfg({**ctrl.cfg, "language": "en"})
    finally:
        _cleanup_controller(ctrl)


# ---------------------------------------------------------------------------
# Sync fixes + live theme switching
# ---------------------------------------------------------------------------
def test_sync_hub_persistent_pushes_and_respects_auto_sync(tmp_path):
    from PyQt6.QtWidgets import QApplication

    QApplication.instance() or QApplication([])
    ctrl = _make_controller(tmp_path)
    try:
        bridge = ctrl.bridge
        hub = bridge._sync_hub
        assert hub is not None
        assert hub.storage is bridge.storage
        # The hub subscribes to storage events once, right after init.
        assert hub._on_event in bridge.storage._listeners
        assert bridge._setup_sync_hub() is hub
        assert "telegram" in bridge._sync_clients

        # Keep Telegram silent for this test, turn auto-sync on.
        bridge.update_app_settings({
            "auto_sync": True, "telegram_reports": False,
            "telegram_token": "", "telegram_chat_id": "",
            "notion_token": "", "notion_database_id": "",
        })

        class _FakeJoplin:
            available = True
            base_url = "http://127.0.0.1:41184"
            token = "x"
            last_error = ""

        fake = _FakeJoplin()
        bridge._sync_clients["joplin"] = fake
        hub.joplin = fake
        assert hub._has_targets() is True

        seen = []
        monkeypatch_process = lambda event, todo: seen.append((event, todo.get("title")))
        hub.process = monkeypatch_process

        # Task created in the notch is queued automatically (no manual sync).
        todo = bridge.add_task("Auto pushed task")
        assert hub.flush(3.0) is True
        assert ("created", "Auto pushed task") in seen
        assert bridge.app_settings()["auto_sync"] is True

        # Turning auto-sync off stops automatic pushes immediately.
        bridge.update_app_settings({"auto_sync": False})
        assert hub._auto_enabled() is False
        seen.clear()
        bridge.add_task("Quiet task")
        hub.flush(0.4)
        assert seen == []

        # Turning it back on re-enables pushes without rebuilding the hub.
        bridge.update_app_settings({"auto_sync": True})
        assert bridge._setup_sync_hub() is hub
        bridge.add_task("Loud task")
        assert hub.flush(3.0) is True
        assert ("created", "Loud task") in seen

        # Completing a task emits the completed event through the same hub
        # and the Telegram report hook fires even while auto-sync is off.
        sent = []

        class _FakeTelegram:
            token = "t"
            chat_id = "1"
            configured = True
            last_error = ""

            def configure(self, token="", chat_id=""):
                self.token, self.chat_id = token, chat_id

            def send(self, text, chat_id=None):
                sent.append(text)
                return True

        bridge._sync_clients["telegram"] = _FakeTelegram()
        bridge.update_app_settings({"telegram_reports": True,
                                    "auto_sync": False})
        bridge.toggle_task(todo["id"], True)
        assert _wait_until(QApplication.instance(), lambda: bool(sent), timeout=3.0)
        assert "Auto pushed task" in sent[0]
        assert todo["id"] not in [t["id"] for t in bridge.open_tasks()]
    finally:
        _cleanup_controller(ctrl)


def test_sync_now_reports_partial_failures_and_cloud_flags(tmp_path, monkeypatch):
    from PyQt6.QtWidgets import QApplication
    from core import cloud as core_cloud

    QApplication.instance() or QApplication([])
    ctrl = _make_controller(tmp_path)
    try:
        bridge = ctrl.bridge
        hub = bridge._sync_hub
        bridge.update_app_settings({
            "auto_sync": True, "telegram_reports": False,
            "telegram_token": "", "telegram_chat_id": "",
            "cloud_enabled": True,
        })

        class _FakeJoplin:
            available = True
            base_url = "http://127.0.0.1:41184"
            token = "x"

        class _FakeGoogle:
            authorized = True
            client_id = ""
            client_secret = ""

        hub.joplin = _FakeJoplin()
        hub.google = _FakeGoogle()
        bridge._sync_clients["joplin"] = hub.joplin
        bridge._sync_clients["google"] = hub.google

        # Google fails while Joplin succeeds + Cloud returns HTTP 502.
        calls = []

        def fake_sync_all(pull=True):
            calls.append(pull)
            return {"pulled": 2, "joplin": {"pushed": 1},
                    "google": {"pushed": 0, "failed": 1},
                    "notion": {}, "errors": ["Google: token expired"]}

        hub.sync_all = fake_sync_all
        monkeypatch.setattr(core_cloud, "load_account",
                            lambda data_dir: {"token": "tok", "url": "https://cloud.test"})
        cloud_calls = []

        def fake_cloud_sync(client, storage, include_sessions=True):
            cloud_calls.append(client)
            return {"ok": False, "error": "HTTP 502", "status": 502}

        monkeypatch.setattr(core_cloud, "sync_with_storage", fake_cloud_sync)
        monkeypatch.setattr(core_cloud, "CloudClient",
                            lambda url, token: {"url": url, "token": token})

        res = bridge.sync_now()
        assert calls == [True]
        assert res["pulled"] == 2
        assert res["ok"] is False  # partial failure is never "ok"
        assert "Google: token expired" in res["errors"]
        assert any("Rakez Cloud" in e and "502" in e for e in res["errors"])
        assert len(cloud_calls) == 1
        assert res["cloud"].get("status") == 502

        # cloud_enabled=False skips Cloud entirely (no request, no error).
        bridge.update_app_settings({"cloud_enabled": False})
        cloud_calls.clear()
        res2 = bridge.sync_now()
        assert cloud_calls == []
        assert "cloud" in res2["skipped"]
        assert not any("Rakez Cloud" in e for e in res2["errors"])
        assert res2["ok"] is False  # Google still failing

        # When every configured service succeeds the result is ok.
        hub.sync_all = lambda pull=True: {"pulled": 1, "joplin": {"pushed": 1},
                                          "google": {"pushed": 1}, "notion": {},
                                          "errors": []}
        res3 = bridge.sync_now()
        assert res3["ok"] is True and res3["pulled"] == 1
        assert "cloud" in res3["skipped"]

        # Cloud-only + no integration targets is still a clean result.
        hub.joplin = None
        hub.google = None
        hub.notion = None
        res4 = bridge.sync_now()
        assert res4["ok"] is True
        assert "integrations" in res4["skipped"]

        # Background helpers respect the flags.
        kinds = []
        bridge.add_listener(kinds.append)
        bridge.update_app_settings({"auto_sync": False, "cloud_enabled": False})
        assert bridge.auto_pull() is None
        assert bridge.auto_cloud_sync() is None
        assert cloud_calls == []

        # auto_pull with auto_sync on pulls completions and emits "tasks".
        bridge.update_app_settings({"auto_sync": True})
        hub.joplin = _FakeJoplin()
        hub.pull = lambda: {"completed": 1, "errors": []}
        pulled = bridge.auto_pull()
        assert pulled and pulled["completed"] == 1

        # auto_cloud_sync runs when cloud_enabled + account, saves last sync.
        bridge.update_app_settings({"cloud_enabled": True})
        monkeypatch.setattr(core_cloud, "sync_with_storage",
                            lambda client, storage, include_sessions=True:
                            {"ok": True, "applied": {"todos": 1}, "pushed": 1})
        cres = bridge.auto_cloud_sync()
        assert cres and cres["ok"] is True
        assert "tasks" in kinds and "sync" in kinds
        assert bridge.app_settings().get("cloud_last_sync")
    finally:
        _cleanup_controller(ctrl)


def test_theme_switch_live_updates_island_and_settings(tmp_path):
    from PyQt6.QtWidgets import QApplication
    from notch.gui import theme
    from notch.settings import THEMES

    app = QApplication.instance() or QApplication([])
    ctrl = _make_controller(tmp_path, theme="black", hidden_until_hover=False)
    try:
        # Initial palette follows the configured theme.
        assert theme.active_name() == "black"
        assert theme.NP_BG == THEMES["black"]["bg"]
        assert theme.NP_ACCENT == THEMES["black"]["accent"]
        assert THEMES["black"]["bg"] in app.styleSheet()

        win = ctrl.open_settings()
        assert THEMES["black"]["bg"] in win.styleSheet()
        win.close()
        app.processEvents()

        # Switching theme through apply_cfg updates the live palette, the app
        # stylesheet, custom-painted widgets and a later settings window.
        ctrl.apply_cfg({**ctrl.cfg, "theme": "ocean"})
        assert ctrl.effective_theme() == "ocean"
        assert theme.active_name() == "ocean"
        assert theme.NP_BG == THEMES["ocean"]["bg"]
        assert theme.NP_CARD == THEMES["ocean"]["panel"]
        assert theme.NP_ACCENT == THEMES["ocean"]["accent"]
        o = THEMES["ocean"]
        assert o["bg"] in app.styleSheet() and o["accent"] in app.styleSheet()
        # The rendered island bar/shell uses the new palette.
        ctrl.notch.show()
        ctrl.notch.collapse()
        app.processEvents()
        bar_img = ctrl.notch.bar.grab()
        assert bar_img.isNull() is False
        assert bar_img.width() > 0

        # Light "sand" theme flips text/background polarity everywhere.
        ctrl.apply_cfg({**ctrl.cfg, "theme": "sand"})
        assert theme.is_light() is True
        s = THEMES["sand"]
        assert theme.NP_BG == s["bg"] and theme.NP_TEXT == s["text"]
        assert s["bg"] in app.styleSheet()
        win2 = ctrl.open_settings()
        assert s["bg"] in win2.styleSheet()
        # Selecting another theme in the settings combo applies live.
        combo = win2.controls["theme"]
        combo.setCurrentIndex(combo.findData("rose"))
        app.processEvents()
        r = THEMES["rose"]
        assert ctrl.cfg["theme"] == "rose"
        assert theme.active_name() == "rose"
        assert theme.NP_BG == r["bg"]
        assert r["bg"] in app.styleSheet()
        assert r["bg"] in win2.styleSheet()
        win2.close()
        app.processEvents()

        # Per-app rule override switches the active palette back on leave.
        from notch import system
        old_fg = system.foreground_info
        try:
            system.foreground_info = lambda: {"exe": "game.exe", "fullscreen": False,
                                              "title": "Game"}
            ctrl.cfg["app_rules"] = [{"exe": "game.exe", "theme": "ocean", "hidden": False}]
            ctrl._poll_foreground()
            assert theme.active_name() == "ocean"
            system.foreground_info = lambda: {"exe": "code.exe", "fullscreen": False,
                                              "title": "Code"}
            ctrl._poll_foreground()
            assert theme.active_name() == "rose"
        finally:
            system.foreground_info = old_fg
    finally:
        _cleanup_controller(ctrl)
