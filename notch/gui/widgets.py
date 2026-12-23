"""Small reusable Qt widgets for the notch shell."""
from __future__ import annotations

import time

from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import (QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit,
                             QPushButton, QVBoxLayout, QWidget)

from .. import i18n
from . import theme


def card(parent=None) -> QFrame:
    frame = QFrame(parent)
    frame.setObjectName("card")
    return frame


def section_label(text: str, parent=None) -> QLabel:
    label = QLabel(text, parent)
    label.setObjectName("section")
    return label


def muted_label(text: str = "", parent=None) -> QLabel:
    label = QLabel(text, parent)
    label.setObjectName("muted")
    return label


def pill(text: str = "", accent: bool = False, parent=None) -> QLabel:
    label = QLabel(text, parent)
    label.setObjectName("pillAccent" if accent else "pill")
    label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    return label


def button(text: str, primary: bool = False, flat: bool = False,
           danger: bool = False, parent=None) -> QPushButton:
    btn = QPushButton(text, parent)
    if primary:
        btn.setObjectName("primary")
    elif flat:
        btn.setObjectName("flat")
    elif danger:
        btn.setObjectName("danger")
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    return btn


def clear_layout(layout) -> None:
    while layout.count():
        item = layout.takeAt(0)
        widget = item.widget()
        if widget is not None:
            widget.setParent(None)
            widget.deleteLater()
        else:
            child = item.layout()
            if child is not None:
                clear_layout(child)


def time_ago(ts: float) -> str:
    try:
        delta = max(0.0, time.time() - float(ts))
    except (TypeError, ValueError):
        return ""
    if delta < 60:
        return "just now"
    if delta < 3600:
        return f"{int(delta // 60)}m ago"
    if delta < 86400:
        return f"{int(delta // 3600)}h ago"
    return f"{int(delta // 86400)}d ago"


class QRDialog(QDialog):
    """Modal dialog showing a QR code + URL (for Deck and Shelf pairing)."""

    def __init__(self, title: str, url: str, png: bytes | None = None, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(False)
        self.setMinimumWidth(330)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 18, 18, 18)
        lay.setSpacing(10)
        heading = QLabel(title)
        heading.setObjectName("title")
        lay.addWidget(heading)
        hint = muted_label(i18n.t("Scan with your phone camera - same Wi-Fi network"))
        hint.setWordWrap(True)
        lay.addWidget(hint)
        self.image_label = QLabel()
        self.image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.image_label.setMinimumHeight(230)
        if png:
            pix = QPixmap()
            if pix.loadFromData(png, "PNG"):
                self.image_label.setPixmap(pix.scaled(
                    230, 230, Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation))
        else:
            self.image_label.setText(i18n.t("QR code unavailable"))
        lay.addWidget(self.image_label)
        self.url_edit = QLineEdit(url)
        self.url_edit.setReadOnly(True)
        lay.addWidget(self.url_edit)
        row = QHBoxLayout()
        self.copy_btn = button(i18n.t("Copy link"))
        self.copy_btn.clicked.connect(self._copy)
        close_btn = button(i18n.t("Done"), primary=True)
        close_btn.clicked.connect(self.close)
        row.addWidget(self.copy_btn)
        row.addStretch(1)
        row.addWidget(close_btn)
        lay.addLayout(row)
        self._status = muted_label("")
        lay.addWidget(self._status)

    def _copy(self):
        from .. import system
        if system.copy_to_clipboard(self.url_edit.text()):
            self._status.setText(i18n.t("Copied"))

    def refresh_theme(self, stylesheet: str):
        self.setStyleSheet(stylesheet)


class ToastLabel(QLabel):
    """Transient inline status label."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("muted")
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(lambda: self.setText(""))

    def show_message(self, text: str, ms: int = 3000):
        self.setText(text)
        self._timer.start(ms)


__all__ = ["card", "section_label", "muted_label", "pill", "button",
           "clear_layout", "time_ago", "QRDialog", "ToastLabel"]
