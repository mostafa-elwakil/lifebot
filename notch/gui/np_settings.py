"""NotchPixel-style settings window for Rakez Notch (800x740, 16 pages)."""
from __future__ import annotations

import math
import threading

from PyQt6.QtCore import QPoint, QPointF, QRectF, QSize, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import (QBrush, QColor, QFont, QFontMetrics, QIcon,
                         QLinearGradient, QPainter, QPainterPath, QPen, QPixmap)
from PyQt6.QtWidgets import (QComboBox, QDialog, QFrame, QHBoxLayout, QLabel,
                             QLineEdit, QListWidget, QListWidgetItem,
                             QPlainTextEdit, QPushButton, QScrollArea,
                             QSizePolicy, QSlider, QStackedWidget,
                             QStyledItemDelegate, QVBoxLayout, QWidget)

from .. import APP_NAME, __version__, i18n, system
from ..settings import DEFAULTS, format_app_rules, parse_app_rules
from . import theme
from .np_widgets import (ColorWheel, NPButton, NPCombo, NPSlider, Segmented,
                         ToggleSwitch, draw_icon, icon_pixmap)

PAGES = [
    ("general", "General", "general"),
    ("accessibility", "Accessibility", "accessibility"),
    ("appearance", "Appearance", "appearance"),
    ("island", "Island", "island"),
    ("taskbar", "Taskbar", "taskbar"),
    ("panels", "Panels", "grid"),
    ("widgets", "Widgets", "widgets"),
    ("rakez", "Rakez", "sparkle"),
    ("wallpaper", "Wallpaper", "wallpaper"),
    ("calls", "Calls", "call"),
    ("streaming", "Streaming", "streaming"),
    ("gaming", "Gaming", "gaming"),
    ("ai", "AI agents", "ai"),
    ("tools", "Tools", "tools"),
    ("keys", "Keys", "keys"),
    ("about", "About", "about"),
]


def _font(size: float, weight: int = 400) -> QFont:
    f = QFont()
    f.setFamilies(["Segoe UI Variable", "Segoe UI", "Tahoma"])
    f.setPixelSize(max(7, int(round(size))))
    f.setWeight(QFont.Weight.Bold if weight >= 700 else
                QFont.Weight.DemiBold if weight >= 600 else
                QFont.Weight.Medium if weight >= 500 else QFont.Weight.Normal)
    return f


def _label(text: str = "", size: float = 11.5, weight: int = 400,
           color: str | None = None, parent=None) -> QLabel:
    lbl = QLabel(text, parent)
    px = max(7, int(round(size)))
    w = 700 if weight >= 700 else 600 if weight >= 600 else 500 if weight >= 500 else 400
    lbl.setFont(_font(size, weight))
    lbl.setProperty("npFontPx", px)
    lbl.setProperty("npFontWeight", w)
    theme.label_tone(lbl, color or "text")
    return lbl


def _hline() -> QFrame:
    line = QFrame()
    line.setObjectName("npDivider")
    line.setFixedHeight(1)
    return line


class SidebarDelegate(QStyledItemDelegate):
    """Draws icon + label + the small white dot for the selected page."""

    def sizeHint(self, option, index):
        return QSize(164, 32)

    def paint(self, painter, option, index):
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(option.rect).adjusted(0, 2, 0, -2)
        selected = bool(option.state & __import__("PyQt6.QtWidgets", fromlist=["QStyle"]).QStyle.StateFlag.State_Selected)
        hover = bool(option.state & __import__("PyQt6.QtWidgets", fromlist=["QStyle"]).QStyle.StateFlag.State_MouseOver)
        if selected or hover:
            painter.setPen(Qt.PenStyle.NoPen)
            bg = QColor(theme.NP_ROW_HOVER if selected else theme.NP_ROW)
            bg.setAlpha(230 if selected else 150)
            painter.setBrush(bg)
            painter.drawRoundedRect(rect, 9, 9)
        icon_name = index.data(Qt.ItemDataRole.UserRole + 1) or "grid"
        color = theme.NP_ACCENT if selected else theme.NP_SUB
        draw_icon(painter, icon_name, QRectF(rect.left() + 10, rect.center().y() - 8, 16, 16),
                  color, 1.5)
        f = _font(12, 600 if selected else 500)
        painter.setFont(f)
        painter.setPen(QColor(theme.NP_TEXT if selected else theme.NP_SUB))
        text_rect = QRectF(rect.left() + 36, rect.top(), rect.width() - 52, rect.height())
        painter.drawText(text_rect, int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                         str(index.data(Qt.ItemDataRole.DisplayRole) or ""))
        if selected:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(theme.NP_ACCENT))
            painter.drawEllipse(QPointF(rect.right() - 12, rect.center().y()), 2.2, 2.2)
        painter.restore()


