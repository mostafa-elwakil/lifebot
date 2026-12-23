"""NotchPixel-style island tabs for Rakez Notch.

Ten compact cards that mirror NotchPixel's tab set (music, web, notifications,
shelf, clipboard, widgets, controls, launcher, deck, call) while staying wired
to Rakez's existing services (media, focus timer, tasks, clipboard, shelf,
deck, weather and system controls).
"""
from __future__ import annotations

import time
from datetime import datetime, timedelta

from PyQt6.QtCore import QPointF, QRectF, QSize, Qt, pyqtSignal
from PyQt6.QtGui import (QBrush, QColor, QFont, QFontMetrics, QIcon, QImage,
                         QLinearGradient, QPainter, QPainterPath, QPen, QPixmap)
from PyQt6.QtWidgets import (QAbstractButton, QFileDialog, QFrame, QGridLayout,
                             QHBoxLayout, QLabel, QLineEdit, QListWidget,
                             QListWidgetItem, QPushButton, QSizePolicy, QSlider,
                             QStackedWidget, QVBoxLayout, QWidget)

from .. import i18n, live, system, tools
from . import theme
from .np_widgets import (DashedFrame, IconButton, NPButton, NPCombo, RingProgress,
                         Segmented, VerticalPillSlider, draw_icon, icon_pixmap)


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
def label(text: str = "", size: float = 11.5, weight: int = 400,
          color: str | None = None, parent=None) -> QLabel:
    lbl = QLabel(text, parent)
    px = max(7, int(round(size)))
    w = 700 if weight >= 700 else 600 if weight >= 600 else 500 if weight >= 500 else 400
    f = lbl.font()
    f.setPixelSize(px)
    f.setWeight(QFont.Weight.Bold if weight >= 700 else
                QFont.Weight.DemiBold if weight >= 600 else
                QFont.Weight.Medium if weight >= 500 else QFont.Weight.Normal)
    lbl.setFont(f)
    # Inline font-size/weight: the app-wide stylesheet sets a base font on
    # every widget, so inline values are needed to keep the type hierarchy.
    lbl.setProperty("npFontPx", px)
    lbl.setProperty("npFontWeight", w)
    theme.label_tone(lbl, color or "text")
    return lbl


def bare_button(icon_name: str | None = None, size: int = 26, icon_size: int = 15,
                color: str = "#d6d6da", tip: str = "") -> QPushButton:
    btn = QPushButton()
    btn.setObjectName("bare")
    btn.setFixedSize(size, size)
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    if icon_name:
        tone = theme.tone_spec(color)
        btn.setProperty("npIconName", icon_name)
        btn.setProperty("npIconSize", int(icon_size))
        btn.setProperty("npIconTone", tone)
        btn.setIcon(QIcon(icon_pixmap(icon_name, icon_size, theme.resolve(tone))))
        btn.setIconSize(QSize(icon_size, icon_size))
    if tip:
        btn.setToolTip(tip)
    return btn


def circle_button(icon_name: str, size: int = 20, bg: str = "#ffffff",
                  color: str = "#0b0b0c", icon_size: int = 11,
                  tip: str = "") -> QPushButton:
    btn = QPushButton()
    btn.setObjectName("bare")
    btn.setFixedSize(size, size)
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    bg_tone = theme.bg_tone_spec(bg)
    fg_tone = theme.tone_spec(color)
    btn.setProperty("npBgTone", bg_tone)
    btn.setProperty("npRadius", size // 2)
    btn.setProperty("npIconName", icon_name)
    btn.setProperty("npIconSize", int(icon_size))
    btn.setProperty("npIconTone", fg_tone)
    btn.setStyleSheet(
        f"QPushButton#bare {{ background: {theme.resolve(bg_tone)};"
        f" border-radius: {size // 2}px; }}"
        f"QPushButton#bare:hover {{ background: {theme.hover_bg(bg_tone)}; }}")
    btn.setIcon(QIcon(icon_pixmap(icon_name, icon_size, theme.resolve(fg_tone))))
    btn.setIconSize(QSize(icon_size, icon_size))
    if tip:
        btn.setToolTip(tip)
    return btn


def _mix(a: str, b: str, t: float) -> str:
    return theme.mix(a, b, t)


def _elide(text: str, font: QFont, width: float) -> str:
    fm = QFontMetrics(font)
    return fm.elidedText(str(text or ""), Qt.TextElideMode.ElideRight, max(8, int(width)))


def _human_net(value) -> str:
    try:
        v = float(value or 0.0)
    except (TypeError, ValueError):
        v = 0.0
    for unit in ("B/s", "KB/s", "MB/s", "GB/s"):
        if v < 1024 or unit == "GB/s":
            return f"{v:.0f} {unit}" if unit == "B/s" else f"{v:.1f} {unit}"
        v /= 1024.0
    return "0 B/s"


class BaseNPTab(QWidget):
    """Common lifecycle hooks used by the overlay."""

    def __init__(self, app, parent=None):
        super().__init__(parent)
        self.app = app
        self.setObjectName("npTab")

    def refresh(self):
        pass

    def on_show(self):
        self.refresh()

    def on_tick(self):
        pass


# ---------------------------------------------------------------------------
# Music
# ---------------------------------------------------------------------------
class MusicTab(BaseNPTab):
    def __init__(self, app, parent=None):
        super().__init__(app, parent)
        self._loading = False
        self._drag = False
        self._snap: dict = {}
        self._snap_at = time.time()
        self._cover_hex: str | None = None
        self._build()
        try:
            app.media_changed.connect(self._on_media_changed)
            app.volume_changed.connect(self._on_volume_changed)
        except Exception:
            pass

    @staticmethod
    def _slider_qss() -> str:
        track = theme.NP_BORDER
        accent = theme.NP_ACCENT
        return (
            "QSlider { background: transparent; }"
            f"QSlider::groove:horizontal {{ height: 3px; background: {track};"
            " border-radius: 1.5px; }"
            f"QSlider::sub-page:horizontal {{ background: {accent}; border-radius: 1.5px; }}"
            f"QSlider::add-page:horizontal {{ background: {track};"
            " border-radius: 1.5px; }"
            f"QSlider::handle:horizontal {{ width: 9px; height: 9px; margin: -3px 0;"
            f" border-radius: 4px; background: {accent}; }}")

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 0, 14, 12)
        root.setSpacing(4)

        top = QHBoxLayout()
        top.setSpacing(10)
        self.art = QLabel()
        self.art.setFixedSize(64, 64)
        self.art.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._style_art()
        self.art.setText("♪")
        top.addWidget(self.art, 0, Qt.AlignmentFlag.AlignTop)

        info = QVBoxLayout()
        info.setSpacing(1)
        head = QHBoxLayout()
        head.setSpacing(4)
        self.title = label("Nothing playing", 16, 600)
        self.title.setMinimumWidth(40)
        head.addWidget(self.title, 1)
        self.source_btn = circle_button("music", 22, "tile", "text", 11)
        head.addWidget(self.source_btn, 0, Qt.AlignmentFlag.AlignTop)
        info.addLayout(head)
        self.artist = label("", 12, 400, "#d0d0d6")
        info.addWidget(self.artist)
        info.addStretch(1)

        top.addLayout(info, 1)

        ctrl = QHBoxLayout()
        ctrl.setSpacing(2)
        self.prev_btn = bare_button("prev", 26, 16, "#e6e6ea", "Previous")
        self.play_btn = bare_button("play", 32, 21, "#ffffff", "Play / Pause")
        self.next_btn = bare_button("next", 26, 16, "#e6e6ea", "Next")
        self.prev_btn.clicked.connect(lambda: self.app.media_control("previous"))
        self.play_btn.clicked.connect(lambda: self.app.media_control("play_pause"))
        self.next_btn.clicked.connect(lambda: self.app.media_control("next"))
        ctrl.addWidget(self.prev_btn)
        ctrl.addWidget(self.play_btn)
        ctrl.addWidget(self.next_btn)
        top.setAlignment(ctrl, Qt.AlignmentFlag.AlignVCenter)
        top.addLayout(ctrl)
        root.addLayout(top)
        root.addSpacing(2)

        self.seek = QSlider(Qt.Orientation.Horizontal)
        self.seek.setRange(0, 1000)
        self.seek.setFixedHeight(14)
        self.seek.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.seek.setStyleSheet(self._slider_qss())
        self.seek.sliderPressed.connect(self._seek_pressed)
        self.seek.sliderReleased.connect(self._seek_released)
        root.addWidget(self.seek)

        foot = QHBoxLayout()
        foot.setSpacing(6)
        self.pos_label = label("0:00", 10, 500, "#c8c8ce")
        self.pos_label.setFixedWidth(60)
        foot.addWidget(self.pos_label)
        foot.addStretch(1)
        self.vol_icon = QLabel()
        self.vol_icon.setProperty("npIconName", "volume")
        self.vol_icon.setProperty("npIconSize", 15)
        self.vol_icon.setProperty("npIconTone", "sub")
        self.vol_icon.setPixmap(icon_pixmap("volume", 15, theme.NP_SUB))
        foot.addWidget(self.vol_icon)
        self.vol_slider = QSlider(Qt.Orientation.Horizontal)
        self.vol_slider.setRange(0, 100)
        self.vol_slider.setFixedWidth(96)
        self.vol_slider.setFixedHeight(14)
        self.vol_slider.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.vol_slider.setStyleSheet(self._slider_qss())
        self.vol_slider.valueChanged.connect(self._on_vol_slider)
        foot.addWidget(self.vol_slider)
        self.vol_label = label("--", 1, 400, "#c8c8ce")
        self.vol_label.setFixedWidth(0)
        self.vol_label.hide()
        foot.addWidget(self.vol_label)
        foot.addStretch(1)
        self.dur_label = label("-0:00", 10, 500, "#c8c8ce")
        self.dur_label.setFixedWidth(60)
        self.dur_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        foot.addWidget(self.dur_label)
        root.addLayout(foot)

    def _style_art(self):
        tile = QColor(theme.NP_TEXT if not theme.NP_IS_LIGHT else theme.NP_TEXT)
        tile.setAlpha(26)
        self.art.setStyleSheet(
            f"background: {theme.NP_TILE}; border-radius: 12px;"
            f"font-size: 26px; color: {theme.NP_SUB};")

    def refresh_theme(self):
        self._style_art()
        self.seek.setStyleSheet(self._slider_qss())
        self.vol_slider.setStyleSheet(self._slider_qss())
        snap = self._snap or {}
        self.play_btn.setIcon(QIcon(icon_pixmap("pause" if snap.get("playing") else "play",
                                               20, theme.NP_TEXT)))

    # -- media snapshot handling --
    def _on_media_changed(self, snap: dict):
        snap = snap or {}
        self._snap = dict(snap)
        self._snap_at = time.time()
        title = snap.get("title") or ""
        self.title.setText(title or i18n.t("Nothing playing"))
        self.artist.setText(snap.get("artist") or ("" if title else
                                                   "Play something and it will show up here."))
        self.play_btn.setProperty("npIconName", "pause" if snap.get("playing") else "play")
        self.play_btn.setProperty("npIconTone", "text")
        self.play_btn.setIcon(QIcon(icon_pixmap("pause" if snap.get("playing") else "play",
                                               20, theme.NP_TEXT)))
        art = snap.get("artwork") or b""
        if art:
            pix = QPixmap()
            if pix.loadFromData(art):
                dpr = 2.0
                side = 64 * int(dpr)
                scaled = pix.scaled(side, side,
                                    Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                                    Qt.TransformationMode.SmoothTransformation)
                rounded = QPixmap(side, side)
                rounded.fill(Qt.GlobalColor.transparent)
                rp = QPainter(rounded)
                rp.setRenderHint(QPainter.RenderHint.Antialiasing, True)
                clip = QPainterPath()
                clip.addRoundedRect(QRectF(0, 0, side, side), 24, 24)
                rp.setClipPath(clip)
                rp.drawPixmap(0, 0, scaled)
                rp.end()
                rounded.setDevicePixelRatio(dpr)
                self.art.setPixmap(rounded)
                self.art.setText("")
                self._apply_cover_color(art)
                self.on_tick()
                return
        self.art.setPixmap(QPixmap())
        self.art.setText("♪")
        self._apply_cover_color(b"")
        self.on_tick()

    def _avg_color(self, artwork: bytes) -> str | None:
        if not artwork:
            return None
        img = QImage.fromData(artwork)
        if img.isNull():
            return None
        small = img.scaled(1, 1, Qt.AspectRatioMode.IgnoreAspectRatio,
                           Qt.TransformationMode.SmoothTransformation)
        c = small.pixelColor(0, 0)
        if c.alpha() < 8:
            return None
        return c.name()

    def _apply_cover_color(self, artwork: bytes):
        color = self._avg_color(artwork)
        self._cover_hex = color
        try:
            self.app.notch.set_album_color(color, artwork)
        except TypeError:
            try:
                self.app.notch.set_album_color(color)
            except Exception:
                pass
        except Exception:
            pass

    # -- seek / volume --
    def _seek_pressed(self):
        self._drag = True

    def _seek_released(self):
        self._drag = False
        duration = float(self._snap.get("duration") or 0)
        if duration > 0:
            self.app.media_control("seek", duration * self.seek.value() / 1000.0)

    def _on_vol_slider(self, value: int):
        self.vol_label.setText(f"{value}%")
        if self._loading:
            return
        system.set_volume(value / 100.0)

    def _on_volume_changed(self, level):
        try:
            pct = int(round(float(level) * 100))
        except (TypeError, ValueError):
            pct = 0
        pct = max(0, min(100, pct))
        self._loading = True
        self.vol_slider.setValue(pct)
        self.vol_label.setText(f"{pct}%")
        self._loading = False

    def on_tick(self):
        snap = self._snap or {}
        position = float(snap.get("position") or 0)
        duration = float(snap.get("duration") or 0)
        if snap.get("playing") and duration > 0:
            position += max(0.0, time.time() - self._snap_at)
            position = min(position, duration)
        if not self._drag:
            self.seek.setValue(int(round(position / duration * 1000)) if duration > 0 else 0)
        self.pos_label.setText(tools.format_elapsed(position))
        remaining = max(0.0, duration - position) if duration > 0 else 0.0
        self.dur_label.setText("-" + tools.format_elapsed(remaining))

    def refresh(self):
        self._on_media_changed(self.app.last_media or {})
        self._on_volume_changed(self.app.last_volume if self.app.last_volume is not None else 0.0)


