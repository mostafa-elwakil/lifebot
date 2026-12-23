"""Inline Rakez tab for the island card.

Everything Rakez can do is available without leaving the notch: tasks
(quick add, priority, category, project, estimate, current task, done),
projects with progress, the focus timer (durations, cycles, logged sessions),
the Hermes coach (morning plan, daily review, unblock a snag), analytics
(today + last 7 days + category breakdown + recent sessions), reminders and
integration/sync status with a manual sync button.
"""
from __future__ import annotations

import threading
from datetime import date, datetime

from PyQt6.QtCore import QRectF, QSize, Qt
from PyQt6.QtGui import QColor, QFont, QPainter
from PyQt6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QLineEdit,
                             QListWidget, QListWidgetItem, QPlainTextEdit,
                             QSizePolicy, QStackedWidget, QVBoxLayout, QWidget)

from .. import i18n
from ..bridge import CATEGORIES, PRIORITIES
from . import theme
from .np_tabs import BaseNPTab, bare_button, circle_button, label
from .np_widgets import (MiniBar, NPButton, NPCombo, RingProgress, Segmented)

_SECTION_ORDER = ["tasks", "projects", "focus", "coach", "stats", "reminders", "sync"]
_PRIORITY_COLORS = {"high": "#f87171", "medium": "#f59e0b", "low": "#71717a"}


def _short(text: str, limit: int = 46) -> str:
    text = " ".join(str(text or "").split())
    if len(text) <= limit:
        return text
    return text[: max(1, limit - 1)].rstrip() + "…"


def _row_host() -> QWidget:
    w = QWidget()
    w.setObjectName("rakezRow")
    # Scoped selector: a bare "background: transparent" cascades to child
    # buttons and wipes their app-stylesheet pill backgrounds.
    w.setStyleSheet("QWidget#rakezRow { background: transparent; }")
    w.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
    return w


