"""Offscreen GUI tests for the sectioned settings page (sidebar + API)."""
import json
import os
import socket
import sys
import urllib.error
import urllib.request

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication, QLabel, QLineEdit  # noqa: E402

import run_lifebot as rl  # noqa: E402
from core import i18n  # noqa: E402
from core.settings import load_settings  # noqa: E402
from core.storage import SqliteStorage  # noqa: E402

_app = None


def _app_instance():
    global _app
    if _app is None:
        _app = QApplication.instance() or QApplication([])
    return _app


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _get(base: str, path: str, token: str = ""):
    request = urllib.request.Request(base + path)
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            return response.status, json.loads(response.read().decode() or "{}")
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read().decode() or "{}")


def test_settings_sidebar_sections_and_api(tmp_path, monkeypatch):
    _app_instance()
    monkeypatch.setattr(rl, "DATA_DIR", tmp_path)
    store = SqliteStorage(data_dir=tmp_path)
    win = rl.RakezMainWindow(store)
    try:
        # --- sidebar wiring ---
        assert len(win._settings_nav_buttons) == 7
        assert win._settings_section_ids == [
            "general", "appearance", "widget", "integrations", "api", "cloud",
            "updates"]
        assert win._settings_stack.currentIndex() == 0
        assert win._settings_nav_buttons[0].isChecked()

        win._jump_to_settings("api")
        assert win._settings_stack.currentIndex() == 4
        assert win._settings_nav_buttons[4].isChecked()
        assert not any(btn.isChecked() for i, btn in enumerate(win._settings_nav_buttons)
                       if i != 4)

        # jumping to an unknown section keeps the current one
        win._jump_to_settings("does-not-exist")
        assert win._settings_stack.currentIndex() == 4

        # --- every legacy widget is still built ---
        for name in (
            "theme_combo", "lang_combo", "set_w_spin", "set_h_spin",
            "accent_combo", "design_combo", "bg_combo", "opacity_spin",
            "sound_combo", "gemini_edit", "joplin_token_edit", "joplin_base_edit",
            "joplin_folder_edit", "joplin_tags_edit", "google_id_edit",
            "google_secret_edit", "tg_token_edit", "tg_chat_edit",
            "tg_reports_check", "tg_daily_check", "tg_hour_spin",
            "telegram_status_label", "update_btn", "update_install_btn",
            "update_label", "settings_status", "api_port_spin", "api_token_edit",
            "api_toggle_btn", "api_status_label", "cloud_url_edit",
            "cloud_check_btn", "cloud_google_btn", "cloud_github_btn",
            "cloud_signout_btn", "cloud_enabled_check", "cloud_sync_btn",
            "cloud_status_label", "cloud_account_label",
        ):
            assert hasattr(win, name), name

        # --- cloud sync is opt-in: no account, no sync ---
        assert win._cloud_account() == {}
        assert win.cloud_signout_btn.isEnabled() is False
        assert win.cloud_signout_btn.isHidden() is True
        assert win.cloud_sync_btn.isEnabled() is False
        assert win.cloud_enabled_check.isEnabled() is False
        assert win.cloud_enabled_check.isChecked() is False
        # status text stays user-facing instead of naming env variables
        assert "GEMINI_API_KEY" not in win.status_label.text()

        # --- the API section really serves the app data ---
        port = _free_port()
        win.api_port_spin.setValue(port)
        win.api_token_edit.setText("ui-test-token")
        win._start_api_server()
        try:
            assert win._api_server is not None
            base = f"http://127.0.0.1:{port}"
            status, payload = _get(base, "/health", token="ui-test-token")
            assert status == 200 and payload["ok"] is True
            # the token is enforced
            status, payload = _get(base, "/health")
            assert status == 401
            # status label reflects the running server
            assert str(port) in win.api_status_label.text()
            assert win.api_toggle_btn.text() == i18n.t("⏹ Stop")

            # a task created through the API shows up in the Task tab
            store.add_todo("Created through the API")
            win._api_watch()
            rows = [win.todos_list.item(i).text()
                    for i in range(win.todos_list.count())]
            assert any("Created through the API" in row for row in rows)
        finally:
            win._stop_api_server()
        assert win._api_server is None
        assert win.api_status_label.text() == i18n.t("Status: stopped")

        # --- Arabic rebuild keeps the section and translates the sidebar ---
        win._show_settings_section(4)
        win.lang_combo.setCurrentIndex(win.lang_combo.findData("ar"))
        assert i18n.is_arabic()
        assert win._settings_stack.currentIndex() == 4
        assert win._settings_nav_buttons[0].text() == "⚙️ عام"
        assert win._settings_nav_buttons[4].text() == "🌐 مفاتيح API"
        assert win.api_status_label.text().startswith("الحالة:")
    finally:
        i18n.set_language("en")
        win._stop_api_server()
        win.close()
        store.close()