# ---------------------------------------------------------------------------
# Web drawer
# ---------------------------------------------------------------------------
class WebTab(BaseNPTab):
    def __init__(self, app, parent=None):
        super().__init__(app, parent)
        self._build()

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 0, 14, 10)
        root.setSpacing(6)

        self.chips_row = QHBoxLayout()
        self.chips_row.setSpacing(5)
        self.chips: list[QPushButton] = []
        root.addLayout(self.chips_row)

        url_row = QHBoxLayout()
        url_row.setSpacing(6)
        self.url_edit = QLineEdit()
        self.url_edit.setObjectName("npInput")
        self.url_edit.setPlaceholderText(i18n.t("Open a link or search the web"))
        self.url_edit.setFixedHeight(30)
        self.url_edit.returnPressed.connect(self._go)
        url_row.addWidget(self.url_edit, 1)
        self.go_btn = NPButton(i18n.t("Go"), role="whitePill", height=30)
        self.go_btn.clicked.connect(self._go)
        url_row.addWidget(self.go_btn)
        root.addLayout(url_row)

        card = QFrame()
        card.setObjectName("npTile")
        card.setFixedHeight(44)
        cl = QHBoxLayout(card)
        cl.setContentsMargins(9, 6, 9, 6)
        cl.setSpacing(9)
        logo = QLabel()
        logo.setFixedSize(28, 28)
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._logo = logo
        logo.setProperty("npIconName", "sparkle")
        logo.setProperty("npIconSize", 16)
        logo.setProperty("npIconTone", "on_accent")
        self._style_logo()
        cl.addWidget(logo)
        texts = QVBoxLayout()
        texts.setSpacing(0)
        self.rakez_title = label("Rakez", 12, 600)
        texts.addWidget(self.rakez_title)
        texts.addWidget(label(i18n.t("Tasks, focus & your day - one click away"), 9.5, 400,
                              "sub"))
        cl.addLayout(texts, 1)
        self.open_btn = NPButton(i18n.t("Open"), role="whitePill", height=26)
        self.open_btn.clicked.connect(self._open_rakez)
        cl.addWidget(self.open_btn)
        root.addWidget(card)
        self._populate_chips()

    def _populate_chips(self):
        while self.chips_row.count():
            item = self.chips_row.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()
        self.chips = []
        for site in (self.app.cfg.get("web_sites") or [])[:4]:
            name = str(site.get("name") or "").strip()
            url = str(site.get("url") or "").strip()
            if not name or not url:
                continue
            btn = NPButton(name, role="darkPill", height=24)
            btn.clicked.connect(lambda _=False, u=url: self._open(u))
            self.chips_row.addWidget(btn)
            self.chips.append(btn)
        self.chips_row.addStretch(1)

    def _style_logo(self):
        self._logo.setStyleSheet(
            f"background: {theme.NP_ACCENT}; border-radius: 14px;")
        self._logo.setPixmap(icon_pixmap("sparkle", 16, theme.NP_ON_ACCENT))

    def refresh_theme(self):
        self._style_logo()

    def _open_rakez(self):
        """Jump to the embedded Rakez tab (Rakez lives inside the island)."""
        notch = getattr(self.app, "notch", None)
        if notch is not None and getattr(notch, "expanded", False):
            notch.select_tab("rakez")
            return
        try:
            self.app.expand_to("rakez")
        except Exception:
            pass

    def _open(self, url: str):
        url = (url or "").strip()
        if url.startswith("rakez://"):
            self._open_rakez()
            return
        system.open_url(url)

    def _go(self):
        text = self.url_edit.text().strip()
        if not text:
            return
        if text.lower() in ("rakez", "rakez://", "rakez://dashboard", "dashboard", "rkz"):
            self.url_edit.clear()
            self._open_rakez()
            return
        if text.lower().startswith(("http://", "https://")):
            url = text
        elif "." in text and " " not in text:
            url = "https://" + text
        else:
            url = "https://www.google.com/search?q=" + text.replace(" ", "+")
        self.url_edit.clear()
        self._open(url)

    def refresh(self):
        self._populate_chips()


