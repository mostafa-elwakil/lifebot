"""HUD, toast, reminder and colour popups for the notch shell."""
from __future__ import annotations

from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QProgressBar,
                             QVBoxLayout, QWidget)

from .. import i18n
from . import theme
from .widgets import button, muted_label

HUD_META = {
    "volume": ("Volume", "🔊"),
    "brightness": ("Brightness", "☀"),
    "battery": ("Battery", "🔋"),
    "mic": ("Microphone", "🎙"),
    "focus": ("Focus timer", "⏱"),
    "saved": ("Saved", "✓"),
}


class _PopupBase(QWidget):
    def __init__(self, app, width: int = 340, height: int = 88, parent=None):
        super().__init__(parent, Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.Tool
                         | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.app = app
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self._w, self._h = width, height
        self.setFixedSize(width, height)
        self.frame = QFrame(self)
        self.frame.setObjectName("popup")
        self.frame.setGeometry(0, 0, width, height)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(self.frame)
        self.body = QVBoxLayout(self.frame)
        self.body.setContentsMargins(14, 10, 14, 10)
        self.body.setSpacing(6)
        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self.hide)

    def place(self, y_offset: int = 54):
        try:
            from PyQt6.QtWidgets import QApplication
            screen = QApplication.primaryScreen()
            if screen is None:
                return
            geo = screen.geometry()
            x = geo.x() + (geo.width() - self._w) // 2
            y = geo.y() + int(y_offset)
            self.move(x, y)
        except Exception:
            pass

    def popup_show(self, ms: int = 1600, y_offset: int = 54):
        self.place(y_offset)
        self.show()
        self.raise_()
        self._hide_timer.start(ms)


class HudPopup(_PopupBase):
    """Volume / brightness / battery / mic HUD."""

    def __init__(self, app):
        super().__init__(app, width=330, height=86)
        top = QHBoxLayout()
        self.glyph = QLabel("🔊")
        self.glyph.setStyleSheet("font-size: 20px;")
        self.title = QLabel("Volume")
        self.title.setStyleSheet("font-weight: 700;")
        self.value = QLabel("")
        self.value.setObjectName("mono")
        top.addWidget(self.glyph)
        top.addWidget(self.title)
        top.addStretch(1)
        top.addWidget(self.value)
        self.body.addLayout(top)
        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setTextVisible(False)
        self.body.addWidget(self.bar)
        self.hide()

    def show_hud(self, kind: str, value: int, text: str = ""):
        title, glyph = HUD_META.get(kind, ("Status", "●"))
        self.title.setText(i18n.t(title))
        self.glyph.setText(glyph)
        if text:
            self.value.setText(text)
        else:
            self.value.setText(f"{int(value)}%")
        self.bar.setRange(0, 100)
        self.bar.setValue(max(0, min(100, int(value))))
        self.popup_show(1500)


class ToastPopup(_PopupBase):
    """Queued notification toast."""

    def __init__(self, app):
        super().__init__(app, width=360, height=86)
        self._queue: list[dict] = []
        top = QHBoxLayout()
        self.dot = QLabel("●")
        theme.label_tone(self.dot, "accent")
        self._dot_entry_tone = "accent"
        self.title = QLabel("")
        self.title.setStyleSheet("font-weight: 700;")
        self.source = muted_label("")
        top.addWidget(self.dot)
        top.addWidget(self.title, 1)
        top.addWidget(self.source)
        self.body.addLayout(top)
        self.text = muted_label("")
        self.text.setWordWrap(True)
        self.body.addWidget(self.text)
        self._hide_timer.timeout.disconnect()
        self._hide_timer.timeout.connect(self._next)
        self.hide()

    def push(self, entry: dict):
        self._queue.append(dict(entry or {}))
        if len(self._queue) > 12:
            self._queue = self._queue[-12:]
        if not self.isVisible():
            self._next()

    def refresh_theme(self):
        try:
            theme.label_tone(self.dot, self._dot_entry_tone)
        except Exception:
            pass

    def _next(self):
        if not self._queue:
            self.hide()
            return
        entry = self._queue.pop(0)
        kind = entry.get("kind", "info")
        self._dot_entry_tone = {
            "success": "#34d399", "warning": "#fbbf24", "error": "#f87171",
            "reminder": "#fb7185", "ticker": "#38bdf8",
        }.get(kind, "accent")
        theme.label_tone(self.dot, self._dot_entry_tone)
        self.title.setText(str(entry.get("title", "")))
        self.text.setText(str(entry.get("body", "")))
        self.source.setText(str(entry.get("source", "") or ""))
        self.popup_show(3800)