def test_arabic_settings_translate_headings_and_option_names(tmp_path, monkeypatch):
    """Every visible heading/label and option name must switch to Arabic.

    Combo boxes keep the English name in ``currentData()`` so saved settings
    stay stable across languages.
    """
    _app_instance()
    monkeypatch.setattr(rl, "DATA_DIR", tmp_path)
    store = SqliteStorage(data_dir=tmp_path)
    win = rl.RakezMainWindow(store)
    try:
        win.lang_combo.setCurrentIndex(win.lang_combo.findData("ar"))
        assert i18n.is_arabic()
        texts = {label.text() for label in win.findChildren(QLabel)}
        for heading in ("عام", "المظهر", "الودجت العائم", "التكاملات"):
            assert heading in texts, heading
        assert win.sound_combo.currentText() == "صفير افتراضي"
        assert win.sound_combo.currentData() == "Default beep"
        assert win.theme_combo.currentData() == "Dark (Tokyo Night)"
        assert win.theme_combo.currentText() == "داكن (طوكيو نايت)"
        # the status bar must not keep English states in the Arabic UI
        assert "مدرب" in win.status_label.text()
        assert "Offline coach" not in win.status_label.text()
        assert "GEMINI_API_KEY" not in win.status_label.text()
        assert "JOPLIN_TOKEN" not in win.status_label.text()
    finally:
        i18n.set_language("en")
        win.close()
        store.close()


def test_cloud_settings_section_and_saved_url(tmp_path, monkeypatch):
    _app_instance()
    monkeypatch.setattr(rl, "DATA_DIR", tmp_path)
    store = SqliteStorage(data_dir=tmp_path)
    win = rl.RakezMainWindow(store)
    try:
        win._jump_to_settings("cloud")
        assert win._settings_stack.currentIndex() == 5
        assert win._settings_nav_buttons[5].isChecked()

        # a URL is normalised (https added) and saved with the toggle
        win.cloud_url_edit.setText("cloud.example.com/")
        win._save_settings()
        cfg = load_settings(tmp_path)
        assert cfg["cloud_url"] == "https://cloud.example.com"
        assert win.cloud_url_edit.text() == "https://cloud.example.com"
        assert cfg["cloud_enabled"] is win.cloud_enabled_check.isChecked()

        # Arabic rebuild keeps the section and translates the sidebar
        win.lang_combo.setCurrentIndex(win.lang_combo.findData("ar"))
        assert i18n.is_arabic()
        assert win._settings_stack.currentIndex() == 5
        assert win._settings_nav_buttons[5].text() == "☁️ السحابة"
        assert win.cloud_account_label.text() == "○ الوضع المحلي — لم تسجّل الدخول"
        assert win.cloud_status_label.text() == "لم تتم أي مزامنة بعد"
        assert win.cloud_sync_btn.isEnabled() is False
    finally:
        i18n.set_language("en")
        win.close()
        store.close()