# ---------------------------------------------------------------------------
# Notifications
# ---------------------------------------------------------------------------
class NotificationsTab(BaseNPTab):
    def __init__(self, app, parent=None):
        super().__init__(app, parent)
        self._build()
        try:
            app.reminders_changed.connect(self.refresh)
        except Exception:
            pass

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 0, 12, 10)
        root.setSpacing(6)

        self.list_host = QWidget()
        self.list_layout = QVBoxLayout(self.list_host)
        self.list_layout.setContentsMargins(0, 0, 0, 0)
        self.list_layout.setSpacing(6)
        root.addWidget(self.list_host, 1)

        self.empty_label = label(i18n.t("No notifications yet"), 11.5, 400, "dim")
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.addWidget(self.empty_label, 1)

        foot = QHBoxLayout()
        foot.setSpacing(8)
        foot.addStretch(1)
        self.count_label = label("0 notices", 10.5, 500, "sub")
        foot.addWidget(self.count_label)
        self.clear_btn = bare_button(None, 22, tip="Clear all")
        self.clear_btn.setText(i18n.t("Clear all"))
        self.clear_btn.setFixedWidth(64)
        self.clear_btn.setProperty("npTone", "sub")
        self.clear_btn.setProperty(
            "npCssExtra", "color: $COLOR; font-size: 11px; font-weight: 600;")
        theme.label_tone(self.clear_btn, "sub",
                         "color: $COLOR; font-size: 11px; font-weight: 600;")
        self.clear_btn.clicked.connect(self._clear_all)
        foot.addWidget(self.clear_btn)
        foot.addStretch(1)
        root.addLayout(foot)

    def _clear_widgets(self):
        while self.list_layout.count():
            item = self.list_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()

    def _make_card(self, item: dict) -> QFrame:
        card = QFrame()
        card.setObjectName("npNotif")
        card.setFixedHeight(46)
        lay = QHBoxLayout(card)
        lay.setContentsMargins(9, 6, 10, 6)
        lay.setSpacing(9)
        kind = str(item.get("kind") or "info").lower()
        colors = {"success": "#22c55e", "warning": "#f59e0b", "error": "#ef4444",
                  "info": "#3b82f6"}
        icon = QLabel()
        icon.setFixedSize(28, 28)
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon.setStyleSheet(
            f"background: {colors.get(kind, '#3b82f6')}; border-radius: 8px;")
        icon.setProperty("npIconName", "bell")
        icon.setProperty("npIconSize", 14)
        icon.setProperty("npIconTone", "on_accent")
        icon.setPixmap(icon_pixmap("bell", 14, "#ffffff"))
        lay.addWidget(icon)
        texts = QVBoxLayout()
        texts.setSpacing(0)
        trow = QHBoxLayout()
        trow.setSpacing(6)
        trow.addWidget(label(str(item.get("title") or i18n.t("Notice"))[:40], 11.5, 600), 1)
        trow.addWidget(label(self._ago(item.get("ts", 0)), 9.5, 400, "sub"))
        texts.addLayout(trow)
        body = QLabel(str(item.get("body") or ""))
        body.setFont(label("", 10.5).font())
        body.setProperty("npFontPx", 11)
        body.setProperty("npFontWeight", 400)
        theme.label_tone(body, "sub")
        body.setText(_elide(" ".join(str(item.get("body") or "").split()), body.font(), 268))
        texts.addWidget(body)
        lay.addLayout(texts, 1)
        return card

    @staticmethod
    def _ago(ts) -> str:
        try:
            delta = max(0.0, time.time() - float(ts))
        except (TypeError, ValueError):
            return ""
        ar = False
        try:
            ar = i18n.get_language() == "ar"
        except Exception:
            pass
        if delta < 60:
            return "الآن" if ar else "now"
        if ar:
            if delta < 3600:
                return f"{int(delta // 60)} د"
            if delta < 86400:
                return f"{int(delta // 3600)} س"
            return f"{int(delta // 86400)} ي"
        if delta < 3600:
            return f"{int(delta // 60)}m"
        if delta < 86400:
            return f"{int(delta // 3600)}h"
        return f"{int(delta // 86400)}d"

    def refresh(self):
        self._clear_widgets()
        try:
            items = live.read_notifications(self.app.data_dir)
        except Exception:
            items = []
        items = list(reversed(items))[:3]
        for item in items:
            self.list_layout.addWidget(self._make_card(item))
        self.list_layout.addStretch(1)
        has_any = bool(items)
        self.list_host.setVisible(has_any)
        self.empty_label.setVisible(not has_any)
        count = len(live.read_notifications(self.app.data_dir)) if has_any else 0
        ar = False
        try:
            ar = i18n.get_language() == "ar"
        except Exception:
            pass
        if ar:
            if count == 1:
                text = "ملاحظة واحدة"
            elif count == 2:
                text = "ملاحظتان"
            elif 3 <= count <= 10:
                text = f"{count} ملاحظات"
            else:
                text = f"{count} ملاحظة"
        else:
            text = f"{count} " + (i18n.t("notice") if count == 1
                                  else i18n.t("notices"))
        self.count_label.setText(text)
        self.clear_btn.setVisible(has_any)

    def _clear_all(self):
        try:
            live.clear_notifications(self.app.data_dir)
        except Exception:
            pass
        self.refresh()
        try:
            self.app.refresh_home()
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Shelf (files)
# ---------------------------------------------------------------------------
class ShelfTab(BaseNPTab):
    def __init__(self, app, parent=None):
        super().__init__(app, parent)
        self.setAcceptDrops(True)
        self._build()
        try:
            app.shelf_changed.connect(lambda _msg="": self.refresh())
        except Exception:
            pass

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 0, 12, 10)
        root.setSpacing(6)

        head = QHBoxLayout()
        head.setSpacing(6)
        head.addWidget(label(i18n.t("Shelf"), 13, 600))
        head.addStretch(1)
        self.send_btn = NPButton(i18n.t("Send to phone"), icon_name="phone",
                                 role="whitePill", height=26, icon_size=12)
        self.send_btn.clicked.connect(self._send_to_phone)
        head.addWidget(self.send_btn)
        self.incoming_btn = bare_button("download", 26, 15, "#c8c8ce",
                                        i18n.t("Open downloads folder"))
        self.incoming_btn.clicked.connect(self._open_incoming)
        head.addWidget(self.incoming_btn)
        root.addLayout(head)

        # Hidden compatibility field: holds the phone upload URL while the
        # shelf server is running (the QR dialog is the primary surface).
        self.url_edit = QLineEdit()
        self.url_edit.setReadOnly(True)
        self.url_edit.hide()

        self.drop = DashedFrame(radius=13, color="#34343a", bg="rgba(255,255,255,0.025)")
        self.drop.setFixedHeight(72)
        dl = QStackedWidget()
        dl.setObjectName("shelfDropStack")
        dl.setStyleSheet("QStackedWidget#shelfDropStack { background: transparent; }")
        drop_lay = QVBoxLayout(self.drop)
        drop_lay.setContentsMargins(8, 6, 8, 6)
        drop_lay.addWidget(dl)

        # empty page
        empty = QWidget()
        el = QHBoxLayout(empty)
        el.setContentsMargins(10, 0, 10, 0)
        el.setSpacing(12)
        art = QLabel()
        art.setProperty("npIconName", "folder")
        art.setProperty("npIconSize", 34)
        art.setProperty("npIconTone", "dim")
        art.setPixmap(icon_pixmap("folder", 34, theme.NP_DIM))
        el.addWidget(art)
        ev = QVBoxLayout()
        ev.setSpacing(0)
        ev.addStretch(1)
        drop_ic = QLabel()
        drop_ic.setProperty("npIconName", "download")
        drop_ic.setProperty("npIconSize", 15)
        drop_ic.setProperty("npIconTone", "sub")
        drop_ic.setPixmap(icon_pixmap("download", 15, theme.NP_SUB))
        ev.addWidget(drop_ic)
        ev.addWidget(label(i18n.t("Drop files here"), 12, 600))
        ev.addWidget(label(i18n.t("They wait here until you need them"), 10, 400,
                           "sub"))
        ev.addStretch(1)
        el.addLayout(ev, 1)
        dl.addWidget(empty)

        # list page
        self.list = QListWidget()
        self.list.setObjectName("npList")
        self.list.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.list.itemDoubleClicked.connect(self._open_item)
        dl.addWidget(self.list)
        self._stack = dl
        root.addWidget(self.drop, 1)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        paths = [u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile()]
        if paths:
            self._add_paths(paths)
            event.acceptProposedAction()

    def mouseDoubleClickEvent(self, event):
        self._add_files()
        super().mouseDoubleClickEvent(event)

    def _add_files(self):
        paths, _ = QFileDialog.getOpenFileNames(None, i18n.t("Add files"), "",
                                                "All files (*.*)")
        if paths:
            self._add_paths(paths)

    def _add_paths(self, paths):
        store = self.app.shelf_store
        added = 0
        for path in paths or []:
            try:
                if store.add(path):
                    added += 1
            except Exception:
                pass
        self.refresh()
        if added:
            try:
                self.app.notify("Shelf", f"{added} " + i18n.t("file(s) added"),
                                kind="info", toast=False)
            except Exception:
                pass
        return added

    def _open_item(self, item: QListWidgetItem):
        path = item.data(Qt.ItemDataRole.UserRole)
        if path:
            system.launch_path(path)

    def _open_incoming(self):
        try:
            folder = str(self.app.shelf_store.incoming_dir)
            system.launch_path(folder)
        except Exception:
            pass

    def _send_to_phone(self):
        try:
            if self.app.shelf_server is None or not self.app.shelf_server.running:
                self.app.start_shelf(show_qr=False)
            self.app.show_shelf_qr()
            self.refresh()
        except Exception:
            pass

    def refresh(self):
        self.list.clear()
        server = getattr(self.app, "shelf_server", None)
        try:
            running = bool(server is not None and server.running)
            self.url_edit.setText(server.url() if running else "")
        except Exception:
            self.url_edit.setText("")
        try:
            entries = self.app.shelf_store.entries()
        except Exception:
            entries = []
        for entry in entries:
            item = QListWidgetItem(f"{entry.get('name', '')}   ·   {entry.get('size_label', '')}")
            item.setData(Qt.ItemDataRole.UserRole, entry.get("path"))
            item.setToolTip(entry.get("path", ""))
            self.list.addItem(item)
        self._stack.setCurrentIndex(1 if entries else 0)