class ReminderPopup(_PopupBase):
    """Reminder card with Done / Snooze actions; queues multiple reminders."""

    done = pyqtSignal(str)
    snooze = pyqtSignal(str, int)

    def __init__(self, app):
        super().__init__(app, width=360, height=128)
        self._queue: list[dict] = []
        self.current: dict | None = None
        head = QHBoxLayout()
        self.badge = QLabel("⏰")
        self.badge.setStyleSheet("font-size: 18px;")
        title = QLabel(i18n.t("Reminder"))
        title.setStyleSheet("font-weight: 700;")
        self.when_label = muted_label("")
        head.addWidget(self.badge)
        head.addWidget(title)
        head.addStretch(1)
        head.addWidget(self.when_label)
        self.body.addLayout(head)
        self.text = QLabel("")
        self.text.setWordWrap(True)
        self.body.addWidget(self.text, 1)
        row = QHBoxLayout()
        self.done_btn = button("Done", primary=True)
        self.snooze_btn = button("Snooze 5m")
        self.dismiss_btn = button("×", flat=True)
        self.done_btn.clicked.connect(self._on_done)
        self.snooze_btn.clicked.connect(self._on_snooze)
        self.dismiss_btn.clicked.connect(self._on_dismiss)
        row.addWidget(self.done_btn)
        row.addWidget(self.snooze_btn)
        row.addStretch(1)
        row.addWidget(self.dismiss_btn)
        self.body.addLayout(row)
        self._hide_timer.timeout.disconnect()
        self._hide_timer.timeout.connect(self._on_dismiss)
        self.hide()

    def push(self, reminder: dict):
        self._queue.append(dict(reminder or {}))
        if not self.isVisible():
            self._next()

    def _next(self):
        if not self._queue:
            self.current = None
            self.hide()
            return
        self.current = self._queue.pop(0)
        self.text.setText(str(self.current.get("text", "")))
        self.when_label.setText(i18n.t("now"))
        self._hide_timer.start(30000)
        self.popup_show(30000)

    def _on_done(self):
        if self.current is not None:
            self.done.emit(str(self.current.get("id", "")))
        self._advance()

    def _on_snooze(self):
        if self.current is not None:
            self.snooze.emit(str(self.current.get("id", "")), 5)
        self._advance()

    def _on_dismiss(self):
        self._advance()

    def _advance(self):
        self._hide_timer.stop()
        self.hide()
        if self._queue:
            QTimer.singleShot(150, self._next)


class ColorPopup(_PopupBase):
    """Shows the picked colour with a copy button."""

    def __init__(self, app):
        super().__init__(app, width=300, height=96)
        row = QHBoxLayout()
        self.swatch = QLabel()
        self.swatch.setFixedSize(46, 46)
        self.swatch.setStyleSheet("border-radius: 10px; border: 1px solid #888;")
        info = QVBoxLayout()
        info.setSpacing(1)
        self.hex_label = QLabel("#------")
        self.hex_label.setObjectName("mono")
        self.hex_label.setStyleSheet("font-size: 17px; font-weight: 700;")
        self.hint = muted_label(i18n.t("Copied to clipboard"))
        info.addWidget(self.hex_label)
        info.addWidget(self.hint)
        row.addWidget(self.swatch)
        row.addLayout(info, 1)
        self.copy_btn = button("Copy", flat=True)
        self.copy_btn.clicked.connect(self._copy)
        row.addWidget(self.copy_btn)
        self.body.addLayout(row)
        self.hide()

    def show_color(self, color: str):
        color = (color or "").strip()
        self._color = color
        self.hex_label.setText(color)
        self.swatch.setStyleSheet(
            f"background: {color}; border-radius: 10px; border: 1px solid #888;")
        self.hint.setText(i18n.t("Copied to clipboard"))
        self.popup_show(2400)

    def _copy(self):
        from .. import system
        if system.copy_to_clipboard(getattr(self, "_color", "")):
            self.hint.setText(i18n.t("Copied to clipboard"))


__all__ = ["HudPopup", "ToastPopup", "ReminderPopup", "ColorPopup"]
