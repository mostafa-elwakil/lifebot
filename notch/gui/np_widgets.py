"""NotchPixel-style custom painted widgets and vector icons for Rakez Notch."""
from __future__ import annotations

import math

from PyQt6.QtCore import (QEvent, QPointF, QRect, QRectF, QSize, Qt, pyqtSignal)
from PyQt6.QtGui import (QBrush, QColor, QConicalGradient, QFont, QFontMetrics,
                         QIcon, QImage, QLinearGradient, QPainter, QPainterPath,
                         QPen, QPixmap, QPolygonF, QRadialGradient)
from PyQt6.QtWidgets import (QAbstractButton, QComboBox, QFrame, QHBoxLayout,
                             QLabel, QLineEdit, QPushButton, QSizePolicy,
                             QSlider, QVBoxLayout, QWidget)

from . import theme

# ---------------------------------------------------------------------------
# Vector icons (24x24 grid, stroked with round caps)
# ---------------------------------------------------------------------------
_ICON_CACHE: dict[tuple, QPixmap] = {}


def _round_rect_path(x, y, w, h, r) -> QPainterPath:
    path = QPainterPath()
    path.addRoundedRect(QRectF(x, y, w, h), r, r)
    return path


def draw_icon(p: QPainter, name: str, rect: QRectF, color, stroke: float = 1.5):
    """Draw one of the built-in vector icons inside ``rect``."""
    col = QColor(color)
    pen = QPen(col, stroke)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    side = min(rect.width(), rect.height())
    scale = side / 24.0
    p.translate(rect.center().x() - 12 * scale, rect.center().y() - 12 * scale)
    p.scale(scale, scale)

    def fill_path(path: QPainterPath, c=None):
        p.save()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor(c) if c else col))
        p.drawPath(path)
        p.restore()

    def line(x1, y1, x2, y2):
        p.drawLine(QPointF(x1, y1), QPointF(x2, y2))

    def circle(cx, cy, r, filled=False):
        p.save()
        if filled:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(col))
            p.drawEllipse(QPointF(cx, cy), r, r)
        else:
            p.drawEllipse(QPointF(cx, cy), r, r)
        p.restore()

    def rrect(x, y, w, h, r, filled=False):
        if filled:
            p.save()
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(col))
            p.drawRoundedRect(QRectF(x, y, w, h), r, r)
            p.restore()
        else:
            p.drawRoundedRect(QRectF(x, y, w, h), r, r)

    def poly(points, close=False, filled=False):
        path = QPainterPath()
        path.moveTo(*points[0])
        for pt in points[1:]:
            path.lineTo(*pt)
        if close:
            path.closeSubpath()
        if filled:
            fill_path(path)
        else:
            p.drawPath(path)

    if name == "music":
        p.drawEllipse(QPointF(7, 17), 2.6, 2.6)
        p.drawEllipse(QPointF(16.5, 15), 2.6, 2.6)
        line(9.5, 17, 9.5, 5.5)
        line(19, 15, 19, 3.5)
        poly([(9.5, 5.5), (19, 3.5)])
    elif name == "globe":
        circle(12, 12, 8.2)
        p.drawEllipse(QPointF(12, 12), 3.4, 8.2)
        line(4, 12, 20, 12)
        # slight latitude curves
        path = QPainterPath()
        path.moveTo(5.2, 7.4)
        path.quadTo(12, 10, 18.8, 7.4)
        path.moveTo(5.2, 16.6)
        path.quadTo(12, 14, 18.8, 16.6)
        p.drawPath(path)
    elif name == "bell":
        path = QPainterPath()
        path.moveTo(5.5, 17)
        path.cubicTo(7, 15.5, 7.2, 14, 7.2, 11.2)
        path.cubicTo(7.2, 7.5, 9.3, 5.2, 12, 5.2)
        path.cubicTo(14.7, 5.2, 16.8, 7.5, 16.8, 11.2)
        path.cubicTo(16.8, 14, 17, 15.5, 18.5, 17)
        path.closeSubpath()
        p.drawPath(path)
        line(5.5, 17, 18.5, 17)
        path2 = QPainterPath()
        path2.moveTo(10, 19.6)
        path2.cubicTo(10.5, 21, 13.5, 21, 14, 19.6)
        p.drawPath(path2)
    elif name == "folder":
        path = QPainterPath()
        path.moveTo(3.5, 7.2)
        path.cubicTo(3.5, 6.2, 4.3, 5.4, 5.3, 5.4)
        path.lineTo(9.1, 5.4)
        path.lineTo(11.2, 7.8)
        path.lineTo(18.7, 7.8)
        path.cubicTo(19.7, 7.8, 20.5, 8.6, 20.5, 9.6)
        path.lineTo(20.5, 16.8)
        path.cubicTo(20.5, 17.8, 19.7, 18.6, 18.7, 18.6)
        path.lineTo(5.3, 18.6)
        path.cubicTo(4.3, 18.6, 3.5, 17.8, 3.5, 16.8)
        path.closeSubpath()
        p.drawPath(path)
    elif name == "clipboard":
        rrect(5.5, 4.8, 13, 15.7, 2.2)
        rrect(9, 3, 6, 3.6, 1.2, filled=True)
        line(8.5, 10, 15.5, 10)
        line(8.5, 13.4, 15.5, 13.4)
        line(8.5, 16.8, 13, 16.8)
    elif name == "widgets" or name == "panels":
        rrect(4, 4, 6.6, 6.6, 1.7)
        rrect(13.4, 4, 6.6, 6.6, 1.7)
        rrect(4, 13.4, 6.6, 6.6, 1.7)
        rrect(13.4, 13.4, 6.6, 6.6, 1.7, filled=True)
    elif name == "sliders" or name == "general":
        for y, kx in ((6.5, 9.5), (12, 15), (17.5, 7.5)):
            line(4, y, 20, y)
            p.save()
            p.setBrush(QBrush(col))
            p.drawRoundedRect(QRectF(kx - 1.4, y - 2.6, 2.8, 5.2), 1.2, 1.2)
            p.restore()
    elif name == "launcher":
        for yy in (6, 12, 18):
            for xx in (6, 12, 18):
                circle(xx, yy, 1.45, filled=True)
    elif name == "deck" or name == "phone":
        rrect(7, 3, 10, 18, 2.4)
        line(7, 17.2, 17, 17.2)
        circle(12, 18.5, 0.8, filled=True)
    elif name == "call" or name == "headphones":
        path = QPainterPath()
        path.moveTo(4.5, 14.5)
        path.lineTo(4.5, 12)
        path.arcTo(QRectF(4.5, 4.5, 15, 15), 180, -180)
        path.lineTo(19.5, 14.5)
        p.drawPath(path)
        rrect(3.5, 13.5, 3.6, 6, 1.5, filled=True)
        rrect(16.9, 13.5, 3.6, 6, 1.5, filled=True)
    elif name == "settings" or name == "gear":
        path = QPainterPath()
        pts = []
        for i in range(16):
            ang = math.radians(i * 22.5 - 90)
            rad = 8.6 if i % 2 == 0 else 6.3
            pts.append((12 + rad * math.cos(ang), 12 + rad * math.sin(ang)))
        path.moveTo(*pts[0])
        for pt in pts[1:]:
            path.lineTo(*pt)
        path.closeSubpath()
        p.drawPath(path)
        circle(12, 12, 2.7)
    elif name == "sun":
        circle(12, 12, 3.5)
        for i in range(8):
            ang = math.radians(i * 45)
            line(12 + 5.6 * math.cos(ang), 12 + 5.6 * math.sin(ang),
                 12 + 8.2 * math.cos(ang), 12 + 8.2 * math.sin(ang))
    elif name == "speaker" or name == "volume":
        poly([(3.5, 9.5), (7.2, 9.5), (11.5, 5.6), (11.5, 18.4), (7.2, 14.5), (3.5, 14.5)], close=True)
        path = QPainterPath()
        path.moveTo(14.5, 9.2)
        path.cubicTo(16.2, 10.7, 16.2, 13.3, 14.5, 14.8)
        p.drawPath(path)
        path = QPainterPath()
        path.moveTo(17.2, 6.6)
        path.cubicTo(20.8, 9.7, 20.8, 14.3, 17.2, 17.4)
        p.drawPath(path)
    elif name == "wifi":
        p.save()
        p.setBrush(QBrush(col))
        p.drawEllipse(QPointF(12, 18.2), 1.35, 1.35)
        p.restore()
        for r in (4.4, 8.2, 12.0):
            rr = QRectF(12 - r, 18.6 - r, 2 * r, 2 * r)
            path = QPainterPath()
            path.arcMoveTo(rr, 132)
            path.arcTo(rr, 132, 96)
            p.drawPath(path)
    elif name == "bluetooth":
        poly([(7.8, 7.6), (16.2, 16.4), (12, 20), (12, 4), (16.2, 7.6), (7.8, 16.4)])
    elif name == "moon":
        a = QPainterPath()
        a.addEllipse(QRectF(3.5, 3.5, 17, 17))
        b = QPainterPath()
        b.addEllipse(QRectF(8.5, 1.2, 16, 16))
        fill_path(a.subtracted(b))
    elif name == "focus":
        circle(12, 12, 7.8)
        circle(12, 12, 3.6)
        circle(12, 12, 1.2, filled=True)
    elif name == "battery":
        rrect(2.8, 7.5, 16.5, 9, 2.2)
        p.save()
        p.setBrush(QBrush(col))
        p.drawRoundedRect(QRectF(20.2, 10, 1.8, 4), 0.9, 0.9)
        p.restore()
        rrect(5, 9.7, 9.6, 4.6, 1.1, filled=True)
    elif name == "mic":
        rrect(8.8, 3, 6.4, 10.4, 3.2)
        path = QPainterPath()
        path.moveTo(5.8, 11.2)
        path.lineTo(5.8, 12)
        path.cubicTo(5.8, 15.2, 8.5, 17.4, 12, 17.4)
        path.cubicTo(15.5, 17.4, 18.2, 15.2, 18.2, 12)
        path.lineTo(18.2, 11.2)
        p.drawPath(path)
        line(12, 17.4, 12, 20.8)
        line(8.8, 20.8, 15.2, 20.8)
    elif name == "camera":
        rrect(3, 7, 18, 12, 2.6)
        poly([(8, 7), (9.5, 4.6), (14.5, 4.6), (16, 7)])
        circle(12, 13, 3.5)
    elif name == "scissors":
        circle(6.5, 7, 2.5)
        circle(6.5, 17, 2.5)
        line(8.6, 8.3, 20, 17.5)
        line(8.6, 15.7, 20, 6.5)
    elif name == "record":
        p.save()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor(color)))
        p.drawEllipse(QPointF(12, 12), 5.6, 5.6)
        p.restore()
    elif name == "download":
        line(12, 4, 12, 14.2)
        poly([(8, 10.5), (12, 14.5), (16, 10.5)])
        poly([(4.5, 16.8), (4.5, 19.5), (19.5, 19.5), (19.5, 16.8)])
    elif name == "power":
        path = QPainterPath()
        rr = QRectF(4.5, 5, 15, 15)
        path.arcMoveTo(rr, 120)
        path.arcTo(rr, 120, 300)
        p.drawPath(path)
        line(12, 2.8, 12, 11.5)
    elif name == "chevron_down":
        poly([(7, 9.5), (12, 14.5), (17, 9.5)])
    elif name == "chevron_up":
        poly([(7, 14.5), (12, 9.5), (17, 14.5)])
    elif name == "chevron_right":
        poly([(9.5, 6.5), (15, 12), (9.5, 17.5)])
    elif name == "chevron_left":
        poly([(14.5, 6.5), (9, 12), (14.5, 17.5)])
    elif name == "close":
        line(6.5, 6.5, 17.5, 17.5)
        line(17.5, 6.5, 6.5, 17.5)
    elif name == "search":
        circle(10.8, 10.8, 6.2)
        line(15.5, 15.5, 20, 20)
    elif name == "play":
        poly([(8.2, 5.2), (19, 12), (8.2, 18.8)], close=True, filled=True)
    elif name == "pause":
        rrect(7, 5, 3.6, 14, 1.2, filled=True)
        rrect(13.4, 5, 3.6, 14, 1.2, filled=True)
    elif name == "prev":
        rrect(5.4, 5.6, 2.4, 12.8, 1.1, filled=True)
        poly([(18.4, 6), (8.6, 12), (18.4, 18)], close=True, filled=True)
    elif name == "next":
        rrect(16.2, 5.6, 2.4, 12.8, 1.1, filled=True)
        poly([(5.6, 6), (15.4, 12), (5.6, 18)], close=True, filled=True)
    elif name == "check":
        poly([(5, 12.5), (10, 17.5), (19, 7.5)])
    elif name == "plus":
        line(12, 5.5, 12, 18.5)
        line(5.5, 12, 18.5, 12)
    elif name == "minus":
        line(6, 12, 18, 12)
    elif name == "more":
        for xx in (7, 10.4, 13.8, 17.2):
            circle(xx, 12, 1.2, filled=True)
    elif name == "grid":
        rrect(4.5, 4.5, 6.2, 6.2, 1.4)
        rrect(13.3, 4.5, 6.2, 6.2, 1.4)
        rrect(4.5, 13.3, 6.2, 6.2, 1.4)
        rrect(13.3, 13.3, 6.2, 6.2, 1.4)
    elif name == "list":
        line(8.5, 6.5, 19.5, 6.5)
        line(8.5, 12, 19.5, 12)
        line(8.5, 17.5, 19.5, 17.5)
        for yy in (6.5, 12, 17.5):
            circle(5, yy, 1.1, filled=True)
    elif name == "eye" or name == "accessibility":
        path = QPainterPath()
        path.moveTo(2.8, 12)
        path.cubicTo(6.2, 6.2, 17.8, 6.2, 21.2, 12)
        path.cubicTo(17.8, 17.8, 6.2, 17.8, 2.8, 12)
        path.closeSubpath()
        p.drawPath(path)
        circle(12, 12, 2.8)
    elif name == "appearance":
        path = QPainterPath()
        path.addEllipse(QRectF(3.5, 3.5, 17, 17))
        hole = QPainterPath()
        hole.addEllipse(QRectF(13.3, 13.3, 4.2, 4.2))
        p.drawPath(path.subtracted(hole))
        circle(8.2, 9.4, 1.15, filled=True)
        circle(12.2, 7.2, 1.15, filled=True)
        circle(16.2, 9.4, 1.15, filled=True)
        circle(7.6, 13.6, 1.15, filled=True)
    elif name == "island":
        path = QPainterPath()
        path.moveTo(4, 15.5)
        path.lineTo(4, 11)
        path.cubicTo(4, 8.5, 6, 7, 8.5, 7)
        path.lineTo(15.5, 7)
        path.cubicTo(18, 7, 20, 8.5, 20, 11)
        path.lineTo(20, 15.5)
        p.drawPath(path)
        line(9, 10.5, 15, 10.5)
    elif name == "taskbar":
        rrect(3, 5, 18, 14, 2.2)
        line(3, 14.8, 21, 14.8)
        circle(7.5, 16.9, 0.9, filled=True)
        circle(12, 16.9, 0.9, filled=True)
        circle(16.5, 16.9, 0.9, filled=True)
    elif name == "wallpaper":
        rrect(3, 5, 18, 14, 2.2)
        circle(8, 9.6, 1.4)
        poly([(4.5, 17.5), (10, 12.5), (13.2, 15.5), (16, 12.8), (19.8, 16.5)])
    elif name == "streaming":
        circle(12, 12, 1.6, filled=True)
        for r in (4.6, 8.4):
            for side in (-1, 1):
                path = QPainterPath()
                rr = QRectF(12 - r, 12 - r, 2 * r, 2 * r)
                if side > 0:
                    path.arcMoveTo(rr, 42)
                    path.arcTo(rr, 42, 70)
                else:
                    path.arcMoveTo(rr, 138)
                    path.arcTo(rr, 138, -70)
                p.drawPath(path)
    elif name == "gaming":
        path = QPainterPath()
        path.moveTo(7, 8)
        path.lineTo(17, 8)
        path.cubicTo(20, 8, 21.5, 11, 21, 15)
        path.cubicTo(20.7, 17.5, 18.6, 18, 17.3, 15.8)
        path.lineTo(16.2, 14)
        path.lineTo(7.8, 14)
        path.lineTo(6.7, 15.8)
        path.cubicTo(5.4, 18, 3.3, 17.5, 3, 15)
        path.cubicTo(2.5, 11, 4, 8, 7, 8)
        path.closeSubpath()
        p.drawPath(path)
        line(6.8, 10.2, 6.8, 12.6)
        line(5.6, 11.4, 8, 11.4)
        circle(16, 10.8, 1.0, filled=True)
        circle(18, 12.2, 1.0, filled=True)
    elif name == "ai":
        rrect(3, 4.5, 18, 15, 2.4)
        poly([(7.2, 9.2), (10, 12), (7.2, 14.8)])
        line(12.4, 15.4, 16.4, 15.4)
    elif name == "tools":
        path = QPainterPath()
        path.moveTo(13.2, 2.5)
        path.lineTo(5.2, 13.2)
        path.lineTo(10.6, 13.2)
        path.lineTo(9.4, 21.5)
        path.lineTo(18.8, 10.4)
        path.lineTo(13, 10.4)
        path.closeSubpath()
        fill_path(path)
    elif name == "keys":
        rrect(2.6, 6, 18.8, 12, 2.2)
        for xx in (6.2, 9.4, 12.6, 15.8, 18.0):
            circle(xx, 9.8, 0.85, filled=True)
        line(8.2, 14.5, 15.8, 14.5)
    elif name == "rakez" or name == "sparkle":
        path = QPainterPath()
        path.moveTo(11.5, 2.8)
        path.cubicTo(12.2, 8.2, 13.8, 9.8, 19.5, 10.6)
        path.cubicTo(13.8, 11.4, 12.2, 13, 11.5, 18.4)
        path.cubicTo(10.8, 13, 9.2, 11.4, 3.5, 10.6)
        path.cubicTo(9.2, 9.8, 10.8, 8.2, 11.5, 2.8)
        path.closeSubpath()
        fill_path(path)
        circle(18.2, 17.8, 1.3, filled=True)
    elif name == "about" or name == "info":
        circle(12, 12, 8.5)
        line(12, 11, 12, 16.8)
        circle(12, 7.8, 1.0, filled=True)
    elif name == "clock":
        circle(12, 12, 8.5)
        poly([(12, 7.2), (12, 12), (15.6, 14.2)])
    elif name == "calendar":
        rrect(4, 5.5, 16, 14.5, 2)
        line(4, 10, 20, 10)
        line(8.5, 3.5, 8.5, 7)
        line(15.5, 3.5, 15.5, 7)
    else:
        circle(12, 12, 6)
    p.restore()