# ---------------------------------------------------------------------------
# Live preview card
# ---------------------------------------------------------------------------
class PreviewCard(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("previewCard")
        self.mode = "open"
        self.setFixedHeight(188)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 10, 18, 10)
        lay.setSpacing(6)
        self.art = QWidget()
        self.art.setFixedHeight(122)
        lay.addWidget(self.art)
        bottom = QHBoxLayout()
        bottom.setSpacing(10)
        self.caption = _label(i18n.t("Live preview. Point at the island, play, skip, scrub."),
                              10.5, 400, "#d0d0dc")
        bottom.addWidget(self.caption, 1)
        self.mode_seg = Segmented([("resting", i18n.t("Resting")), ("open", i18n.t("Open"))],
                                  "open", height=26, font_px=10)
        self.mode_seg.changed.connect(self.set_mode)
        bottom.addWidget(self.mode_seg)
        lay.addLayout(bottom)
        self._progress = 0.34
        self.art.paintEvent = self._paint_art  # type: ignore[assignment]

    def set_mode(self, mode: str):
        self.mode = mode
        try:
            self.mode_seg.set_value(mode)
        except Exception:
            pass
        self.art.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(0.5, 0.5, self.width() - 1.0, self.height() - 1.0)
        path = QPainterPath()
        path.addRoundedRect(rect, 18, 18)
        p.setPen(Qt.PenStyle.NoPen)
        accent = theme.NP_ACCENT
        card, bg = theme.NP_CARD, theme.NP_BG
        g = QLinearGradient(0, 0, self.width(), self.height())
        g.setColorAt(0.0, QColor(theme.mix(card, accent, 0.34)))
        g.setColorAt(0.45, QColor(theme.mix(card, accent, 0.20)))
        g.setColorAt(1.0, QColor(theme.mix(bg, accent, 0.12)))
        p.setBrush(g)
        p.drawPath(path)
        # soft accent glow
        rg = QLinearGradient(self.width() * 0.2, 0, self.width() * 0.8, 0)
        rg.setColorAt(0.0, QColor(255, 255, 255, 0))
        glow = QColor(accent)
        glow.setAlpha(70)
        rg.setColorAt(0.5, glow)
        rg.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.setBrush(rg)
        p.drawRoundedRect(QRectF(self.width() * 0.15, 0, self.width() * 0.7, self.height() * 0.55),
                          30, 30)
        p.setBrush(Qt.BrushStyle.NoBrush)
        border = QColor(theme.NP_BORDER)
        border.setAlpha(200)
        p.setPen(QPen(border, 1))
        p.drawPath(path)
        p.end()
        super().paintEvent(event)

    # -- mini island mock painted inside the art area --
    def _paint_art(self, event):
        p = QPainter(self.art)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = self.art.width(), self.art.height()
        ink = QColor(theme.NP_TEXT)
        sub = QColor(theme.NP_SUB)
        accent = QColor(theme.NP_ACCENT)
        on_accent = QColor(theme.NP_ON_ACCENT)
        pill = QColor(theme.NP_PILL_BG)

        def _a(c: QColor, alpha: int) -> QColor:
            out = QColor(c)
            out.setAlpha(alpha)
            return out

        if self.mode == "resting":
            pw, ph = 206, 44
            r = QRectF((w - pw) / 2, (h - ph) / 2, pw, ph)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(_a(pill, 240))
            p.drawRoundedRect(r, ph / 2, ph / 2)
            ag = QLinearGradient(r.left(), 0, r.right(), 0)
            ag.setColorAt(0.0, _a(QColor(theme.mix(theme.NP_PILL_BG, theme.NP_ACCENT, 0.45)), 190))
            ag.setColorAt(0.6, _a(QColor(theme.mix(theme.NP_PILL_BG, theme.NP_ACCENT, 0.22)), 205))
            ag.setColorAt(1.0, _a(pill, 240))
            p.setBrush(ag)
            p.drawRoundedRect(r.adjusted(1, 1, -1, -1), (ph - 2) / 2, (ph - 2) / 2)
            p.setBrush(QColor(theme.mix(theme.NP_ACCENT, "#e0a25a", 0.35)))
            p.drawRoundedRect(QRectF(r.left() + 7, r.top() + 5, 34, 34), 8, 8)
            p.setPen(on_accent)
            p.setFont(_font(13, 700))
            p.drawText(QRectF(r.left() + 9, r.top() + 11, 30, 20),
                       int(Qt.AlignmentFlag.AlignCenter), "♪")
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(ink)
            for i in range(4):
                p.drawEllipse(QPointF(r.right() - 27 + i * 6, r.center().y()), 1.6, 1.6)
            p.end()
            return
        # open card mock
        cw, ch = 336, 108
        card = QRectF((w - cw) / 2, (h - ch) / 2, cw, ch)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_a(pill, 242))
        p.drawRoundedRect(card, 14, 14)
        # mini toolbar dots
        for i in range(10):
            x = card.left() + 112 + i * 11
            p.setBrush(_a(accent, 230) if i == 0 else _a(sub, 120))
            p.drawEllipse(QPointF(x, card.top() + 12), 1.5, 1.5)
        # album art
        ax, ay, asz = card.left() + 16, card.top() + 28, 40
        ag = QLinearGradient(ax, ay, ax + asz, ay + asz)
        ag.setColorAt(0.0, QColor(theme.mix(theme.NP_ACCENT, "#e2a35c", 0.4)))
        ag.setColorAt(0.5, QColor(theme.mix(theme.NP_ACCENT, theme.NP_PILL_BG, 0.45)))
        ag.setColorAt(1.0, QColor(theme.mix(theme.NP_ACCENT, theme.NP_BG, 0.7)))
        p.setBrush(ag)
        p.drawRoundedRect(QRectF(ax, ay, asz, asz), 8, 8)
        p.setPen(_a(on_accent, 230))
        p.setFont(_font(15, 700))
        p.drawText(QRectF(ax, ay, asz, asz), int(Qt.AlignmentFlag.AlignCenter), "♪")
        # texts
        p.setFont(_font(11.5, 600))
        p.setPen(ink)
        p.drawText(QRectF(ax + asz + 10, ay + 1, 130, 16),
                   int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                   "Lanterns for Tue…")
        p.setFont(_font(9.5, 400))
        p.setPen(sub)
        p.drawText(QRectF(ax + asz + 10, ay + 17, 130, 14),
                   int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                   "Oren Talvik")
        # prev / play / next
        cy = ay + 26
        draw_icon(p, "prev", QRectF(card.right() - 116, cy - 7, 14, 14), theme.NP_TEXT, 1.6)
        p.setBrush(accent)
        p.setPen(Qt.PenStyle.NoPen)
        path = QPainterPath()
        px, py = card.right() - 82, cy
        path.moveTo(px - 5, py - 6)
        path.lineTo(px + 6, py)
        path.lineTo(px - 5, py + 6)
        path.closeSubpath()
        p.drawPath(path)
        draw_icon(p, "next", QRectF(card.right() - 52, cy - 7, 14, 14), theme.NP_TEXT, 1.6)
        # waveform progress
        wy = card.top() + 78
        bars = 46
        bw = 3.0
        start_x = card.left() + 16
        for i in range(bars):
            x = start_x + i * (bw + 1.4)
            amp = 2.0 + 5.0 * abs(math.sin(i * 0.7) * math.cos(i * 0.23))
            if i < int(bars * self._progress):
                p.setBrush(accent)
            else:
                p.setBrush(_a(sub, 110))
            p.drawRoundedRect(QRectF(x, wy - amp / 2, bw, amp), 1.2, 1.2)
        p.setFont(_font(8.5, 500))
        p.setPen(sub)
        p.drawText(QRectF(card.left() + 16, card.bottom() - 20, 40, 12),
                   int(Qt.AlignmentFlag.AlignLeft), "1:12")
        draw_icon(p, "volume", QRectF(card.right() - 148, card.bottom() - 20, 12, 12),
                  theme.NP_SUB, 1.4)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_a(sub, 110))
        p.drawRoundedRect(QRectF(card.right() - 132, card.bottom() - 16, 54, 3), 1.5, 1.5)
        p.setBrush(accent)
        p.drawRoundedRect(QRectF(card.right() - 132, card.bottom() - 16, 34, 3), 1.5, 1.5)
        p.setPen(sub)
        p.setFont(_font(8.5, 500))
        p.drawText(QRectF(card.right() - 74, card.bottom() - 20, 58, 12),
                   int(Qt.AlignmentFlag.AlignRight), "3:48")
        p.end()


