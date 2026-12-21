"""Capture real Rakez screenshots for the product video.

Usage: python video/capture_shots.py [output-dir]

Renders the real PyQt6 app (never offscreen, so fonts render correctly) with
an isolated demo profile: no credentials, no network, realistic sample tasks,
projects and focus history. Outputs PNGs into video/shots/ plus a manifest.
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import time
from datetime import datetime, timedelta
from pathlib import Path

# Real platform plugin + hidden windows = crisp native fonts, nothing pops up.
os.environ.pop("QT_QPA_PLATFORM", None)
os.environ.setdefault("QT_LOGGING_RULES", "qt.qpa.*=false")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PyQt6.QtCore import Qt  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

import run_lifebot as rl  # noqa: E402
from core import i18n  # noqa: E402
from core.storage import SqliteStorage  # noqa: E402
from core.updater import APP_VERSION  # noqa: E402

VIEWPORT = (1280, 800)
SECTIONS = (
    ("general", "General"),
    ("appearance", "Appearance"),
    ("widget", "Floating widget"),
    ("integrations", "Integrations"),
    ("api", "API keys"),
    ("cloud", "Cloud"),
    ("updates", "Updates"),
)


def _settle(app: QApplication, seconds: float = 0.35) -> None:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        app.processEvents()
        time.sleep(0.01)


def _isolate_credentials() -> None:
    for key in (
        "GEMINI_API_KEY", "GOOGLE_API_KEY", "JOPLIN_TOKEN", "JOPLIN_BASE_URL",
        "NOTION_TOKEN", "NOTION_DATABASE_ID", "TELEGRAM_BOT_TOKEN",
        "TELEGRAM_CHAT_ID", "GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET",
        "API_TOKEN",
    ):
        os.environ.pop(key, None)
    rl._joplin_cfg = {}
    rl._ai_cfg = {}


def _fixture_dir() -> Path:
    fixture = Path(tempfile.mkdtemp(prefix="rakez-video-"))
    settings = {
        "theme": "dark",
        "language": "en",
        "auto_sync": False,
        "telegram_reports": False,
        "telegram_daily": False,
        "sound": "Default beep",
        "design": "pill",
        "opacity": 95,
    }
    (fixture / "settings.json").write_text(
        json.dumps(settings, indent=2), encoding="utf-8")
    return fixture


def _seed_demo(storage: SqliteStorage) -> None:
    """Realistic projects, tasks and focus sessions for the video."""
    # drop the sample starter tasks so only the demo story is visible
    for todo in storage.get_todos():
        storage.delete_todo(todo["id"])
    web = storage.create_project("Website Redesign")["id"]
    content = storage.create_project("Q4 Content Plan")["id"]
    health = storage.create_project("Personal Health")["id"]

    web_tasks = [
        ("Wireframe the pricing page", "Deep Work", "medium", 2, True),
        ("Pick the type scale", "Scripting", "low", 1, True),
        ("Design the landing page", "Deep Work", "high", 6, False),
        ("Write the hero section copy", "Scripting", "medium", 2, False),
        ("QA the mobile layout", "Ops", "medium", 2, False),
    ]
    content_tasks = [
        ("Collect customer quotes", "Admin", "low", 1, True),
        ("Outline the launch video script", "Scripting", "high", 3, False),
        ("Plan the launch sprint", "Project", "medium", 2, False),
    ]
    health_tasks = [
        ("30-minute evening walk", "Exercise", "medium", 1, False),
        ("Meal prep for the week", "Exercise", "low", 1, False),
    ]
    for title, cat, pri, est, done in web_tasks:
        t = storage.add_todo(title, cat, pri, est, web)
        if done:
            storage.set_completed(t["id"], True)
    for title, cat, pri, est, done in content_tasks:
        t = storage.add_todo(title, cat, pri, est, content)
        if done:
            storage.set_completed(t["id"], True)
    for title, cat, pri, est, done in health_tasks:
        t = storage.add_todo(title, cat, pri, est, health)
        if done:
            storage.set_completed(t["id"], True)
    storage.add_todo("Review the weekly budget", "Admin", "medium", 1)

    now = datetime.now()
    day = lambda n, h=10, m=0: (now - timedelta(days=n)).replace(
        hour=h, minute=m, second=0, microsecond=0).isoformat()

    # 7-day streak, 12 focus sessions, 300 minutes across 6 categories.
    sessions = [
        (0, 9, "Design the landing page", "Deep Work", 25, "focus"),
        (0, 11, "Outline the launch video script", "Scripting", 25, "focus"),
        (0, 11, "Short break", "Deep Work", 5, "short_break"),
        (1, 9, "Design the landing page", "Deep Work", 25, "focus"),
        (1, 10, "Design the landing page", "Deep Work", 25, "focus"),
        (1, 14, "QA the mobile layout", "Ops", 25, "focus"),
        (2, 9, "Outline the launch video script", "Scripting", 25, "focus"),
        (2, 13, "Review the weekly budget", "Admin", 25, "focus"),
        (3, 9, "Design the landing page", "Deep Work", 25, "focus"),
        (3, 15, "Plan the launch sprint", "Project", 25, "focus"),
        (4, 18, "30-minute evening walk", "Exercise", 25, "focus"),
        (5, 10, "Design the landing page", "Deep Work", 25, "focus"),
        (6, 10, "Write the hero section copy", "Scripting", 25, "focus"),
    ]
    for days_ago, hour, task, cat, mins, kind in sessions:
        storage.log_session({
            "task": task, "category": cat, "duration_min": mins,
            "kind": kind, "timestamp": day(days_ago, hour),
        })


def _shoot(win, app: QApplication, out: Path, name: str, entry: dict,
           entries: list) -> None:
    _settle(app)
    pixmap = win.grab()
    if pixmap.isNull():
        raise SystemExit(f"grab returned a null pixmap for {name}")
    path = out / f"{name}.png"
    pixmap.save(str(path), "PNG")
    entry = dict(entry)
    entry["file"] = f"{name}.png"
    entries.append(entry)


def _select_language(win, app: QApplication, code: str) -> None:
    for i in range(win.lang_combo.count()):
        if win.lang_combo.itemData(i) == code:
            if win.lang_combo.currentIndex() != i:
                win.lang_combo.setCurrentIndex(i)
                win._change_language()
            break
    _settle(app)


def _capture_widget(win, app: QApplication, out: Path, entries: list) -> None:
    w = win.floating_widget
    w.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    w.set_task("Design the landing page", "Deep Work", 25)
    w.remaining_seconds = 18 * 60 + 42
    w.total_seconds = 25 * 60
    w._update_time_display()
    w._refresh_progress()
    designs = (
        ("glass-pill", "pill", (390, 156), "#1a1b26", "#7aa2f7"),
        ("neon-card", "neon", (430, 178), "#1a1b26", "#9ece6a"),
        ("split-flip", "split", (500, 148), "#1a1b26", "#bb9af7"),
        ("typewriter", "retro", (380, 470), "#1a1b26", "#7aa2f7"),
        ("glass-pill-light", "pill", (390, 156), "#f6f7fb", "#3b6fd4"),
        ("neon-card-light", "neon", (430, 178), "#f6f7fb", "#7c3aed"),
    )
    for slug, design, (wd, ht), bg, accent in designs:
        w.background = bg
        w.accent = accent
        w.set_design(design)
        w.set_size(wd, ht)
        w.set_task("Design the landing page", "Deep Work", 25)
        w.remaining_seconds = 18 * 60 + 42
        w.total_seconds = 25 * 60
        w._update_time_display()
        w._refresh_progress()
        if hasattr(w, "toggle_btn"):
            w.toggle_btn.setText("⏸")
        if hasattr(w, "time_label"):
            light = bg == "#f6f7fb"
            color = "#2f9e44" if light else "#9ece6a"
            w.time_label.setStyleSheet(f"color: {color};")
        w.show()
        _settle(app, 0.45)
        pixmap = w.grab()
        path = out / f"widget-{slug}.png"
        pixmap.save(str(path), "PNG")
        entries.append({
            "file": f"widget-{slug}.png",
            "state": f"Floating widget / {design}",
            "language": "English (LTR)",
            "theme": "light" if bg == "#f6f7fb" else "dark",
            "shows": f"The {design} floating Pomodoro widget with a running task.",
        })
        w.hide()
        _settle(app, 0.15)


def main() -> int:
    out = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else (
        Path(__file__).resolve().parent / "shots")
    out.mkdir(parents=True, exist_ok=True)

    _isolate_credentials()
    fixture = _fixture_dir()
    rl.DATA_DIR = fixture
    i18n.set_language("en")

    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    app.setQuitOnLastWindowClosed(False)

    storage = SqliteStorage(data_dir=fixture)
    _seed_demo(storage)

    win = rl.RakezMainWindow(storage)
    win.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    win.resize(*VIEWPORT)
    win.show()
    for attr in ("_remote_pull_timer", "_cloud_sync_timer", "_telegram_daily_timer",
                 "_api_watch_timer"):
        timer = getattr(win, attr, None)
        if timer is not None:
            timer.stop()
    _settle(app)
    if hasattr(win, "update_label"):
        win.update_label.setText(f"Current version: {APP_VERSION}")

    entries: list[dict] = []
    try:
        # ---- dark theme tabs ----
        win.tabs.setCurrentIndex(0)
        if win.task_selector.count():
            win.task_selector.setCurrentIndex(0)
        _shoot(win, app, out, "app-pomodoro-dark", {
            "state": "Pomodoro tab", "language": "English (LTR)",
            "theme": "dark (Tokyo Night)",
            "shows": "Task picker, focus/break durations and the start button.",
        }, entries)

        win.tabs.setCurrentIndex(1)
        _shoot(win, app, out, "app-tasks-dark", {
            "state": "Tasks tab", "language": "English (LTR)",
            "theme": "dark (Tokyo Night)",
            "shows": "Projects with progress, tasks grouped under them, add-task bar and sync buttons.",
        }, entries)

        win.tabs.setCurrentIndex(2)
        win._plan_morning()
        _shoot(win, app, out, "app-coach-dark", {
            "state": "Hermes AI Coach tab", "language": "English (LTR)",
            "theme": "dark (Tokyo Night)",
            "shows": "The offline morning plan generated from the demo tasks.",
        }, entries)

        win.tabs.setCurrentIndex(3)
        win._load_analytics()
        _shoot(win, app, out, "app-analytics-dark", {
            "state": "Analytics tab", "language": "English (LTR)",
            "theme": "dark (Tokyo Night)",
            "shows": "7-day focus minutes, task counts, streak and category bars.",
        }, entries)

        win.tabs.setCurrentIndex(4)
        for section_id, label in SECTIONS:
            win._jump_to_settings(section_id)
            _shoot(win, app, out, f"app-settings-{section_id}-dark", {
                "state": f"Settings / {label}", "language": "English (LTR)",
                "theme": "dark (Tokyo Night)",
                "shows": f"The {label} section of Settings.",
            }, entries)

        # ---- light theme (second app design) ----
        win.tabs.setCurrentIndex(4)
        win._jump_to_settings("general")
        _settle(app)
        for i in range(win.theme_combo.count()):
            if win.theme_combo.itemData(i) == "Light (Paper)":
                win.theme_combo.setCurrentIndex(i)
                break
        _settle(app, 0.5)
        assert win.theme == "light", "light theme did not apply"
        for tab_index, tab_name in ((0, "pomodoro"), (1, "tasks"), (3, "analytics")):
            win.tabs.setCurrentIndex(tab_index)
            if tab_name == "analytics":
                win._load_analytics()
            _shoot(win, app, out, f"app-{tab_name}-light", {
                "state": f"{tab_name.title()} tab", "language": "English (LTR)",
                "theme": "light (Paper)",
                "shows": f"The {tab_name} tab in the light Paper theme.",
            }, entries)
        win.tabs.setCurrentIndex(4)
        for section_id, label in (("appearance", "Appearance"), ("widget", "Floating widget")):
            win._jump_to_settings(section_id)
            _shoot(win, app, out, f"app-settings-{section_id}-light", {
                "state": f"Settings / {label}", "language": "English (LTR)",
                "theme": "light (Paper)",
                "shows": f"The {label} section in the light Paper theme.",
            }, entries)

        # ---- Arabic RTL (third app design) ----
        win.tabs.setCurrentIndex(4)
        _select_language(win, app, "ar")
        win.tabs.setCurrentIndex(1)
        _shoot(win, app, out, "app-tasks-ar", {
            "state": "Tasks tab", "language": "Arabic (RTL)",
            "theme": "light (Paper)",
            "shows": "The whole Tasks tab mirrored right-to-left in Arabic.",
        }, entries)
        win.tabs.setCurrentIndex(4)
        win._jump_to_settings("general")
        _shoot(win, app, out, "app-settings-general-ar", {
            "state": "Settings / General", "language": "Arabic (RTL)",
            "theme": "light (Paper)",
            "shows": "The General settings section in Arabic, right-to-left.",
        }, entries)

        # back to English + dark for the widget shots
        _select_language(win, app, "en")
        for i in range(win.theme_combo.count()):
            if win.theme_combo.itemData(i) == "Dark (Tokyo Night)":
                win.theme_combo.setCurrentIndex(i)
                break
        _settle(app, 0.5)
        _capture_widget(win, app, out, entries)
    finally:
        win.close()
        _settle(app, 0.2)
        storage.close()
        shutil.rmtree(fixture, ignore_errors=True)

    manifest = {
        "note": ("Real Rakez app captures with an isolated demo profile: sample "
                 "tasks/projects/focus history, no credentials, no network. "
                 "Window captures are 1280x800; widget captures are transparent "
                 "PNGs sized to the widget."),
        "images": entries,
    }
    (out / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {len(entries)} shots to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