def icon_pixmap(name: str, size: int = 18, color: str = "#ffffff", dpr: float = 2.0) -> QPixmap:
    key = (name, size, color, round(dpr, 1))
    cached = _ICON_CACHE.get(key)
    if cached is not None:
        return cached
    px_size = max(1, int(round(size * dpr)))
    pm = QPixmap(px_size, px_size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.scale(dpr, dpr)
    draw_icon(p, name, QRectF(0, 0, size, size), color)
    p.end()
    pm.setDevicePixelRatio(dpr)
    _ICON_CACHE[key] = pm
    return pm


def icon_label(name: str, size: int = 16, color: str = "#ffffff") -> QLabel:
    lbl = QLabel()
    tone = theme.tone_spec(color)
    lbl.setProperty("npIconName", name)
    lbl.setProperty("npIconSize", int(size))
    lbl.setProperty("npIconTone", tone)
    lbl.setPixmap(icon_pixmap(name, size, theme.resolve(tone)))
    lbl.setFixedSize(size + 2, size + 2)
    lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lbl.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
    return lbl


def icon_button(name: str, tooltip: str = "", size: int = 28, icon_size: int = 16,
                color: str = "#ffffff") -> QPushButton:
    btn = QPushButton()
    tone = theme.tone_spec(color)
    btn.setIcon(QIcon(icon_pixmap(name, icon_size, theme.resolve(tone))))
    btn.setIconSize(QSize(icon_size, icon_size))
    btn.setFixedSize(size, size)
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    btn.setToolTip(tooltip)
    btn.setObjectName("soft" if color == "#ffffff" else "flat")
    btn.setProperty("npIconName", name)
    btn.setProperty("npIconSize", int(icon_size))
    btn.setProperty("npIconTone", tone)
    return btn


# ---------------------------------------------------------------------------
# Toolbar icon button (active = white icon + small dot underneath)
# ---------------------------------------------------------------------------
class IconButton(QPushButton):
    def __init__(self, icon_name: str, tooltip: str = "", parent=None,
                 btn_size: tuple[int, int] = (24, 28), icon_size: int = 17,
                 checkable: bool = False):
        super().__init__(parent)
        self.icon_name = icon_name
        self.icon_size = icon_size
        self.active = False
        self.badge = False
        self.setFixedSize(*btn_size)
        self.setCheckable(checkable)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(tooltip)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self._hover = False

    def set_active(self, active: bool):
        active = bool(active)
        if active != self.active:
            self.active = active
            self.update()

    def set_icon_name(self, name: str):
        self.icon_name = name
        self.update()

    def enterEvent(self, event):
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = self.width(), self.height()
        hov = QColor(theme.NP_TEXT)
        hov.setAlpha(18)
        if self._hover:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(hov)
            p.drawRoundedRect(QRectF(1, 2, w - 2, h - 4), 7, 7)
        color = theme.NP_TEXT if self.active else (
            theme.NP_TEXT if self._hover else theme.NP_SUB)
        if not self.isEnabled():
            color = theme.NP_DIM
        icon_rect = QRectF((w - self.icon_size) / 2, (h - self.icon_size) / 2 - 1.5,
                           self.icon_size, self.icon_size)
        draw_icon(p, self.icon_name, icon_rect, color, 1.55)
        if self.active and self.isEnabled():
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(theme.NP_ACCENT))
            p.drawEllipse(QPointF(w / 2, h - 2.2), 1.5, 1.5)
        p.end()