# ---------------------------------------------------------------------------
# One settings page (rows + searchable text)
# ---------------------------------------------------------------------------
class Page(QWidget):
    def __init__(self, win: "SettingsWindow", key: str):
        super().__init__()
        self.win = win
        self.key = key
        self.texts: list[str] = []
        self.root = QVBoxLayout(self)
        self.root.setContentsMargins(0, 0, 6, 28)
        self.root.setSpacing(0)

    # -- building blocks --
    def section(self, title: str):
        lbl = _label(i18n.t(title).upper(), 9, 700, "dim")
        spacing = "" if i18n.get_language() == "ar" else "letter-spacing: 1.2px;"
        theme.label_tone(lbl, "dim", spacing)
        wrap = QWidget()
        wl = QVBoxLayout(wrap)
        wl.setContentsMargins(0, 16, 0, 2)
        wl.addWidget(lbl)
        self.root.addWidget(wrap)
        self.texts.append(title)

    def row(self, title: str, desc: str, control: QWidget | None = None):
        frame = QFrame()
        frame.setObjectName("npRow")
        lay = QHBoxLayout(frame)
        lay.setContentsMargins(0, 10, 0, 10)
        lay.setSpacing(16)
        left = QVBoxLayout()
        left.setSpacing(2)
        t = _label(title, 12.5, 600)
        t.setObjectName("npRowTitle")
        left.addWidget(t)
        if desc:
            d = _label(desc, 10.5, 400, theme.NP_SUB)
            d.setObjectName("npRowDesc")
            d.setWordWrap(True)
            d.setMaximumWidth(450)
            left.addWidget(d)
        lay.addLayout(left, 1)
        if control is not None:
            lay.addWidget(control, 0, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.root.addWidget(frame)
        self.root.addWidget(_hline())
        self.texts.extend([title, desc or ""])
        return frame

    def _add_control(self, key: str, control: QWidget):
        self.win.controls[key] = control

    def toggle_row(self, key: str, title: str, desc: str = ""):
        sw = ToggleSwitch(bool(self.win._get(key)))
        sw.toggled.connect(lambda checked: self.win._set(key, bool(checked)))
        self._add_control(key, sw)
        self.row(title, desc, sw)
        return sw

    def combo_row(self, key: str, title: str, desc: str, options):
        combo = NPCombo()
        combo.setFixedHeight(30)
        combo.setMinimumWidth(150)
        for value, text in options:
            combo.addItem(text, value)
        current = self.win._get(key)
        idx = combo.findData(current)
        if idx >= 0:
            combo.setCurrentIndex(idx)
        combo.currentIndexChanged.connect(
            lambda _i, c=combo, k=key: self.win._set(k, c.currentData()))
        self._add_control(key, combo)
        self.row(title, desc, combo)
        return combo

    def segment_row(self, key: str, title: str, desc: str, options):
        current = str(self.win._get(key))
        seg = Segmented(options, current, height=28, font_px=10)
        seg.changed.connect(lambda value, k=key: self.win._set(k, value))
        self._add_control(key, seg)
        self.row(title, desc, seg)
        return seg

    def slider_row(self, key: str, title: str, desc: str, lo: int, hi: int,
                   suffix: str = "", scale: float = 1.0, is_float: bool = False):
        box = QWidget()
        box.setFixedWidth(260)
        lay = QHBoxLayout(box)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)
        slider = NPSlider()
        slider.setRange(lo, hi)
        val_label = _label("", 11, 600, theme.NP_SUB)
        val_label.setFixedWidth(50)
        val_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        def fmt(v: int) -> str:
            if key == "opacity":
                return f"{int(v)}%"
            num = v / scale if is_float else v
            text = f"{num:g}" if is_float else str(int(num))
            return f"{text}{suffix}"

        cur = self.win._get(key)
        try:
            cur_v = int(round(float(cur) * scale)) if cur is not None else lo
        except (TypeError, ValueError):
            cur_v = lo
        slider.blockSignals(True)
        slider.setValue(max(lo, min(hi, cur_v)))
        slider.blockSignals(False)
        val_label.setText(fmt(slider.value()))

        def on_change(v: int):
            val_label.setText(fmt(v))
            value = (v / scale) if is_float else int(v)
            if key in ("run_at_startup",):
                return
            self.win._set_debounced(key, value)

        slider.valueChanged.connect(on_change)
        slider.sliderReleased.connect(self.win.flush_pending)
        lay.addWidget(slider, 1)
        lay.addWidget(val_label)
        self._add_control(key, slider)
        self.row(title, desc, box)
        return slider

    def text_row(self, key: str, title: str, desc: str = "", placeholder: str = "",
                 numeric: bool = False):
        edit = QLineEdit()
        edit.setObjectName("npInput")
        edit.setFixedHeight(30)
        edit.setFixedWidth(230)
        edit.setPlaceholderText(placeholder)
        cur = self.win._get(key)
        edit.setText("" if cur is None else str(cur))
        def commit():
            text = edit.text().strip()
            if numeric:
                try:
                    self.win._set(key, int(text))
                except ValueError:
                    pass
            else:
                self.win._set(key, text)
        edit.editingFinished.connect(commit)
        self._add_control(key, edit)
        self.row(title, desc, edit)
        return edit

    def file_row(self, key: str, title: str, desc: str = ""):
        box = QWidget()
        lay = QHBoxLayout(box)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)
        edit = QLineEdit(str(self.win._get(key) or ""))
        edit.setObjectName("npInput")
        edit.setFixedHeight(30)
        edit.setFixedWidth(180)
        edit.editingFinished.connect(lambda: self.win._set(key, edit.text().strip()))
        browse = NPButton(i18n.t("Browse"), role="darkPill", height=30)
        def pick():
            from PyQt6.QtWidgets import QFileDialog
            path, _ = QFileDialog.getOpenFileName(None, title, "",
                                                  "Videos (*.mp4 *.webm *.mov *.mkv);;All files (*.*)")
            if path:
                edit.setText(path)
                self.win._set(key, path)
        browse.clicked.connect(pick)
        lay.addWidget(edit)
        lay.addWidget(browse)
        self._add_control(key, edit)
        self.row(title, desc, box)
        return edit

    def button_row(self, title: str, desc: str, buttons):
        box = QWidget()
        lay = QHBoxLayout(box)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)
        for label_text, cb, role in buttons:
            btn = NPButton(label_text, role=role, height=30)
            btn.clicked.connect(cb)
            lay.addWidget(btn)
        self.row(title, desc, box)
        return box

    def note(self, text: str, color: str | None = None):
        lbl = _label(text, 11, 400, color or theme.NP_SUB)
        lbl.setWordWrap(True)
        lbl.setContentsMargins(0, 8, 0, 8)
        self.root.addWidget(lbl)
        self.texts.append(text)
        return lbl

    def finish(self):
        self.root.addStretch(1)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)


