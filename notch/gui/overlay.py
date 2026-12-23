"""The NotchPixel-style island overlay: resting pill + icon toolbar card."""
from __future__ import annotations

import sys
import time

from PyQt6.QtCore import QPoint, QPointF, QRect, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import (QCursor, QColor, QFont, QFontMetrics, QImage,
                         QLinearGradient, QPainter, QPainterPath, QPen, QPixmap)
from PyQt6.QtWidgets import (QApplication, QFrame, QHBoxLayout, QLabel, QLayout,
                             QStackedWidget, QVBoxLayout, QWidget)

from .. import i18n, live, tools
from core.ticker import active_ticker
from . import theme
from .np_rakez import RakezTab
from .np_tabs import (CallTab, ClipboardTab, ControlsTab, DeckTab, LauncherTab,
                      MusicTab, NotificationsTab, ShelfTab, WebTab, WidgetsTab)
from .np_widgets import IconButton, ToolbarSeparator, draw_icon

TAB_SPECS = [
    ("music", "Music", MusicTab),
    ("web", "Web", WebTab),
    ("notifications", "Notifications", NotificationsTab),
    ("shelf", "Files", ShelfTab),
    ("clipboard", "Clipboard", ClipboardTab),
    ("widgets", "Widgets", WidgetsTab),
    ("rakez", "Rakez", RakezTab),
    ("controls", "Controls", ControlsTab),
    ("launcher", "Launcher", LauncherTab),
    ("deck", "Deck", DeckTab),
    ("call", "Call", CallTab),
]

TAB_ICONS = {
    "music": "music",
    "web": "globe",
    "notifications": "bell",
    "shelf": "folder",
    "clipboard": "clipboard",
    "widgets": "widgets",
    "rakez": "sparkle",
    "controls": "sliders",
    "launcher": "launcher",
    "deck": "deck",
    "call": "call",
}

# Card height (including the 40 px icon toolbar). NotchPixel's ten heights
# plus the embedded Rakez tab, which needs room for its seven sections.
TAB_HEIGHTS = {
    "music": 176,
    "web": 166,
    "notifications": 232,
    "shelf": 156,
    "clipboard": 196,
    "widgets": 192,
    "rakez": 300,
    "controls": 204,
    "launcher": 160,
    "deck": 216,
    "call": 216,
}

TAB_ALIASES = {
    "home": "widgets",
    "calls": "call",
    "system": "controls",
    "studio": "launcher",
    "rakez": "rakez",
    "settings": "settings",
}

CARD_WIDTH = 400
TOOLBAR_HEIGHT = 40


class ClickableBar(QWidget):
    clicked = pyqtSignal()

    def mouseReleaseEvent(self, event):
        if (event.button() == Qt.MouseButton.LeftButton
                and self.rect().contains(event.position().toPoint())):
            self.clicked.emit()
        super().mouseReleaseEvent(event)