class ToolbarSeparator(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(7, 24)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(theme.NP_BORDER))
        p.drawRoundedRect(QRectF(self.width() / 2 - 0.5, 6, 1, 12), 0.5, 0.5)
        p.end()


# ---------------------------------------------------------------------------
# Toggle switch (white track + dark knob when on)
# ---------------------------------------------------------------------------
class ToggleSwitch(QAbstractButton):
    def __init__(self, checked: bool = False, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(bool(checked))
        self.setFixedSize(40, 22)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = self.width(), self.height()
        on = self.isChecked()
        track = QColor(theme.NP_ACCENT) if on else QColor(theme.NP_ROW_HOVER)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(track)
        p.drawRoundedRect(QRectF(0, 0, w, h), h / 2, h / 2)
        knob_r = 8.0
        if on:
            cx = w - 11.0
            knob = QColor(theme.NP_ON_ACCENT)
        else:
            cx = 11.0
            knob = QColor(theme.NP_SUB)
        p.setBrush(knob)
        p.drawEllipse(QPointF(cx, h / 2), knob_r, knob_r)
        p.end()


# ---------------------------------------------------------------------------
# Segmented control (pill container, active item is a white pill)
# ---------------------------------------------------------------------------
class Segmented(QWidget):
    changed = pyqtSignal(str)

    def __init__(self, options, value: str | None = None, columns: int | None = None,
                 parent=None, stretch: bool = False, height: int | None = None,
                 font_px: float = 10.5):
        super().__init__(parent)
        self._options: list[tuple[str, str]] = []
        self._value = ""
        self._columns = columns
        self._stretch = stretch
        self._font_px = font_px
        self._hover = -1
        self._rects: list[tuple[QRectF, int]] = []
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding if stretch else QSizePolicy.Policy.Fixed,
                           QSizePolicy.Policy.Fixed)
        self.set_options(options, value)
        if height is not None:
            self.setFixedHeight(height)

    # -- API --
    def set_options(self, options, value: str | None = None):
        opts = []
        for item in options or []:
            if isinstance(item, (tuple, list)):
                opts.append((str(item[0]), str(item[1])))
            else:
                opts.append((str(item), str(item)))
        self._options = opts
        if value is not None and any(v == value for v, _ in opts):
            self._value = str(value)
        elif not any(v == self._value for v, _ in opts):
            self._value = opts[0][0] if opts else ""
        self._recalc()

    def value(self) -> str:
        return self._value

    def set_value(self, value: str, emit: bool = False):
        value = str(value)
        if not any(v == value for v, _ in self._options):
            return
        if value == self._value:
            return
        self._value = value
        self.update()
        if emit:
            self.changed.emit(value)

    # Qt-style aliases
    def setValue(self, value: str):  # noqa: N802
        self.set_value(value, emit=False)

    def _font(self) -> QFont:
        f = QFont(self.font())
        f.setPixelSize(max(8, int(round(self._font_px))))
        f.setWeight(QFont.Weight.DemiBold)
        return f

    def _recalc(self):
        fm = QFontMetrics(self._font())
        cols = self._columns or max(1, len(self._options))
        rows = max(1, math.ceil(len(self._options) / cols))
        col_w = []
        for c in range(cols):
            w = 0
            for i in range(c, len(self._options), cols):
                w = max(w, fm.horizontalAdvance(self._options[i][1]) + 22)
            col_w.append(max(40, w))
        row_h = 24
        pad = 2
        if self._stretch:
            total_w = max(120, sum(col_w) + pad * 2)
        else:
            total_w = sum(col_w) + pad * 2
        h = rows * row_h + pad * 2
        if not self._stretch:
            self.setFixedWidth(total_w)
        self.setFixedHeight(h)

    def sizeHint(self) -> QSize:
        return QSize(self.width() or 100, self.height() or 28)

    def _layout_rects(self):
        fm = QFontMetrics(self._font())
        cols = self._columns or max(1, len(self._options))
        rows = max(1, math.ceil(len(self._options) / cols))
        col_w = []
        for c in range(cols):
            w = 0
            for i in range(c, len(self._options), cols):
                w = max(w, fm.horizontalAdvance(self._options[i][1]) + 22)
            col_w.append(max(40, w))
        pad = 2
        row_h = 24
        total_w = sum(col_w) + pad * 2
        avail_w = self.width() if self._stretch else total_w
        if self._stretch and total_w > 0:
            scale = avail_w / total_w
            col_w = [w * scale for w in col_w]
        rects = []
        for i, (_val, _label) in enumerate(self._options):
            r = i // cols
            c = i % cols
            x = pad + sum(col_w[:c])
            y = pad + r * row_h
            rects.append((QRectF(x + 1, y + 1, col_w[c] - 2, row_h - 2), i))
        self._rects = rects

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = self.width(), self.height()
        p.setPen(QPen(QColor(theme.NP_BORDER), 1))
        p.setBrush(QColor(theme.NP_CARD))
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), 14, 14)
        self._layout_rects()
        font = self._font()
        p.setFont(font)
        fm = QFontMetrics(font)
        for rect, i in self._rects:
            val, label = self._options[i]
            active = val == self._value
            hover = i == self._hover and not active
            if active:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(theme.NP_ACCENT))
                p.drawRoundedRect(rect, rect.height() / 2, rect.height() / 2)
            elif hover:
                p.setPen(Qt.PenStyle.NoPen)
                hov = QColor(theme.NP_TEXT)
                hov.setAlpha(16)
                p.setBrush(hov)
                p.drawRoundedRect(rect, rect.height() / 2, rect.height() / 2)
            p.setPen(QColor(theme.NP_ON_ACCENT) if active else
                     QColor(theme.NP_TEXT if hover else theme.NP_SUB))
            elided = fm.elidedText(label, Qt.TextElideMode.ElideRight, int(rect.width() - 8))
            p.drawText(rect, int(Qt.AlignmentFlag.AlignCenter), elided)
        p.end()

    def _index_at(self, pos) -> int:
        for rect, i in self._rects:
            if rect.contains(pos):
                return i
        return -1

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._layout_rects()
            i = self._index_at(event.position())
            if i >= 0:
                self.set_value(self._options[i][0], emit=True)
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        i = self._index_at(event.position())
        if i != self._hover:
            self._hover = i
            self.update()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event):
        self._hover = -1
        self.update()
        super().leaveEvent(event)