# ---------------------------------------------------------------------------
# Clipboard
# ---------------------------------------------------------------------------
class ClipboardTab(BaseNPTab):
    def __init__(self, app, parent=None):
        super().__init__(app, parent)
        self._mode = "all"
        self._pinned_first = False
        self._build()
        try:
            app.bridge_changed.connect(self._on_bridge)
        except Exception:
            pass

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 0, 12, 8)
        root.setSpacing(6)

        head = QHBoxLayout()
        head.setSpacing(6)
        self.seg = Segmented([("all", i18n.t("All")), ("snippets", i18n.t("Snippets"))],
                             "all", height=26)
        self.seg.changed.connect(self._on_mode)
        head.addWidget(self.seg)
        head.addStretch(1)
        self.grid_btn = bare_button("grid", 26, 15, "#c8c8ce", "Toggle layout")
        self.grid_btn.clicked.connect(self._toggle_density)
        head.addWidget(self.grid_btn)
        root.addLayout(head)

        self.stack = QStackedWidget()
        self.stack.setObjectName("shelfStack")
        self.stack.setStyleSheet("QStackedWidget#shelfStack { background: transparent; }")

        # empty state
        empty = QWidget()
        el = QHBoxLayout(empty)
        el.setContentsMargins(8, 8, 8, 8)
        el.setSpacing(12)
        art = DashedFrame(radius=12, color="#34343a")
        art.setFixedSize(92, 74)
        al = QVBoxLayout(art)
        al.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ic = QLabel()
        ic.setProperty("npIconName", "clipboard")
        ic.setProperty("npIconSize", 26)
        ic.setProperty("npIconTone", "dim")
        ic.setPixmap(icon_pixmap("clipboard", 26, theme.NP_DIM))
        ic.setAlignment(Qt.AlignmentFlag.AlignCenter)
        al.addWidget(ic)
        el.addWidget(art)
        ev = QVBoxLayout()
        ev.setSpacing(2)
        ev.addStretch(1)
        self.empty_title = label(i18n.t("Copy anything"), 12.5, 600)
        ev.addWidget(self.empty_title)
        self.empty_desc = label(i18n.t("Ctrl+C, and it lands here. Pin the ones you keep."),
                                10.5, 400, "sub")
        self.empty_desc.setWordWrap(True)
        ev.addWidget(self.empty_desc)
        ev.addStretch(1)
        el.addLayout(ev, 1)
        self.stack.addWidget(empty)

        # list page
        self.list = QListWidget()
        self.list.setObjectName("npList")
        self.list.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.list.itemDoubleClicked.connect(self._copy_item)
        self.stack.addWidget(self.list)
        root.addWidget(self.stack, 1)

    def _on_bridge(self, kind: str):
        if kind in ("clipboard",):
            self.refresh()

    def _on_mode(self, mode: str):
        self._mode = mode
        self.refresh()

    def _toggle_density(self):
        self._pinned_first = not self._pinned_first
        self.refresh()

    def _entries(self) -> list[dict]:
        if self._mode == "snippets":
            out = []
            for i, text in enumerate(self.app.cfg.get("snippets") or []):
                out.append({"id": None, "text": str(text), "pinned": False,
                            "snippet": True})
            return out
        try:
            entries = list(self.app.bridge.clip_entries("", 40))
        except Exception:
            entries = []
        if self._pinned_first:
            entries.sort(key=lambda e: 0 if e.get("pinned") else 1)
        return entries[:12]

    def refresh(self):
        self.list.clear()
        entries = self._entries()
        for entry in entries:
            text = " ".join(str(entry.get("text") or "").split())
            prefix = "★  " if entry.get("pinned") else ""
            item = QListWidgetItem(prefix + (text[:120] or "(empty)"))
            item.setData(Qt.ItemDataRole.UserRole, entry)
            item.setToolTip(str(entry.get("text") or "")[:400])
            self.list.addItem(item)
        self.stack.setCurrentIndex(1 if entries else 0)
        if not entries:
            if self._mode == "snippets":
                self.empty_title.setText(i18n.t("No snippets yet"))
                self.empty_desc.setText(i18n.t(
                    "Add reusable text snippets in Settings > Tools."))
            else:
                self.empty_title.setText(i18n.t("Copy anything"))
                self.empty_desc.setText(i18n.t(
                    "Ctrl+C, and it lands here. Pin the ones you keep."))

    def _copy_item(self, item: QListWidgetItem):
        entry = item.data(Qt.ItemDataRole.UserRole) or {}
        if entry.get("snippet"):
            system.copy_to_clipboard(str(entry.get("text") or ""))
            return
        try:
            self.app.bridge.copy_clip(int(entry.get("id")))
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Widgets (calendar, focus timer, weather, system stats)
# ---------------------------------------------------------------------------
class CalendarTile(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(74)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = self.width(), self.height()
        p.setPen(Qt.PenStyle.NoPen)
        ov = QColor(theme.NP_TEXT)
        ov.setAlpha(17 if not theme.NP_IS_LIGHT else 14)
        p.setBrush(ov)
        p.drawRoundedRect(QRectF(0, 0, w, h), 14, 14)
        now = datetime.now()
        try:
            week = now.isocalendar()[1]
        except Exception:
            week = int(now.strftime("%W"))
        # big day number
        f = QFont(self.font())
        f.setPixelSize(25)
        f.setWeight(QFont.Weight.Bold)
        p.setFont(f)
        p.setPen(QColor(theme.NP_TEXT))
        p.drawText(QRectF(12, 6, 52, 32), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                   str(now.day))
        ar = False
        try:
            ar = i18n.get_language() == "ar"
        except Exception:
            ar = False
        if ar:
            wd_names = ["الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]
            mon_names = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو",
                         "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]
            wd_text = wd_names[now.weekday()]
            mon_text = mon_names[now.month - 1]
            week_text = f"أسبوع {week}"
            letters = ["ح", "ن", "ث", "ر", "خ", "ج", "س"]
        else:
            wd_text = now.strftime("%a").upper()
            mon_text = now.strftime("%b").upper()
            week_text = f"Week {week}"
            letters = ["S", "M", "T", "W", "T", "F", "S"]
        f2 = QFont(self.font())
        f2.setPixelSize(9)
        f2.setWeight(QFont.Weight.DemiBold)
        p.setFont(f2)
        p.setPen(QColor(theme.NP_TEXT))
        p.drawText(QRectF(58, 11, 64, 12), int(Qt.AlignmentFlag.AlignLeft), wd_text)
        p.setPen(QColor(theme.NP_SUB))
        p.drawText(QRectF(58, 23, 64, 12), int(Qt.AlignmentFlag.AlignLeft), mon_text)
        f3 = QFont(self.font())
        f3.setPixelSize(10)
        p.setFont(f3)
        p.setPen(QColor(theme.NP_SUB))
        p.drawText(QRectF(0, 12, w - 12, 12), int(Qt.AlignmentFlag.AlignRight), week_text)
        # week strip (Sunday-first)
        start = now - timedelta(days=(now.weekday() + 1) % 7)
        days = [start + timedelta(days=i) for i in range(7)]
        col_w = (w - 20) / 7.0
        x0 = 10.0
        p.setPen(QColor(theme.NP_DIM))
        f4 = QFont(self.font())
        f4.setPixelSize(9)
        f4.setWeight(QFont.Weight.DemiBold)
        p.setFont(f4)
        for i, day in enumerate(days):
            cx = x0 + col_w * i + col_w / 2
            p.setPen(QColor(theme.NP_DIM))
            p.drawText(QRectF(cx - 10, 41, 20, 11), int(Qt.AlignmentFlag.AlignCenter),
                       letters[i] if ar or day != now else day.strftime("%a")[0])
        f5 = QFont(self.font())
        f5.setPixelSize(9)
        f5.setWeight(QFont.Weight.DemiBold)
        p.setFont(f5)
        for i, day in enumerate(days):
            cx = x0 + col_w * i + col_w / 2
            cell = QRectF(cx - 9, 53, 18, 16)
            if day.date() == now.date():
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(theme.NP_ACCENT))
                p.drawRoundedRect(cell, 6, 6)
                p.setPen(QColor(theme.NP_ON_ACCENT))
            else:
                p.setPen(QColor(theme.NP_SUB))
            p.drawText(cell, int(Qt.AlignmentFlag.AlignCenter), str(day.day))
        p.end()


class FocusTile(QFrame):
    def __init__(self, app, parent=None):
        super().__init__(parent)
        self.app = app
        self.setObjectName("npTile")
        self.setFixedHeight(74)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(9, 8, 8, 8)
        lay.setSpacing(8)
        self.ring = RingProgress(size=44, thickness=3.5)
        lay.addWidget(self.ring, 0, Qt.AlignmentFlag.AlignVCenter)
        col = QVBoxLayout()
        col.setSpacing(1)
        col.addWidget(label(i18n.t("Focus timer"), 11, 600))
        self.sub = label("25 + 5 min", 9.5, 400, theme.NP_SUB)
        col.addWidget(self.sub)
        btns = QHBoxLayout()
        btns.setSpacing(4)
        self.play_btn = circle_button("play", 20, "#f4f4f5", "#0b0b0c", 10,
                                      i18n.t("Start / pause focus timer"))
        self.minus_btn = circle_button("minus", 20, "#2a2a2e", "#d0d0d5", 10, "-1 min")
        self.plus_btn = circle_button("plus", 20, "#2a2a2e", "#d0d0d5", 10, "+1 min")
        self.play_btn.clicked.connect(self._toggle)
        self.minus_btn.clicked.connect(lambda: self._bump(-1))
        self.plus_btn.clicked.connect(lambda: self._bump(1))
        btns.addWidget(self.play_btn)
        btns.addWidget(self.minus_btn)
        btns.addWidget(self.plus_btn)
        btns.addStretch(1)
        col.addLayout(btns)
        col.addStretch(1)
        lay.addLayout(col, 1)
        self.refresh()

    def _toggle(self):
        timer = self.app.bridge.timer
        if timer.running:
            timer.pause()
        else:
            timer.start()
        self.refresh()

    def _bump(self, delta: int):
        cfg = dict(self.app.cfg)
        cfg["focus_min"] = max(1, min(180, int(cfg.get("focus_min", 25)) + delta))
        self.app.cfg["focus_min"] = cfg["focus_min"]
        timer = self.app.bridge.timer
        timer.set_durations(cfg["focus_min"], cfg.get("short_break_min", 5),
                            cfg.get("long_break_min", 15))
        try:
            self.app.save_cfg()
        except Exception:
            pass
        self.refresh()

    def refresh(self):
        snap = self.app.bridge.timer.snapshot()
        self.ring.set_text(snap.get("label") or "25:00")
        self.ring.set_progress(float(snap.get("progress") or 0.0))
        self.sub.setText(f"{int(self.app.cfg.get('focus_min', 25))} + "
                         f"{int(self.app.cfg.get('short_break_min', 5))} min")
        name = "pause" if snap.get("running") else "play"
        self.play_btn.setProperty("npIconName", name)
        self.play_btn.setProperty("npIconTone", "on_accent")
        self.play_btn.setIcon(QIcon(icon_pixmap(name, 10, theme.NP_ON_ACCENT)))


class WeatherTile(QFrame):
    def __init__(self, app, parent=None):
        super().__init__(parent)
        self.app = app
        self.setObjectName("npTile")
        self.setFixedHeight(62)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(11, 7, 11, 7)
        lay.setSpacing(0)
        top = QHBoxLayout()
        self.temp_label = label("--°", 21, 700)
        top.addWidget(self.temp_label)
        top.addStretch(1)
        self.icon = QLabel()
        self.icon.setProperty("npIconName", "sun")
        self.icon.setProperty("npIconSize", 20)
        self.icon.setProperty("npIconTone", "text")
        self.icon.setPixmap(icon_pixmap("sun", 20, theme.NP_TEXT))
        top.addWidget(self.icon)
        lay.addLayout(top)
        self.weather_line = label(i18n.t("Set a city in Settings"), 10, 400, "sub")
        lay.addWidget(self.weather_line)
        self.detail = label("", 9, 400, "dim")
        self.detail.setAlignment(Qt.AlignmentFlag.AlignRight)
        lay.addWidget(self.detail)
        try:
            app.weather_ready.connect(lambda _d: self.refresh())
        except Exception:
            pass
        self.refresh()

    def refresh(self):
        data = self.app.weather or {}
        if data.get("ok"):
            self.temp_label.setText(f"{float(data.get('temp') or 0):g}°")
            self.weather_line.setText(str(data.get("label") or ""))
            self.detail.setText(str(data.get("city") or ""))
        else:
            self.temp_label.setText("--°")
            city = str(self.app.cfg.get("weather_city") or "").strip()
            self.weather_line.setText(city or i18n.t("Set a city in Settings"))
            self.detail.setText("")


class StatsTile(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(62)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.cpu = 0.0
        self.gpu: float | None = None
        self.ram = 0.0
        self.down = 0.0
        self.up = 0.0
        self.battery: float | None = None

    def set_stats(self, stats: dict | None):
        stats = stats or {}
        self.cpu = float(stats.get("cpu") or 0.0)
        self.gpu = stats.get("gpu")
        self.ram = float(stats.get("ram") or 0.0)
        self.down = float(stats.get("net_down") or stats.get("download") or 0.0)
        self.up = float(stats.get("net_up") or stats.get("upload") or 0.0)
        self.battery = stats.get("battery")
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = self.width(), self.height()
        p.setPen(Qt.PenStyle.NoPen)
        ov = QColor(theme.NP_TEXT)
        ov.setAlpha(17 if not theme.NP_IS_LIGHT else 14)
        p.setBrush(ov)
        p.drawRoundedRect(QRectF(0, 0, w, h), 14, 14)
        f = QFont(self.font())
        f.setPixelSize(9)
        f.setWeight(QFont.Weight.DemiBold)
        rows = [("CPU", self.cpu, theme.NP_TEXT), ("GPU", self.gpu, theme.NP_ACCENT),
                ("RAM", self.ram, "#f59e0b")]
        for i, (name, value, color) in enumerate(rows):
            y = 9 + i * 14
            p.setFont(f)
            p.setPen(QColor(theme.NP_SUB))
            p.drawText(QRectF(10, y, 26, 11), int(Qt.AlignmentFlag.AlignLeft |
                                                  Qt.AlignmentFlag.AlignVCenter), name)
            track = QRectF(38, y + 5, max(20, w - 38 - 52), 2.5)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(theme.NP_BORDER))
            p.drawRoundedRect(track, 1.2, 1.2)
            val = max(0.0, min(100.0, float(value or 0.0)))
            if val > 0.5:
                p.setBrush(QColor(color))
                p.drawRoundedRect(QRectF(track.left(), track.top(),
                                         max(2.0, track.width() * val / 100.0), track.height()),
                                  1.2, 1.2)
            p.setPen(QColor(theme.NP_TEXT))
            txt = "--" if value is None else f"{val:.0f}%"
            p.drawText(QRectF(w - 48, y, 38, 11),
                       int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), txt)
        f2 = QFont(self.font())
        f2.setPixelSize(9)
        p.setFont(f2)
        p.setPen(QColor(theme.NP_SUB))
        net = f"↓ {_human_net(self.down)}   ↑ {_human_net(self.up)}"
        p.drawText(QRectF(10, h - 16, w - 20, 12), int(Qt.AlignmentFlag.AlignLeft), net)
        p.end()