class RestingBar(ClickableBar):
    """Compact pill at the top centre (album art + dots) or the game strip."""

    def __init__(self, window):
        super().__init__(window)
        self._window = window
        self._mode = "resting"
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

    def set_mode(self, mode: str):
        self._mode = mode
        self.setCursor(Qt.CursorShape.PointingHandCursor if mode == "resting"
                       else Qt.CursorShape.ArrowCursor)
        self.update()

    def _pill_font(self, size: int = 10) -> QFont:
        f = QFont(self.font())
        f.setPixelSize(max(7, int(size)))
        f.setWeight(QFont.Weight.DemiBold)
        return f

    def pill_focus_text(self) -> str:
        """Countdown shown in the pill while a focus/break phase is active."""
        try:
            app = self._window.app
            if not app.cfg.get("resting_show_focus", True):
                return ""
            snap = app.bridge.timer.snapshot()
            running = bool(snap.get("running"))
            remaining = float(snap.get("remaining") or 0.0)
            total = float(snap.get("total") or 0.0)
            if not running and remaining >= total - 0.5:
                return ""
            return str(snap.get("label") or "")
        except Exception:
            return ""

    def pill_focus_mode(self) -> str:
        try:
            return str(self._window.app.bridge.timer.snapshot().get("mode") or "focus")
        except Exception:
            return "focus"

    def pill_task_text(self) -> str:
        """Current task (rotating through the open tasks when idle)."""
        try:
            app = self._window.app
            if not app.cfg.get("resting_show_task", True):
                return ""
            bridge = app.bridge
            tasks = bridge.open_tasks()
            titles: list[str] = []
            current = str(bridge.current_task or "")
            if current:
                titles.append(current)
            for task in tasks:
                title = str(task.get("title") or "")
                if title and title not in titles:
                    titles.append(title)
            if not titles:
                return ""
            idx = int(getattr(self._window, "_pill_rotate_index", 0) or 0)
            return titles[idx % len(titles)]
        except Exception:
            return ""

    def _pill_metrics(self) -> dict:
        app = self._window.app
        media = app.last_media or {}
        artwork = bool(media.get("artwork"))
        title = "" if artwork else str(media.get("title") or "")
        focus = self.pill_focus_text()
        task = self.pill_task_text()
        fm = QFontMetrics(self._pill_font(10))
        focus_w = (12 + 4 + fm.horizontalAdvance(focus)) if focus else 0
        task_w = min(150, max(24, fm.horizontalAdvance(task))) if task else 0
        if artwork:
            base, content_start, right_reserve = 206, 44, 30
        elif title:
            base, content_start, right_reserve = 176, 36, 26
        else:
            base, content_start, right_reserve = 84, 12, 28
        segs = 0
        if focus:
            segs += focus_w
        if task:
            segs += (8 if focus else 0) + task_w
        width = base if not segs else max(base, content_start + segs + right_reserve + 10)
        return {
            "media": media,
            "artwork": artwork,
            "title": title,
            "focus": focus,
            "focus_mode": self.pill_focus_mode() if focus else "focus",
            "focus_w": focus_w,
            "task": task,
            "task_w": task_w,
            "content_start": content_start,
            "right_reserve": right_reserve,
            "segs": segs,
            "width": int(width),
        }

    def pill_width(self) -> int:
        return int(self._pill_metrics()["width"])

    def pill_rect(self) -> QRectF:
        w = max(1, self.width())
        if self._mode == "strip":
            pw = min(max(240, w - 160), 380)
            return QRectF((w - pw) / 2.0, 4.0, pw, 30.0)
        pw = self.pill_width()
        return QRectF((w - pw) / 2.0, 6.0, pw, 38.0)

    def mouseReleaseEvent(self, event):
        if (self._mode == "resting"
                and event.button() == Qt.MouseButton.LeftButton
                and self.pill_rect().contains(event.position())):
            self.clicked.emit()
            event.accept()
            return
        if self._mode != "resting":
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def _blurred(self, artwork: bytes, w: int, h: int) -> QImage | None:
        img = QImage.fromData(artwork)
        if img.isNull():
            return None
        sw, sh = max(8, w // 7), max(4, h // 7)
        small = img.scaled(sw, sh, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                           Qt.TransformationMode.SmoothTransformation)
        return small.scaled(w, h, Qt.AspectRatioMode.IgnoreAspectRatio,
                            Qt.TransformationMode.SmoothTransformation)

    def paintEvent(self, _event):
        if self._mode == "none":
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        rect = self.pill_rect()
        w, h = rect.width(), rect.height()
        path = QPainterPath()
        path.addRoundedRect(rect, h / 2.0, h / 2.0)

        def _alpha(hex_color: str, a: int) -> QColor:
            c = QColor(hex_color)
            c.setAlpha(int(a))
            return c

        bg_hex = theme.NP_PILL_BG
        border_hex = theme.NP_PILL_BORDER
        ink = theme.NP_TEXT
        sub_ink = theme.NP_SUB
        on_accent = theme.NP_ON_ACCENT

        if self._mode == "strip":
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(_alpha(bg_hex, 235))
            p.drawPath(path)
            p.setPen(QPen(_alpha(border_hex, 200), 1))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(path)
            f = QFont(self.font())
            f.setPixelSize(11)
            f.setWeight(QFont.Weight.DemiBold)
            p.setFont(f)
            p.setPen(QColor(ink))
            text = self._window.title_label.text() or "Rakez Notch"
            p.drawText(rect, int(Qt.AlignmentFlag.AlignCenter), text)
            p.end()
            return

        meta = self._pill_metrics()
        media = meta["media"]
        artwork = media.get("artwork") or b""
        # Base pill fill
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_alpha(bg_hex, 246))
        p.drawPath(path)
        if artwork:
            blurred = self._blurred(artwork, int(w), int(h))
            if blurred is not None:
                p.save()
                p.setClipPath(path)
                p.setOpacity(0.72)
                p.drawImage(rect.topLeft(), blurred)
                grad = QLinearGradient(rect.left(), 0, rect.right(), 0)
                grad.setColorAt(0.0, _alpha(bg_hex, 205))
                grad.setColorAt(0.28, _alpha(bg_hex, 110))
                grad.setColorAt(0.62, _alpha(bg_hex, 150))
                grad.setColorAt(1.0, _alpha(bg_hex, 215))
                p.setOpacity(1.0)
                p.fillRect(rect, grad)
                p.restore()
                # rounded thumbnail on the left
                art_x, art_y, art_s = rect.left() + 6.0, rect.top() + 4.0, 30.0
                thumb_path = QPainterPath()
                thumb_path.addRoundedRect(QRectF(art_x, art_y, art_s, art_s), 8, 8)
                p.save()
                p.setClipPath(thumb_path)
                pix = QPixmap.fromImage(blurred)
                p.drawPixmap(QRectF(art_x, art_y, art_s, art_s), pix,
                             QRectF(0, 0, pix.width(), pix.height()))
                p.restore()
        elif meta["title"]:
            # small music glyph on the left when there is a title but no art
            draw_icon(p, "music", QRectF(rect.left() + 13, rect.top() + 11, 16, 16),
                      ink, 1.5)
        # subtle outline
        p.setPen(QPen(_alpha(border_hex, 220), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)
        # focus countdown + current/rotating task inside the pill
        cy = rect.center().y()
        x = rect.left() + float(meta["content_start"])
        if meta["focus"]:
            mode_color = {"short": "#fbbf24", "long": "#c4b5fd"}.get(
                meta["focus_mode"], ink)
            draw_icon(p, "focus", QRectF(x, cy - 6.0, 12, 12), mode_color, 1.7)
            p.setFont(self._pill_font(10))
            p.setPen(QColor(mode_color))
            p.drawText(QRectF(x + 16, rect.top(), max(1, meta["focus_w"] - 16), h),
                       int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                       meta["focus"])
            x += meta["focus_w"] + (8 if meta["task"] else 0)
        if meta["task"]:
            avail = max(10.0, rect.right() - meta["right_reserve"] - 10 - x)
            f = self._pill_font(10)
            p.setFont(f)
            fm = QFontMetrics(f)
            text = fm.elidedText(meta["task"], Qt.TextElideMode.ElideRight, int(avail))
            p.setPen(QColor(ink))
            p.drawText(QRectF(x, rect.top(), avail, h),
                       int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), text)
        # four dots on the right (or centred when idle)
        if artwork:
            start = rect.right() - 26.0
        elif meta["title"]:
            start = rect.right() - 20.0
        elif meta["segs"]:
            start = rect.right() - 24.0
        else:
            start = rect.center().x() - 12.5
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(ink))
        for i in range(4):
            p.drawEllipse(QPointF(start + i * 6.5, cy), 1.6, 1.6)
        # recording indicator
        try:
            obs = self._window.app.obs.state if self._window.app.obs is not None else {}
            if obs.get("recording") or obs.get("streaming"):
                p.setBrush(QColor("#ef4444"))
                p.drawEllipse(QPointF(rect.left() + 14, rect.top() + 4), 3.0, 3.0)
        except Exception:
            pass
        p.end()