# ---------------------------------------------------------------------------
# Dark rounded combo box with a painted chevron
# ---------------------------------------------------------------------------
class NPCombo(QComboBox):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(30)
        self.setMaxVisibleItems(12)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        try:
            self.setItemDelegate(_ComboDelegate(self))
        except Exception:
            pass

    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        draw_icon(p, "chevron_down", QRectF(self.width() - 23, self.height() / 2 - 7, 14, 14),
                  theme.NP_SUB, 1.5)
        p.end()


class _ComboDelegate(__import__("PyQt6.QtWidgets", fromlist=["QStyledItemDelegate"]).QStyledItemDelegate):
    def __init__(self, parent=None):
        super().__init__(parent)

    def sizeHint(self, option, index):
        size = super().sizeHint(option, index)
        size.setHeight(max(28, size.height() + 6))
        return size


# ---------------------------------------------------------------------------
# Horizontal pill sliders / buttons
# ---------------------------------------------------------------------------
class NPSlider(QSlider):
    def __init__(self, orientation=Qt.Orientation.Horizontal, parent=None):
        super().__init__(orientation, parent)
        self.setFixedHeight(20)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)


class NPButton(QPushButton):
    def __init__(self, text: str = "", icon_name: str | None = None, role: str = "soft",
                 parent=None, height: int = 30, icon_size: int = 14):
        super().__init__(text, parent)
        self.setObjectName(role)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(height)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        if icon_name:
            tone = "on_accent" if role == "primary" else "text"
            self.setIcon(QIcon(icon_pixmap(icon_name, icon_size, theme.resolve(tone))))
            self.setIconSize(QSize(icon_size, icon_size))
            self.setProperty("npIconName", icon_name)
            self.setProperty("npIconSize", int(icon_size))
            self.setProperty("npIconTone", tone)
        f = self.font()
        f.setPixelSize(11)
        f.setWeight(QFont.Weight.DemiBold)
        self.setFont(f)


