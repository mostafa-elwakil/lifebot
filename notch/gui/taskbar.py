"""Optional NotchPixel-style custom taskbar replacement."""
from __future__ import annotations

import time
from pathlib import Path

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget,
                             QListWidgetItem, QVBoxLayout, QWidget)

from .. import i18n, system
from .widgets import button, muted_label

TASKBAR_HEIGHT = 46


class StartMenuPopup(QWidget):
    """Small Start-menu style launcher with search."""

    def __init__(self, app):
        super().__init__(None, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.app = app
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.resize(380, 440)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self.frame = QFrame()
        self.frame.setObjectName("popup")
        self.frame.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        outer.addWidget(self.frame)
        lay = QVBoxLayout(self.frame)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(8)
        self.search = QLineEdit()
        self.search.setPlaceholderText(i18n.t("Search apps..."))
        self.search.textChanged.connect(self._filter)
        self.search.returnPressed.connect(self._launch_first)
        lay.addWidget(self.search)
        self.list = QListWidget()
        self.list.itemClicked.connect(self._launch_item)
        lay.addWidget(self.list, 1)
        self._apps: list[dict] = []
        self._loaded = False

    def open_menu(self, x: int, y: int):
        if not self._loaded:
            try:
                self._apps = system.start_menu_apps(300)
            except Exception:
                self._apps = []
            self._loaded = True
            self._filter("")
        self.move(x, y)
        self.show()
        self.raise_()
        self.search.setFocus()
        self.search.selectAll()

    def _filter(self, text: str):
        needle = (text or "").strip().casefold()
        self.list.clear()
        for app_info in self._apps:
            name = app_info.get("name", "")
            if needle and needle not in name.casefold():
                continue
            item = QListWidgetItem(name)
            item.setData(Qt.ItemDataRole.UserRole, app_info.get("path", ""))
            self.list.addItem(item)
            if self.list.count() >= 120:
                break

    def _launch_item(self, item: QListWidgetItem):
        path = item.data(Qt.ItemDataRole.UserRole)
        if path:
            system.launch_path(path)
        self.hide()

    def _launch_first(self):
        item = self.list.item(0)
        if item is not None:
            self._launch_item(item)


class TaskbarWindow(QWidget):
    def __init__(self, app):
        super().__init__(None, Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.Tool
                         | Qt.WindowType.WindowStaysOnTopHint)
        self.app = app
        self.setObjectName("taskbar")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedHeight(TASKBAR_HEIGHT)
        self._sig = None
        self._tick_count = 0
        self._start_menu = None
        self._build()
        self.reposition()

    def _build(self):
        lay = QHBoxLayout(self)
        lay.setContentsMargins(8, 4, 8, 4)
        lay.setSpacing(5)

        self.start_btn = button("⊞", flat=True)
        self.start_btn.setToolTip(i18n.t("Start"))
        self.start_btn.setFixedSize(34, 34)
        self.start_btn.setStyleSheet("font-size: 17px;")
        self.start_btn.clicked.connect(self._open_start)
        lay.addWidget(self.start_btn)

        self.pin_box = QHBoxLayout()
        self.pin_box.setSpacing(4)
        lay.addLayout(self.pin_box)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.VLine)
        sep.setFixedHeight(24)
        sep.setStyleSheet("color: rgba(127,127,127,0.35);")
        lay.addWidget(sep)

        self.win_box = QHBoxLayout()
        self.win_box.setSpacing(4)
        lay.addLayout(self.win_box)

        lay.addStretch(1)

        self.music_label = muted_label("")
        self.music_label.setMaximumWidth(220)
        self.music_label.setCursor(Qt.CursorShape.PointingHandCursor)
        self.music_label.mouseReleaseEvent = lambda _e: self.app.expand_to("music")
        lay.addWidget(self.music_label)

        self.timer_label = QLabel("")
        self.timer_label.setObjectName("pillAccent")
        self.timer_label.setCursor(Qt.CursorShape.PointingHandCursor)
        self.timer_label.mouseReleaseEvent = lambda _e: self.app.expand_to("rakez")
        self.timer_label.hide()
        lay.addWidget(self.timer_label)

        lay.addStretch(1)

        self.notch_btn = button("◉", flat=True)
        self.notch_btn.setToolTip(i18n.t("Toggle notch"))
        self.notch_btn.setFixedSize(32, 32)
        self.notch_btn.clicked.connect(self.app.notch.toggle)
        lay.addWidget(self.notch_btn)

        self.quick_btn = button("⚙", flat=True)
        self.quick_btn.setToolTip(i18n.t("Quick settings"))
        self.quick_btn.setFixedSize(32, 32)
        self.quick_btn.clicked.connect(lambda: self.app.expand_to("system"))
        lay.addWidget(self.quick_btn)

        self.clock_label = QLabel("")
        self.clock_label.setStyleSheet("font-weight: 700;")
        self.clock_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.clock_label.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clock_label.mouseReleaseEvent = lambda _e: self.app.expand_to("home")
        lay.addWidget(self.clock_label)

    def reposition(self):
        try:
            from PyQt6.QtWidgets import QApplication
            screen = QApplication.primaryScreen()
            if screen is None:
                return
            geo = screen.geometry()
            self.setGeometry(geo.x(), geo.y() + geo.height() - TASKBAR_HEIGHT,
                             geo.width(), TASKBAR_HEIGHT)
        except Exception:
            pass

    def showEvent(self, event):
        super().showEvent(event)
        self.reposition()
        self.refresh(force=True)

    # ------------------------------------------------------------------
    def _open_start(self):
        if self._start_menu is None:
            self._start_menu = StartMenuPopup(self.app)
        geo = self.geometry()
        self._start_menu.open_menu(geo.x() + 8, geo.y() - 448)

    def _clear_layout(self, layout):
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()

    def _short_name(self, path: str) -> str:
        name = str(path).replace("\\", "/").rstrip("/").split("/")[-1]
        if name.lower().endswith(".lnk"):
            name = name[:-4]
        return name[:14]

    def _rebuild_apps(self):
        favs = [p for p in (self.app.cfg.get("favorite_apps") or []) if p]
        windows = []
        try:
            windows = [w for w in system.list_windows() if w.get("exe") != "python.exe"][:6]
        except Exception:
            windows = []
        self._clear_layout(self.pin_box)
        for i, path in enumerate(favs[:3]):
            btn = button(self._short_name(path), flat=True)
            btn.setToolTip(path)
            btn.setFixedHeight(32)
            btn.clicked.connect(lambda _=False, p=path: system.launch_path(p))
            self.pin_box.addWidget(btn)
        self._clear_layout(self.win_box)
        for win in windows:
            title = win.get("title") or win.get("exe") or "Window"
            btn = button(title[:16], flat=True)
            btn.setToolTip(title)
            btn.setFixedHeight(32)
            btn.setMaximumWidth(150)
            btn.clicked.connect(lambda _=False, hwnd=win.get("hwnd"): system.focus_window(hwnd))
            self.win_box.addWidget(btn)

    def refresh(self, force: bool = False):
        self._tick_count += 1
        self.clock_label.setText(time.strftime("%H:%M"))
        media = self.app.last_media or {}
        if media.get("title"):
            text = f"♪ {media['title']} — {media.get('artist', '')}".strip(" —")
            self.music_label.setText(text[:34])
        else:
            self.music_label.setText("")
        timer = self.app.bridge.timer
        if timer.running:
            self.timer_label.setText(f"⏱ {timer.snapshot()['label']}")
            self.timer_label.show()
        else:
            self.timer_label.hide()
        if force or self._tick_count % 6 == 0:
            favs = tuple(self.app.cfg.get("favorite_apps") or [])
            sig = (favs, time.strftime("%M"))
            if force or sig != self._sig:
                self._sig = sig
                self._rebuild_apps()

    def on_tick(self):
        self.refresh()


__all__ = ["TaskbarWindow", "StartMenuPopup", "TASKBAR_HEIGHT"]
