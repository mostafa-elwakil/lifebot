"""Screenshots, region snip, and colour picking helpers for the notch shell."""
from __future__ import annotations

import time
from pathlib import Path

from . import system


def format_elapsed(seconds: float) -> str:
    seconds = max(0, int(seconds))
    hours, rem = divmod(seconds, 3600)
    minutes, sec = divmod(rem, 60)
    if hours:
        return f"{hours:d}:{minutes:02d}:{sec:02d}"
    return f"{minutes:02d}:{sec:02d}"


def default_folder(kind: str, cfg: dict | None = None) -> Path:
    cfg = cfg or {}
    key = f"{kind}_dir"
    raw = str(cfg.get(key) or "").strip()
    if raw:
        return Path(raw).expanduser()
    pictures = Path.home() / "Pictures" / "RakezNotch"
    names = {
        "screenshot": "Screenshots",
        "recording": "Recordings",
        "render": "Renders",
        "incoming": "Incoming",
    }
    return pictures / names.get(kind, kind.title())


def _timestamp_name(prefix: str, suffix: str = ".png") -> str:
    return f"{prefix}-{time.strftime('%Y%m%d-%H%M%S')}{suffix}"


def grab_fullscreen(folder: str | Path | None = None) -> Path | None:
    """Capture the primary screen to a PNG and copy it to the clipboard."""
    try:
        from PyQt6.QtWidgets import QApplication
    except Exception:
        return None
    app = QApplication.instance()
    if app is None:
        return None
    try:
        screen = app.primaryScreen()
        if screen is None:
            return None
        pixmap = screen.grabWindow(0)
        if pixmap.isNull():
            return None
        target_dir = Path(folder) if folder else default_folder("screenshot")
        target_dir.mkdir(parents=True, exist_ok=True)
        path = target_dir / _timestamp_name("shot")
        if not pixmap.save(str(path), "PNG"):
            return None
        try:
            app.clipboard().setPixmap(pixmap)
        except Exception:
            pass
        return path
    except Exception:
        return None


def grab_region_geometry(folder: str | Path | None = None) -> Path | None:
    """Save a full-screen grab (used by tests/fallbacks)."""
    return grab_fullscreen(folder)


def pick_color(copy: bool = True) -> str | None:
    color = system.color_at_cursor()
    if color and copy:
        system.copy_to_clipboard(color)
    return color


def make_region_snip(folder: str | Path | None = None, on_done=None):
    """Build a full-screen selection overlay; returns the widget (or None)."""
    try:
        from PyQt6.QtCore import QPoint, QRect, Qt, pyqtSignal
        from PyQt6.QtGui import QColor, QGuiApplication, QPainter, QPen
        from PyQt6.QtWidgets import QApplication, QWidget
    except Exception:
        return None
    app = QApplication.instance()
    if app is None:
        return None
    try:
        screen = app.primaryScreen()
        if screen is None:
            return None
        shot = screen.grabWindow(0)
        if shot.isNull():
            return None
        geo = screen.geometry()

        class RegionSnip(QWidget):
            done = pyqtSignal(str)

            def __init__(self):
                super().__init__(None, Qt.WindowType.FramelessWindowHint
                                 | Qt.WindowType.WindowStaysOnTopHint
                                 | Qt.WindowType.Tool)
                self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
                self.setGeometry(geo)
                self._shot = shot
                self._origin: QPoint | None = None
                self._current: QPoint | None = None
                self._folder = Path(folder) if folder else default_folder("screenshot")
                self._callback = on_done
                self.setCursor(Qt.CursorShape.CrossCursor)

            def _rect(self) -> QRect:
                if self._origin is None or self._current is None:
                    return QRect()
                return QRect(self._origin, self._current).normalized()

            def paintEvent(self, event):
                painter = QPainter(self)
                painter.drawPixmap(0, 0, self._shot)
                painter.fillRect(self.rect(), QColor(0, 0, 0, 110))
                rect = self._rect()
                if not rect.isNull():
                    painter.drawPixmap(rect, self._shot, rect)
                    painter.setPen(QPen(QColor("#7aa2f7"), 2))
                    painter.drawRect(rect)

            def mousePressEvent(self, event):
                if event.button() == Qt.MouseButton.LeftButton:
                    self._origin = event.position().toPoint()
                    self._current = self._origin
                    self.update()
                elif event.button() == Qt.MouseButton.RightButton:
                    self.close()

            def mouseMoveEvent(self, event):
                if self._origin is not None:
                    self._current = event.position().toPoint()
                    self.update()

            def mouseReleaseEvent(self, event):
                if event.button() != Qt.MouseButton.LeftButton or self._origin is None:
                    return
                rect = self._rect()
                self.close()
                if rect.width() < 4 or rect.height() < 4:
                    return
                try:
                    pixmap = self._shot.copy(rect)
                    self._folder.mkdir(parents=True, exist_ok=True)
                    path = self._folder / _timestamp_name("snip")
                    if pixmap.save(str(path), "PNG"):
                        try:
                            QGuiApplication.clipboard().setPixmap(pixmap)
                        except Exception:
                            pass
                        self.done.emit(str(path))
                        if self._callback is not None:
                            try:
                                self._callback(str(path))
                            except Exception:
                                pass
                except Exception:
                    pass

            def keyPressEvent(self, event):
                if event.key() == Qt.Key.Key_Escape:
                    self.close()

        overlay = RegionSnip()
        overlay.showFullScreen()
        overlay.raise_()
        overlay.activateWindow()
        return overlay
    except Exception:
        return None


__all__ = ["format_elapsed", "default_folder", "grab_fullscreen",
           "pick_color", "make_region_snip"]