# ---------------------------------------------------------------------------
# Vertical pill sliders used by the Controls tab
# ---------------------------------------------------------------------------
class VerticalPillSlider(QWidget):
    valueChanged = pyqtSignal(int)

    def __init__(self, icon_name: str, value: int = 50, parent=None):
        super().__init__(parent)
        self.icon_name = icon_name
        self._value = max(0, min(100, int(value)))
        self._drag = False
        self.setFixedSize(55, 112)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def value(self) -> int:
        return self._value

    def set_value(self, value: int, emit: bool = False):
        value = max(0, min(100, int(value)))
        if value == self._value:
            return
        self._value = value
        self.update()
        if emit:
            self.valueChanged.emit(value)

    def _set_from_y(self, y: float):
        frac = 1.0 - (y / max(1.0, float(self.height())))
        self.set_value(int(round(frac * 100)), emit=True)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag = True
            self._set_from_y(event.position().y())
            event.accept()

    def mouseMoveEvent(self, event):
        if self._drag:
            self._set_from_y(event.position().y())
            event.accept()

    def mouseReleaseEvent(self, event):
        self._drag = False
        super().mouseReleaseEvent(event)

    def wheelEvent(self, event):
        delta = 4 if event.angleDelta().y() > 0 else -4
        self.set_value(self._value + delta, emit=True)
        event.accept()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = self.width(), self.height()
        full = QPainterPath()
        full.addRoundedRect(QRectF(0, 0, w, h), 15, 15)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(theme.NP_ROW))
        p.drawPath(full)
        frac = self._value / 100.0
        fill_h = h * frac
        p.save()
        p.setClipPath(full)
        p.setBrush(QColor(theme.NP_ACCENT))
        p.drawRect(QRectF(0, h - fill_h, w, fill_h))
        p.restore()
        # value text (top)
        text_on_fill = (1.0 - frac) * h < 22  # top area covered by the accent fill
        p.setPen(QColor(theme.NP_ON_ACCENT) if text_on_fill else QColor(theme.NP_TEXT))
        f = QFont(self.font())
        f.setPixelSize(11)
        f.setWeight(QFont.Weight.Bold)
        p.setFont(f)
        p.drawText(QRectF(0, 9, w, 16), int(Qt.AlignmentFlag.AlignCenter), f"{self._value}%")
        # icon near the bottom
        icon_on_fill = frac > 0.18
        icon_color = theme.NP_ON_ACCENT if icon_on_fill else theme.NP_TEXT
        draw_icon(p, self.icon_name, QRectF(w / 2 - 9, h - 32, 18, 18), icon_color, 1.6)
        p.end()