# ---------------------------------------------------------------------------
# Settings window
# ---------------------------------------------------------------------------
class SettingsWindow(QDialog):
    def __init__(self, app, parent=None):
        super().__init__(parent, Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.app = app
        self.setWindowTitle(i18n.t("Rakez Notch settings"))
        self.setObjectName("dialogRoot")
        self.resize(800, 740)
        self.setMinimumSize(760, 620)
        self.controls: dict[str, QWidget] = {}
        self._pending: dict = {}
        self._apply_timer = QTimer(self)
        self._apply_timer.setSingleShot(True)
        self._apply_timer.setInterval(220)
        self._apply_timer.timeout.connect(self.flush_pending)
        self.pages: dict[str, Page] = {}
        self._drag_pos: QPoint | None = None
        self._build()
        self._build_pages()
        self.select_page("general")
        self.apply_theme()

    def apply_theme(self):
        """Recolour the window (dialogs do not inherit app QSS once styled)."""
        try:
            name = self.app.effective_theme() if hasattr(self.app, "effective_theme") else theme.active_name()
            style = str(self.app.cfg.get("style", "island") if hasattr(self.app, "cfg") else "island")
            self.setStyleSheet(theme.build_stylesheet(name, 1.0, 24, style=style))
        except Exception:
            pass
        theme.apply_to_tree(self)
        try:
            self.list.viewport().update()
            self.preview.update()
            self.preview.art.update()
        except Exception:
            pass

    # -- chrome --
    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        title = QWidget()
        title.setFixedHeight(38)
        tl = QHBoxLayout(title)
        tl.setContentsMargins(14, 0, 10, 0)
        tl.setSpacing(8)
        icon = QLabel()
        icon.setProperty("npIconName", "sparkle")
        icon.setProperty("npIconSize", 15)
        icon.setProperty("npIconTone", "accent")
        icon.setPixmap(icon_pixmap("sparkle", 15, theme.NP_ACCENT))
        icon.setFixedSize(18, 18)
        tl.addWidget(icon)
        tl.addWidget(_label(APP_NAME, 12, 600))
        tl.addWidget(_label(f"v{__version__}", 10, 400, "dim"))
        tl.addStretch(1)
        self.close_btn = QPushButton()
        self.close_btn.setObjectName("bare")
        self.close_btn.setFixedSize(28, 28)
        self.close_btn.setProperty("npIconName", "close")
        self.close_btn.setProperty("npIconSize", 15)
        self.close_btn.setProperty("npIconTone", "sub")
        self.close_btn.setIcon(QIcon(icon_pixmap("close", 15, theme.NP_SUB)))
        self.close_btn.setIconSize(QSize(15, 15))
        self.close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.close_btn.clicked.connect(self.close)
        tl.addWidget(self.close_btn)
        title.installEventFilter(self)
        self._title_bar = title
        root.addWidget(title)

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        root.addLayout(body, 1)

        # sidebar
        side = QWidget()
        side.setObjectName("settingsSide")
        side.setFixedWidth(196)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(14, 4, 10, 12)
        sl.setSpacing(8)
        search_wrap = QWidget()
        search_wrap.setFixedHeight(32)
        self.search_edit = QLineEdit(search_wrap)
        self.search_edit.setObjectName("npSearch")
        self.search_edit.setPlaceholderText(i18n.t("Search settings"))
        self.search_edit.setGeometry(0, 0, 172, 32)
        self.search_edit.textChanged.connect(self._filter_pages)
        search_icon = QLabel(search_wrap)
        search_icon.setProperty("npIconName", "search")
        search_icon.setProperty("npIconSize", 13)
        search_icon.setProperty("npIconTone", "dim")
        search_icon.setPixmap(icon_pixmap("search", 13, theme.NP_DIM))
        search_icon.setGeometry(10, 9, 14, 14)
        search_icon.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        sl.addWidget(search_wrap)
        self.list = QListWidget()
        self.list.setObjectName("settingsList")
        self.list.setItemDelegate(SidebarDelegate(self.list))
        self.list.setMouseTracking(True)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.list.setFrameShape(QFrame.Shape.NoFrame)
        self.list.setSpacing(0)
        self.list.currentRowChanged.connect(self._on_row_changed)
        sl.addWidget(self.list, 1)
        body.addWidget(side)

        # right side: preview + page stack
        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(0)
        body.addLayout(right, 1)
        self.preview = PreviewCard()
        right.addSpacing(2)
        preview_wrap = QWidget()
        pwl = QVBoxLayout(preview_wrap)
        pwl.setContentsMargins(22, 6, 22, 6)
        pwl.addWidget(self.preview)
        right.addWidget(preview_wrap)

        self.page_stack = QStackedWidget()
        right.addWidget(self.page_stack, 1)

    # -- pages --
    def _scroll_page(self, page: Page) -> QScrollArea:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: 0px; }")
        host = QWidget()
        host.setObjectName("npSettingsHost")
        host.setStyleSheet("QWidget#npSettingsHost { background: transparent; }")
        hl = QVBoxLayout(host)
        hl.setContentsMargins(22, 2, 18, 0)
        hl.setSpacing(0)
        kicker = _label(i18n.t("SETTINGS"), 9, 700, "dim")
        spacing = "" if i18n.get_language() == "ar" else "letter-spacing: 1.5px;"
        theme.label_tone(kicker, "dim", spacing)
        title_text = next((t for k, t, _i in PAGES if k == page.key), page.key.title())
        title = _label(i18n.t(title_text), 28, 700)
        hl.addWidget(kicker)
        hl.addWidget(title)
        hl.addSpacing(4)
        hl.addWidget(page)
        scroll.setWidget(host)
        return scroll

    def _new_page(self, key: str) -> Page:
        page = Page(self, key)
        self.pages[key] = page
        return page

    def _build_pages(self):
        builders = {
            "general": self._page_general,
            "accessibility": self._page_accessibility,
            "appearance": self._page_appearance,
            "island": self._page_island,
            "taskbar": self._page_taskbar,
            "panels": self._page_panels,
            "widgets": self._page_widgets,
            "rakez": self._page_rakez,
            "wallpaper": self._page_wallpaper,
            "calls": self._page_calls,
            "streaming": self._page_streaming,
            "gaming": self._page_gaming,
            "ai": self._page_ai,
            "tools": self._page_tools,
            "keys": self._page_keys,
            "about": self._page_about,
        }
        for key, title_text, icon_name in PAGES:
            page = self._new_page(key)
            builders[key](page)
            page.finish()
            item = QListWidgetItem(i18n.t(title_text))
            item.setData(Qt.ItemDataRole.UserRole, key)
            item.setData(Qt.ItemDataRole.UserRole + 1, icon_name)
            item.setToolTip(title_text)
            self.list.addItem(item)
            self.page_stack.addWidget(self._scroll_page(page))

    def _page_general(self, page: Page):
        page.combo_row("language", i18n.t("Language"),
                       i18n.t("The language used across the island and this window."),
                       [("en", "English"), ("ar", "العربية")])
        page.toggle_row("run_at_startup", i18n.t("Run at startup"),
                        i18n.t("Start Rakez Notch automatically when you sign in to Windows."))
        page.toggle_row("slim_under_maximized", i18n.t("Slim strip under maximized windows"),
                        i18n.t("Fold the island into a thin strip when the active window is maximized."))
        page.button_row(i18n.t("Rules for one app"),
                        i18n.t("Hide the island or change its theme for a specific program."),
                        [(i18n.t("Open"), self._open_rules_dialog, "soft")])
        page.section("OPENING")
        page.segment_row("open_tab", i18n.t("When the island opens"),
                         i18n.t("Last tab opens the card on the tab you were on when it closed, "
                               "even after a restart. Music always opens on the music card, or on "
                               "the widgets while nothing is playing. A tab you have turned off is skipped."),
                         [("last", i18n.t("Last tab")), ("music", i18n.t("Music"))])
        page.toggle_row("software_render", i18n.t("Draw with the processor"),
                        i18n.t("Use software rendering if the island flickers on your graphics driver."))

    def _page_accessibility(self, page: Page):
        page.section("READING")
        page.combo_row("text_size", i18n.t("Text size"),
                       i18n.t("Scale the text inside the island and this window."),
                       [("system", i18n.t("Same as Windows")), ("100", "100%"),
                        ("110", "110%"), ("125", "125%"), ("150", "150%")])
        page.toggle_row("higher_contrast", i18n.t("Higher contrast text"),
                        i18n.t("Brighten secondary text for better readability."))
        page.section("MOTION AND TIMING")
        page.toggle_row("reduce_motion", i18n.t("Reduce motion"),
                        i18n.t("Turn off sliding, fading and pulsing animations."))
        page.slider_row("open_delay_ms", i18n.t("Open delay"),
                        i18n.t("How long the pointer rests on the island before the card opens."),
                        0, 600, suffix=" ms")

    def _page_appearance(self, page: Page):
        page.combo_row("theme", i18n.t("Theme"),
                       i18n.t("Colour palette used across the island, taskbar, popups and this window."),
                       [("black", i18n.t("Black")), ("glass", i18n.t("Liquid glass")),
                        ("graphite", i18n.t("Graphite")), ("ocean", i18n.t("Ocean")),
                        ("rose", i18n.t("Rose")), ("sand", i18n.t("Sand"))])
        page.segment_row("style", i18n.t("Shape"),
                         i18n.t("Island floats slightly below the top edge; Notch sits flush with it."),
                         [("notch", i18n.t("Notch")), ("island", i18n.t("Island"))])
        page.slider_row("top_gap", i18n.t("Distance from top"),
                        i18n.t("Gap between the top of the screen and the island."),
                        0, 24, suffix=" px")
        page.combo_row("resting_show", i18n.t("When resting show"),
                       i18n.t("What the compact pill shows while nothing is open."),
                       [("nothing", i18n.t("Nothing, just the island")),
                        ("media", i18n.t("Now playing")), ("clock", i18n.t("Clock"))])
        page.segment_row("pet", i18n.t("Pet"),
                         i18n.t("A tiny companion that lives beside the resting island."),
                         [("none", i18n.t("None")), ("cat", i18n.t("Cat")),
                          ("dog", i18n.t("Dog")), ("bunny", i18n.t("Bunny"))])
        page.slider_row("opacity", i18n.t("Opacity"),
                        i18n.t("How opaque the island card is."),
                        55, 100, suffix="%", scale=100.0, is_float=True)

    def _page_island(self, page: Page):
        page.segment_row("position", i18n.t("Position"),
                         i18n.t("Where the island is anchored on the primary display."),
                         [("left", i18n.t("Left")), ("center", i18n.t("Center")),
                          ("right", i18n.t("Right"))])
        page.slider_row("edge_margin", i18n.t("Edge margin"),
                        i18n.t("Distance from the screen edge when positioned left or right."),
                        0, 80, suffix=" px")
        page.slider_row("side_height", i18n.t("Height on the side"),
                        i18n.t("Relative height of the island when it sits on a side edge."),
                        20, 80, suffix="%")
        page.slider_row("x_offset", i18n.t("Horizontal offset"),
                        i18n.t("Fine-tune the horizontal position of the island."),
                        -400, 400, suffix=" px")
        page.toggle_row("always_on_top", i18n.t("Always on top"),
                        i18n.t("Keep the island above other windows."))
        page.toggle_row("hidden_until_hover", i18n.t("Hidden until hover"),
                        i18n.t("Keep only a tiny hotspot at the top edge. Rest the pointer there to reveal the island."))

    def _page_taskbar(self, page: Page):
        page.toggle_row("taskbar_enabled", i18n.t("Custom taskbar"),
                        i18n.t("Replace the Windows taskbar with the Rakez Notch taskbar."))
        page.toggle_row("hide_windows_taskbar", i18n.t("Hide the Windows taskbar"),
                        i18n.t("Hide the native Windows taskbar while the custom one is active."))
        page.section("LAYOUT")
        page.segment_row("taskbar_style", i18n.t("Taskbar style"),
                         i18n.t("Shape of the custom taskbar."),
                         [("notch", i18n.t("Notch")), ("island", i18n.t("Island"))])
        page.segment_row("taskbar_position", i18n.t("Position"),
                         i18n.t("Screen edge used by the custom taskbar."),
                         [("bottom", i18n.t("Bottom")), ("left", i18n.t("Left")),
                          ("right", i18n.t("Right"))])
        page.combo_row("taskbar_apps_mode", i18n.t("Apps"),
                       i18n.t("Which apps are listed on the custom taskbar."),
                       [("windows", i18n.t("Windows apps")), ("own", i18n.t("Pinned apps only")),
                        ("all", i18n.t("All apps"))])
        page.toggle_row("taskbar_show_music", i18n.t("Show now playing"),
                        i18n.t("Show the current track on the taskbar."))
        page.toggle_row("taskbar_show_timer", i18n.t("Show focus timer"),
                        i18n.t("Show the running focus timer on the taskbar."))

    def _page_panels(self, page: Page):
        page.toggle_row("notifications_tab_enabled", i18n.t("Notifications tab"),
                        i18n.t("Show the bell tab in the island toolbar."))
        page.toggle_row("notifications_enabled", i18n.t("Notifications"),
                        i18n.t("Show toasts and notifications when apps or Rakez report something."))
        page.toggle_row("mirror_notifications", i18n.t("Mirror Windows notifications"),
                        i18n.t("Also list notifications raised by Windows apps."))
        page.slider_row("notification_seconds", i18n.t("Notification timeout"),
                        i18n.t("How long a notification toast stays on screen."),
                        2, 15, suffix=" s")
        page.section("TABS")
        page.toggle_row("files_tab_enabled", i18n.t("Files tab"),
                        i18n.t("Show the shelf tab for files waiting to be used."))
        page.toggle_row("clipboard_tab_enabled", i18n.t("Clipboard tab"),
                        i18n.t("Show the clipboard history tab."))
        page.toggle_row("ticker_enabled", i18n.t("Ticker"),
                        i18n.t("Show ticker messages in the resting island."))

    def _page_widgets(self, page: Page):
        page.toggle_row("show_widgets_timer", i18n.t("Focus timer"),
                        i18n.t("Show the focus timer in the widgets tab."))
        page.toggle_row("show_widgets_weather", i18n.t("Weather"),
                        i18n.t("Show the weather tile in the widgets tab."))
        page.toggle_row("show_widgets_stats", i18n.t("System stats"),
                        i18n.t("Show CPU, GPU, RAM and network usage in the widgets tab."))
        page.section("DESKTOP DAY CLOCK")
        page.toggle_row("desktop_day_clock", i18n.t("Desktop day clock"),
                        i18n.t("Put a large clock on the desktop wallpaper."))
        page.slider_row("day_clock_size", i18n.t("Clock size"),
                        i18n.t("Size of the desktop day clock."),
                        50, 150, suffix="%")
        page.combo_row("day_clock_style", i18n.t("Clock style"),
                       i18n.t("Typeface and layout of the desktop clock."),
                       [("classic", "Classic"), ("big", "Big"), ("stacked", "Stacked"),
                        ("outline", "Outline"), ("mono", "Mono")])
        wheel = ColorWheel(str(self._get("day_clock_color") or "#ffffff"), 112)
        wheel.colorChanged.connect(lambda c: self._set_debounced("day_clock_color", c))
        page.row(i18n.t("Colour"), i18n.t("Colour of the desktop day clock."), wheel)
        page.section("WEATHER")
        page.text_row("weather_city", i18n.t("City"),
                      i18n.t("City used for the weather tile and resting island."),
                      placeholder="e.g. Cairo")
        page.segment_row("weather_units", i18n.t("Units"),
                         i18n.t("Temperature unit."),
                         [("c", "°C"), ("f", "°F")])

    def _page_rakez(self, page: Page):
        page.section("IN THE ISLAND")
        page.toggle_row("resting_show_focus", i18n.t("Show focus timer in the resting pill"),
                        i18n.t("Display the running countdown inside the compact pill."))
        page.toggle_row("resting_show_task", i18n.t("Show current task in the resting pill"),
                        i18n.t("Show the current task inside the compact pill and rotate through open tasks."))
        page.slider_row("resting_rotate_seconds", i18n.t("Task rotation interval"),
                        i18n.t("How long each task stays on the resting pill before switching."),
                        2, 30, suffix=" s")
        page.note(i18n.t("Tip: hover the island and pick the sparkle tab for tasks, projects, "
                         "focus, coach, stats, reminders and sync."))
        page.section("FOCUS TIMER")
        page.slider_row("focus_min", i18n.t("Focus session length"),
                        i18n.t("Length of one focus session in minutes."), 1, 180, suffix=" min")
        page.slider_row("short_break_min", i18n.t("Short break"),
                        i18n.t("Length of a short break in minutes."), 1, 60, suffix=" min")
        page.slider_row("long_break_min", i18n.t("Long break"),
                        i18n.t("Length of a long break in minutes."), 1, 120, suffix=" min")
        page.slider_row("long_break_every", i18n.t("Long break every"),
                        i18n.t("Number of focus sessions before a long break."), 1, 12)
        page.section("HERMES COACH (GEMINI)")
        self._rakez_text_row(page, "gemini_key", i18n.t("Gemini API key"),
                             i18n.t("Powers the Hermes coach (morning plan, daily review and "
                                    "getting unstuck). Stored locally in Rakez settings."),
                             placeholder=i18n.t("Paste your Gemini API key"), secret=True)
        page.section("SYNC & INTEGRATIONS")
        self._rakez_toggle_row(page, "auto_sync", i18n.t("Auto-sync tasks"),
                               i18n.t("Push and pull tasks with the integrations below when "
                                      "tasks change."))
        self._rakez_text_row(page, "joplin_base", i18n.t("Joplin base URL"),
                             i18n.t("Address of your Joplin Web Clipper service."),
                             placeholder="http://127.0.0.1:41184")
        self._rakez_text_row(page, "joplin_token", i18n.t("Joplin token"),
                             i18n.t("Joplin Web Clipper token."), secret=True)
        self._rakez_text_row(page, "joplin_folder", i18n.t("Joplin folder"),
                             i18n.t("Folder used for synced tasks."),
                             placeholder="Projects/Lifebot/Tasks")
        self._rakez_text_row(page, "joplin_tags", i18n.t("Joplin tags"),
                             i18n.t("Comma separated tags for synced notes."),
                             placeholder="task,lifebot")
        self._rakez_text_row(page, "notion_token", i18n.t("Notion token"),
                             i18n.t("Notion integration token."), secret=True)
        self._rakez_text_row(page, "notion_database_id", i18n.t("Notion database"),
                             i18n.t("Database id that receives synced tasks."))
        self._rakez_text_row(page, "google_client_id", i18n.t("Google client id"),
                             i18n.t("OAuth client id for Google Tasks."))
        self._rakez_text_row(page, "google_client_secret", i18n.t("Google client secret"),
                             i18n.t("OAuth client secret for Google Tasks."), secret=True)
        self._rakez_text_row(page, "telegram_token", i18n.t("Telegram bot token"),
                             i18n.t("Bot token used for reports and remote task management."),
                             secret=True)
        self._rakez_text_row(page, "telegram_chat_id", i18n.t("Telegram chat id"),
                             i18n.t("Chat that receives Telegram reports."))
        self._rakez_status = _label("", 10.5, 400, "sub")
        self._rakez_status.setWordWrap(True)
        self._rakez_status.setContentsMargins(0, 10, 0, 4)
        page.root.addWidget(self._rakez_status)
        page.texts.append(i18n.t("Integration status"))
        self._refresh_rakez_status()
        page.button_row(i18n.t("Integrations"),
                        i18n.t("Run the configured integrations once, open the full "
                               "dashboard or jump to the data folder."),
                        [(i18n.t("Sync now"), self._rakez_sync_now, "whitePill"),
                         (i18n.t("Open dashboard"), lambda: self.app.open_dashboard(), "soft"),
                         (i18n.t("Data folder"), self._open_data_folder, "soft")])

    def _rakez_get(self, key: str, default=None):
        try:
            return self.app.bridge.app_settings().get(key, default)
        except Exception:
            return default

    def _rakez_set(self, key: str, value):
        try:
            self.app.bridge.update_app_settings({key: value})
        except Exception:
            pass
        self._refresh_rakez_status()
        return value

    def _rakez_text_row(self, page: Page, key: str, title: str, desc: str = "",
                        placeholder: str = "", secret: bool = False):
        edit = QLineEdit()
        edit.setObjectName("npInput")
        edit.setFixedHeight(30)
        edit.setFixedWidth(230)
        if secret:
            edit.setEchoMode(QLineEdit.EchoMode.Password)
        edit.setPlaceholderText(placeholder)
        edit.setText(str(self._rakez_get(key, "") or ""))
        edit.editingFinished.connect(
            lambda k=key, e=edit: self._rakez_set(k, e.text().strip()))
        self.controls["rkz_" + key] = edit
        page.row(title, desc, edit)
        return edit

    def _rakez_toggle_row(self, page: Page, key: str, title: str, desc: str = ""):
        sw = ToggleSwitch(bool(self._rakez_get(key, False)))
        sw.toggled.connect(lambda checked, k=key: self._rakez_set(k, bool(checked)))
        self.controls["rkz_" + key] = sw
        page.row(title, desc, sw)
        return sw

    def _rakez_status_text(self) -> str:
        try:
            statuses = self.app.bridge.integration_status()
        except Exception:
            statuses = []
        if not statuses:
            return ""
        labels = {
            "connected": "connected",
            "configured": "configured",
            "offline": "offline",
            "not configured": "not configured",
            "needs authorization": "needs authorization",
            "not signed in": "not signed in",
        }
        parts = []
        for info in statuses:
            name = i18n.t(str(info.get("name") or info.get("key") or ""))
            raw = str(info.get("status") or "")
            state = i18n.t(labels.get(raw, raw))
            parts.append(f"{name}: {state}")
        return " · ".join(parts)

    def _refresh_rakez_status(self):
        lbl = getattr(self, "_rakez_status", None)
        if lbl is None:
            return
        try:
            lbl.setText(i18n.t("Integration status") + ": " + self._rakez_status_text())
            lbl.setToolTip("")
        except RuntimeError:
            pass

    def _rakez_sync_now(self):
        if getattr(self, "_rakez_syncing", False):
            return
        self._rakez_syncing = True
        self._rakez_sync_result = None
        lbl = getattr(self, "_rakez_status", None)
        if lbl is not None:
            try:
                lbl.setText(i18n.t("Syncing..."))
            except RuntimeError:
                pass
        bridge = self.app.bridge

        def work():
            try:
                result = bridge.sync_now()
            except Exception as exc:
                result = {"ok": False, "errors": [str(exc)]}
            self._rakez_sync_result = result
            self._rakez_syncing = False

        threading.Thread(target=work, daemon=True).start()
        QTimer.singleShot(250, self._poll_rakez_sync)

    def _poll_rakez_sync(self):
        if getattr(self, "_rakez_syncing", False):
            QTimer.singleShot(250, self._poll_rakez_sync)
            return
        lbl = getattr(self, "_rakez_status", None)
        if lbl is None:
            return
        res = getattr(self, "_rakez_sync_result", None) or {}
        try:
            errors = [str(e) for e in (res.get("errors") or []) if str(e).strip()]
            if res.get("ok"):
                skipped = res.get("skipped") or []
                no_cloud = not bool(res.get("cloud"))
                if ("integrations" in skipped and no_cloud
                        and not int(res.get("pulled") or 0)):
                    text = i18n.t("No integrations configured yet.")
                else:
                    text = i18n.tf("Last sync finished · {n} pulled",
                                   n=int(res.get("pulled") or 0))
            elif errors:
                text = errors[0] if len(errors) == 1 else f"{errors[0]} (+{len(errors) - 1})"
            else:
                text = i18n.t("Sync failed")
            lbl.setText(text)
            lbl.setToolTip("\n".join(errors))
            if res.get("ok") or errors:
                QTimer.singleShot(4000, self._refresh_rakez_status)
        except RuntimeError:
            pass

    def _page_wallpaper(self, page: Page):
        page.toggle_row("live_wallpaper", i18n.t("Live wallpaper"),
                        i18n.t("Play a video behind your desktop icons."))
        page.file_row("wallpaper_video", i18n.t("Wallpaper video"),
                      i18n.t("Video used on the primary display."))
        page.file_row("wallpaper_screen2_video", i18n.t("Second screen video"),
                      i18n.t("Optional video for a second display."))
        page.text_row("wallpaper_color", i18n.t("Wallpaper colour"),
                      i18n.t("Fallback solid colour when no video is set."),
                      placeholder="#0b0b0c")

    def _page_calls(self, page: Page):
        page.toggle_row("call_tab_enabled", i18n.t("Call tab"),
                        i18n.t("Show the headphones tab for call checks and mic controls."))
        page.toggle_row("call_timer", i18n.t("Call timer"),
                        i18n.t("Count how long the microphone has been in use."))
        page.toggle_row("mic_hud", i18n.t("Mic HUD"),
                        i18n.t("Show an on-screen indicator when the microphone is muted or unmuted."))
        page.toggle_row("meeting_clock", i18n.t("Meeting clock"),
                        i18n.t("Show a compact clock while a call is active."))

    def _page_streaming(self, page: Page):
        page.toggle_row("hide_from_capture", i18n.t("Hide from capture"),
                        i18n.t("Keep the island out of screenshots and recordings (Windows 10 2004+)."))
        page.toggle_row("glass_in_capture", i18n.t("Glass in capture"),
                        i18n.t("Let the translucent glass effect show up in captures."))
        page.section("OBS STUDIO")
        page.toggle_row("obs_connect", i18n.t("Connect to OBS"),
                        i18n.t("Control recording and streaming from the island via OBS WebSocket."))
        page.toggle_row("obs_use_native", i18n.t("Use native OBS controls"),
                        i18n.t("Prefer OBS WebSocket over hotkey emulation."))
        page.text_row("obs_host", i18n.t("Host"), i18n.t("OBS WebSocket host."),
                      placeholder="127.0.0.1")
        page.text_row("obs_port", i18n.t("Port"), i18n.t("OBS WebSocket port (default 4455)."),
                      numeric=True)
        page.text_row("obs_password", i18n.t("Password"),
                      i18n.t("OBS WebSocket password, if one is configured."))
        page.section("STREAM CHAT")
        page.segment_row("chat_platform", i18n.t("Platform"),
                         i18n.t("Chat service shown in the stream chat panel."),
                         [("twitch", "Twitch"), ("youtube", "YouTube")])
        page.text_row("chat_target", i18n.t("Channel"),
                      i18n.t("Twitch channel name or YouTube video id."),
                      placeholder="channel")

    def _page_gaming(self, page: Page):
        page.segment_row("game_mode", i18n.t("In fullscreen games"),
                         i18n.t("What the island does when a game runs fullscreen."),
                         [("strip", i18n.t("Slim strip")), ("hide", i18n.t("Hide"))])
        page.toggle_row("show_in_fullscreen", i18n.t("Show in fullscreen"),
                        i18n.t("Keep the island visible over fullscreen apps."))
        page.toggle_row("gaming_hide_fullscreen", i18n.t("Hide in fullscreen games"),
                        i18n.t("Always hide the island while a fullscreen game is focused."))
        page.toggle_row("game_strip_bg", i18n.t("Game strip background"),
                        i18n.t("Draw a dark pill behind the game strip."))
        page.toggle_row("gamer_overlay", i18n.t("Gamer overlay"),
                        i18n.t("Show the performance overlay on top of games."))
        page.toggle_row("overlay_everywhere", i18n.t("Overlay everywhere"),
                        i18n.t("Keep the performance overlay visible on the desktop too."))
        page.toggle_row("overlay_every_fullscreen", i18n.t("Overlay in every fullscreen app"),
                        i18n.t("Show the overlay in every fullscreen window, not only games."))
        page.toggle_row("fps_counter", i18n.t("FPS counter"),
                        i18n.t("Measure and show the frame rate of the foreground game."))
        page.section("GAME STRIP ITEMS")
        for key, title_text in (
                ("overlay_fps", "FPS"), ("overlay_frametime", "Frame time"),
                ("overlay_cpu", "CPU"), ("overlay_gpu", "GPU"), ("overlay_ram", "RAM"),
                ("overlay_network", "Network"), ("overlay_upload", "Upload"),
                ("overlay_clock", "Clock"), ("overlay_bars", "Usage bars")):
            page.toggle_row(key, i18n.t(title_text),
                            i18n.t("Show this item on the game strip and overlay."))

    def _page_ai(self, page: Page):
        page.toggle_row("ai_agents", i18n.t("AI agents"),
                        i18n.t("Show coding-agent activity from Claude Code, Codex and Antigravity in the island."))
        page.toggle_row("ai_notify_done", i18n.t("Notify when done"),
                        i18n.t("Show a notification when an agent finishes a task."))
        page.section("CONNECTIONS")
        page.toggle_row("ai_connect_claude", i18n.t("Connect Claude Code"),
                        i18n.t("Allow Claude Code hooks to publish status to Rakez Notch."))
        page.toggle_row("ai_connect_codex", i18n.t("Connect Codex"),
                        i18n.t("Allow Codex hooks to publish status to Rakez Notch."))
        page.toggle_row("ai_connect_antigravity", i18n.t("Connect Antigravity"),
                        i18n.t("Allow Antigravity hooks to publish status to Rakez Notch."))
        page.note(i18n.t("Agents report their state through the local API (default port 8773)."))

    def _page_tools(self, page: Page):
        page.toggle_row("night_light_warning", i18n.t("Night light warning"),
                        i18n.t("Warn before enabling night light for the first time."))
        page.toggle_row("media_info_on_drop", i18n.t("Media info on drop"),
                        i18n.t("Show title and artist when media is playing."))
        page.toggle_row("notify_endpoint", i18n.t("Notify endpoint"),
                        i18n.t("Allow POST /notify on the local API to raise notifications."))
        page.toggle_row("focus_assist", i18n.t("Focus assist"),
                        i18n.t("Silence toasts while the focus timer is running."))
        page.section("SNIPPETS")
        box = QWidget()
        bl = QHBoxLayout(box)
        bl.setContentsMargins(0, 0, 0, 0)
        bl.setSpacing(6)
        self.snippet_edit = QLineEdit()
        self.snippet_edit.setObjectName("npInput")
        self.snippet_edit.setPlaceholderText(i18n.t("Reusable text snippet"))
        self.snippet_edit.setFixedHeight(30)
        self.snippet_edit.setFixedWidth(190)
        add = NPButton(i18n.t("Add"), role="soft", height=30)
        add.clicked.connect(self._add_snippet)
        bl.addWidget(self.snippet_edit)
        bl.addWidget(add)
        page.row(i18n.t("Add snippet"), i18n.t("Snippets appear under the Snippets filter in the clipboard tab."), box)
        page.section("RAKEZ")
        page.button_row(i18n.t("Rakez dashboard"),
                        i18n.t("Open your tasks, focus sessions, notes and coach in the full window."),
                        [(i18n.t("Open"), lambda: self.app.open_dashboard(), "whitePill"),
                         (i18n.t("Data folder"), self._open_data_folder, "soft")])

    def _page_keys(self, page: Page):
        page.toggle_row("hotkeys_enabled", i18n.t("Global shortcuts"),
                        i18n.t("Enable the system-wide shortcuts below."))
        page.section("SHORTCUTS")
        for key, title_text, desc in (
                ("hotkey_mic_mute", "Mute microphone", "Toggle the microphone mute state."),
                ("hotkey_toggle_notch", "Toggle island", "Open or collapse the island."),
                ("hotkey_clipboard", "Clipboard", "Open the clipboard dialog."),
                ("hotkey_color_picker", "Colour picker", "Pick a pixel colour and copy it."),
                ("hotkey_quick_add", "Quick add", "Add a task without leaving the current app."),
                ("hotkey_island", "Island", "Open the island."),
                ("hotkey_media", "Media", "Play or pause the current track."),
                ("hotkey_timer", "Focus timer", "Start or pause the focus timer."),
                ("hotkey_hide", "Hide", "Hide the island until it is needed again."),
                ("hotkey_obs_record", "OBS record", "Start or stop recording in OBS."),
                ("hotkey_obs_stream", "OBS stream", "Start or stop streaming in OBS."),
                ("hotkey_audio_output", "Audio output", "Cycle the default audio output device."),
                ("hotkey_power_mode", "Power mode", "Cycle the Windows power mode.")):
            page.text_row(key, i18n.t(title_text), i18n.t(desc), placeholder="Ctrl+Alt+…")

    def _page_about(self, page: Page):
        page.note(f"{APP_NAME} {__version__}", "text")
        page.note(i18n.t("A standalone Windows island with Rakez built in: music, files, clipboard, "
                         "focus timer, tasks, quick controls and a phone deck. The shell follows "
                         "the NotchPixel look and layout; it is an independent Rakez project and is "
                         "not affiliated with KORE INDUSTRIES."))
        page.button_row(i18n.t("Rakez dashboard"),
                        i18n.t("Open the full Rakez window."),
                        [(i18n.t("Open"), lambda: self.app.open_dashboard(), "whitePill")])
        page.button_row(i18n.t("Data folder"),
                        i18n.t("Settings, clipboard history and Rakez data live here."),
                        [(i18n.t("Show"), self._open_data_folder, "soft")])
        page.button_row(i18n.t("Reset settings"),
                        i18n.t("Restore every option on this window to its default value."),
                        [(i18n.t("Reset"), self._reset_settings, "danger")])

    # -- config helpers --
    def _get(self, key: str):
        value = self.app.cfg.get(key)
        if value is None:
            value = DEFAULTS.get(key)
        return value

    def _apply_dict(self, cfg: dict, changed: set[str]):
        if "run_at_startup" in changed:
            try:
                system.set_run_at_startup(bool(cfg.get("run_at_startup")))
            except Exception:
                pass
        self.app.apply_cfg(cfg)
        self.app.cfg = {**self.app.cfg}
        if "hidden_until_hover" in changed or "style" in changed or "position" in changed:
            try:
                self.app.notch.apply_geometry()
            except Exception:
                pass

    def _set(self, key: str, value):
        cfg = dict(self.app.cfg)
        cfg[key] = value
        self._pending.pop(key, None)
        self._apply_dict(cfg, {key})
        return self.app.cfg.get(key)

    def _set_debounced(self, key: str, value):
        self._pending[key] = value
        self._apply_timer.start()

    def flush_pending(self):
        if not self._pending:
            return
        pending, self._pending = self._pending, {}
        cfg = dict(self.app.cfg)
        cfg.update(pending)
        self._apply_dict(cfg, set(pending.keys()))

    def closeEvent(self, event):
        try:
            self.flush_pending()
        except Exception:
            pass
        super().closeEvent(event)

    # -- page wiring --
    def select_page(self, key: str):
        for row in range(self.list.count()):
            if self.list.item(row).data(Qt.ItemDataRole.UserRole) == key:
                self.list.setCurrentRow(row)
                return True
        return False

    def current_page_key(self) -> str:
        item = self.list.currentItem()
        if item is None:
            return ""
        return str(item.data(Qt.ItemDataRole.UserRole) or "")

    def _on_row_changed(self, row: int):
        if row < 0:
            return
        key = str(self.list.item(row).data(Qt.ItemDataRole.UserRole) or "")
        if key in self.pages:
            self.page_stack.setCurrentWidget(self._scroll_page_for(key))

    def _scroll_page_for(self, key: str) -> QWidget:
        if not hasattr(self, "_scrolls"):
            self._scrolls = {}
        if key not in self._scrolls:
            for i in range(self.page_stack.count()):
                w = self.page_stack.widget(i)
                self._scrolls[PAGES[i][0]] = w
        return self._scrolls.get(key, self.page_stack.widget(0))

    def _filter_pages(self, text: str):
        query = (text or "").strip().lower()
        first_visible = -1
        for row in range(self.list.count()):
            item = self.list.item(row)
            key = str(item.data(Qt.ItemDataRole.UserRole) or "")
            page = self.pages.get(key)
            title = str(PAGES[row][1] if row < len(PAGES) else "")
            haystack = (title + " " + " ".join(page.texts if page else [])).lower()
            visible = (not query) or (query in haystack)
            item.setHidden(not visible)
            if visible and first_visible < 0:
                first_visible = row
        current = self.list.currentRow()
        if current >= 0 and self.list.item(current).isHidden() and first_visible >= 0:
            self.list.setCurrentRow(first_visible)

    # -- actions --
    def _add_snippet(self):
        text = self.snippet_edit.text().strip()
        if not text:
            return
        snippets = list(self._get("snippets") or [])
        if text not in snippets:
            snippets.append(text)
        self.snippet_edit.clear()
        self._set("snippets", snippets)

    def _open_data_folder(self):
        try:
            system.launch_path(str(self.app.data_dir))
        except Exception:
            pass

    def _reset_settings(self):
        cfg = dict(DEFAULTS)
        self.app.apply_cfg(cfg)
        self.close()

    def _open_rules_dialog(self):
        dialog = QDialog(self)
        dialog.setWindowTitle(i18n.t("Rules for one app"))
        dialog.resize(420, 320)
        lay = QVBoxLayout(dialog)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(8)
        lay.addWidget(_label(i18n.t("Rules for one app"), 14, 600))
        lay.addWidget(_label(i18n.t("One rule per line: exe=theme, or exe=!theme to hide the "
                                    "island for that program. Example: chrome.exe=!black"),
                             10.5, 400, "sub"))
        edit = QPlainTextEdit()
        edit.setPlainText(format_app_rules(self.app.cfg.get("app_rules") or []))
        lay.addWidget(edit, 1)
        row = QHBoxLayout()
        row.addStretch(1)
        cancel = NPButton(i18n.t("Cancel"), role="soft", height=30)
        cancel.clicked.connect(dialog.reject)
        save = NPButton(i18n.t("Save"), role="whitePill", height=30)
        def commit():
            self._set("app_rules", parse_app_rules(edit.toPlainText()))
            dialog.accept()
        save.clicked.connect(commit)
        row.addWidget(cancel)
        row.addWidget(save)
        lay.addLayout(row)
        dialog.show()
        self._rules_dialog = dialog
        return dialog

    # -- window drag --
    def eventFilter(self, obj, event):
        if obj is self._title_bar:
            if event.type() == event.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
                self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
                return True
            if event.type() == event.Type.MouseMove and self._drag_pos is not None:
                self.move(event.globalPosition().toPoint() - self._drag_pos)
                return True
            if event.type() == event.Type.MouseButtonRelease:
                self._drag_pos = None
                return True
        return super().eventFilter(obj, event)


__all__ = ["SettingsWindow", "PreviewCard", "PAGES"]