class WeekBars(QWidget):
    """Small 7-day focus-minutes bar chart."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._days: list[dict] = []
        self.setFixedHeight(54)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setToolTip(i18n.t("Focus minutes over the last 7 days"))

    def set_data(self, days: list[dict]):
        self._days = list(days or [])[-7:]
        self.setToolTip(i18n.t("Focus minutes over the last 7 days"))
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = self.width(), self.height()
        p.setPen(Qt.PenStyle.NoPen)
        ov = QColor(theme.NP_TEXT)
        ov.setAlpha(15 if not theme.NP_IS_LIGHT else 12)
        p.setBrush(ov)
        p.drawRoundedRect(QRectF(0, 0, w, h), 12, 12)
        days = self._days
        if not days:
            f = QFont(self.font())
            f.setPixelSize(9)
            p.setFont(f)
            p.setPen(QColor(theme.NP_SUB))
            p.drawText(QRectF(0, 0, w, h), int(Qt.AlignmentFlag.AlignCenter),
                       i18n.t("No focus sessions yet"))
            p.end()
            return
        ar = i18n.get_language() == "ar"
        en_letters = ["M", "T", "W", "T", "F", "S", "S"]
        ar_letters = ["ن", "ث", "ر", "خ", "ج", "س", "ح"]
        today = date.today()
        peak = max(30, max(int(d.get("minutes") or 0) for d in days))
        pad = 9.0
        col_w = (w - pad * 2) / float(max(1, len(days)))
        base_y = h - 16.0
        max_h = h - 30.0
        f = QFont(self.font())
        f.setPixelSize(8)
        f.setWeight(QFont.Weight.DemiBold)
        p.setFont(f)
        for i, item in enumerate(days):
            cx = pad + col_w * i + col_w / 2.0
            minutes = int(item.get("minutes") or 0)
            try:
                wd = date.fromisoformat(str(item.get("date"))).weekday()
            except Exception:
                wd = i
            is_today = str(item.get("date")) == today.isoformat()
            bar_w = max(7.0, min(16.0, col_w * 0.42))
            p.setPen(Qt.PenStyle.NoPen)
            track = QColor(theme.NP_TEXT)
            track.setAlpha(18 if not theme.NP_IS_LIGHT else 14)
            p.setBrush(track)
            p.drawRoundedRect(QRectF(cx - bar_w / 2, base_y - max_h, bar_w, max_h), 3, 3)
            bh = max_h * min(1.0, minutes / float(peak))
            if minutes > 0:
                p.setBrush(QColor(theme.NP_ACCENT if is_today else theme.NP_SUB))
                p.drawRoundedRect(QRectF(cx - bar_w / 2, base_y - max(3.0, bh), bar_w,
                                         max(3.0, bh)), 3, 3)
            p.setPen(QColor(theme.NP_TEXT if is_today else theme.NP_SUB))
            letter = (ar_letters if ar else en_letters)[wd % 7]
            p.drawText(QRectF(cx - 10, h - 14, 20, 12),
                       int(Qt.AlignmentFlag.AlignCenter), letter)
        p.end()


class RakezTab(BaseNPTab):
    def __init__(self, app, parent=None):
        super().__init__(app, parent)
        self._tr: list[tuple[QWidget, str, str]] = []
        self._pending_coach: str | None = None
        self._last_sync: dict | None = None
        self._syncing = False
        self.task_rows: list[dict] = []
        self.project_rows: list[dict] = []
        self.reminder_rows: list[dict] = []
        self.sync_rows: dict[str, dict] = {}
        self.stat_values: dict[str, QLabel] = {}
        self.duration_widgets: dict[str, dict] = {}
        self._build()
        for signal_name, slot in (
                ("bridge_changed", self._on_bridge),
                ("coach_ready", self._on_coach_ready),
                ("timer_finished", self._on_timer_finished),
                ("reminders_changed", self._refresh_reminders)):
            try:
                getattr(app, signal_name).connect(slot)
            except Exception:
                pass
        self.refresh()

    # ------------------------------------------------------------ helpers
    def _tlabel(self, key: str, size: float = 10.5, weight: int = 500,
                color: str | None = None) -> QLabel:
        lbl = label(i18n.t(key), size, weight, color)
        self._tr.append((lbl, "text", key))
        return lbl

    def _tbutton(self, key: str, role: str = "darkPill", height: int = 26,
                 icon_name: str | None = None) -> NPButton:
        btn = NPButton(i18n.t(key), icon_name=icon_name, role=role, height=height)
        self._tr.append((btn, "text", key))
        return btn

    def _tinput(self, placeholder_key: str, height: int = 28) -> QLineEdit:
        edit = QLineEdit()
        edit.setObjectName("npInput")
        edit.setFixedHeight(height)
        edit.setPlaceholderText(i18n.t(placeholder_key))
        self._tr.append((edit, "placeholder", placeholder_key))
        return edit

    def _page(self) -> tuple[QWidget, QVBoxLayout]:
        page = QWidget()
        page.setObjectName("rakezPage")
        page.setStyleSheet("QWidget#rakezPage { background: transparent; }")
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(5)
        return page, lay

    # -------------------------------------------------------------- build
    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 0, 12, 8)
        root.setSpacing(5)

        self._section_labels = [
            ("tasks", "Tasks"), ("projects", "Projects"), ("focus", "Focus"),
            ("coach", "Coach"), ("stats", "Stats"),
            ("reminders", "Reminders"), ("sync", "Sync"),
        ]
        self.sections = Segmented(
            [(key, i18n.t(text)) for key, text in self._section_labels],
            "tasks", columns=4, stretch=True, font_px=9.5)
        self.sections.changed.connect(self._show_section)
        root.addWidget(self.sections)

        self.stack = QStackedWidget()
        self.stack.setObjectName("npStack")
        self.stack.setStyleSheet("QStackedWidget#npStack { background: transparent; }")
        builders = {
            "tasks": self._build_tasks,
            "projects": self._build_projects,
            "focus": self._build_focus,
            "coach": self._build_coach,
            "stats": self._build_stats,
            "reminders": self._build_reminders,
            "sync": self._build_sync,
        }
        self._pages: dict[str, QWidget] = {}
        for key in _SECTION_ORDER:
            page = builders[key]()
            self._pages[key] = page
            self.stack.addWidget(page)
        root.addWidget(self.stack, 1)

    def _build_tasks(self) -> QWidget:
        page, lay = self._page()
        add = QHBoxLayout()
        add.setSpacing(4)
        self.task_edit = self._tinput("Add a task...")
        self.task_edit.returnPressed.connect(self._add_task)
        add.addWidget(self.task_edit, 1)
        self.task_add_btn = self._tbutton("Add", "whitePill", 28)
        self.task_add_btn.clicked.connect(self._add_task)
        add.addWidget(self.task_add_btn)
        lay.addLayout(add)

        opts = QHBoxLayout()
        opts.setSpacing(4)
        self.cat_combo = NPCombo()
        self.cat_combo.setFixedHeight(26)
        for cat in CATEGORIES:
            self.cat_combo.addItem(i18n.t(cat), cat)
        self.prio_combo = NPCombo()
        self.prio_combo.setFixedHeight(26)
        for prio in PRIORITIES:
            self.prio_combo.addItem(i18n.t(prio.capitalize()), prio)
        self.prio_combo.setCurrentIndex(1)
        self.project_combo = NPCombo()
        self.project_combo.setFixedHeight(26)
        opts.addWidget(self.cat_combo, 3)
        opts.addWidget(self.prio_combo, 2)
        opts.addWidget(self.project_combo, 3)
        lay.addLayout(opts)

        self.task_list = QListWidget()
        self.task_list.setObjectName("npList")
        self.task_list.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.task_list.setSelectionMode(QListWidget.SelectionMode.NoSelection)
        self.task_list.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.task_list.setStyleSheet("QListWidget#npList { background: transparent; }")
        lay.addWidget(self.task_list, 1)
        self.task_empty = self._tlabel("No open tasks", 10.5, 400, theme.NP_DIM)
        self.task_empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self.task_empty, 1)

        foot = QHBoxLayout()
        foot.setSpacing(6)
        self.current_label = label("", 9.5, 500, theme.NP_SUB)
        foot.addWidget(self.current_label, 1)
        self.clear_done_btn = self._tbutton("Clear done", "darkPill", 24)
        self.clear_done_btn.clicked.connect(self._clear_done)
        foot.addWidget(self.clear_done_btn)
        lay.addLayout(foot)
        return page

    def _build_projects(self) -> QWidget:
        page, lay = self._page()
        add = QHBoxLayout()
        add.setSpacing(4)
        self.project_edit = self._tinput("New project name...")
        self.project_edit.returnPressed.connect(self._add_project)
        add.addWidget(self.project_edit, 1)
        self.project_add_btn = self._tbutton("Add", "whitePill", 28)
        self.project_add_btn.clicked.connect(self._add_project)
        add.addWidget(self.project_add_btn)
        lay.addLayout(add)

        self.project_list = QListWidget()
        self.project_list.setObjectName("npList")
        self.project_list.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.project_list.setSelectionMode(QListWidget.SelectionMode.NoSelection)
        self.project_list.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.project_list.setStyleSheet("QListWidget#npList { background: transparent; }")
        lay.addWidget(self.project_list, 1)
        self.project_empty = self._tlabel("No projects yet", 10.5, 400, theme.NP_DIM)
        self.project_empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self.project_empty, 1)
        self.project_hint = self._tlabel(
            "Assign tasks to a project from the Tasks tab.", 9, 400, theme.NP_DIM)
        lay.addWidget(self.project_hint)
        return page

    def _build_focus(self) -> QWidget:
        page, lay = self._page()
        top = QHBoxLayout()
        top.setSpacing(10)
        self.focus_ring = RingProgress(size=64, thickness=4.5)
        top.addWidget(self.focus_ring, 0, Qt.AlignmentFlag.AlignVCenter)
        col = QVBoxLayout()
        col.setSpacing(2)
        self.focus_mode_label = label("", 12, 600)
        col.addWidget(self.focus_mode_label)
        self.focus_task_label = label("", 9.5, 400, theme.NP_SUB)
        col.addWidget(self.focus_task_label)
        btns = QHBoxLayout()
        btns.setSpacing(4)
        self.focus_play_btn = circle_button(
            "play", 26, "#f4f4f5", "#0b0b0c", 12,
            i18n.t("Start / pause focus timer"))
        self.focus_play_btn.clicked.connect(self._toggle_timer)
        btns.addWidget(self.focus_play_btn)
        self.focus_reset_btn = self._tbutton("Reset", "darkPill", 24)
        self.focus_reset_btn.clicked.connect(lambda: self._timer_action("reset"))
        btns.addWidget(self.focus_reset_btn)
        self.focus_skip_btn = self._tbutton("Skip", "darkPill", 24)
        self.focus_skip_btn.clicked.connect(lambda: self._timer_action("skip"))
        btns.addWidget(self.focus_skip_btn)
        btns.addStretch(1)
        col.addLayout(btns)
        col.addStretch(1)
        top.addLayout(col, 1)
        lay.addLayout(top)

        durs = QHBoxLayout()
        durs.setSpacing(4)
        for key, title in (("focus_min", "Focus"), ("short_break_min", "Short break"),
                           ("long_break_min", "Long break")):
            durs.addWidget(self._make_stepper(key, title), 1)
        lay.addLayout(durs)
        self.focus_meta = label("", 9.5, 400, theme.NP_SUB)
        self.focus_meta.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self.focus_meta)
        self.focus_hint = self._tlabel(
            "Pick a current task in the Tasks tab to log focus sessions against it.",
            9, 400, theme.NP_DIM)
        self.focus_hint.setWordWrap(True)
        lay.addWidget(self.focus_hint)
        lay.addStretch(1)
        return page

    def _make_stepper(self, key: str, title: str) -> QWidget:
        box = QWidget()
        box.setObjectName("rakezStepper")
        box.setStyleSheet("QWidget#rakezStepper { background: transparent; }")
        lay = QVBoxLayout(box)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(1)
        cap = label(i18n.t(title), 8.5, 500, theme.NP_DIM)
        cap.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(cap)
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(2)
        minus = circle_button("minus", 18, "#26262a", "#d0d0d5", 9, "-1 min")
        plus = circle_button("plus", 18, "#26262a", "#d0d0d5", 9, "+1 min")
        val = label("25", 11, 600)
        val.setAlignment(Qt.AlignmentFlag.AlignCenter)
        val.setMinimumWidth(22)
        minus.clicked.connect(lambda _=False, k=key: self._bump_duration(k, -1))
        plus.clicked.connect(lambda _=False, k=key: self._bump_duration(k, 1))
        row.addStretch(1)
        row.addWidget(minus)
        row.addWidget(val)
        row.addWidget(plus)
        row.addStretch(1)
        lay.addLayout(row)
        self.duration_widgets[key] = {"value": val, "title": title, "caption": cap}
        return box

    def _build_coach(self) -> QWidget:
        page, lay = self._page()
        head = QHBoxLayout()
        head.setSpacing(4)
        self.coach_status = label("", 9, 500, theme.NP_SUB)
        head.addWidget(self.coach_status, 1)
        self.coach_plan_btn = self._tbutton("Morning plan", "whitePill", 24)
        self.coach_plan_btn.clicked.connect(lambda: self._run_coach("plan"))
        self.coach_review_btn = self._tbutton("Daily review", "darkPill", 24)
        self.coach_review_btn.clicked.connect(lambda: self._run_coach("review"))
        head.addWidget(self.coach_plan_btn)
        head.addWidget(self.coach_review_btn)
        lay.addLayout(head)

        snag = QHBoxLayout()
        snag.setSpacing(4)
        self.snag_edit = self._tinput("What is blocking you?", 26)
        self.snag_edit.returnPressed.connect(lambda: self._run_coach("snag"))
        snag.addWidget(self.snag_edit, 1)
        self.coach_snag_btn = self._tbutton("Unblock me", "darkPill", 26)
        self.coach_snag_btn.clicked.connect(lambda: self._run_coach("snag"))
        snag.addWidget(self.coach_snag_btn)
        lay.addLayout(snag)

        self.coach_text = QPlainTextEdit()
        self.coach_text.setReadOnly(True)
        self.coach_text.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.coach_text.setPlaceholderText(
            i18n.t("Ask the coach for a plan, a review, or help getting unstuck."))
        self._tr.append((self.coach_text, "placeholder",
                         "Ask the coach for a plan, a review, or help getting unstuck."))
        self._style_coach_text()
        self.coach_text.setMinimumHeight(70)
        lay.addWidget(self.coach_text, 1)
        return page

    def _style_coach_text(self):
        self.coach_text.setStyleSheet(
            f"QPlainTextEdit {{ background: {theme.NP_CARD};"
            f" border: 1px solid {theme.NP_BORDER}; border-radius: 12px;"
            f" padding: 6px; color: {theme.NP_TEXT}; font-size: 11px; }}")

    def refresh_theme(self):
        self._style_coach_text()
        self._apply_sync_dots()

    def _build_stats(self) -> QWidget:
        page, lay = self._page()
        chips = QHBoxLayout()
        chips.setSpacing(4)
        for key, title in (("focus_minutes", "Focus min"), ("sessions", "Sessions"),
                           ("tasks_done_today", "Done today"), ("streak_days", "Streak")):
            chips.addWidget(self._make_stat_chip(key, title), 1)
        lay.addLayout(chips)
        self.week_bars = WeekBars()
        lay.addWidget(self.week_bars)
        self.cat_label = label("", 9.5, 400, theme.NP_SUB)
        self.cat_label.setWordWrap(True)
        lay.addWidget(self.cat_label)
        self.session_list = QListWidget()
        self.session_list.setObjectName("npList")
        self.session_list.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.session_list.setSelectionMode(QListWidget.SelectionMode.NoSelection)
        self.session_list.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.session_list.setStyleSheet("QListWidget#npList { background: transparent; }")
        lay.addWidget(self.session_list, 1)
        return page

    def _make_stat_chip(self, key: str, title: str) -> QFrame:
        chip = QFrame()
        chip.setObjectName("npTile")
        chip.setFixedHeight(44)
        lay = QVBoxLayout(chip)
        lay.setContentsMargins(8, 4, 8, 4)
        lay.setSpacing(0)
        val = label("0", 14, 700)
        lay.addWidget(val)
        cap = label(i18n.t(title), 8.5, 400, theme.NP_DIM)
        lay.addWidget(cap)
        self.stat_values[key] = val
        return chip

    def _build_reminders(self) -> QWidget:
        page, lay = self._page()
        add = QHBoxLayout()
        add.setSpacing(4)
        self.reminder_edit = self._tinput("Remind me to...", 28)
        self.reminder_edit.returnPressed.connect(self._add_reminder)
        add.addWidget(self.reminder_edit, 1)
        self.reminder_minutes = NPCombo()
        self.reminder_minutes.setFixedHeight(28)
        self.reminder_minutes.setFixedWidth(76)
        for mins in (5, 10, 20, 30, 60):
            self.reminder_minutes.addItem(i18n.tf("{n} min", n=mins), mins)
        self.reminder_minutes.setCurrentIndex(1)
        add.addWidget(self.reminder_minutes)
        self.reminder_add_btn = self._tbutton("Add", "whitePill", 28)
        self.reminder_add_btn.clicked.connect(self._add_reminder)
        add.addWidget(self.reminder_add_btn)
        lay.addLayout(add)

        self.reminder_list = QListWidget()
        self.reminder_list.setObjectName("npList")
        self.reminder_list.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.reminder_list.setSelectionMode(QListWidget.SelectionMode.NoSelection)
        self.reminder_list.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.reminder_list.setStyleSheet("QListWidget#npList { background: transparent; }")
        lay.addWidget(self.reminder_list, 1)
        self.reminder_empty = self._tlabel("No reminders yet", 10.5, 400, theme.NP_DIM)
        self.reminder_empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self.reminder_empty, 1)
        self.reminder_hint = self._tlabel(
            "Reminders fire as notch notifications when they are due.", 9, 400,
            theme.NP_DIM)
        lay.addWidget(self.reminder_hint)
        return page

    def _build_sync(self) -> QWidget:
        page, lay = self._page()
        self.sync_list = QListWidget()
        self.sync_list.setObjectName("npList")
        self.sync_list.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.sync_list.setSelectionMode(QListWidget.SelectionMode.NoSelection)
        self.sync_list.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.sync_list.setStyleSheet("QListWidget#npList { background: transparent; }")
        lay.addWidget(self.sync_list, 1)

        self.sync_status = label("", 9, 400, theme.NP_SUB)
        self.sync_status.setWordWrap(True)
        lay.addWidget(self.sync_status)
        row = QHBoxLayout()
        row.setSpacing(4)
        self.sync_now_btn = self._tbutton("Sync now", "whitePill", 26)
        self.sync_now_btn.clicked.connect(self._sync_now)
        self.dashboard_btn = self._tbutton("Dashboard", "darkPill", 26)
        self.dashboard_btn.clicked.connect(lambda: self.app.open_dashboard())
        self.rakez_settings_btn = self._tbutton("Settings", "darkPill", 26)
        self.rakez_settings_btn.clicked.connect(
            lambda: self.app.open_settings("rakez"))
        row.addWidget(self.sync_now_btn)
        row.addWidget(self.dashboard_btn)
        row.addWidget(self.rakez_settings_btn)
        row.addStretch(1)
        lay.addLayout(row)
        return page

    # ---------------------------------------------------------- navigation
    def section_key(self) -> str:
        return self.sections.value()

    def select_section(self, key: str):
        if key not in _SECTION_ORDER:
            return
        self.sections.set_value(key)
        self._show_section(key)

    def _show_section(self, key: str):
        if key == "stats":
            self._refresh_stats()
        elif key == "coach":
            self._refresh_coach_status()
        elif key == "sync":
            self._refresh_sync()
        elif key == "reminders":
            self._refresh_reminders()
        page = self._pages.get(key)
        if page is not None:
            self.stack.setCurrentWidget(page)

    # ------------------------------------------------------------- tasks
    def _refresh_tasks(self):
        bridge = self.app.bridge
        tasks = bridge.open_tasks()
        done = bridge.done_tasks()
        projects = bridge.projects()
        prev_pid = self.project_combo.currentData() or ""
        self.project_combo.blockSignals(True)
        self.project_combo.clear()
        self.project_combo.addItem(i18n.t("No project"), "")
        for project in projects:
            self.project_combo.addItem(str(project.get("name") or ""), project["id"])
        idx = self.project_combo.findData(prev_pid)
        self.project_combo.setCurrentIndex(idx if idx >= 0 else 0)
        self.project_combo.blockSignals(False)

        self.task_list.clear()
        self.task_rows = []
        for task in tasks:
            title = str(task.get("title") or "")
            item = QListWidgetItem()
            item.setData(Qt.ItemDataRole.UserRole, task)
            widget = self._task_row(task)
            item.setSizeHint(QSize(10, max(30, widget.sizeHint().height())))
            self.task_list.addItem(item)
            self.task_list.setItemWidget(item, widget)
            self.task_rows.append({"id": task.get("id"), "title": title,
                                   "current": title == bridge.current_task,
                                   "widget": widget})
        has_tasks = bool(tasks)
        self.task_list.setVisible(has_tasks)
        self.task_empty.setVisible(not has_tasks)
        current = bridge.current_task
        if current:
            self.current_label.setText(
                i18n.tf("Current: {title}", title=_short(current, 30)))
        elif tasks:
            self.current_label.setText(i18n.t("No current task"))
        else:
            self.current_label.setText(i18n.t("No open tasks"))
        self.clear_done_btn.setVisible(bool(done))
        self.clear_done_btn.setText(i18n.tf("Clear done ({n})", n=len(done)))
        self.clear_done_btn.setToolTip(
            i18n.t("Delete every completed task from Rakez."))

    def _task_row(self, task: dict) -> QWidget:
        bridge = self.app.bridge
        title = str(task.get("title") or "")
        is_current = title == bridge.current_task
        row = _row_host()
        lay = QHBoxLayout(row)
        lay.setContentsMargins(2, 2, 2, 2)
        lay.setSpacing(5)

        done_btn = circle_button("check", 20, "#202024", "#a1a1aa", 10,
                                 i18n.t("Mark done"))
        done_btn.clicked.connect(
            lambda _=False, tid=task.get("id"): self._complete_task(tid))
        lay.addWidget(done_btn)

        cur_btn = circle_button(
            "focus" if is_current else "play", 20,
            "#f4f4f5" if is_current else "#26262a",
            "#0b0b0c" if is_current else "#d0d0d5", 9,
            i18n.t("Current task") if is_current else i18n.t("Make current"))
        cur_btn.clicked.connect(
            lambda _=False, t=title: self._make_current(t))
        lay.addWidget(cur_btn)

        dot = QLabel()
        dot.setFixedSize(8, 8)
        prio = str(task.get("priority") or "medium")
        dot.setStyleSheet(
            f"background: {_PRIORITY_COLORS.get(prio, '#f59e0b')};"
            " border-radius: 4px;")
        dot.setToolTip(i18n.t(prio.capitalize()))
        lay.addWidget(dot)

        title_lbl = label(_short(title, 40), 10.5, 600 if is_current else 500,
                          "#f4f4f5" if is_current else "#dcdce0")
        title_lbl.setToolTip(title)
        title_lbl.setSizePolicy(QSizePolicy.Policy.Expanding,
                                QSizePolicy.Policy.Preferred)
        lay.addWidget(title_lbl, 1)

        estimate = int(task.get("estimate_pomodoros") or 1)
        done_poms = int(task.get("done_pomodoros") or 0)
        poms = label(f"{done_poms}/{estimate}", 8.5, 500, theme.NP_DIM)
        poms.setToolTip(i18n.t("Focus sessions"))
        lay.addWidget(poms)

        del_btn = bare_button("close", 20, 10, "#77777d", i18n.t("Delete"))
        del_btn.clicked.connect(
            lambda _=False, tid=task.get("id"): self._delete_task(tid))
        lay.addWidget(del_btn)
        return row

    def _add_task(self):
        title = self.task_edit.text().strip()
        if not title:
            return
        category = self.cat_combo.currentData() or "Deep Work"
        priority = self.prio_combo.currentData() or "medium"
        project_id = self.project_combo.currentData() or ""
        try:
            self.app.bridge.add_task(title, category=category, priority=priority,
                                     estimate=1, project_id=project_id)
        except Exception:
            return
        self.task_edit.clear()
        self._refresh_tasks()

    def _complete_task(self, todo_id: str):
        self.app.bridge.toggle_task(todo_id, True)
        self._refresh_tasks()

    def _delete_task(self, todo_id: str):
        self.app.bridge.delete_task(todo_id)
        self._refresh_tasks()

    def _make_current(self, title: str):
        self.app.bridge.set_current_task(title)
        self._refresh_tasks()
        self._refresh_focus()

    def _clear_done(self):
        self.app.bridge.clear_completed()
        self._refresh_tasks()
        self._refresh_projects()

    # ---------------------------------------------------------- projects
    def _refresh_projects(self):
        projects = self.app.bridge.projects()
        self.project_list.clear()
        self.project_rows = []
        for project in projects:
            row = _row_host()
            lay = QHBoxLayout(row)
            lay.setContentsMargins(4, 2, 2, 2)
            lay.setSpacing(6)
            col = QVBoxLayout()
            col.setSpacing(0)
            name = label(_short(str(project.get("name") or ""), 26), 10.5, 600)
            col.addWidget(name)
            total = int(project.get("total") or 0)
            done = int(project.get("done") or 0)
            sub = label(i18n.tf("{done}/{total} tasks", done=done, total=total),
                        8.5, 400, theme.NP_DIM)
            col.addWidget(sub)
            lay.addLayout(col, 1)
            bar = MiniBar(float(project.get("pct") or 0), "accent")
            bar.setFixedWidth(64)
            lay.addWidget(bar)
            pct = label(f"{int(project.get('pct') or 0)}%", 9, 600, theme.NP_SUB)
            pct.setFixedWidth(30)
            pct.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            lay.addWidget(pct)
            del_btn = bare_button("close", 20, 10, "#77777d", i18n.t("Delete"))
            del_btn.clicked.connect(
                lambda _=False, pid=project.get("id"): self._delete_project(pid))
            lay.addWidget(del_btn)
            item = QListWidgetItem()
            item.setData(Qt.ItemDataRole.UserRole, project)
            item.setSizeHint(QSize(10, 36))
            self.project_list.addItem(item)
            self.project_list.setItemWidget(item, row)
            self.project_rows.append({"id": project.get("id"),
                                      "name": project.get("name"),
                                      "pct": project.get("pct"), "widget": row})
        has_projects = bool(projects)
        self.project_list.setVisible(has_projects)
        self.project_empty.setVisible(not has_projects)
        # Keep task assignment choices in sync.
        prev_pid = self.project_combo.currentData() or ""
        if self.project_combo.count() - 1 != len(projects) or prev_pid not in (
                [None] + [p.get("id") for p in projects]):
            self._refresh_task_projects(projects, prev_pid)

    def _refresh_task_projects(self, projects: list[dict], prev_pid: str):
        self.project_combo.blockSignals(True)
        self.project_combo.clear()
        self.project_combo.addItem(i18n.t("No project"), "")
        for project in projects:
            self.project_combo.addItem(str(project.get("name") or ""), project["id"])
        idx = self.project_combo.findData(prev_pid)
        self.project_combo.setCurrentIndex(idx if idx >= 0 else 0)
        self.project_combo.blockSignals(False)

    def _add_project(self):
        name = self.project_edit.text().strip()
        if not name:
            return
        try:
            self.app.bridge.create_project(name)
        except Exception:
            return
        self.project_edit.clear()
        self._refresh_projects()

    def _delete_project(self, project_id: str):
        self.app.bridge.delete_project(project_id)
        self._refresh_projects()
        self._refresh_tasks()

    # ------------------------------------------------------------- focus
    def _snapshot(self) -> dict:
        return self.app.bridge.timer.snapshot()

    def _refresh_focus(self):
        snap = self._snapshot()
        self.focus_ring.set_text(snap.get("label") or "25:00")
        self.focus_ring.set_progress(float(snap.get("progress") or 0.0))
        mode = snap.get("mode") or "focus"
        mode_text = {"focus": "Focus", "short": "Short break",
                     "long": "Long break"}.get(mode, "Focus")
        self.focus_mode_label.setText(i18n.t(mode_text))
        task = str(snap.get("task") or self.app.bridge.current_task or "")
        self.focus_task_label.setText(_short(task, 34) if task else i18n.t("No open tasks"))
        icon_name = "pause" if snap.get("running") else "play"
        self.focus_play_btn.setProperty("npIconName", icon_name)
        self.focus_play_btn.setProperty("npIconTone", "on_accent")
        self.focus_play_btn.setIcon(circle_button_icon(icon_name))
        cfg = self.app.cfg
        for key, widget in self.duration_widgets.items():
            widget["value"].setText(str(int(cfg.get(key, 25) or 25)))
        timer = self.app.bridge.timer
        try:
            today = self.app.bridge.today_stats()
        except Exception:
            today = {}
        cycle = int(snap.get("completed_focus") or 0) % max(1, int(timer.long_every))
        self.focus_meta.setText(i18n.tf(
            "Cycle {cycle}/{every} · Today {sessions} sessions · {minutes} min",
            cycle=cycle + 1, every=max(1, int(timer.long_every)),
            sessions=int(today.get("sessions") or 0),
            minutes=int(today.get("focus_minutes") or 0)))

    def _toggle_timer(self):
        self._timer_action("toggle")

    def _timer_action(self, action: str):
        bridge = self.app.bridge
        if action == "toggle":
            bridge.timer_toggle()
        elif action == "reset":
            bridge.timer_reset()
        elif action == "skip":
            bridge.timer_skip()
        elif action == "start":
            bridge.timer_start()
        elif action == "pause":
            bridge.timer_pause()
        self._refresh_focus()

    def _bump_duration(self, key: str, delta: int):
        limits = {"focus_min": (1, 180), "short_break_min": (1, 60),
                  "long_break_min": (1, 120)}
        lo, hi = limits.get(key, (1, 180))
        current = int(self.app.cfg.get(key, 25) or 25)
        value = max(lo, min(hi, current + int(delta)))
        self.app.cfg[key] = value
        timer = self.app.bridge.timer
        timer.set_durations(self.app.cfg.get("focus_min", 25),
                            self.app.cfg.get("short_break_min", 5),
                            self.app.cfg.get("long_break_min", 15))
        try:
            self.app.save_cfg()
        except Exception:
            pass
        self._refresh_focus()
        try:
            self.app.refresh_bar()
        except Exception:
            pass

    def _on_timer_finished(self, _event):
        self._refresh_focus()
        self._refresh_stats()

    # ------------------------------------------------------------- coach
    def _refresh_coach_status(self):
        online = False
        try:
            online = self.app.bridge.coach_online()
        except Exception:
            online = False
        if self._pending_coach:
            self.coach_status.setText(i18n.t("Thinking..."))
        elif online:
            self.coach_status.setText(i18n.t("Coach: online"))
        else:
            self.coach_status.setText(i18n.t("Coach: offline (set a Gemini key)"))

    def _run_coach(self, kind: str):
        self._pending_coach = kind
        self._refresh_coach_status()
        excuse = self.snag_edit.text().strip() if kind == "snag" else ""
        try:
            self.app.run_coach(kind, excuse)
        except TypeError:
            try:
                self.app.run_coach(kind)
            except Exception as exc:
                self._on_coach_ready(f"{i18n.t('Coach error')}: {exc}")
        except Exception as exc:
            self._on_coach_ready(f"{i18n.t('Coach error')}: {exc}")

    def _on_coach_ready(self, text: str):
        self._pending_coach = None
        self.coach_text.setPlainText(str(text or ""))
        self._refresh_coach_status()

    # ------------------------------------------------------------- stats
    def _refresh_stats(self):
        bridge = self.app.bridge
        try:
            today = bridge.today_stats()
        except Exception:
            today = {}
        for key in ("focus_minutes", "sessions", "tasks_done_today", "streak_days"):
            lbl = self.stat_values.get(key)
            if lbl is not None:
                lbl.setText(str(int(today.get(key) or 0)))
        try:
            self.week_bars.set_data(bridge.daily_focus(7))
        except Exception:
            self.week_bars.set_data([])
        try:
            cats = bridge.category_breakdown(7)
        except Exception:
            cats = []
        if cats:
            parts = [f"{i18n.t(c['category'])} {int(c['minutes'])}m" for c in cats[:4]]
            self.cat_label.setText(i18n.t("By category:") + " " + " · ".join(parts))
        else:
            self.cat_label.setText(i18n.t("No focus sessions yet"))
        self.session_list.clear()
        try:
            sessions = bridge.sessions(8)
        except Exception:
            sessions = []
        for session in sessions:
            stamp = str(session.get("timestamp") or "")
            when = stamp[11:16] if len(stamp) >= 16 else stamp[:10]
            if stamp[:10] and stamp[:10] != datetime.now().strftime("%Y-%m-%d"):
                when = stamp[5:10] + " " + when if len(stamp) >= 16 else stamp[5:10]
            text = (f"{when}  ·  {_short(session.get('task') or 'Focus', 24)}"
                    f"  ·  {int(session.get('duration_min') or 0)}m")
            item = QListWidgetItem(text)
            item.setToolTip(str(session.get("task") or ""))
            self.session_list.addItem(item)

    # --------------------------------------------------------- reminders
    def _refresh_reminders(self):
        try:
            items = self.app.bridge.reminders()
        except Exception:
            items = []
        self.reminder_list.clear()
        self.reminder_rows = []
        for reminder in items:
            if reminder.get("done"):
                continue
            row = _row_host()
            lay = QHBoxLayout(row)
            lay.setContentsMargins(4, 1, 2, 1)
            lay.setSpacing(4)
            col = QVBoxLayout()
            col.setSpacing(0)
            text = label(_short(reminder.get("text") or "", 30), 10.5, 500)
            col.addWidget(text)
            when_text = self._format_when(reminder)
            sub = label(when_text, 8.5, 400, theme.NP_DIM)
            col.addWidget(sub)
            lay.addLayout(col, 1)

            done_btn = bare_button("check", 22, 12, "#d0d0d5", i18n.t("Done"))
            done_btn.clicked.connect(
                lambda _=False, rid=reminder.get("id"): self._reminder_done(rid))
            lay.addWidget(done_btn)
            snooze_btn = bare_button("clock", 22, 12, "#d0d0d5", i18n.t("Snooze 5 min"))
            snooze_btn.clicked.connect(
                lambda _=False, rid=reminder.get("id"): self._reminder_snooze(rid))
            lay.addWidget(snooze_btn)
            del_btn = bare_button("close", 22, 11, "#77777d", i18n.t("Delete"))
            del_btn.clicked.connect(
                lambda _=False, rid=reminder.get("id"): self._reminder_delete(rid))
            lay.addWidget(del_btn)

            item = QListWidgetItem()
            item.setData(Qt.ItemDataRole.UserRole, reminder)
            item.setSizeHint(QSize(10, 38))
            self.reminder_list.addItem(item)
            self.reminder_list.setItemWidget(item, row)
            self.reminder_rows.append({"id": reminder.get("id"),
                                       "text": reminder.get("text"), "widget": row})
        active = bool(self.reminder_rows)
        self.reminder_list.setVisible(active)
        self.reminder_empty.setVisible(not active)

    def _format_when(self, reminder: dict) -> str:
        try:
            ts = max(float(reminder.get("when", 0) or 0),
                     float(reminder.get("snoozed_until", 0) or 0))
            dt = datetime.fromtimestamp(ts)
            if dt.date() == datetime.now().date():
                text = dt.strftime("%H:%M")
            else:
                text = dt.strftime("%m-%d %H:%M")
            repeat = str(reminder.get("repeat") or "once")
            if repeat != "once":
                text += " · " + i18n.t(repeat.capitalize())
            return text
        except Exception:
            return ""

    def _add_reminder(self):
        text = self.reminder_edit.text().strip()
        if not text:
            return
        minutes = self.reminder_minutes.currentData() or 10
        try:
            self.app.bridge.add_reminder(text, minutes_from_now=int(minutes))
        except Exception:
            return
        self.reminder_edit.clear()
        self._refresh_reminders()

    def _reminder_done(self, rid: str):
        self.app.bridge.complete_reminder(rid)
        self._refresh_reminders()

    def _reminder_snooze(self, rid: str):
        self.app.bridge.snooze_reminder(rid, 5)
        self._refresh_reminders()

    def _reminder_delete(self, rid: str):
        self.app.bridge.delete_reminder(rid)
        self._refresh_reminders()

    # -------------------------------------------------------------- sync
    @staticmethod
    def _dot_qss(state: str) -> str:
        color = {"ok": "#22c55e", "error": "#ef4444"}.get(state) or theme.NP_DIM
        return f"background: {color}; border-radius: 4px;"

    def _apply_sync_dots(self):
        for info in (getattr(self, "sync_rows", None) or {}).values():
            dot = info.get("dot")
            if dot is None:
                continue
            try:
                dot.setStyleSheet(self._dot_qss(str(dot.property("npDotState") or "idle")))
            except RuntimeError:
                pass

    @staticmethod
    def _sync_status_summary(res: dict) -> str:
        res = res or {}
        if res.get("ok"):
            skipped = res.get("skipped") or []
            no_cloud = not bool(res.get("cloud"))
            if ("integrations" in skipped and no_cloud
                    and not int(res.get("pulled") or 0)):
                return i18n.t("No integrations configured yet.")
            return i18n.tf("Last sync finished · {n} pulled",
                           n=int(res.get("pulled") or 0))
        errors = [str(e) for e in (res.get("errors") or []) if str(e).strip()]
        if not errors:
            return i18n.t("Sync failed")
        if len(errors) > 1:
            return f"{errors[0]} (+{len(errors) - 1})"
        return errors[0]

    def _refresh_sync(self):
        try:
            statuses = self.app.bridge.integration_status()
        except Exception:
            statuses = []
        last = self._last_sync or {}
        errors = [str(e).lower() for e in (last.get("errors") or [])]

        def _key_error(key: str) -> bool:
            for err in errors:
                if key == "cloud":
                    if "cloud" in err:
                        return True
                elif err.startswith(key.lower()):
                    return True
            return False

        self.sync_list.clear()
        self.sync_rows = {}
        for info in statuses:
            key = str(info.get("key") or "")
            row = _row_host()
            lay = QHBoxLayout(row)
            lay.setContentsMargins(4, 2, 4, 2)
            lay.setSpacing(7)
            dot = QLabel()
            dot.setFixedSize(8, 8)
            configured = bool(info.get("configured"))
            state = "idle"
            if configured:
                state = "error" if _key_error(key) else "ok"
            dot.setProperty("npDotState", state)
            dot.setStyleSheet(self._dot_qss(state))
            lay.addWidget(dot)
            name = label(i18n.t(str(info.get("name") or key)), 10.5, 600)
            name.setFixedWidth(106)
            lay.addWidget(name)
            raw_status = str(info.get("status") or "")
            status_map = {
                "connected": "connected", "configured": "configured",
                "offline": "offline", "not configured": "not configured",
                "needs authorization": "needs authorization",
                "not signed in": "not signed in",
            }
            status_text = i18n.t(status_map.get(raw_status, raw_status))
            status = label(_short(status_text, 30), 9, 400, theme.NP_SUB)
            status.setToolTip(status_text)
            lay.addWidget(status, 1)
            item = QListWidgetItem()
            item.setSizeHint(QSize(10, 26))
            self.sync_list.addItem(item)
            self.sync_list.setItemWidget(item, row)
            self.sync_rows[key] = {"dot": dot, "name": name, "status": status}
        online = False
        try:
            online = self.app.bridge.coach_online()
        except Exception:
            online = False
        base = i18n.t("Sync:") + " " + (
            i18n.t("Auto-sync is on") if bool(
                self.app.bridge.app_settings().get("auto_sync", True))
            else i18n.t("Auto-sync is off"))
        tip = i18n.t("Gemini coach: connected") if online else i18n.t("Gemini coach: offline")
        if self._syncing:
            self.sync_status.setText(i18n.t("Syncing..."))
            self.sync_status.setToolTip(tip)
        elif self._last_sync is not None:
            res = self._last_sync or {}
            self.sync_status.setText(_short(self._sync_status_summary(res), 78))
            all_errors = [str(e) for e in (res.get("errors") or []) if str(e).strip()]
            self.sync_status.setToolTip("\n".join(all_errors) if all_errors else tip)
        else:
            self.sync_status.setText(base)
            self.sync_status.setToolTip(tip)

    def _sync_now(self):
        if self._syncing:
            return
        self._syncing = True
        self._refresh_sync()
        app = self.app
        bridge = app.bridge

        def work():
            result = None
            try:
                result = bridge.sync_now()
            except Exception as exc:
                result = {"ok": False, "errors": [str(exc)]}
            self._last_sync = result
            self._syncing = False
            try:
                app._safe_emit(app.bridge_changed, "sync")
            except Exception:
                pass

        threading.Thread(target=work, daemon=True).start()

    # ------------------------------------------------------------ bridge
    def _on_bridge(self, kind: str):
        if kind in ("tasks", "projects"):
            self._refresh_tasks()
            self._refresh_projects()
            self._refresh_focus()
        elif kind == "timer":
            self._refresh_focus()
        elif kind == "sessions":
            self._refresh_focus()
            self._refresh_stats()
        elif kind == "reminders":
            self._refresh_reminders()
        elif kind == "sync":
            self._refresh_sync()
        elif kind == "settings":
            self._refresh_coach_status()
            self._refresh_sync()

    def refresh(self):
        try:
            self.sections.set_options(
                [(key, i18n.t(text)) for key, text in self._section_labels],
                self.sections.value())
        except Exception:
            pass
        for widget, mode, key in self._tr:
            text = i18n.t(key)
            try:
                if mode == "placeholder":
                    widget.setPlaceholderText(text)
                else:
                    widget.setText(text)
            except Exception:
                pass
        for widget in self.duration_widgets.values():
            try:
                widget["caption"].setText(i18n.t(widget["title"]))
            except Exception:
                pass
        if hasattr(self, "cat_combo"):
            cat_val = self.cat_combo.currentData() or CATEGORIES[0]
            prio_val = self.prio_combo.currentData() or "medium"
            self.cat_combo.blockSignals(True)
            self.cat_combo.clear()
            for cat in CATEGORIES:
                self.cat_combo.addItem(i18n.t(cat), cat)
            self.cat_combo.setCurrentIndex(max(0, self.cat_combo.findData(cat_val)))
            self.cat_combo.blockSignals(False)
            self.prio_combo.blockSignals(True)
            self.prio_combo.clear()
            for prio in PRIORITIES:
                self.prio_combo.addItem(i18n.t(prio.capitalize()), prio)
            self.prio_combo.setCurrentIndex(max(0, self.prio_combo.findData(prio_val)))
            self.prio_combo.blockSignals(False)
        self._refresh_tasks()
        self._refresh_projects()
        self._refresh_focus()
        self._refresh_coach_status()
        self._refresh_stats()
        self._refresh_reminders()
        self._refresh_sync()

    def on_tick(self):
        snap = self._snapshot()
        self.focus_ring.set_text(snap.get("label") or "25:00")
        self.focus_ring.set_progress(float(snap.get("progress") or 0.0))


def circle_button_icon(name: str):
    """Small helper so the focus play button can swap its icon in place."""
    from PyQt6.QtGui import QIcon
    from .np_widgets import icon_pixmap
    return QIcon(icon_pixmap(name, 12, theme.NP_ON_ACCENT))


__all__ = ["RakezTab", "WeekBars"]