# ---------------------------------------------------------------------------
# Dashed rounded frame (drop zone / add slots / placeholders)
# ---------------------------------------------------------------------------
class DashedFrame(QFrame):
    def __init__(self, parent=None, radius: float = 12, color: str = "#3a3a3f",
                 bg: str | None = None, dash=(4, 4), width: float = 1.2):
        super().__init__(parent)
        self.radius = radius
        self._border_tone = theme.tone_spec(color)
        self._bg_tone = theme.tone_spec(bg) if bg else None
        self.border_color = theme.resolve(self._border_tone)
        self.bg_color = theme.resolve(self._bg_tone) if self._bg_tone else None
        self.dash = dash
        self.border_width = width
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

    def set_border_color(self, color: str):
        self._border_tone = theme.tone_spec(color)
        self.border_color = theme.resolve(self._border_tone)
        self.update()

    def refresh_theme(self):
        self.border_color = theme.resolve(self._border_tone)
        self.bg_color = theme.resolve(self._bg_tone) if self._bg_tone else None

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(0.8, 0.8, self.width() - 1.6, self.height() - 1.6)
        if self.bg_color:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(theme.resolve(self._bg_tone) if self._bg_tone else self.bg_color))
            p.drawRoundedRect(rect, self.radius, self.radius)
        pen = QPen(QColor(theme.resolve(self._border_tone) if self._border_tone else self.border_color),
                   self.border_width)
        pen.setStyle(Qt.PenStyle.CustomDashLine)
        pen.setDashPattern(list(self.dash))
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(rect, self.radius, self.radius)
        p.end()