def test_cloud_sync_now_is_repeatable(tmp_path, monkeypatch):
    """Pressing Sync now twice must not kill the app (QThread has no is_alive)."""
    _app_instance()
    monkeypatch.setattr(rl, "DATA_DIR", tmp_path)
    from core import cloud

    cloud.save_account(tmp_path, "http://127.0.0.1:9", "token", {"email": "a@b.c"})
    started = []

    class StubWorker(rl.QThread):
        done = rl.pyqtSignal(dict)

        def __init__(self, account, storage, parent=None):
            super().__init__(parent)
            started.append(account.get("url"))

        def run(self):
            self.msleep(150)
            self.done.emit({"ok": True, "applied": {}})

    monkeypatch.setattr(rl, "_CloudSyncWorker", StubWorker)
    store = SqliteStorage(data_dir=tmp_path)
    win = rl.RakezMainWindow(store)
    try:
        win._jump_to_settings("cloud")
        win._cloud_sync_now()
        win._cloud_sync_now()      # ignored while the first one is running
        assert win._cloud_sync_thread.wait(3000)
        QApplication.processEvents()
        assert len(started) == 1

        # a finished thread used to raise AttributeError -> native crash
        win._cloud_sync_now()
        assert win._cloud_sync_thread.wait(3000)
        QApplication.processEvents()
        assert len(started) == 2
        assert win.cloud_status_label.text().startswith("✓ Synced")
    finally:
        win.close()
        store.close()


def test_excepthook_logs_instead_of_aborting(tmp_path, monkeypatch):
    """An exception in a Qt slot must leave a traceback, not kill the app."""
    monkeypatch.setattr(rl, "DATA_DIR", tmp_path)
    old_hook = sys.excepthook
    try:
        rl._install_excepthook()
        try:
            raise ValueError("boom")
        except ValueError:
            sys.excepthook(*sys.exc_info())
        log = (tmp_path / "errors.log").read_text(encoding="utf-8")
        assert "ValueError: boom" in log
    finally:
        sys.excepthook = old_hook


def test_settings_hints_render_at_full_height(tmp_path, monkeypatch):
    """Hints must not be clipped to a 1px strip by the divider stylesheet.

    ``QLabel`` derives from ``QFrame``, so a broad ``QFrame[muted="true"]``
    rule used to collapse every muted hint (and paint labels like dark bars).
    """
    _app_instance()
    monkeypatch.setattr(rl, "DATA_DIR", tmp_path)
    store = SqliteStorage(data_dir=tmp_path)
    win = rl.RakezMainWindow(store)
    try:
        win.show()
        QApplication.processEvents()
        from PyQt6.QtWidgets import QLabel

        hints = [label for label in win.findChildren(QLabel)
                 if label.property("muted") is True]
        assert hints, "settings screen should have muted hint labels"
        assert all(label.height() >= 10 for label in hints)
        assert "QFrame[muted=" not in win.styleSheet()
    finally:
        win.close()
        store.close()


def test_notion_settings_and_sync_toggle(tmp_path, monkeypatch):
    _app_instance()
    monkeypatch.setattr(rl, "DATA_DIR", tmp_path)
    store = SqliteStorage(data_dir=tmp_path)
    win = rl.RakezMainWindow(store)
    try:
        # the sync hub is subscribed to storage events
        assert win.sync_hub is not None
        assert store._listeners

        win._jump_to_settings("integrations")
        assert hasattr(win, "notion_db_edit")
        assert hasattr(win, "notion_status_label")
        assert win.auto_sync_check.isChecked() is True

        win._jump_to_settings("api")
        assert win.notion_token_edit.echoMode() == QLineEdit.EchoMode.Password
        win.notion_token_edit.setText("  secret  ")
        win.notion_db_edit.setText("  db-id  ")
        win.auto_sync_check.setChecked(False)
        win._save_settings()

        cfg = load_settings(tmp_path)
        assert cfg["notion_token"] == "secret"
        assert cfg["notion_database_id"] == "db-id"
        assert cfg["auto_sync"] is False
        assert win.notion.token == "secret"
        assert win.notion.database_id == "db-id"
    finally:
        i18n.set_language("en")
        win.close()
        store.close()