class CardShell(QFrame):
    """Rounded dark island card (optionally tinted by album artwork)."""

    def __init__(self, window, parent=None):
        super().__init__(parent)
        self._window = window
        self._album_hex: str | None = None
        self._art: bytes = b""
        self._radius = 24
        self.setObjectName("shell")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

    def set_album_hex(self, hex_color: str | None):
        self._album_hex = hex_color
        self.update()

    def set_album_artwork(self, data: bytes | None):
        data = data or b""
        if data != self._art:
            self._art = data
            self.update()

    def set_radius(self, radius: int):
        self._radius = max(0, int(radius))
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(0.5, 0.5, self.width() - 1.0, self.height() - 1.0)
        path = QPainterPath()
        path.addRoundedRect(rect, self._radius, self._radius)
        p.setPen(Qt.PenStyle.NoPen)
        bg_hex = theme.NP_BG

        def _alpha(hex_color: str, a: int) -> QColor:
            c = QColor(hex_color)
            c.setAlpha(int(a))
            return c

        base = QColor(bg_hex)
        base.setAlpha(252)
        p.setBrush(base)
        p.drawPath(path)
        if self._album_hex:
            w, h = max(1, self.width()), max(1, self.height())
            art_img = QImage.fromData(self._art) if self._art else QImage()
            if not art_img.isNull():
                sw, sh = max(8, w // 6), max(4, h // 6)
                small = art_img.scaled(
                    sw, sh, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                    Qt.TransformationMode.SmoothTransformation)
                blurred = small.scaled(
                    w, h, Qt.AspectRatioMode.IgnoreAspectRatio,
                    Qt.TransformationMode.SmoothTransformation)
                p.save()
                p.setClipPath(path)
                p.drawImage(0, 0, blurred)
                # Theme-tinted wash like the NotchPixel music card: vivid
                # blurred artwork shows through at the top-left and behind
                # the controls, while edges stay close to the island colour.
                tint = theme.mix(bg_hex, theme.NP_PURPLE, 0.25)
                g = QLinearGradient(0, 0, w, h * 0.4)
                g.setColorAt(0.0, _alpha(bg_hex, 115))
                g.setColorAt(0.32, _alpha(bg_hex, 35))
                g.setColorAt(0.62, _alpha(tint, 112))
                g.setColorAt(0.86, _alpha(bg_hex, 165))
                g.setColorAt(1.0, _alpha(bg_hex, 195))
                p.fillRect(rect, g)
                vg = QLinearGradient(0, 0, 0, h)
                vg.setColorAt(0.0, _alpha(bg_hex, 55))
                vg.setColorAt(0.35, _alpha(bg_hex, 0))
                vg.setColorAt(0.68, _alpha(bg_hex, 55))
                vg.setColorAt(1.0, _alpha(bg_hex, 175))
                p.fillRect(rect, vg)
                p.restore()
            else:
                g = QLinearGradient(0, 0, self.width() * 0.35, self.height())
                top = theme.mix(self._album_hex, "#ffffff", 0.12)
                mid = theme.mix(self._album_hex, theme.NP_PURPLE, 0.45)
                bottom = theme.mix(self._album_hex, bg_hex, 0.82)
                g.setColorAt(0.0, QColor(top))
                g.setColorAt(0.55, QColor(mid))
                g.setColorAt(1.0, QColor(bottom))
                p.save()
                p.setClipPath(path)
                p.fillRect(rect, g)
                p.restore()
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(_alpha(theme.NP_BORDER, 220), 1.0))
        p.drawPath(path)
        p.end()