# ---------------------------------------------------------------------------
# Thin progress bar (custom painted, supports a gradient / accent colour)
# ---------------------------------------------------------------------------
class MiniBar(QWidget):
    def __init__(self, value: float = 0.0, color: str = "#ffffff", parent=None,
                 track: str = "#2b2b2f"):
        super().__init__(parent)
        self._value = max(0.0, min(100.0, float(value)))
        self._color_tone = theme.tone_spec(color)
        self._track_tone = theme.tone_spec(track)
        self.color = theme.resolve(self._color_tone)
        self.track = theme.resolve(self._track_tone)
        self.setFixedHeight(8)

    def refresh_theme(self):
        self.color = theme.resolve(self._color_tone)
        self.track = theme.resolve(self._track_tone)

    def set_value(self, value: float):
        value = max(0.0, min(100.0, float(value)))
        if abs(value - self._value) > 0.05:
            self._value = value
            self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = self.width(), self.height()
        y = h / 2 - 1.5
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(theme.resolve(self._track_tone)))
        p.drawRoundedRect(QRectF(0, y, w, 3), 1.5, 1.5)
        fw = w * self._value / 100.0
        if fw > 0.5:
            p.setBrush(QColor(theme.resolve(self._color_tone)))
            p.drawRoundedRect(QRectF(0, y, max(3.0, fw), 3), 1.5, 1.5)
        p.end()


# ---------------------------------------------------------------------------
# Circular progress ring (Focus timer)
# ---------------------------------------------------------------------------
class RingProgress(QWidget):
    def __init__(self, parent=None, size: int = 44, thickness: float = 3.5):
        super().__init__(parent)
        self._progress = 0.0
        self._text = "25:00"
        self.thickness = thickness
        self.setFixedSize(size, size)

    def set_progress(self, value: float):
        value = max(0.0, min(1.0, float(value)))
        if abs(value - self._progress) > 0.005:
            self._progress = value
            self.update()

    def set_text(self, text: str):
        if text != self._text:
            self._text = text
            self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = self.width(), self.height()
        t = self.thickness
        rect = QRectF(t / 2 + 1, t / 2 + 1, w - t - 2, h - t - 2)
        p.setPen(QPen(QColor(theme.NP_BORDER), t))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(rect)
        if self._progress > 0.004:
            pen = QPen(QColor(theme.NP_ACCENT), t)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.drawArc(rect, 90 * 16, int(-360 * 16 * self._progress))
        f = QFont(self.font())
        f.setPixelSize(10)
        f.setWeight(QFont.Weight.Bold)
        p.setFont(f)
        p.setPen(QColor(theme.NP_TEXT))
        p.drawText(QRectF(0, 0, w, h), int(Qt.AlignmentFlag.AlignCenter), self._text)
        p.end()