class WidgetsTab(BaseNPTab):
    def __init__(self, app, parent=None):
        super().__init__(app, parent)
        root = QGridLayout(self)
        root.setContentsMargins(12, 0, 12, 8)
        root.setHorizontalSpacing(6)
        root.setVerticalSpacing(6)
        self.calendar_tile = CalendarTile()
        self.focus_tile = FocusTile(app)
        self.weather_tile = WeatherTile(app)
        self.stats_tile = StatsTile()
        root.addWidget(self.calendar_tile, 0, 0)
        root.addWidget(self.focus_tile, 0, 1)
        root.addWidget(self.weather_tile, 1, 0)
        root.addWidget(self.stats_tile, 1, 1)
        root.setColumnStretch(0, 1)
        root.setColumnStretch(1, 1)
        try:
            app.timer_finished.connect(lambda _e: self.refresh())
        except Exception:
            pass
        self.refresh()

    def refresh(self):
        self.calendar_tile.update()
        self.focus_tile.refresh()
        self.weather_tile.refresh()
        self.stats_tile.set_stats(self.app.stats)

    def on_tick(self):
        self.focus_tile.refresh()
        self.stats_tile.set_stats(self.app.stats)
        self.calendar_tile.update()


# ---------------------------------------------------------------------------
# Controls
# ---------------------------------------------------------------------------
class ControlTile(QWidget):
    clicked = pyqtSignal()

    def __init__(self, icon_name: str, title: str, accent: str | None = "#3b82f6",
                 chevron: bool = True, parent=None):
        super().__init__(parent)
        self.icon_name = icon_name
        self.title = title
        self.accent = accent
        self.chevron = chevron
        self.on = False
        self.subtitle = "Off"
        self._hover = False
        self.setFixedHeight(49)
        self.setMinimumWidth(56)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)

    def set_state(self, on: bool, subtitle: str | None = None):
        self.on = bool(on)
        if subtitle is not None:
            self.subtitle = subtitle
        self.update()

    def enterEvent(self, event):
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.isEnabled():
            self.clicked.emit()
            event.accept()
            return
        super().mousePressEvent(event)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = self.width(), self.height()
        bg = theme.NP_ROW
        if self.accent and self.on:
            bg = _mix(theme.NP_ROW, self.accent, 0.30)
        if self._hover:
            bg = _mix(bg, "#ffffff" if not theme.NP_IS_LIGHT else "#000000", 0.08)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(bg))
        p.drawRoundedRect(QRectF(0, 0, w, h), 12, 12)
        # icon circle
        cx, cy = 17.0, 15.0
        p.setBrush(QColor(self.accent if (self.accent and self.on) else theme.NP_BORDER))
        if self.icon_name == "battery" and self.accent:
            p.setBrush(QColor(self.accent if self.on else theme.NP_BORDER))
        p.drawEllipse(QPointF(cx, cy), 9.5, 9.5)
        draw_icon(p, self.icon_name, QRectF(cx - 6.5, cy - 6.5, 13, 13),
                  theme.NP_ON_ACCENT if (self.accent and self.on) else theme.NP_TEXT, 1.5)
        # texts
        f = QFont(self.font())
        f.setPixelSize(10)
        f.setWeight(QFont.Weight.DemiBold)
        p.setFont(f)
        p.setPen(QColor(theme.NP_TEXT))
        tw = w - 34 - (14 if self.chevron else 6)
        p.drawText(QRectF(32, 6, max(10, tw), 13),
                   int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                   _elide(self.title, f, tw))
        f2 = QFont(self.font())
        f2.setPixelSize(9)
        p.setFont(f2)
        p.setPen(QColor(theme.NP_SUB))
        p.drawText(QRectF(32, 21, max(10, tw), 12),
                   int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                   _elide(self.subtitle, f2, tw))
        if self.chevron:
            draw_icon(p, "chevron_right", QRectF(w - 15, cy - 5, 10, 10), theme.NP_SUB, 1.5)
        p.end()


