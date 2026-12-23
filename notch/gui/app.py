"""NotchApp: controller wiring services, overlay, taskbar, hotkeys and tray."""
from __future__ import annotations

import os
import threading
import time
from pathlib import Path

from PyQt6.QtCore import QObject, QTimer, pyqtSignal
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication, QFileDialog, QMenu, QSystemTrayIcon

from .. import (events as events_mod, i18n, live, paths, reminders, settings as settings_mod,
                system, tools)
from ..api import NotchApiServer
from ..bridge import RakezBridge
from ..capture import RenderWatcher, ScreenRecorder
from ..chat import ChatClient
from ..deck import DeckServer
from ..lyrics import fetch_lyrics
from ..media import MediaService
from ..obs import OBSClient
from ..shelf import ShelfServer, ShelfStore
from ..weather import fetch_weather
from . import theme
from .overlay import NotchWindow
from .popups import ColorPopup, HudPopup, ReminderPopup, ToastPopup
from .taskbar import TaskbarWindow
from .widgets import QRDialog


class NotchApp(QObject):
    # cross-thread -> GUI signals
    bridge_changed = pyqtSignal(str)
    media_changed = pyqtSignal(dict)
    volume_changed = pyqtSignal(float)
    lyrics_ready = pyqtSignal(dict)
    shelf_changed = pyqtSignal(str)
    chat_message = pyqtSignal(str, str)
    chat_status = pyqtSignal(str)
    obs_state = pyqtSignal(dict)
    render_state = pyqtSignal(dict)
    recorder_changed = pyqtSignal()
    weather_ready = pyqtSignal(dict)
    coach_ready = pyqtSignal(str)
    api_changed = pyqtSignal(str, object)
    timer_finished = pyqtSignal(dict)
    reminders_changed = pyqtSignal()

    def __init__(self, data_dir=None, cfg: dict | None = None,
                 enable_timers: bool = True, enable_hotkeys: bool = True,
                 enable_tray: bool = True, start_api: bool = False):
        super().__init__()
        self.data_dir = paths.ensure_data_dir(data_dir)
        if cfg is not None:
            self.cfg = settings_mod.normalize_settings(cfg)
        else:
            self.cfg = settings_mod.load_settings(self.data_dir)
        self._enable_timers = bool(enable_timers)
        self._enable_hotkeys = bool(enable_hotkeys)
        self._enable_tray = bool(enable_tray)
        self._start_api = bool(start_api)
        self._started = False
        self._shut_down = False
        self._quitting = False
        self._tick_count = 0
        self._theme_override: str | None = None
        self._qr_dialogs: list = []
        self._quick_dialog = None
        self._clip_dialog = None
        self._settings_window = None
        self._dashboard = None
        self._snip_overlay = None
        self._shown_reminders: set[str] = set()
        self._last_presence_ts = time.time()
        self._render_sig = None
        self._native_taskbar_hidden = False
        self._last_weather_params = None

        def _dbg(message: str):
            target = os.environ.get("RAKEZ_NOTCH_DEBUG")
            if not target:
                return
            try:
                with open(target, "a", encoding="utf-8") as fh:
                    fh.write(f"{time.strftime('%H:%M:%S')} {message}\n")
            except Exception:
                pass
        self._debug = _dbg
        _dbg("init: settings loaded")

        i18n.set_language(self.cfg.get("language", "en"))

        # --- services ---
        self.bridge = RakezBridge(
            self.data_dir, clipboard_enabled=True,
            durations=(self.cfg["focus_min"], self.cfg["short_break_min"],
                       self.cfg["long_break_min"]))
        self.bridge.timer.long_every = max(1, int(self.cfg.get("long_break_every", 4)))
        self.bridge.add_listener(lambda kind: self._safe_emit(self.bridge_changed, kind))
        _dbg("init: bridge ready")

        self.media = MediaService()
        self.last_media: dict = {}
        self.last_volume = system.get_volume()
        self.output_muted = bool(system.get_mute() or False)
        self.mic_muted = bool(system.get_mic_mute() or False)
        self.mic_in_use = False
        self.camera_in_use = False
        self.mic_use_seconds = 0.0
        self.stats: dict = {}
        self.radio_states: dict | None = None
        self.power_mode = "balanced"
        self.weather: dict | None = None
        self.foreground: dict = {}

        self.shelf_store = ShelfStore(
            self.data_dir,
            incoming_dir=self.cfg.get("incoming_dir") or None)
        self.shelf_server: ShelfServer | None = None
        self.deck_server: DeckServer | None = None
        self.api_server: NotchApiServer | None = None
        self.obs: OBSClient | None = None
        self.chat: ChatClient | None = None
        self.render_watcher = RenderWatcher(self.cfg.get("render_dir") or "")
        self.recorder = ScreenRecorder(self.cfg.get("recording_fps", 30))
        self.tray: QSystemTrayIcon | None = None
        self.hotkeys = None
        self._registered_hotkeys: dict[str, str] = {}
        _dbg("init: services ready")

        # --- UI ---
        theme.set_active(self.effective_theme())
        self.notch = NotchWindow(self)
        _dbg("init: notch window built")
        self.hud = HudPopup(self)
        self.toast = ToastPopup(self)
        self.reminder_popup = ReminderPopup(self)
        self.reminder_popup.done.connect(self.complete_reminder)
        self.reminder_popup.snooze.connect(self.snooze_reminder)
        self.color_popup = ColorPopup(self)
        self.taskbar = TaskbarWindow(self)

        self.api_changed.connect(self._on_api_changed)
        self.weather_ready.connect(self._on_weather_ready)
        self.bridge_changed.connect(self._on_bridge_changed)

        if enable_hotkeys:
            from core.hotkeys import make_global_hotkeys
            self.hotkeys = make_global_hotkeys(self)
            self.hotkeys.activated.connect(self._on_hotkey)
            self.apply_hotkeys()

        if enable_tray:
            self.setup_tray()

        # --- timers ---
        self._tick_timer = QTimer(self)
        self._tick_timer.setInterval(1000)
        self._tick_timer.timeout.connect(self._on_tick)
        self._weather_timer = QTimer(self)
        self._weather_timer.setInterval(20 * 60 * 1000)
        self._weather_timer.timeout.connect(self.refresh_weather)
        # Background Rakez sync: remote completions, Rakez Cloud, daily report.
        self._sync_busy: set[str] = set()
        self._sync_busy_lock = threading.Lock()
        self._remote_pull_timer = QTimer(self)
        self._remote_pull_timer.setInterval(120_000)
        self._remote_pull_timer.timeout.connect(self._auto_pull_remote)
        self._cloud_sync_timer = QTimer(self)
        self._cloud_sync_timer.setInterval(120_000)
        self._cloud_sync_timer.timeout.connect(self._auto_cloud_sync)
        self._telegram_daily_timer = QTimer(self)
        self._telegram_daily_timer.setInterval(60_000)
        self._telegram_daily_timer.timeout.connect(self._check_telegram_daily)

        self.apply_theme()
        self.notch.apply_geometry()
        self.notch.refresh_bar()
        _dbg("init: done")

    # ------------------------------------------------------------------ utils
    def _safe_emit(self, signal, *args):
        try:
            signal.emit(*args)
        except RuntimeError:
            pass
        except Exception:
            pass

    def _spawn(self, fn):
        thread = threading.Thread(target=fn, daemon=True)
        thread.start()
        return thread

    # -------------------------------------------------------------- lifecycle
    def start(self):
        if self._started:
            return
        self._started = True
        self._debug("start: poll_media")
        self.poll_media(force=True)
        self._debug("start: weather")
        self.refresh_weather()
        try:
            self.stats = system.system_stats()
        except Exception:
            self.stats = {}
        self._debug("start: radio_states")
        try:
            self.radio_states = system.radio_states()
        except Exception:
            self.radio_states = {}
        self._debug("start: presence")
        try:
            self._poll_presence()
        except Exception:
            pass
        self._debug("start: foreground")
        try:
            self._poll_foreground()
        except Exception:
            pass
        self._debug("start: clipboard watcher")
        self.bridge.start_clipboard_watcher()
        if self._start_api:
            self._debug("start: api")
            self.start_api()
        self._debug("start: taskbar/timers")
        if self.cfg.get("taskbar_enabled"):
            self.apply_taskbar()
        if self._enable_timers:
            self._tick_timer.start()
            self._weather_timer.start()
            self._start_sync_timers()
        self.notch.refresh_bar()
        self._debug("start: done")

    # ----------------------------------------------------------- background sync
    def _run_sync_job(self, name: str, worker):
        with self._sync_busy_lock:
            if name in self._sync_busy:
                return
            self._sync_busy.add(name)

        def run():
            try:
                worker()
            except Exception:
                pass
            finally:
                with self._sync_busy_lock:
                    self._sync_busy.discard(name)

        self._spawn(run)

    def _start_sync_timers(self):
        s = self.bridge.app_settings()
        if bool(s.get("auto_sync", True)):
            self._remote_pull_timer.start()
            QTimer.singleShot(8000, self._auto_pull_remote)
        if bool(s.get("cloud_enabled", False)):
            try:
                from core.cloud import load_account
                acct = load_account(self.data_dir)
            except Exception:
                acct = {}
            if acct.get("token") and acct.get("url"):
                self._cloud_sync_timer.start()
                QTimer.singleShot(12000, self._auto_cloud_sync)
        self._telegram_daily_timer.start()

    def _update_sync_timers(self):
        if not (self._started and self._enable_timers):
            return
        s = self.bridge.app_settings()
        if bool(s.get("auto_sync", True)):
            if not self._remote_pull_timer.isActive():
                self._remote_pull_timer.start()
        else:
            self._remote_pull_timer.stop()
        cloud_ok = False
        if bool(s.get("cloud_enabled", False)):
            try:
                from core.cloud import load_account
                acct = load_account(self.data_dir)
                cloud_ok = bool(acct.get("token") and acct.get("url"))
            except Exception:
                cloud_ok = False
        if cloud_ok:
            if not self._cloud_sync_timer.isActive():
                self._cloud_sync_timer.start()
        else:
            self._cloud_sync_timer.stop()

    def _auto_pull_remote(self):
        def work():
            res = self.bridge.auto_pull()
            if res and int(res.get("completed") or 0) > 0:
                self._safe_emit(self.bridge_changed, "tasks")
        self._run_sync_job("pull", work)

    def _auto_cloud_sync(self):
        def work():
            res = self.bridge.auto_cloud_sync()
            if res and res.get("ok") and (res.get("applied") or {}).get("todos"):
                self._safe_emit(self.bridge_changed, "tasks")
        self._run_sync_job("cloud", work)

    def _check_telegram_daily(self):
        self._run_sync_job("telegram_daily", self.bridge.check_telegram_daily)

    def run(self):
        self.notch.show()
        self.notch.raise_()
        self.start()
        return self

    def quit_app(self):
        if self._quitting:
            return
        self._quitting = True
        self.shutdown()
        app = QApplication.instance()
        if app is not None:
            app.quit()

    def shutdown(self):
        if self._shut_down:
            return
        self._shut_down = True
        for timer in (self._tick_timer, self._weather_timer,
                      getattr(self, "_remote_pull_timer", None),
                      getattr(self, "_cloud_sync_timer", None),
                      getattr(self, "_telegram_daily_timer", None)):
            if timer is None:
                continue
            try:
                timer.stop()
            except Exception:
                pass
        if self.hotkeys is not None:
            try:
                self.hotkeys.unregister_all()
            except Exception:
                pass
        self._close_dashboard()
        try:
            self.stop_obs()
        except Exception:
            pass
        try:
            self.stop_chat()
        except Exception:
            pass
        try:
            self.stop_deck()
        except Exception:
            pass
        try:
            self.stop_shelf()
        except Exception:
            pass
        try:
            self.stop_api()
        except Exception:
            pass
        try:
            self.bridge.close()
        except Exception:
            pass
        if self._snip_overlay is not None:
            try:
                self._snip_overlay.close()
            except Exception:
                pass
            self._snip_overlay = None
        if self.recorder is not None and self.recorder.running:
            try:
                self.recorder.stop()
            except Exception:
                pass
        for dialog in list(self._qr_dialogs):
            try:
                dialog.close()
            except Exception:
                pass
        self._qr_dialogs.clear()
        for attr in ("_quick_dialog", "_clip_dialog", "_settings_window"):
            dialog = getattr(self, attr, None)
            if dialog is not None:
                try:
                    dialog.close()
                except Exception:
                    pass
                setattr(self, attr, None)
        for popup in (self.hud, self.toast, self.reminder_popup, self.color_popup):
            try:
                popup.hide()
            except Exception:
                pass
        try:
            self.taskbar.hide()
        except Exception:
            pass
        if self._native_taskbar_hidden:
            try:
                system.set_windows_taskbar_hidden(False)
            except Exception:
                pass
            self._native_taskbar_hidden = False
        if self.tray is not None:
            try:
                self.tray.hide()
            except Exception:
                pass
        try:
            settings_mod.save_settings(self.data_dir, self.cfg)
        except Exception:
            pass

    # ---------------------------------------------------------------- config
    def effective_theme(self) -> str:
        return self._theme_override or self.cfg.get("theme", "black")

    def save_cfg(self):
        settings_mod.save_settings(self.data_dir, self.cfg)

    def apply_theme(self):
        name = self.effective_theme()
        theme.set_active(name)
        app = QApplication.instance()
        if app is None:
            return
        stylesheet = theme.build_stylesheet(
            name, self.cfg.get("opacity", 0.97),
            radius=self.cfg.get("radius", 18), style=self.cfg.get("style", "notch"))
        app.setStyleSheet(stylesheet)
        for widget in (getattr(self, "notch", None), getattr(self, "taskbar", None),
                       getattr(self, "hud", None), getattr(self, "toast", None),
                       getattr(self, "reminder_popup", None),
                       getattr(self, "color_popup", None)):
            if widget is None:
                continue
            try:
                theme.apply_to_tree(widget)
            except Exception:
                pass
        win = getattr(self, "_settings_window", None)
        if win is not None:
            try:
                win.apply_theme()
            except Exception:
                pass
        notch = getattr(self, "notch", None)
        if notch is not None:
            try:
                notch.refresh_bar()
                notch.update()
            except Exception:
                pass

    def _refresh_music_theme(self):
        try:
            tabs = self.notch._tabs.values()
        except Exception:
            return
        for tab in tabs:
            if tab.__class__.__name__ == "MusicTab":
                try:
                    tab._apply_cover_color((self.last_media or {}).get("artwork") or b"")
                except Exception:
                    pass

    def set_theme_override(self, name: str | None):
        name = name if name in settings_mod.THEMES else None
        if name == self._theme_override:
            return
        self._theme_override = name
        self.apply_theme()
        for tab in self.notch._tabs.values():
            if tab.__class__.__name__ == "MusicTab":
                try:
                    tab._apply_cover_color((self.last_media or {}).get("artwork") or b"")
                except Exception:
                    pass

    def apply_cfg(self, new_cfg: dict):
        old = dict(self.cfg)
        self.cfg = settings_mod.normalize_settings(new_cfg)
        self.save_cfg()
        i18n.set_language(self.cfg.get("language", "en"))
        timer = self.bridge.timer
        timer.set_durations(self.cfg["focus_min"], self.cfg["short_break_min"],
                            self.cfg["long_break_min"])
        timer.long_every = max(1, int(self.cfg.get("long_break_every", 4)))
        if self.shelf_store is not None:
            incoming = self.cfg.get("incoming_dir") or None
            self.shelf_store.incoming_dir = Path(incoming) if incoming else (
                Path.home() / "Downloads" / "RakezNotch")
            if self.shelf_server is not None:
                self.shelf_server.incoming_dir = self.shelf_store.incoming_dir
        if self.shelf_server is not None:
            self.shelf_server.set_lang(self.cfg.get("language", "en"))
            if self.shelf_server.running and int(old.get("shelf_port", 0)) != int(self.cfg["shelf_port"]):
                self.stop_shelf()
                self.start_shelf()
        if self.deck_server is not None:
            self.deck_server.mode = self.cfg.get("deck_mode", "desktop")
            if self.deck_server.running and int(old.get("deck_port", 0)) != int(self.cfg["deck_port"]):
                self.stop_deck()
                self.start_deck()
        if self.api_server is not None and self.api_server.running:
            if int(old.get("api_port", 0)) != int(self.cfg["api_port"]):
                self.stop_api()
                self.start_api()
        if old.get("render_dir") != self.cfg.get("render_dir"):
            self.render_watcher.set_folder(self.cfg.get("render_dir") or "")
        self.recorder.fps = max(5, min(60, int(self.cfg.get("recording_fps", 30) or 30)))
        if bool(old.get("always_on_top", True)) != bool(self.cfg.get("always_on_top", True)):
            self.notch.set_always_on_top(bool(self.cfg.get("always_on_top", True)))
        self.apply_theme()
        if old.get("theme") != self.cfg.get("theme"):
            self._refresh_music_theme()
        self.apply_hotkeys()
        self.apply_taskbar()
        self.notch.apply_geometry()
        self.notch.retranslate()
        weather_params = (self.cfg.get("weather_city"), self.cfg.get("weather_lat"),
                          self.cfg.get("weather_lon"))
        if weather_params != self._last_weather_params:
            self.weather = None
            self.refresh_weather()
        self.notch.refresh_bar()

    def apply_hotkeys(self) -> dict:
        hk = self.hotkeys
        if hk is None:
            return {}
        try:
            hk.unregister_all()
        except Exception:
            pass
        self._registered_hotkeys = {}
        if not self.cfg.get("hotkeys_enabled", True):
            return {}
        mapping = {
            "mic_mute": self.cfg.get("hotkey_mic_mute", "Ctrl+Alt+M"),
            "color_picker": self.cfg.get("hotkey_color_picker", "Ctrl+Alt+C"),
            "quick_add": self.cfg.get("hotkey_quick_add", "Ctrl+Alt+N"),
            "toggle_notch": self.cfg.get("hotkey_toggle_notch", "Ctrl+Alt+Space"),
            "clipboard": self.cfg.get("hotkey_clipboard", "Ctrl+Alt+V"),
        }
        for i, path in enumerate(self.cfg.get("favorite_apps") or []):
            if path:
                mapping[f"fav_{i}"] = f"Ctrl+Alt+{i + 1}"
        for name, spec in mapping.items():
            try:
                if hk.register(name, spec):
                    self._registered_hotkeys[name] = spec
            except Exception:
                pass
        return dict(self._registered_hotkeys)

    def _on_hotkey(self, name: str):
        if name == "mic_mute":
            self.toggle_mic()
        elif name == "color_picker":
            self.pick_color()
        elif name == "quick_add":
            self.open_quick_add()
        elif name == "toggle_notch":
            self.notch.toggle()
        elif name == "clipboard":
            self.open_clipboard_dialog()
        elif name.startswith("fav_"):
            try:
                self.on_favorite_clicked(int(name.split("_", 1)[1]))
            except Exception:
                pass

    # ------------------------------------------------------------------ tray
    def setup_tray(self):
        self.tray = None
        try:
            if not QSystemTrayIcon.isSystemTrayAvailable():
                return
            icon = QIcon(str(paths.resource_path("assets", "icon.ico")))
            if icon.isNull():
                icon = QIcon(str(paths.resource_path("assets", "logo.svg")))
            tray = QSystemTrayIcon(icon, self)
            menu = QMenu()
            act_show = menu.addAction(i18n.t("Show notch"))
            act_show.triggered.connect(self._show_notch)
            act_open = menu.addAction(i18n.t("Open notch"))
            act_open.triggered.connect(lambda: self.expand_to("widgets"))
            act_rakez = menu.addAction(i18n.t("Rakez"))
            act_rakez.triggered.connect(lambda: self.expand_to("rakez"))
            act_dash = menu.addAction(i18n.t("Open dashboard"))
            act_dash.triggered.connect(lambda: self.open_dashboard())
            act_set = menu.addAction(i18n.t("Settings"))
            act_set.triggered.connect(lambda: self.open_settings())
            menu.addSeparator()
            act_quit = menu.addAction(i18n.t("Quit"))
            act_quit.triggered.connect(self.quit_app)
            tray.setContextMenu(menu)
            tray.setToolTip("Rakez Notch")
            tray.activated.connect(self._on_tray_activated)
            tray.show()
            self.tray = tray
            self._tray_menu = menu
        except Exception:
            self.tray = None

    def _on_tray_activated(self, reason):
        try:
            if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
                self.expand_to("widgets")
        except Exception:
            pass

    def _show_notch(self):
        self.notch.reveal(hold_ms=2500)

    def expand_to(self, key: str):
        if key == "settings":
            self.open_settings()
            return
        self.notch.show()
        self.notch.raise_()
        self.notch.expand(pin=True)
        self.notch.select_tab(key)

    def open_settings(self, page: str | None = None):
        """Open (or focus) the NotchPixel-style settings window."""
        win = self._settings_window
        if win is not None:
            try:
                win.show()
                win.raise_()
                win.activateWindow()
                if page:
                    try:
                        win.select_page(page)
                    except Exception:
                        pass
                return win
            except Exception:
                self._settings_window = None
        try:
            from .np_settings import SettingsWindow
            win = SettingsWindow(self)
            win.finished.connect(lambda _r: self._forget_settings(win))
            self._settings_window = win
            win.show()
            win.raise_()
            win.activateWindow()
            if page:
                try:
                    win.select_page(page)
                except Exception:
                    pass
            return win
        except Exception as exc:
            self._debug(f"settings window failed: {exc!r}")
            self.notify("Settings", str(exc), kind="error")
            return None

    def _forget_settings(self, win):
        if self._settings_window is win:
            self._settings_window = None
        try:
            from PyQt6.QtCore import QTimer
            QTimer.singleShot(80, self._after_settings_closed)
        except Exception:
            pass

    def _after_settings_closed(self):
        """Let the island collapse/hide once its settings window is gone."""
        try:
            if self.has_open_dialog():
                return
            notch = self.notch
            if notch.expanded:
                notch._hover_close()
            elif not notch._pointer_inside() and not notch._pointer_near():
                notch._hide_to_hidden()
        except Exception:
            pass

    # ------------------------------------------------------------- background
    def _on_tick(self):
        self._tick_count += 1
        self.notch.on_tick()
        if self.taskbar.isVisible():
            self.taskbar.on_tick()
        self.poll_media()
        event = self.bridge.tick_timer()
        if event:
            self._on_timer_finished(event)
        if self._tick_count % 2 == 0:
            self._poll_presence()
            self._poll_foreground()
            self._poll_render()
        if self._tick_count % 3 == 0:
            self.stats = system.system_stats()
            self._sync_volume_state()
        if self._tick_count % 5 == 0:
            self._poll_reminders()
        if self._tick_count % 20 == 0:
            self.radio_states = system.radio_states()

    def _sync_volume_state(self):
        volume = system.get_volume()
        if volume is not None:
            self.last_volume = volume
            self._safe_emit(self.volume_changed, volume)
        self.output_muted = bool(system.get_mute() or False)

    def _poll_presence(self):
        now = time.time()
        delta = max(0.0, now - (self._last_presence_ts or now))
        self._last_presence_ts = now
        mic = system.mic_in_use()
        cam = system.camera_in_use()
        if mic:
            if not self.mic_in_use:
                self.mic_use_seconds = 0.0
            else:
                self.mic_use_seconds += delta
        self.mic_in_use = bool(mic)
        self.camera_in_use = bool(cam)
        muted = system.get_mic_mute()
        if muted is not None:
            self.mic_muted = bool(muted)

    def _poll_foreground(self):
        info = system.foreground_info()
        self.foreground = info
        exe = (info.get("exe") or "").lower()
        rule = None
        for item in self.cfg.get("app_rules") or []:
            if item.get("exe") == exe:
                rule = item
                break
        self.set_theme_override(rule.get("theme") if rule else None)
        hidden_by_rule = bool(rule and rule.get("hidden"))
        fullscreen = bool(info.get("fullscreen"))
        hidden = hidden_by_rule
        strip = False
        if fullscreen and not hidden_by_rule:
            if not self.cfg.get("show_in_fullscreen", True) or self.cfg.get("game_mode") == "hide":
                hidden = True
            else:
                strip = True
        self.notch.set_environment(hidden=hidden, strip=strip)

    def _poll_render(self):
        state = self.render_watcher.poll()
        sig = (state.get("name"), state.get("size"), state.get("active"), state.get("done"))
        if sig != self._render_sig:
            self._render_sig = sig
            self._safe_emit(self.render_state, state)
            if state.get("done"):
                self.notify("Render finished",
                            f"{state.get('name', '')} · {state.get('size_label', '')}",
                            kind="success", toast=True)

    def _poll_reminders(self):
        try:
            due = reminders.due_reminders(self.data_dir)
        except Exception:
            return
        for item in due:
            rid = str(item.get("id", ""))
            if not rid or rid in self._shown_reminders:
                continue
            self._shown_reminders.add(rid)
            self.reminder_popup.push(item)
            self._safe_emit(self.reminders_changed)

    def complete_reminder(self, reminder_id: str):
        reminders.complete_reminder(self.data_dir, reminder_id)
        self._shown_reminders.discard(reminder_id)
        self.refresh_home()

    def snooze_reminder(self, reminder_id: str, minutes: int = 5):
        reminders.snooze_reminder(self.data_dir, reminder_id, minutes)
        self._shown_reminders.discard(reminder_id)
        self.refresh_home()

    # ----------------------------------------------------------------- media
    def poll_media(self, force: bool = False):
        snap = self.media.snapshot(min_interval=0.0 if force else 0.8)
        prev = self.last_media or {}
        def sig(s):
            return (s.get("title"), s.get("artist"), s.get("album"), s.get("source"),
                    s.get("status"), round(float(s.get("duration") or 0), 1),
                    round(float(s.get("position") or 0), 0), len(s.get("artwork") or b""))
        if force or sig(snap) != sig(prev):
            self.last_media = snap
            self._safe_emit(self.media_changed, dict(snap))

    def media_control(self, action: str, value=None):
        if action == "play_pause":
            self.media.play_pause()
        elif action == "next":
            self.media.next()
        elif action == "previous":
            self.media.previous()
        elif action == "seek" and value is not None:
            self.media.seek(float(value))
        QTimer.singleShot(280, lambda: self._delayed_media_poll())

    def _delayed_media_poll(self):
        try:
            self.poll_media(force=True)
        except Exception:
            pass

    # --------------------------------------------------------- weather/lyrics
    def weather_text(self) -> str:
        data = self.weather
        if not data or not data.get("ok"):
            if self.cfg.get("weather_city") or (self.cfg.get("weather_lat") and self.cfg.get("weather_lon")):
                return i18n.t("Weather: --")
            return i18n.t("Weather: not set")
        return (f"{data.get('glyph', '')} {data.get('temp', 0):g}°C "
                f"{data.get('label', '')} · {data.get('city', '')}")

    def refresh_weather(self):
        cfg = self.cfg
        city = str(cfg.get("weather_city") or "").strip()
        lat = str(cfg.get("weather_lat") or "").strip()
        lon = str(cfg.get("weather_lon") or "").strip()
        self._last_weather_params = (city, lat, lon)
        if not city and not (lat and lon):
            self.weather = None
            return
        def work():
            data = fetch_weather(city, lat, lon)
            self._safe_emit(self.weather_ready, data)
        self._spawn(work)

    def _on_weather_ready(self, data: dict):
        if isinstance(data, dict) and data.get("ok"):
            self.weather = data
            self.notch.refresh_bar()
            for key in ("widgets", "controls", "music"):
                tab = self.notch._tabs.get(key)
                if tab is not None:
                    try:
                        tab.refresh()
                    except Exception:
                        pass

    def request_lyrics(self, title: str, artist: str, album: str = "", duration: float = 0):
        key = f"{title}|{artist}"
        def work():
            data = fetch_lyrics(title, artist, album, duration)
            data["key"] = key
            self._safe_emit(self.lyrics_ready, data)
        self._spawn(work)

    def run_coach(self, kind: str, excuse: str = ""):
        bridge = self.bridge
        kind = str(kind or "plan")
        excuse = str(excuse or "")

        def work():
            try:
                text = bridge.coach(kind, excuse)
            except Exception as exc:
                text = f"{i18n.t('Coach error')}: {exc}"
            self._safe_emit(self.coach_ready, str(text or ""))

        self._spawn(work)

    # ----------------------------------------------------------------- events
    def events(self) -> list[dict]:
        try:
            return events_mod.upcoming_events(
                self.data_dir, self.cfg.get("ics_path", ""), limit=4)
        except Exception:
            return []

    # ------------------------------------------------------------------ shelf
    def start_shelf(self, show_qr: bool = False) -> str | None:
        try:
            if self.shelf_server is None or not self.shelf_server.running:
                server = ShelfServer(
                    self.shelf_store, self.data_dir, port=int(self.cfg.get("shelf_port", 8771)),
                    lang=self.cfg.get("language", "en"), incoming_dir=self.shelf_store.incoming_dir,
                    on_upload=self._on_shelf_upload)
                server.start()
                self.shelf_server = server
            url = self.shelf_server.url()
            self._safe_emit(self.shelf_changed, "started")
            if show_qr:
                self.show_shelf_qr()
            return url
        except Exception as exc:
            self.notify("Shelf", f"{i18n.t('Could not start sharing')}: {exc}", kind="error")
            return None

    def stop_shelf(self):
        server, self.shelf_server = self.shelf_server, None
        if server is not None:
            try:
                server.stop()
            except Exception:
                pass
        self._safe_emit(self.shelf_changed, "stopped")

    def show_shelf_qr(self):
        server = self.shelf_server
        if server is None or not server.running:
            self.notify("Shelf", i18n.t("Start sharing first"), kind="warning")
            return
        self.show_qr("Shelf", server.url(), server.qr_png())

    def _on_shelf_upload(self, path: str):
        name = Path(path).name
        self._safe_emit(self.shelf_changed, name)
        entry = live.add_notification(self.data_dir, "File received", name,
                                      kind="success", source="shelf")
        if self.cfg.get("notifications_enabled", True):
            self._safe_emit(self.api_changed, "notifications", entry)

    # ------------------------------------------------------------------- deck
    def start_deck(self, show_qr: bool = False) -> str | None:
        try:
            if self.deck_server is None or not self.deck_server.running:
                server = DeckServer(
                    port=int(self.cfg.get("deck_port", 8772)),
                    mode=self.cfg.get("deck_mode", "desktop"),
                    get_apps=self._deck_apps, on_launch=self._deck_launch,
                    on_media=self._deck_media)
                server.start()
                self.deck_server = server
            url = self.deck_server.url()
            if show_qr:
                self.show_deck_qr()
            return url
        except Exception as exc:
            self.notify("Deck", f"{i18n.t('Could not start deck')}: {exc}", kind="error")
            return None

    def stop_deck(self):
        server, self.deck_server = self.deck_server, None
        if server is not None:
            try:
                server.stop()
            except Exception:
                pass

    def _deck_apps(self) -> list[dict]:
        out = []
        for path in self.cfg.get("favorite_apps") or []:
            if not path:
                continue
            name = Path(path).stem
            out.append({"name": name, "path": path})
        return out

    def _deck_launch(self, app_info: dict) -> bool:
        path = app_info.get("path", "") if isinstance(app_info, dict) else ""
        return system.launch_path(path) if path else False

    def _deck_media(self, action: str):
        if action == "play_pause":
            self.media.play_pause()
            QTimer.singleShot(280, self._delayed_media_poll)
        elif action == "next":
            self.media.next()
            QTimer.singleShot(280, self._delayed_media_poll)
        elif action == "prev":
            self.media.previous()
            QTimer.singleShot(280, self._delayed_media_poll)
        elif action == "volup":
            level = system.get_volume()
            if level is not None:
                system.set_volume(min(1.0, level + 0.05))
                self.hud.show_hud("volume", round(min(1.0, level + 0.05) * 100))
        elif action == "voldown":
            level = system.get_volume()
            if level is not None:
                system.set_volume(max(0.0, level - 0.05))
                self.hud.show_hud("volume", round(max(0.0, level - 0.05) * 100))
        elif action == "mute":
            current = system.get_mute()
            if current is not None:
                system.set_mute(not current)
                self.hud.show_hud("volume", 0 if not current else 100,
                                  text=i18n.t("Muted") if not current else i18n.t("Unmuted"))

    def show_deck_qr(self):
        server = self.deck_server
        if server is None or not server.running:
            self.notify("Deck", i18n.t("Start deck first"), kind="warning")
            return
        self.show_qr("PC Deck", server.url(), server.qr_png())

    # -------------------------------------------------------------------- api
    def start_api(self) -> str | None:
        try:
            if self.api_server is None or not self.api_server.running:
                server = NotchApiServer(
                    self.data_dir, port=int(self.cfg.get("api_port", 8773)),
                    bridge=self.bridge,
                    on_change=lambda kind, payload=None: self._safe_emit(
                        self.api_changed, kind, payload))
                server.start()
                self.api_server = server
            return self.api_server.url()
        except Exception as exc:
            self._debug(f"api failed: {exc!r}")
            return None

    def stop_api(self):
        server, self.api_server = self.api_server, None
        if server is not None:
            try:
                server.stop()
            except Exception:
                pass

    def _on_bridge_changed(self, kind: str):
        """Keep the resting pill and shared widgets in sync with Rakez."""
        if kind == "settings":
            try:
                self._update_sync_timers()
            except Exception:
                pass
        if kind in ("tasks", "timer"):
            try:
                self.notch._pill_rotate_index = 0
                self.notch._pill_rotate_ts = time.monotonic()
            except Exception:
                pass
        try:
            self.notch.refresh_bar()
        except Exception:
            pass
        if kind in ("tasks", "timer", "sessions"):
            widgets = self.notch._tabs.get("widgets")
            if widgets is not None:
                try:
                    widgets.refresh()
                except Exception:
                    pass

    def _on_api_changed(self, kind: str, payload):
        if kind == "notifications":
            if isinstance(payload, dict) and self.cfg.get("notifications_enabled", True):
                self.toast.push(payload)
            self.refresh_home()
        elif kind == "hud" and isinstance(payload, dict):
            self.hud.show_hud(payload.get("kind", "volume"), payload.get("value", 0))
        elif kind == "tiles":
            self.refresh_home()
        elif kind == "reminders":
            self.refresh_home()
        elif kind == "rakez":
            self.bridge_changed.emit("tasks")
        elif kind == "timer":
            self.bridge_changed.emit("timer")
        self.notch.refresh_bar()

    # -------------------------------------------------------------------- obs
    def start_obs(self):
        self.stop_obs()
        cfg = self.cfg
        client = OBSClient(
            cfg.get("obs_host", "127.0.0.1"), int(cfg.get("obs_port", 4455)),
            cfg.get("obs_password", ""),
            on_event=lambda state: self._safe_emit(self.obs_state, state))
        self.obs = client
        client.start()

    def stop_obs(self):
        client, self.obs = self.obs, None
        if client is not None:
            try:
                client.stop()
            except Exception:
                pass
        self._safe_emit(self.obs_state, {})

    # ------------------------------------------------------------------- chat
    def start_chat(self, platform: str, target: str):
        self.stop_chat()
        client = ChatClient(
            platform, target,
            on_message=lambda author, text: self._safe_emit(self.chat_message, author, text),
            on_status=lambda text: self._safe_emit(self.chat_status, text))
        self.chat = client
        client.start()

    def stop_chat(self):
        client = self.chat
        if client is not None:
            try:
                client.stop()
            except Exception:
                pass

    # ------------------------------------------------------------ screenshots
    def screenshot_folder(self) -> Path:
        return tools.default_folder("screenshot", self.cfg)

    def take_screenshot(self) -> Path | None:
        if self.notch.expanded:
            self.notch.collapse()
            app = QApplication.instance()
            if app is not None:
                app.processEvents()
        path = tools.grab_fullscreen(self.screenshot_folder())
        if path:
            self.notify("Screenshot saved", str(path), kind="success", toast=True)
        else:
            self.notify("Screenshot failed", i18n.t("Could not take screenshot"), kind="error")
        return path

    def take_snip(self):
        if self._snip_overlay is not None:
            try:
                self._snip_overlay.close()
            except Exception:
                pass
            self._snip_overlay = None
        if self.notch.expanded:
            self.notch.collapse()
            app = QApplication.instance()
            if app is not None:
                app.processEvents()
        overlay = tools.make_region_snip(self.screenshot_folder(), on_done=self._on_snip_done)
        if overlay is None:
            self.notify("Snip failed", i18n.t("Could not start region capture"), kind="error")
            return None
        self._snip_overlay = overlay
        return overlay

    def _on_snip_done(self, path: str):
        self._snip_overlay = None
        self.notify("Snip saved", str(path), kind="success", toast=True)

    def pick_color(self) -> str | None:
        color = tools.pick_color(copy=True)
        if color:
            self.color_popup.show_color(color)
        else:
            self.notify("Color picker", i18n.t("Could not read the pixel color"), kind="warning")
        return color

    # -------------------------------------------------------------- recording
    def start_screen_recording(self) -> bool:
        if self.recorder.running:
            return False
        folder = tools.default_folder("recording", self.cfg)
        folder.mkdir(parents=True, exist_ok=True)
        output = folder / f"recording-{time.strftime('%Y%m%d-%H%M%S')}.mp4"
        self.recorder.fps = max(5, min(60, int(self.cfg.get("recording_fps", 30) or 30)))
        ok = self.recorder.start(output)
        if ok:
            self.notify("Screen recording started", str(output), kind="info", toast=True)
        else:
            self.notify("Screen recording failed",
                        i18n.t("ffmpeg was not found or recording could not start"),
                        kind="error")
        self._safe_emit(self.recorder_changed)
        return ok

    def stop_screen_recording(self):
        path = self.recorder.stop()
        if path:
            self.notify("Recording saved", str(path), kind="success", toast=True)
        self._safe_emit(self.recorder_changed)

    def toggle_screen_recording(self):
        if self.recorder.running:
            self.stop_screen_recording()
        else:
            self.start_screen_recording()

    # -------------------------------------------------------------- mic / HUD
    def camera_preview_on(self) -> bool:
        tab = self.notch._tabs.get("call")
        return bool(getattr(tab, "_preview_on", False))

    def toggle_mic(self):
        result = system.toggle_mic_mute()
        if result is None:
            target = not self.mic_muted
            system.set_mic_mute(target)
            result = target
        self.mic_muted = bool(result)
        self.cfg["mic_muted"] = self.mic_muted
        self.save_cfg()
        self.hud.show_hud("mic", 0 if self.mic_muted else 100,
                          text=i18n.t("Muted") if self.mic_muted else i18n.t("Unmuted"))
        call_tab = self.notch._tabs.get("call")
        if call_tab is not None:
            try:
                call_tab._sync_mic()
            except Exception:
                pass
        controls = self.notch._tabs.get("controls")
        if controls is not None:
            try:
                controls.refresh()
            except Exception:
                pass
        self.notch.refresh_bar()
        return self.mic_muted

    # ----------------------------------------------------------- notifications
    def notify(self, title: str, body: str = "", kind: str = "info",
               toast: bool = True, source: str = "local") -> dict:
        entry = live.add_notification(self.data_dir, title, body, kind=kind, source=source)
        if toast and self.cfg.get("notifications_enabled", True):
            self.toast.push(entry)
        try:
            self.refresh_home()
            self.notch.refresh_bar()
        except Exception:
            pass
        return entry

    def refresh_home(self):
        for key in ("notifications", "widgets", "controls", "clipboard", "rakez"):
            tab = self.notch._tabs.get(key)
            if tab is not None:
                try:
                    tab.refresh()
                except Exception:
                    pass
        self.notch.refresh_bar()

    def refresh_bar(self):
        try:
            self.notch.refresh_bar()
        except Exception:
            pass

    def refresh_all_tabs(self):
        for tab in self.notch._tabs.values():
            try:
                tab.refresh()
            except Exception:
                pass

    # ------------------------------------------------------------ taskbar/tray
    def apply_taskbar(self):
        enabled = bool(self.cfg.get("taskbar_enabled"))
        if enabled:
            self.taskbar.reposition()
            self.taskbar.refresh(force=True)
            self.taskbar.show()
            self.taskbar.raise_()
        else:
            self.taskbar.hide()
        want_hidden = bool(enabled and self.cfg.get("hide_windows_taskbar"))
        if want_hidden != self._native_taskbar_hidden:
            try:
                system.set_windows_taskbar_hidden(want_hidden)
                self._native_taskbar_hidden = want_hidden
            except Exception:
                pass

    # ---------------------------------------------------------------- dialogs
    def show_qr(self, title: str, url: str, png: bytes | None):
        dialog = QRDialog(i18n.t(title), url, png)
        app = QApplication.instance()
        if app is not None:
            dialog.setStyleSheet(app.styleSheet())
        dialog.finished.connect(lambda _r, d=dialog: self._forget_dialog(d))
        self._qr_dialogs.append(dialog)
        dialog.show()
        dialog.raise_()
        return dialog

    def _forget_dialog(self, dialog):
        try:
            self._qr_dialogs.remove(dialog)
        except ValueError:
            pass

    def has_open_dialog(self) -> bool:
        for dialog in list(self._qr_dialogs):
            try:
                if dialog.isVisible():
                    return True
            except Exception:
                pass
        for attr in ("_quick_dialog", "_clip_dialog", "_settings_window"):
            dialog = getattr(self, attr, None)
            if dialog is not None:
                try:
                    if dialog.isVisible():
                        return True
                except Exception:
                    pass
        return False

    def open_quick_add(self):
        try:
            from gui.tools import QuickCaptureDialog
            accent = theme.palette(self.effective_theme())["accent"]
            dialog = QuickCaptureDialog(self.bridge.storage,
                                        dark=self.effective_theme() != "sand",
                                        accent=accent)
            dialog.finished.connect(lambda _r: self.bridge._emit("tasks"))
            dialog.popup()
            self._quick_dialog = dialog
            return dialog
        except Exception as exc:
            self.notify("Quick add", str(exc), kind="error")
            return None

    def open_clipboard_dialog(self):
        try:
            from gui.tools import ClipboardDialog
            accent = theme.palette(self.effective_theme())["accent"]
            dialog = ClipboardDialog(self.bridge.clipboard, self.bridge.watcher,
                                     dark=self.effective_theme() != "sand", accent=accent)
            dialog.finished.connect(lambda _r: self.bridge._emit("clipboard"))
            dialog.open_dialog()
            self._clip_dialog = dialog
            return dialog
        except Exception as exc:
            self.notify("Clipboard", str(exc), kind="error")
            return None

    def on_favorite_clicked(self, index: int):
        favs = self.cfg.get("favorite_apps") or [""] * 6
        if not (0 <= index < 6):
            return
        path = favs[index] if index < len(favs) else ""
        if not path:
            path, _ = QFileDialog.getOpenFileName(
                None, i18n.t("Choose an app"), "",
                "Programs (*.exe *.lnk *.bat *.cmd);;All files (*.*)")
            if not path:
                return
            while len(favs) < 6:
                favs.append("")
            favs[index] = path
            self.cfg["favorite_apps"] = favs
            self.save_cfg()
            self.apply_hotkeys()
            self.refresh_home()
        system.launch_path(path)

    # ---------------------------------------------------------------- Rakez
    def open_dashboard(self):
        if self._dashboard is not None:
            try:
                self._dashboard.show()
                self._dashboard.raise_()
                self._dashboard.activateWindow()
                return self._dashboard
            except Exception:
                self._dashboard = None
        try:
            import run_lifebot as rl
            rl.DATA_DIR = Path(self.data_dir)
            window = rl.RakezMainWindow(self.bridge.storage)
            window.show()
            window.raise_()
            window.activateWindow()
            self._dashboard = window
            return window
        except Exception as exc:
            self.notify("Rakez", f"{i18n.t('Could not open the Rakez dashboard')}: {exc}",
                        kind="error")
            return None

    def _close_dashboard(self):
        window, self._dashboard = self._dashboard, None
        if window is None:
            return
        for attr, method in (("_stop_telegram_polling", None), ("_stop_api_server", None),
                             ("_stop_share_server", None), ("_hotkeys", "unregister_all"),
                             ("_clipboard_watcher", "stop"), ("_ticker_timer", "stop"),
                             ("_clipboard_store", "close")):
            target = getattr(window, attr, None)
            try:
                if target is None:
                    continue
                if method is None:
                    if callable(target):
                        target()
                else:
                    getattr(target, method)()
            except Exception:
                pass
        try:
            if window.tray is not None:
                window.tray.hide()
                window.tray = None
        except Exception:
            pass
        try:
            window.floating_widget.hide()
        except Exception:
            pass
        try:
            window.hide()
            window.close()
        except Exception:
            pass

    # ------------------------------------------------------------------ timers
    def _on_timer_finished(self, event: dict):
        completed = event.get("completed")
        minutes = event.get("duration_min", 0)
        if completed == "focus":
            self.notify("Focus complete",
                        i18n.tf("Great work - {n} minutes of focus logged.", n=minutes),
                        kind="success", toast=True)
        else:
            self.notify("Break over", i18n.t("Time to focus again."), kind="info", toast=True)
        try:
            app = QApplication.instance()
            if app is not None:
                app.beep()
        except Exception:
            pass
        self._safe_emit(self.timer_finished, event)
        self.refresh_home()


__all__ = ["NotchApp"]