# ---------------------------------------------------------------------------
# Color picker wheel with brightness bar (Settings > Widgets > Colour)
# ---------------------------------------------------------------------------
class ColorWheel(QWidget):
    colorChanged = pyqtSignal(str)

    def __init__(self, color: str = "#ffffff", wheel_size: int = 132, parent=None):
        super().__init__(parent)
        self._wheel_size = wheel_size
        self._hue = 0.0
        self._sat = 0.0
        self._val = 1.0
        self._wheel_img: QImage | None = None
        self._bright_img: QImage | None = None
        self._drag = None
        self.setFixedSize(wheel_size + 4, wheel_size + 44)
        self.set_color(color, emit=False)

    def color(self) -> str:
        c = QColor.fromHsvF(max(0.0, min(0.9999, self._hue)), self._sat,
                            max(0.0, min(1.0, self._val)))
        return c.name()

    def set_color(self, color: str, emit: bool = False):
        c = QColor(color)
        if not c.isValid():
            return
        h, s, v, _a = c.getHsvF()
        if h < 0:
            h = 0.0
        self._hue, self._sat, self._val = float(h), float(s), float(v)
        self._refresh_bright()
        self.update()
        if emit:
            self.colorChanged.emit(self.color())

    def _refresh_bright(self):
        size = 150
        base = QColor.fromHsvF(max(0.0, min(0.9999, self._hue)), self._sat, 1.0)
        img = QImage(size, 4, QImage.Format.Format_RGB32)
        for x in range(size):
            t = x / (size - 1)
            c = QColor.fromRgbF(base.redF() * t, base.greenF() * t, base.blueF() * t)
            for y in range(4):
                img.setPixelColor(x, y, c)
        self._bright_img = img

    def _wheel(self) -> QImage:
        ws = self._wheel_size
        if self._wheel_img is not None and self._wheel_img.width() == ws:
            return self._wheel_img
        img = QImage(ws, ws, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(Qt.GlobalColor.transparent)
        cx = cy = (ws - 1) / 2.0
        radius = ws / 2.0 - 1
        for y in range(ws):
            for x in range(ws):
                dx = x - cx
                dy = y - cy
                dist = math.hypot(dx, dy)
                if dist > radius:
                    continue
                ang = math.degrees(math.atan2(dy, dx)) + 90.0
                if ang < 0:
                    ang += 360.0
                hue = (ang % 360.0) / 360.0
                sat = min(1.0, dist / radius)
                c = QColor.fromHsvF(min(0.9999, hue), sat, 1.0)
                c.setAlpha(255 if dist < radius - 0.8 else int(255 * max(0.0, radius - dist + 0.8)))
                img.setPixelColor(x, y, c)
        self._wheel_img = img
        return img

    def _wheel_geom(self) -> QRectF:
        ws = self._wheel_size
        x = (self.width() - ws) / 2
        return QRectF(x, 0, ws, ws)

    def _bar_geom(self) -> QRectF:
        return QRectF(22, self._wheel_size + 12, self.width() - 44, 10)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        wg = self._wheel_geom()
        p.drawImage(wg.topLeft(), self._wheel())
        # indicator
        ws = self._wheel_size
        cx = wg.center().x()
        cy = wg.center().y()
        r = (ws / 2.0 - 1) * self._sat
        ang = math.radians(self._hue * 360.0 - 90.0)
        ix, iy = cx + r * math.cos(ang), cy + r * math.sin(ang)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(0, 0, 0, 130), 3))
        p.drawEllipse(QPointF(ix, iy), 5, 5)
        p.setPen(QPen(QColor("#ffffff"), 1.6))
        p.drawEllipse(QPointF(ix, iy), 5, 5)
        # brightness bar
        bg = self._bar_geom()
        if self._bright_img is not None:
            p.drawImage(QRectF(bg.left(), bg.top(), bg.width(), bg.height()),
                        self._bright_img)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(theme.NP_BORDER), 1))
        p.drawRoundedRect(bg, 5, 5)
        hx = bg.left() + bg.width() * self._val
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(theme.NP_ACCENT))
        p.drawEllipse(QPointF(hx, bg.center().y()), 6.5, 6.5)
        p.setPen(QPen(QColor(theme.NP_BG), 1.5))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(hx, bg.center().y()), 6.5, 6.5)
        # hex label
        f = QFont(self.font())
        f.setPixelSize(10)
        f.setWeight(QFont.Weight.DemiBold)
        p.setFont(f)
        p.setPen(QColor(theme.NP_SUB))
        p.drawText(QRectF(0, self._wheel_size + 24, self.width(), 16),
                   int(Qt.AlignmentFlag.AlignCenter), self.color().upper())
        p.end()

    def mousePressEvent(self, event):
        pos = event.position()
        wg = self._wheel_geom()
        if wg.contains(pos):
            self._drag = "wheel"
            self._update_wheel(pos)
        elif self._bar_geom().adjusted(-6, -8, 6, 8).contains(pos):
            self._drag = "bright"
            self._update_bright(pos)
        event.accept()

    def mouseMoveEvent(self, event):
        if self._drag == "wheel":
            self._update_wheel(event.position())
        elif self._drag == "bright":
            self._update_bright(event.position())

    def mouseReleaseEvent(self, event):
        self._drag = None
        super().mouseReleaseEvent(event)

    def _update_wheel(self, pos):
        wg = self._wheel_geom()
        radius = self._wheel_size / 2.0 - 1
        dx = pos.x() - wg.center().x()
        dy = pos.y() - wg.center().y()
        dist = math.hypot(dx, dy)
        ang = math.degrees(math.atan2(dy, dx)) + 90.0
        if ang < 0:
            ang += 360.0
        self._hue = (ang % 360.0) / 360.0
        self._sat = min(1.0, dist / radius)
        self._refresh_bright()
        self.update()
        self.colorChanged.emit(self.color())

    def _update_bright(self, pos):
        bg = self._bar_geom()
        self._val = max(0.0, min(1.0, (pos.x() - bg.left()) / max(1.0, bg.width())))
        self.update()
        self.colorChanged.emit(self.color())


__all__ = [
    "draw_icon", "icon_pixmap", "icon_label", "icon_button", "IconButton",
    "ToolbarSeparator", "ToggleSwitch", "Segmented", "NPCombo", "NPSlider",
    "NPButton", "VerticalPillSlider", "DashedFrame", "MiniBar", "RingProgress",
    "ColorWheel",
]