class NotchWindow(QWidget):
    """Frameless top-centre overlay window."""

    def __init__(self, app):
        super().__init__(None, Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.Tool
                         | Qt.WindowType.WindowStaysOnTopHint)
        self.app = app
        self.expanded = False
        self._pinned = False
        self._revealed = False
        self._strip = False
        self._hidden_by_rule = False
        self._suppress_hover = False
        self._armed = True          # proximity reveal allowed
        self._hotspot_since: float | None = None
        self._click_through = None
        self._album_hex: str | None = None
        self._album_art: bytes = b""
        self._pill_rotate_index = 0
        self._pill_rotate_ts = time.monotonic()
        self._tabs: dict[str, QWidget] = {}
        self._tab_buttons: dict[str, IconButton] = {}
        self._tab_index: dict[str, int] = {}
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        # Never steal keyboard focus from apps running behind the notch just
        # because the notch was shown/raised by hovering.
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setMouseTracking(True)
        self.setWindowTitle(i18n.t("Rakez Notch"))

        self._open_timer = QTimer(self)
        self._open_timer.setSingleShot(True)
        self._open_timer.timeout.connect(self._hover_open)
        self._close_timer = QTimer(self)
        self._close_timer.setSingleShot(True)
        self._close_timer.timeout.connect(self._hover_close)
        # Grace period before the revealed bar hides again once the cursor
        # moves away from the top-centre hotspot.
        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self._auto_hide)
        # Cheap global cursor poll: in hidden mode the window is fully
        # transparent and click-through, so it cannot rely on mouse events.
        self._proximity_timer = QTimer(self)
        self._proximity_timer.setInterval(60)
        self._proximity_timer.timeout.connect(self._poll_proximity)
        if getattr(app, "_enable_timers", True):
            self._proximity_timer.start()

        self._build()
        key = str(self.app.cfg.get("last_tab") or "music")
        if key in self._tabs:
            self._select_initial(key)
        self.apply_geometry()

    # ------------------------------------------------------------------ UI
    def _select_initial(self, key: str):
        self.stack.setCurrentIndex(self._tab_index[key])
        for k, btn in self._tab_buttons.items():
            btn.set_active(k == key)

    def _build(self):
        # hidden compatibility label used by the strip / legacy tests
        self.title_label = QLabel("Rakez Notch", self)
        self.title_label.setFixedSize(0, 0)
        self.title_label.hide()

        self.bar = RestingBar(self)
        self.bar.clicked.connect(self.toggle)

        self.shell = CardShell(self, self)
        shell_lay = QVBoxLayout(self.shell)
        shell_lay.setContentsMargins(0, 0, 0, 0)
        shell_lay.setSpacing(0)

        # -- icon toolbar --
        self.toolbar = QWidget(self.shell)
        self.toolbar.setObjectName("npToolbar")
        self.toolbar.setFixedHeight(TOOLBAR_HEIGHT)
        tb = QHBoxLayout(self.toolbar)
        tb.setContentsMargins(0, 7, 0, 0)
        tb.setSpacing(1)
        tb.addStretch(1)
        for key, label_text, _cls in TAB_SPECS:
            btn = IconButton(TAB_ICONS.get(key, "grid"), i18n.t(label_text),
                             btn_size=(24, 30), icon_size=17)
            btn.clicked.connect(lambda _=False, k=key: self.select_tab(k))
            self._tab_buttons[key] = btn
            tb.addWidget(btn)
        tb.addWidget(ToolbarSeparator())
        self.gear_btn = IconButton("gear", i18n.t("Settings"), btn_size=(24, 30),
                                   icon_size=17)
        self.gear_btn.clicked.connect(self._open_settings)
        tb.addWidget(self.gear_btn)
        tb.addStretch(1)
        shell_lay.addWidget(self.toolbar)

        # -- expanded body --
        self.body = QWidget(self.shell)
        self.body.setObjectName("npBody")
        body_lay = QVBoxLayout(self.body)
        body_lay.setContentsMargins(0, 0, 0, 0)
        body_lay.setSpacing(0)
        self.stack = QStackedWidget()
        self.stack.setObjectName("npStack")
        for index, (key, _label, cls) in enumerate(TAB_SPECS):
            tab = cls(self.app)
            self._tabs[key] = tab
            self._tab_index[key] = index
            self.stack.addWidget(tab)
        body_lay.addWidget(self.stack)
        shell_lay.addWidget(self.body, 1)

        self.bar.raise_()
        self.shell.hide()
        self.body.hide()
        self.bar.hide()

    def _open_settings(self):
        try:
            self.app.open_settings()
        except Exception:
            pass

    def _tab_enabled(self, key: str) -> bool:
        cfg = self.app.cfg
        if key == "notifications":
            return bool(cfg.get("notifications_tab_enabled", True))
        if key == "shelf":
            return bool(cfg.get("files_tab_enabled", True))
        if key == "clipboard":
            return bool(cfg.get("clipboard_tab_enabled", True))
        if key == "call":
            return bool(cfg.get("call_tab_enabled", True))
        return True

    # -------------------------------------------------------------- state
    def current_tab_key(self) -> str:
        index = self.stack.currentIndex()
        for key, idx in self._tab_index.items():
            if idx == index:
                return key
        return "music"

    def current_tab(self):
        return self._tabs.get(self.current_tab_key())

    def select_tab(self, key: str):
        key = TAB_ALIASES.get(key, key)
        if key == "settings":
            self._open_settings()
            return
        if key not in self._tabs:
            return
        if not self._tab_enabled(key):
            key = "music"
        self.stack.setCurrentIndex(self._tab_index[key])
        for k, btn in self._tab_buttons.items():
            btn.set_active(k == key)
        try:
            self.app.cfg["last_tab"] = key
        except Exception:
            pass
        tab = self._tabs[key]
        try:
            tab.on_show()
        except Exception:
            try:
                tab.refresh()
            except Exception:
                pass
        if self.expanded:
            self.apply_geometry()
        self.refresh_bar()

    def _preferred_open_key(self) -> str:
        cfg = self.app.cfg
        mode = cfg.get("open_tab", "last")
        if mode == "music":
            media = self.app.last_media or {}
            key = "music" if media.get("title") else "widgets"
        else:
            key = str(cfg.get("last_tab") or "music")
            if key == "settings" or key not in self._tabs:
                key = "music"
        if not self._tab_enabled(key):
            key = "music"
        return key

    def expand(self, pin: bool = False):
        if self._hidden_by_rule:
            return
        self._open_timer.stop()
        self._close_timer.stop()
        self._hide_timer.stop()
        was_expanded = self.expanded
        self.expanded = True
        self._pinned = bool(pin)
        self._revealed = True
        self.bar.show()
        self.body.show()
        if not was_expanded:
            key = self._preferred_open_key()
            if key in self._tabs and key != self.current_tab_key():
                self.select_tab(key)
        self.apply_geometry()
        self.refresh_bar()
        tab = self.current_tab()
        if tab is not None:
            try:
                tab.on_show()
            except Exception:
                try:
                    tab.refresh()
                except Exception:
                    pass
        self.raise_()

    def collapse(self):
        self._open_timer.stop()
        self._close_timer.stop()
        self._hide_timer.stop()
        self._hotspot_since = None
        self.expanded = False
        self._pinned = False
        self.body.hide()
        if self.app.cfg.get("hidden_until_hover") and not self._strip:
            self._revealed = False
            # Stay hidden while the cursor is still on the notch (e.g. after
            # clicking the bar / Hide); require it to leave the hotspot first.
            self._armed = False
        self.apply_geometry()
        self.refresh_bar()

    def toggle(self):
        if self.expanded:
            self.collapse()
        else:
            self.expand(pin=True)

    # ----------------------------------------------------------- geometry
    def _is_hidden_mode(self) -> bool:
        return (not self.expanded and not self._strip
                and not self._hidden_by_rule
                and bool(self.app.cfg.get("hidden_until_hover"))
                and not self._revealed)

    def _window_width(self) -> int:
        return max(520, int(self.app.cfg.get("expanded_width", 678) or 678))

    def _anchor_x(self, width: int, geo) -> int:
        cfg = self.app.cfg
        pos = str(cfg.get("position") or "center")
        margin = int(cfg.get("edge_margin", 24) or 0)
        if pos == "left":
            x = geo.x() + margin
        elif pos == "right":
            x = geo.x() + geo.width() - width - margin
        else:
            x = geo.x() + (geo.width() - width) // 2
        x += int(cfg.get("x_offset", 0) or 0)
        return max(geo.x(), min(geo.x() + geo.width() - width, x))

    def _window_top(self, geo) -> int:
        island = self.app.cfg.get("style") == "island"
        return geo.y() + (8 if island else 0)

    def _card_height(self, key: str | None = None) -> int:
        key = key or self.current_tab_key()
        return int(TAB_HEIGHTS.get(key, 176))

    def apply_geometry(self):
        app = self.app
        cfg = app.cfg
        screen = QApplication.primaryScreen()
        if screen is None:
            return
        geo = screen.geometry()
        hidden_mode = self._is_hidden_mode()
        win_w = self._window_width()
        top = self._window_top(geo)
        top_gap = max(0, int(cfg.get("top_gap", 6) or 6))
        collapsed_h = max(44, int(cfg.get("collapsed_height", 50) or 50))

        if self.expanded:
            key = self.current_tab_key()
            card_h = self._card_height(key)
            win_h = top_gap + card_h + 12
            x = self._anchor_x(win_w, geo)
            self.setFixedSize(win_w, win_h)
            self.move(x, top)
            self.bar.set_mode("none")
            self.bar.setGeometry(0, 0, win_w, 0)
            self.bar.show()
            self.shell.setProperty("island", "true" if cfg.get("style") == "island" else "false")
            self.shell.set_radius(int(cfg.get("radius", 24) or 24))
            self.shell.set_album_hex(self._album_hex if key == "music" else None)
            self.shell.set_album_artwork(self._album_art if key == "music" else b"")
            self.shell.setGeometry((win_w - CARD_WIDTH) // 2, top_gap, CARD_WIDTH, card_h)
            self.shell.show()
            self.shell.raise_()
            self.body.setFixedHeight(card_h - TOOLBAR_HEIGHT)
            self.body.show()
            self._set_click_through(False)
            self._sync_toolbar()
            return

        if self._strip:
            x = self._anchor_x(win_w, geo)
            self.setFixedSize(win_w, collapsed_h)
            self.move(x, top)
            self.shell.hide()
            self.body.hide()
            self.bar.set_mode("strip")
            self.bar.setGeometry(0, 0, win_w, collapsed_h)
            self.bar.show()
            self.bar.raise_()
            self._set_click_through(False)
            return

        if hidden_mode:
            hotspot_w = min(win_w, max(80, self.HOTSPOT_HALF_WIDTH * 2))
            center = self._anchor_x(win_w, geo) + win_w // 2
            x = center - hotspot_w // 2
            x = max(geo.x(), min(geo.x() + geo.width() - hotspot_w, x))
            self.setFixedSize(hotspot_w, 4)
            self.move(x, top)
            self.bar.set_mode("none")
            self.bar.setGeometry(0, 0, hotspot_w, 4)
            self.shell.hide()
            self.body.hide()
            self.bar.hide()
            self._set_click_through(True)
            return

        # Revealed resting pill / normal collapsed state
        x = self._anchor_x(win_w, geo)
        self.setFixedSize(win_w, collapsed_h)
        self.move(x, top)
        # Keep the shell logically visible (so visibility based code/tests see
        # a live card) but with an empty geometry: the compact pill is painted
        # by the bar on top of it.
        self.shell.setGeometry(0, 0, 0, 0)
        self.shell.show()
        self.shell.lower()
        self.body.hide()
        self.bar.set_mode("resting")
        self.bar.setGeometry(0, 0, win_w, collapsed_h)
        self.bar.show()
        self.bar.raise_()
        self._set_click_through(False)
        self._sync_toolbar()

    def _sync_toolbar(self):
        for key, btn in self._tab_buttons.items():
            btn.setVisible(self._tab_enabled(key))
        key = self.current_tab_key()
        for k, btn in self._tab_buttons.items():
            btn.set_active(k == key)
        self.gear_btn.set_active(False)

    def set_album_color(self, hex_color: str | None, artwork: bytes | None = None):
        self._album_hex = hex_color
        if artwork is not None:
            self._album_art = artwork or b""
        try:
            on_music = self.current_tab_key() == "music"
            self.shell.set_album_hex(hex_color if on_music else None)
            self.shell.set_album_artwork(self._album_art if on_music else b"")
        except Exception:
            pass
        self.bar.update()

    def _set_click_through(self, enabled: bool):
        """Let clicks pass through the invisible hidden-mode hotspot."""
        enabled = bool(enabled)
        if self._click_through == enabled:
            return
        self._click_through = enabled
        if sys.platform != "win32":
            return
        try:
            import ctypes
            from ctypes import wintypes
            hwnd = int(self.winId())
            if not hwnd:
                return
            user32 = ctypes.windll.user32
            ptr = ctypes.c_longlong if ctypes.sizeof(ctypes.c_void_p) == 8 else ctypes.c_long
            get_long = getattr(user32, "GetWindowLongPtrW", None) or user32.GetWindowLongW
            set_long = getattr(user32, "SetWindowLongPtrW", None) or user32.SetWindowLongW
            get_long.argtypes = [wintypes.HWND, ctypes.c_int]
            get_long.restype = ptr
            set_long.argtypes = [wintypes.HWND, ctypes.c_int, ptr]
            set_long.restype = ptr
            gwl_exstyle = -20
            ws_ex_transparent = 0x20
            ws_ex_layered = 0x80000
            style = int(get_long(hwnd, gwl_exstyle))
            if enabled:
                new_style = style | ws_ex_transparent | ws_ex_layered
            else:
                new_style = style & ~ws_ex_transparent
            if new_style != style:
                set_long(hwnd, gwl_exstyle, new_style)
                # SWP_NOSIZE | SWP_NOMOVE | SWP_NOZORDER | SWP_NOACTIVATE | SWP_FRAMECHANGED
                user32.SetWindowPos(hwnd, 0, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0004 | 0x0010 | 0x0020)
        except Exception:
            pass

    def set_always_on_top(self, enabled: bool):
        was_visible = self.isVisible()
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, bool(enabled))
        # Changing window flags can recreate the native window, so re-apply
        # both geometry and the hidden-mode click-through style.
        self._click_through = None
        self.apply_geometry()
        if was_visible:
            self.show()

    # ------------------------------------------------------- environment
    def set_environment(self, hidden: bool = False, strip: bool = False):
        """Apply fullscreen-game strip / per-app hide rules."""
        if hidden:
            if not self._hidden_by_rule:
                self._hidden_by_rule = True
                if self.expanded:
                    self.collapse()
                self.hide()
            return
        if self._hidden_by_rule:
            self._hidden_by_rule = False
            self._armed = True
            self.show()
        if strip != self._strip:
            self._strip = strip
            if strip:
                self.collapse()
                self.show()
            else:
                self.apply_geometry()
                if not self.app.cfg.get("hidden_until_hover") or self.expanded:
                    self.show()
                self.refresh_bar()

    @property
    def in_strip_mode(self) -> bool:
        return self._strip

    # -------------------------------------------------------- hover logic
    # Hidden-mode hotspot: a tiny strip at the very top edge of the screen,
    # directly under the webcam (top centre). The cursor must rest there for
    # a moment before the compact bar appears; hovering the bar expands the
    # panel; leaving the area collapses and hides it again. Keeping the zone
    # this small avoids popping over apps that are open behind the notch.
    HOTSPOT_HALF_WIDTH = 80
    HOTSPOT_DEPTH = 6
    REVEAL_DWELL_MS = 350
    HIDE_GRACE_MS = 700

    def _pointer_pos(self) -> QPoint:
        try:
            return QCursor.pos()
        except Exception:
            return QPoint(-100000, -100000)

    def _proximity_zone(self) -> QRect | None:
        screen = QApplication.primaryScreen()
        if screen is None:
            return None
        geo = screen.geometry()
        cfg = self.app.cfg
        win_w = self._window_width()
        top = self._window_top(geo)
        x = self._anchor_x(win_w, geo)
        half = min(win_w, self.HOTSPOT_HALF_WIDTH * 2) // 2
        center = x + win_w // 2
        left = max(geo.x(), center - half)
        right = min(geo.x() + geo.width(), center + half)
        height = (top - geo.y()) + self.HOTSPOT_DEPTH
        return QRect(left, geo.y(), max(1, right - left), max(1, height))

    def _pointer_near(self) -> bool:
        zone = self._proximity_zone()
        return bool(zone is not None and zone.contains(self._pointer_pos()))

    def _pill_screen_rect(self) -> QRect:
        geo = self.frameGeometry()
        cfg = self.app.cfg
        if self.expanded:
            return geo
        if self._strip:
            return QRect(geo.x(), geo.y(), geo.width(), max(1, geo.height()))
        # Match the painted RestingBar pill exactly (bar-local rect:
        # ((w - pw) / 2, 6, pw, 38)), so resting the cursor on the tiny
        # hotspot above the pill keeps it in its resting state instead of
        # counting as a hover over the pill and opening the card at once.
        pw = self.bar.pill_width()
        x = geo.x() + (geo.width() - pw) // 2
        return QRect(x, geo.y() + 6, pw, 38)

    def _pointer_inside(self) -> bool:
        try:
            return self._pill_screen_rect().contains(self._pointer_pos())
        except Exception:
            return False

    def reveal(self, hold_ms: int = 0):
        """Explicitly show the compact bar (tray menu / API helpers)."""
        if self._hidden_by_rule:
            return
        self._armed = True
        self._hotspot_since = None
        was_hidden = self._is_hidden_mode()
        self._revealed = True
        if was_hidden:
            self.apply_geometry()
        self.show()
        self.raise_()
        if hold_ms > 0:
            self._hide_timer.start(int(hold_ms))

    def _reveal(self):
        if self._hidden_by_rule or self.expanded or self._strip:
            return
        if not self.app.cfg.get("hidden_until_hover"):
            self.show()
            self.raise_()
            return
        if not self._armed:
            return
        self._hotspot_since = None
        self._hide_timer.stop()
        if self._is_hidden_mode():
            self._revealed = True
            self.apply_geometry()
            self.show()
            self.raise_()
        delay = int(self.app.cfg.get("open_delay_ms", 120) or 0)
        self._open_timer.start(max(0, delay))

    def _hide_to_hidden(self):
        if not self.app.cfg.get("hidden_until_hover"):
            return
        if self.expanded or self._strip or self._hidden_by_rule:
            return
        self._open_timer.stop()
        self._hide_timer.stop()
        self._revealed = False
        self._armed = False
        self._hotspot_since = None
        self.apply_geometry()

    def _auto_hide(self):
        if self.expanded or self._strip or self._hidden_by_rule:
            return
        if self._pointer_inside() or self._pointer_near():
            return
        self._hide_to_hidden()

    def _poll_proximity(self):
        if self._hidden_by_rule or self._strip or self.expanded or not self.isVisible():
            return
        if not self.app.cfg.get("hidden_until_hover"):
            return
        try:
            if self.app.has_open_dialog():
                return
        except Exception:
            pass
        near = self._pointer_near()
        if not self._revealed:
            if not self._armed:
                self._hotspot_since = None
                if not near:
                    self._armed = True
                return
            if not near:
                # Passing over the top edge is not enough: the cursor must
                # stop on the hotspot for the dwell time before revealing.
                self._hotspot_since = None
                return
            now = time.monotonic()
            if self._hotspot_since is None:
                self._hotspot_since = now
            if (now - self._hotspot_since) * 1000.0 >= self.REVEAL_DWELL_MS:
                self._reveal()
            return
        # Revealed but still collapsed.
        inside = self._pointer_inside()
        if inside:
            self._hide_timer.stop()
            if not self._open_timer.isActive():
                delay = int(self.app.cfg.get("open_delay_ms", 120) or 0)
                self._open_timer.start(max(0, delay))
        elif near:
            self._hide_timer.stop()
            if self._open_timer.isActive():
                self._open_timer.stop()
        else:
            if self._open_timer.isActive():
                self._open_timer.stop()
            if not self._hide_timer.isActive():
                self._hide_timer.start(self.HIDE_GRACE_MS)

    def enterEvent(self, event):
        super().enterEvent(event)
        if self._suppress_hover or self._hidden_by_rule:
            return
        if not self.expanded:
            if (self.app.cfg.get("hidden_until_hover") and not self._revealed
                    and not self._strip):
                if not self._armed or not self._pointer_near():
                    return
                self._reveal()
                return
            if not self._pointer_inside():
                return
            self._hide_timer.stop()
            delay = int(self.app.cfg.get("open_delay_ms", 120) or 0)
            self._open_timer.start(max(0, delay))

    def leaveEvent(self, event):
        super().leaveEvent(event)
        self._open_timer.stop()
        if (self.expanded and not self._pinned
                and bool(self.app.cfg.get("auto_collapse", True))):
            self._close_timer.start(650)

    def _hover_open(self):
        if self.expanded or self._hidden_by_rule or self._strip:
            return
        if (self.app.cfg.get("hidden_until_hover") and not self._revealed
                and not self._armed):
            return
        if not self._pointer_inside():
            return
        self.expand(pin=False)

    def _hover_close(self):
        if not self.expanded or self._pinned:
            return
        if not self.app.cfg.get("auto_collapse", True):
            return
        try:
            if QApplication.activePopupWidget() is not None:
                return
        except Exception:
            pass
        if self.app.has_open_dialog():
            return
        if self._pointer_inside():
            return
        self.collapse()

    # -------------------------------------------------------------- paint
    def refresh_bar(self):
        app = self.app
        cfg = app.cfg
        if self._strip:
            stats = app.stats or {}
            gpu = stats.get("gpu")
            cpu = stats.get("cpu")
            text = (f"CPU {cpu:.0f}%   " if cpu is not None else "CPU --   ")
            text += (f"GPU {gpu:.0f}%   " if gpu is not None else "GPU --   ")
            text += f"RAM {stats.get('ram', 0.0):.0f}%"
            if stats.get("battery") is not None:
                text += f"   BAT {stats['battery']:.0f}%"
            self.title_label.setText(text)
        else:
            title = ""
            media = app.last_media or {}
            ticker = active_ticker(app.data_dir) if cfg.get("ticker_enabled", True) else None
            if media.get("title"):
                artist = media.get("artist") or ""
                title = f"♪ {media['title']}" + (f" — {artist}" if artist else "")
            elif ticker:
                title = str(ticker.get("text") or "")
            if not title:
                title = i18n.t("Rakez Notch")
            if len(title) > 52:
                title = title[:50] + "…"
            self.title_label.setText(title)
            self.title_label.setToolTip(title)
            # Resting-pill tooltip: full timer and task titles.
            tip_parts: list[str] = []
            try:
                focus_text = self.bar.pill_focus_text()
                if focus_text:
                    tip_parts.append(f"{i18n.t('Focus timer')} · {focus_text}")
                task_text = self.bar.pill_task_text()
                if task_text:
                    tip_parts.append(f"{i18n.t('Current task')}: {task_text}")
            except Exception:
                pass
            self.bar.setToolTip("\n".join(tip_parts))
        self.bar.update()
        try:
            self._sync_toolbar()
        except Exception:
            pass

    def _rotate_pill_task(self, now: float | None = None):
        """Cycle the resting pill through the open tasks every N seconds."""
        try:
            every = max(2, int(self.app.cfg.get("resting_rotate_seconds", 6) or 6))
        except Exception:
            every = 6
        now = time.monotonic() if now is None else float(now)
        if now - self._pill_rotate_ts >= every:
            self._pill_rotate_ts = now
            self._pill_rotate_index = int(self._pill_rotate_index) + 1

    def on_tick(self):
        self._rotate_pill_task()
        self.refresh_bar()
        if self.expanded:
            tab = self.current_tab()
            if tab is not None:
                try:
                    tab.on_tick()
                except Exception:
                    pass

    # ------------------------------------------------------------ helpers
    def retranslate(self):
        self.setWindowTitle(i18n.t("Rakez Notch"))
        for key, label_text, _cls in TAB_SPECS:
            btn = self._tab_buttons.get(key)
            if btn is not None:
                btn.setToolTip(i18n.t(label_text))
        self.gear_btn.setToolTip(i18n.t("Settings"))
        i18n.translate_tree(self)
        for tab in self._tabs.values():
            try:
                tab.refresh()
            except Exception:
                pass
        self.refresh_bar()

    def apply_style(self):
        self.apply_geometry()

    def closeEvent(self, event):
        event.accept()
        self.app.quit_app()


__all__ = ["NotchWindow", "TAB_SPECS", "TAB_HEIGHTS", "CARD_WIDTH"]