class ControlsTab(BaseNPTab):
    def __init__(self, app, parent=None):
        super().__init__(app, parent)
        self._loading = False
        self._build()
        self.refresh()

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 0, 12, 8)
        root.setSpacing(6)

        top = QHBoxLayout()
        top.setSpacing(8)
        self.bright_slider = VerticalPillSlider("sun", 100)
        self.vol_slider = VerticalPillSlider("volume", 50)
        top.addWidget(self.bright_slider)
        top.addWidget(self.vol_slider)
        grid = QGridLayout()
        grid.setHorizontalSpacing(5)
        grid.setVerticalSpacing(5)
        self.wifi_tile = ControlTile("wifi", "Wi-Fi", "#2f7cf6")
        self.bt_tile = ControlTile("bluetooth", "Bluetooth", "#2f7cf6")
        self.night_tile = ControlTile("moon", i18n.t("Night light"), "#f5c451")
        self.focus_tile = ControlTile("focus", i18n.t("Focus"), theme.NP_ACCENT)
        self.mic_tile = ControlTile("mic", i18n.t("Mute"), "#ef4444", chevron=False)
        self.battery_tile = ControlTile("battery", i18n.t("Battery"), "#22c55e",
                                        chevron=False)
        for i, tile in enumerate((self.wifi_tile, self.bt_tile, self.night_tile,
                                  self.focus_tile, self.mic_tile, self.battery_tile)):
            grid.addWidget(tile, i // 3, i % 3)
        top.addLayout(grid, 1)
        root.addLayout(top)

        self.power_seg = Segmented(
            [("balanced", i18n.t("Balanced")), ("ultimate", i18n.t("Ultimate Performance")),
             ("performance", i18n.t("High performance")), ("saver", i18n.t("Power saver"))],
            "balanced", stretch=True, height=28, font_px=9.5)
        root.addWidget(self.power_seg)

        self.bright_slider.valueChanged.connect(self._on_bright)
        self.vol_slider.valueChanged.connect(self._on_vol)
        self.wifi_tile.clicked.connect(lambda: self._toggle_radio("wifi", not self.wifi_tile.on))
        self.bt_tile.clicked.connect(lambda: self._toggle_radio("bluetooth", not self.bt_tile.on))
        self.night_tile.clicked.connect(self._toggle_night)
        self.focus_tile.clicked.connect(
            lambda: system.open_settings_uri("ms-settings:quiethours"))
        self.mic_tile.clicked.connect(self._toggle_mic)
        self.power_seg.changed.connect(self._set_power)

    # -- refresh --
    def refresh(self):
        cfg = self.app.cfg
        self._loading = True
        self.vol_slider.set_value(int(round(float(self.app.last_volume or 0.0) * 100)))
        self._loading = False
        bright = system.get_brightness()
        self._loading = True
        self.bright_slider.set_value(int(bright) if bright is not None else 0)
        self._loading = False
        self._refresh_tiles()

    def _refresh_tiles(self):
        radios = self.app.radio_states if isinstance(self.app.radio_states, dict) else {}
        for tile, key in ((self.wifi_tile, "wifi"), (self.bt_tile, "bluetooth")):
            state = radios.get(key)
            on = bool(state)
            tile.set_state(on, i18n.t("On") if on else i18n.t("Off"))
            if state is None:
                tile.setToolTip(i18n.t("Unavailable on this device"))
            else:
                tile.setToolTip("")
        night = bool(self.app.cfg.get("night_light"))
        self.night_tile.set_state(night, i18n.t("On") if night else i18n.t("Off"))
        running = bool(self.app.bridge.timer.running)
        self.focus_tile.set_state(running, i18n.t("On") if running else i18n.t("Off"))
        muted = bool(self.app.mic_muted)
        self.mic_tile.set_state(muted, i18n.t("Muted") if muted else i18n.t("Sound on"))
        stats = self.app.stats or {}
        bat = stats.get("battery")
        if bat is not None:
            plugged = bool(stats.get("plugged"))
            self.battery_tile.accent = "#22c55e"
            self.battery_tile.set_state(
                True, f"{float(bat):.0f}%" + (" · " + i18n.t("Plugged in") if plugged else ""))
        else:
            self.battery_tile.accent = None
            self.battery_tile.set_state(False, i18n.t("No battery"))
        mode = str(self.app.power_mode or "balanced")
        if mode not in ("balanced", "ultimate", "performance", "saver"):
            mode = "balanced"
        self.power_seg.set_value(mode)

    def refresh_theme(self):
        self.focus_tile.accent = theme.NP_ACCENT
        self.update()

    def on_tick(self):
        self._refresh_tiles()

    # -- actions --
    def _on_bright(self, value: int):
        if self._loading:
            return
        system.set_brightness(int(value))

    def _on_vol(self, value: int):
        if self._loading:
            return
        system.set_volume(int(value) / 100.0)
        self.app.last_volume = int(value) / 100.0
        try:
            self.app.hud.show_hud("volume", int(value))
        except Exception:
            pass

    def _toggle_radio(self, kind: str, on: bool):
        system.set_radio(kind, bool(on))
        try:
            self.app.radio_states = system.radio_states()
        except Exception:
            pass
        self._refresh_tiles()

    def _toggle_night(self):
        enabled = not bool(self.app.cfg.get("night_light"))
        system.set_night_light(enabled)
        self.app.cfg["night_light"] = enabled
        try:
            self.app.save_cfg()
        except Exception:
            pass
        self._refresh_tiles()

    def _toggle_mic(self):
        try:
            self.app.toggle_mic()
        except Exception:
            pass
        self._refresh_tiles()

    def _set_power(self, mode: str):
        system.set_power_mode(mode)
        self.app.power_mode = mode
        try:
            self.app.notify("Power mode", i18n.t(mode.title()), kind="info", toast=True)
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Launcher (capture tools + favourite app slots)
# ---------------------------------------------------------------------------
class SlotButton(QAbstractButton):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.text_initials = ""
        self.filled = False
        self.setFixedSize(46, 46)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def set_app(self, path: str):
        self.filled = bool(path)
        self.text_initials = ""
        if path:
            stem = path.replace("\\", "/").split("/")[-1].rsplit(".", 1)[0]
            parts = [p for p in stem.replace("_", " ").replace("-", " ").split() if p]
            self.text_initials = "".join(p[0] for p in parts[:2]).upper() or stem[:2].upper()
        self.setToolTip(path)
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = self.width(), self.height()
        rect = QRectF(0.8, 0.8, w - 1.6, h - 1.6)
        if self.filled:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(theme.NP_ROW))
            p.drawRoundedRect(rect, 12, 12)
            f = QFont(self.font())
            f.setPixelSize(14)
            f.setWeight(QFont.Weight.Bold)
            p.setFont(f)
            p.setPen(QColor(theme.NP_TEXT))
            p.drawText(rect, int(Qt.AlignmentFlag.AlignCenter), self.text_initials or "A")
        else:
            pen = QPen(QColor(theme.NP_BORDER), 1.2)
            pen.setStyle(Qt.PenStyle.CustomDashLine)
            pen.setDashPattern([3, 3])
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(rect, 12, 12)
            draw_icon(p, "plus", QRectF(w / 2 - 8, h / 2 - 8, 16, 16), theme.NP_SUB, 1.6)
        p.end()


class LauncherTab(BaseNPTab):
    def __init__(self, app, parent=None):
        super().__init__(app, parent)
        self._build()
        try:
            app.recorder_changed.connect(self.refresh)
        except Exception:
            pass
        self.refresh()

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 0, 12, 8)
        root.setSpacing(8)

        tools_row = QHBoxLayout()
        tools_row.setSpacing(6)
        self.shot_btn = NPButton(i18n.t("Screenshot"), icon_name="camera",
                                 role="darkPill", height=32, icon_size=14)
        self.snip_btn = NPButton(i18n.t("Snip"), icon_name="scissors",
                                 role="darkPill", height=32, icon_size=14)
        self.record_btn = NPButton(i18n.t("Record"), icon_name="record",
                                   role="darkPill", height=32, icon_size=14)
        self.shot_btn.clicked.connect(lambda: self.app.take_screenshot())
        self.snip_btn.clicked.connect(lambda: self.app.take_snip())
        self.record_btn.clicked.connect(lambda: self.app.toggle_screen_recording())
        for b in (self.shot_btn, self.snip_btn, self.record_btn):
            b.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            tools_row.addWidget(b)
        root.addLayout(tools_row)

        slots_row = QHBoxLayout()
        slots_row.setSpacing(8)
        self.slots: list[SlotButton] = []
        self.slot_labels: list[QLabel] = []
        for i in range(6):
            col = QVBoxLayout()
            col.setSpacing(2)
            btn = SlotButton()
            btn.clicked.connect(lambda _=False, idx=i: self._click_slot(idx))
            lbl = label("Add", 9, 500, theme.NP_SUB)
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            col.addWidget(btn, 0, Qt.AlignmentFlag.AlignHCenter)
            col.addWidget(lbl)
            slots_row.addLayout(col)
            self.slots.append(btn)
            self.slot_labels.append(lbl)
        slots_row.addStretch(1)
        root.addLayout(slots_row)
        root.addStretch(1)

    def _click_slot(self, index: int):
        favs = self.app.cfg.get("favorite_apps") or [""] * 6
        if index < len(favs) and favs[index]:
            system.launch_path(favs[index])
        else:
            self.app.on_favorite_clicked(index)
            self.refresh()

    def refresh(self):
        favs = list(self.app.cfg.get("favorite_apps") or [])
        while len(favs) < 6:
            favs.append("")
        for i, btn in enumerate(self.slots):
            path = favs[i] if i < len(favs) else ""
            btn.set_app(path)
            if path:
                stem = path.replace("\\", "/").split("/")[-1].rsplit(".", 1)[0]
                self.slot_labels[i].setText(stem[:10])
            else:
                self.slot_labels[i].setText(i18n.t("Add"))
        recording = bool(getattr(self.app, "recorder", None) and self.app.recorder.running)
        self.record_btn.setText(i18n.t("Stop") if recording else i18n.t("Record"))
        tone = "text" if recording else theme.tone_spec("#ff453a")
        self.record_btn.setProperty("npIconTone", tone)
        self.record_btn.setIcon(QIcon(icon_pixmap(
            "record", 14, theme.resolve(tone))))


# ---------------------------------------------------------------------------
# Deck (phone as trackpad / media remote)
# ---------------------------------------------------------------------------
class DeckTab(BaseNPTab):
    def __init__(self, app, parent=None):
        super().__init__(app, parent)
        self._build()
        self.refresh()

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 0, 14, 12)
        root.setSpacing(3)

        root.addWidget(label(i18n.t("Your phone, as a deck for this PC"), 14, 600))
        for text in (i18n.t("A trackpad, music, apps, and modes for games and slides."),
                     i18n.t("With the free Rakez Notch Deck web app on your phone."),
                     i18n.t("Off until you turn it on. Allow each phone here.")):
            root.addWidget(label(text, 10.5, 400, "#b8b8be"))
        root.addStretch(1)

        self.url_edit = QLineEdit()
        self.url_edit.setObjectName("npInput")
        self.url_edit.setReadOnly(True)
        self.url_edit.setFixedHeight(26)
        self.url_edit.hide()
        root.addWidget(self.url_edit)

        btns = QHBoxLayout()
        btns.setSpacing(6)
        self.turn_btn = NPButton(i18n.t("Turn on"), icon_name="power", role="whitePill",
                                 height=30, icon_size=13)
        self.turn_btn.clicked.connect(self._toggle)
        btns.addWidget(self.turn_btn)
        self.app_btn = NPButton(i18n.t("Get the app"), icon_name="phone", role="darkPill",
                                height=30, icon_size=13)
        self.app_btn.clicked.connect(self._show_qr)
        btns.addWidget(self.app_btn)
        self.qr_btn = NPButton(i18n.t("Show QR"), icon_name="grid", role="darkPill",
                               height=30, icon_size=13)
        self.qr_btn.clicked.connect(self._show_qr)
        self.qr_btn.hide()
        btns.addWidget(self.qr_btn)
        btns.addStretch(1)
        root.addLayout(btns)

    def _is_running(self) -> bool:
        server = self.app.deck_server
        return bool(server is not None and server.running)

    def _toggle(self):
        if self._is_running():
            self.app.stop_deck()
        else:
            self.app.start_deck(show_qr=False)
        self.refresh()

    def _show_qr(self):
        if not self._is_running():
            self.app.start_deck(show_qr=False)
            self.refresh()
        self.app.show_deck_qr()

    def refresh(self):
        running = self._is_running()
        server = self.app.deck_server
        url = server.url() if running and server is not None else ""
        self.url_edit.setText(url)
        self.url_edit.setVisible(running)
        self.qr_btn.setVisible(running)
        self.turn_btn.setText(i18n.t("Turn off") if running else i18n.t("Turn on"))
        self.turn_btn.setProperty("npIconTone", "on_accent")
        self.turn_btn.setIcon(QIcon(icon_pixmap(
            "power", 13, theme.NP_ON_ACCENT)))


# ---------------------------------------------------------------------------
# Call (mic / speaker test before a call)
# ---------------------------------------------------------------------------
class MicCircle(QAbstractButton):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.muted = False
        self.setFixedSize(58, 58)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def set_muted(self, muted: bool):
        self.muted = bool(muted)
        self.setToolTip(i18n.t("Unmute microphone") if self.muted
                        else i18n.t("Mute microphone"))
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = self.width(), self.height()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(theme.NP_ROW_HOVER))
        p.drawEllipse(QPointF(w / 2, h / 2), w / 2, h / 2)
        color = "#f87171" if self.muted else theme.NP_TEXT
        draw_icon(p, "mic", QRectF(w / 2 - 13, h / 2 - 13, 26, 26), color, 1.7)
        if self.muted:
            p.setPen(QPen(QColor("#f87171"), 2.0))
            p.drawLine(QPointF(w / 2 - 13, h / 2 + 13), QPointF(w / 2 + 13, h / 2 - 13))
        p.end()


class CallTab(BaseNPTab):
    def __init__(self, app, parent=None):
        super().__init__(app, parent)
        self._camera = None
        self._session = None
        self._preview_on = False
        self._preview_dialog = None
        self._build()
        self._sync_mic()

    def _build(self):
        root = QHBoxLayout(self)
        root.setContentsMargins(14, 0, 14, 12)
        root.setSpacing(14)

        left = QVBoxLayout()
        left.setSpacing(4)
        left.addWidget(label("", 4))
        self.mic_btn = MicCircle()
        self.mic_btn.clicked.connect(self._toggle_mic)
        left.addWidget(self.mic_btn, 0, Qt.AlignmentFlag.AlignHCenter)
        self.mic_status = label("Mic on", 11.5, 600)
        self.mic_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        left.addWidget(self.mic_status)
        self.mic_hint = label("Click to mute", 9.5, 400, theme.NP_SUB)
        self.mic_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        left.addWidget(self.mic_hint)
        self.call_clock = label("", 9.5, 500, theme.NP_SUB)
        self.call_clock.setAlignment(Qt.AlignmentFlag.AlignCenter)
        left.addWidget(self.call_clock)
        left.addStretch(1)
        root.addLayout(left)

        right = QVBoxLayout()
        right.setSpacing(4)
        right.addWidget(label(i18n.t("Ready for calls"), 14, 600))
        right.addWidget(label(i18n.t("Test your mic and speaker before you join."),
                              10.5, 400, theme.NP_SUB))
        right.addSpacing(2)

        out_row = QHBoxLayout()
        out_row.setSpacing(5)
        self.output_combo = NPCombo()
        self.output_combo.setFixedHeight(28)
        self.output_combo.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.test_out_btn = NPButton(i18n.t("Test"), role="darkPill", height=28)
        self.test_out_btn.clicked.connect(self._test_speaker)
        out_row.addWidget(self.output_combo, 1)
        out_row.addWidget(self.test_out_btn)
        right.addLayout(out_row)

        in_row = QHBoxLayout()
        in_row.setSpacing(5)
        self.input_combo = NPCombo()
        self.input_combo.setFixedHeight(28)
        self.input_combo.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.test_in_btn = NPButton(i18n.t("Test"), role="darkPill", height=28)
        self.test_in_btn.clicked.connect(self._test_mic)
        in_row.addWidget(self.input_combo, 1)
        in_row.addWidget(self.test_in_btn)
        right.addLayout(in_row)

        cam_row = QHBoxLayout()
        cam_row.setSpacing(5)
        self.cam_btn = NPButton(i18n.t("Check camera"), icon_name="camera",
                                role="darkPill", height=28, icon_size=13)
        self.cam_btn.clicked.connect(self._toggle_camera)
        cam_row.addWidget(self.cam_btn)
        cam_row.addStretch(1)
        right.addLayout(cam_row)
        right.addStretch(1)
        root.addLayout(right, 1)
        self._populate_devices()

    def _populate_devices(self):
        try:
            devices = system.audio_devices()
        except Exception:
            devices = {"outputs": [], "inputs": []}
        for combo, key in ((self.output_combo, "outputs"), (self.input_combo, "inputs")):
            names = [str(n) for n in (devices.get(key) or []) if str(n).strip()]
            if not names:
                names = [i18n.t("Default device")]
            current = combo.currentText()
            if combo.count() == len(names) and [combo.itemText(i) for i in range(combo.count())] == names:
                continue
            combo.blockSignals(True)
            combo.clear()
            combo.addItems(names)
            if current in names:
                combo.setCurrentIndex(names.index(current))
            combo.blockSignals(False)

    def refresh(self):
        self._sync_mic()
        self._populate_devices()
        running = bool(getattr(self.app, "recorder", None) and self.app.recorder.running)
        if running:
            self.cam_btn.setProperty("npIconTone", theme.tone_spec("#ff453a"))
            self.cam_btn.setIcon(QIcon(icon_pixmap("record", 13, "#ff453a")))
        self.on_tick()

    def _sync_mic(self):
        muted = system.get_mic_mute()
        is_muted = bool(muted) if muted is not None else bool(self.app.cfg.get("mic_muted"))
        self.mic_status.setText(i18n.t("Muted") if is_muted else i18n.t("Unmuted"))
        self.mic_hint.setText(i18n.t("Click to unmute") if is_muted else i18n.t("Click to mute"))
        self.mic_btn.set_muted(is_muted)

    def _toggle_mic(self):
        try:
            self.app.toggle_mic()
        except Exception:
            pass
        self._sync_mic()

    def _test_speaker(self):
        try:
            self.app.hud.show_hud("volume", int(round(float(self.app.last_volume or 0.5) * 100)),
                                  text=i18n.t("Speaker test"))
        except Exception:
            pass

    def _test_mic(self):
        try:
            self.app.hud.show_hud("mic", 0 if self.app.mic_muted else 100,
                                  text=i18n.t("Muted") if self.app.mic_muted
                                  else i18n.t("Unmuted"))
        except Exception:
            pass

    def on_tick(self):
        self._sync_mic()
        if self.app.mic_in_use:
            self.call_clock.setText(tools.format_elapsed(self.app.mic_use_seconds))
        else:
            self.call_clock.setText("")

    # -- camera preview (small floating window) --
    def _toggle_camera(self):
        if self._preview_on:
            self.stop_camera()
        else:
            self.start_camera()

    def start_camera(self) -> bool:
        if self._preview_on:
            return True
        try:
            from PyQt6.QtMultimedia import QCamera, QMediaCaptureSession, QMediaDevices
            from PyQt6.QtMultimediaWidgets import QVideoWidget
            from PyQt6.QtWidgets import QDialog
            devices = QMediaDevices.videoInputs()
            if not devices:
                try:
                    self.app.notify("Camera", i18n.t("No camera found"), kind="warning",
                                    toast=True)
                except Exception:
                    pass
                self._preview_on = False
                return False
            dialog = QDialog(None)
            dialog.setWindowTitle(i18n.t("Camera preview"))
            dialog.resize(360, 240)
            dl = QVBoxLayout(dialog)
            dl.setContentsMargins(0, 0, 0, 0)
            video = QVideoWidget()
            dl.addWidget(video)
            self._camera = QCamera(devices[0])
            self._session = QMediaCaptureSession()
            self._session.setCamera(self._camera)
            self._session.setVideoOutput(video)
            dialog.finished.connect(lambda _r: self.stop_camera())
            dialog.show()
            self._camera.start()
            self._preview_dialog = dialog
            self._video = video
            self._preview_on = True
            self.cam_btn.setText(i18n.t("Stop camera"))
            return True
        except Exception:
            self._preview_on = False
            self._camera = None
            self._session = None
            return False

    def stop_camera(self):
        cam = self._camera
        self._camera = None
        if cam is not None:
            try:
                cam.stop()
            except Exception:
                pass
        dialog = self._preview_dialog
        self._preview_dialog = None
        if dialog is not None:
            try:
                dialog.close()
                dialog.deleteLater()
            except Exception:
                pass
        self._session = None
        self._preview_on = False
        self.cam_btn.setText(i18n.t("Check camera"))


__all__ = [
    "BaseNPTab", "MusicTab", "WebTab", "NotificationsTab", "ShelfTab",
    "ClipboardTab", "WidgetsTab", "ControlsTab", "LauncherTab", "DeckTab",
    "CallTab",
]
