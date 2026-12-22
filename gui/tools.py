"""Small utility dialogs inspired by NotchPixel.

* :class:`QuickCaptureDialog` - system-wide quick add (hotkey ``Ctrl+Alt+N``)
* :class:`ClipboardDialog`     - searchable clipboard history (``Ctrl+Alt+V``)
* :class:`ShareDialog`         - QR code + phone companion page over Wi-Fi

Dialogs are plain Qt widgets so they work in the offscreen test suite too.
"""
from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QKeySequence, QPixmap, QShortcut
from PyQt6.QtWidgets import (
    QApplication, QComboBox, QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit,
    QListWidget, QListWidgetItem, QPushButton, QVBoxLayout,
)

from core.i18n import is_arabic, t, tf, translate_tree
from core.storage import CATEGORIES


def tool_stylesheet(dark: bool = True, accent: str = "#7aa2f7",
                    frameless: bool = False) -> str:
    if dark:
        bg, input_bg, border = "#1f2335", "#24283b", "#414868"
        text, muted, hover_text = "#c0caf5", "#8f9bc4", "#1a1b26"
    else:
        bg, input_bg, border = "#ffffff", "#f5f6fa", "#d7dbe7"
        text, muted, hover_text = "#1f2430", "#6b7280", "#ffffff"
    dialog_bg = "transparent" if frameless else bg
    return f"""
        QDialog {{ background-color: {dialog_bg}; color: {text}; }}
        QFrame#toolCard {{ background-color: {bg}; border: 2px solid {accent};
                           border-radius: 14px; }}
        QLabel {{ color: {text}; background: transparent; }}
        QLabel[muted="true"] {{ color: {muted}; }}
        QLineEdit, QComboBox, QListWidget {{
            background-color: {input_bg}; border: 1px solid {border};
            border-radius: 8px; color: {text}; padding: 8px;
            selection-background-color: {accent}; selection-color: {hover_text};
        }}
        QComboBox QAbstractItemView {{
            background-color: {input_bg}; color: {text}; border: 1px solid {border};
            selection-background-color: {accent}; selection-color: {hover_text};
        }}
        QListWidget {{ padding: 2px; }}
        QListWidget::item {{ padding: 7px 6px; border-bottom: 1px solid {border}; }}
        QListWidget::item:selected {{ background-color: {accent}; color: {hover_text}; }}
        QPushButton {{
            background-color: {input_bg}; border: 1px solid {border}; border-radius: 8px;
            color: {accent}; padding: 7px 12px; font-weight: bold;
        }}
        QPushButton:hover {{ background-color: {accent}; color: {hover_text}; }}
        QPushButton:disabled {{ color: {muted}; }}
        QPushButton#primaryBtn {{ background-color: {accent}; color: {hover_text};
                                  border-color: {accent}; }}
    """


class QuickCaptureDialog(QDialog):
    """Frameless always-on-top input: type a task, press Enter, done."""

    task_added = pyqtSignal(dict)

    def __init__(self, storage, dark: bool = True, accent: str = "#7aa2f7", parent=None):
        super().__init__(parent)
        self.storage = storage
        self.setWindowFlags(
            Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setModal(False)
        self.setWindowTitle(t("Quick add task"))
        self.setStyleSheet(tool_stylesheet(dark, accent, frameless=True))
        self.setFixedWidth(560)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(10, 10, 10, 10)
        card = QFrame()
        card.setObjectName("toolCard")
        outer.addWidget(card)
        lay = QVBoxLayout(card)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setSpacing(8)

        title = QLabel("⚡ " + t("Quick add task"))
        title.setStyleSheet(f"color: {accent}; font-weight: bold; font-size: 14px;")
        lay.addWidget(title)

        self.title_edit = QLineEdit()
        self.title_edit.setPlaceholderText(t("Task title... (Enter to add)"))
        self.title_edit.setFont(self.title_edit.font())
        self.title_edit.returnPressed.connect(self.submit)
        lay.addWidget(self.title_edit)

        row = QHBoxLayout()
        self.category_combo = QComboBox()
        for cat in CATEGORIES:
            self.category_combo.addItem(t(cat), cat)
        row.addWidget(self.category_combo, stretch=1)
        hint = QLabel(t("Enter to add · Esc to close"))
        hint.setProperty("muted", True)
        row.addWidget(hint, stretch=2)
        add_btn = QPushButton(t("Add"))
        add_btn.setObjectName("primaryBtn")
        add_btn.clicked.connect(self.submit)
        row.addWidget(add_btn)
        lay.addLayout(row)
        self.setLayoutDirection(
            Qt.LayoutDirection.RightToLeft if is_arabic()
            else Qt.LayoutDirection.LeftToRight)

    def popup(self):
        self.setWindowTitle(t("Quick add task"))
        translate_tree(self)
        self._position()
        self.title_edit.clear()
        self.show()
        self.raise_()
        self.activateWindow()
        self.title_edit.setFocus()

    def _position(self):
        try:
            screen = QApplication.primaryScreen()
            if screen is None:
                return
            geo = screen.availableGeometry()
            self.adjustSize()
            x = geo.x() + (geo.width() - self.width()) // 2
            y = geo.y() + 70
            self.move(max(geo.x(), x), y)
        except Exception:
            pass

    def submit(self):
        title = self.title_edit.text().strip()
        if not title:
            return
        category = self.category_combo.currentData() or "Deep Work"
        try:
            todo = self.storage.add_todo(title, category)
        except ValueError:
            return
        self.title_edit.clear()
        self.hide()
        self.task_added.emit(todo)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.hide()
            event.accept()
            return
        super().keyPressEvent(event)


class ClipboardDialog(QDialog):
    """Searchable clipboard history with pin / copy / delete."""

    def __init__(self, store, watcher=None, dark: bool = True,
                 accent: str = "#7aa2f7", parent=None):
        super().__init__(parent)
        self.store = store
        self.watcher = watcher
        self.dark = dark
        self.accent = accent
        self.setWindowTitle(t("📋 Clipboard history"))
        self.setMinimumSize(580, 520)
        self.resize(600, 560)
        self.setStyleSheet(tool_stylesheet(dark, accent))
        self.setLayoutDirection(
            Qt.LayoutDirection.RightToLeft if is_arabic()
            else Qt.LayoutDirection.LeftToRight)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 14, 14, 14)
        lay.setSpacing(8)

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText(t("Search clipboard..."))
        self.search_edit.textChanged.connect(self._refresh)
        lay.addWidget(self.search_edit)

        self.list_widget = QListWidget()
        self.list_widget.itemDoubleClicked.connect(lambda _item: self.copy_selected())
        self.list_widget.currentItemChanged.connect(lambda *_: self._sync_buttons())
        lay.addWidget(self.list_widget, stretch=1)

        row = QHBoxLayout()
        self.copy_btn = QPushButton(t("Copy"))
        self.copy_btn.setObjectName("primaryBtn")
        self.copy_btn.clicked.connect(self.copy_selected)
        self.pin_btn = QPushButton(t("Pin selected"))
        self.pin_btn.clicked.connect(self.toggle_pin_selected)
        self.delete_btn = QPushButton(t("Delete selected"))
        self.delete_btn.clicked.connect(self.delete_selected)
        self.clear_btn = QPushButton(t("Clear unpinned"))
        self.clear_btn.clicked.connect(self.clear_unpinned)
        for btn in (self.copy_btn, self.pin_btn, self.delete_btn, self.clear_btn):
            row.addWidget(btn)
        row.addStretch()
        lay.addLayout(row)

        self.status_label = QLabel("")
        self.status_label.setProperty("muted", True)
        lay.addWidget(self.status_label)

        self._search_shortcut = QShortcut(QKeySequence("Delete"), self.list_widget)
        self._search_shortcut.activated.connect(self.delete_selected)
        self._enter_shortcut = QShortcut(QKeySequence("Return"), self.list_widget)
        self._enter_shortcut.activated.connect(self.copy_selected)

    def open_dialog(self):
        self.search_edit.clear()
        self._refresh()
        self.show()
        self.raise_()
        self.activateWindow()
        self.search_edit.setFocus()

    def _selected_id(self):
        item = self.list_widget.currentItem()
        if item is None:
            return None
        data = item.data(Qt.ItemDataRole.UserRole)
        return data.get("id") if isinstance(data, dict) else None

    def _selected_entry(self):
        item = self.list_widget.currentItem()
        if item is None:
            return None
        data = item.data(Qt.ItemDataRole.UserRole)
        return data if isinstance(data, dict) else None

    def _sync_buttons(self):
        entry = self._selected_entry()
        has = entry is not None
        self.copy_btn.setEnabled(has)
        self.delete_btn.setEnabled(has)
        self.pin_btn.setEnabled(has)
        if has:
            self.pin_btn.setText(t("Unpin selected") if entry.get("pinned")
                                 else t("Pin selected"))

    def _refresh(self):
        query = self.search_edit.text().strip() if hasattr(self, "search_edit") else ""
        entries = self.store.entries(query)
        current_id = self._selected_id()
        self.list_widget.blockSignals(True)
        self.list_widget.clear()
        selected_row = -1
        for row, entry in enumerate(entries):
            preview = " ".join(entry["text"].split())
            if len(preview) > 110:
                preview = preview[:109] + "…"
            prefix = "📌 " if entry.get("pinned") else ""
            item = QListWidgetItem(prefix + preview)
            item.setData(Qt.ItemDataRole.UserRole, entry)
            item.setToolTip(entry["text"][:4000])
            self.list_widget.addItem(item)
            if entry.get("id") == current_id:
                selected_row = row
        self.list_widget.blockSignals(False)
        if selected_row >= 0:
            self.list_widget.setCurrentRow(selected_row)
        elif entries:
            self.list_widget.setCurrentRow(0)
        if not entries:
            self.status_label.setText(
                t("No matches") if query else t("No clipboard items yet"))
        else:
            self.status_label.setText(tf("{n} item(s)", n=len(entries)))
        self._sync_buttons()

    def copy_selected(self):
        entry = self._selected_entry()
        if entry is None:
            return
        clip = QApplication.clipboard()
        if self.watcher is not None:
            try:
                self.watcher.pause()
            except Exception:
                pass
        try:
            clip.setText(entry["text"])
        finally:
            if self.watcher is not None:
                try:
                    self.watcher.resume()
                except Exception:
                    pass
        self.status_label.setText(t("Copied"))
        self.hide()

    def toggle_pin_selected(self):
        entry = self._selected_entry()
        if entry is None:
            return
        self.store.pin(entry["id"], not entry.get("pinned"))
        self._refresh()

    def delete_selected(self):
        entry = self._selected_entry()
        if entry is None:
            return
        self.store.delete(entry["id"])
        self._refresh()

    def clear_unpinned(self):
        removed = self.store.clear(keep_pinned=True)
        self._refresh()
        if removed:
            self.status_label.setText(t("Cleared unpinned clipboard items"))


class ShareDialog(QDialog):
    """QR code + URL for the phone companion page; stops when closed."""

    def __init__(self, session, dark: bool = True, accent: str = "#7aa2f7", parent=None):
        super().__init__(parent)
        self.session = session
        self.accent = accent
        self.setWindowTitle(t("Phone companion"))
        self.setMinimumWidth(420)
        self.setStyleSheet(tool_stylesheet(dark, accent))
        self.setLayoutDirection(
            Qt.LayoutDirection.RightToLeft if is_arabic()
            else Qt.LayoutDirection.LeftToRight)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(10)

        heading = QLabel("📱 " + t("Phone companion"))
        heading.setStyleSheet(f"color: {accent}; font-weight: bold; font-size: 15px;")
        lay.addWidget(heading)

        hint = QLabel(t("Same Wi-Fi, no app and no account needed."))
        hint.setWordWrap(True)
        lay.addWidget(hint)

        self.qr_label = QLabel("")
        self.qr_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.qr_label.setMinimumHeight(280)
        lay.addWidget(self.qr_label)

        self.qr_hint = QLabel(t("Scan with your phone camera"))
        self.qr_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.qr_hint.setProperty("muted", True)
        lay.addWidget(self.qr_hint)

        url_row = QHBoxLayout()
        self.url_edit = QLineEdit()
        self.url_edit.setReadOnly(True)
        self.url_edit.setPlaceholderText("")
        url_row.addWidget(self.url_edit, stretch=1)
        self.copy_btn = QPushButton(t("Copy link"))
        self.copy_btn.clicked.connect(self.copy_url)
        url_row.addWidget(self.copy_btn)
        lay.addLayout(url_row)

        self.toggle_btn = QPushButton(t("Stop sharing"))
        self.toggle_btn.setObjectName("primaryBtn")
        self.toggle_btn.clicked.connect(self._toggle)
        lay.addWidget(self.toggle_btn)

        self.status_label = QLabel("")
        self.status_label.setWordWrap(True)
        self.status_label.setProperty("muted", True)
        lay.addWidget(self.status_label)

        footer = QLabel(t("The page stops when this window closes."))
        footer.setProperty("muted", True)
        footer.setWordWrap(True)
        lay.addWidget(footer)
        self._refresh_ui()

    # -- lifecycle --
    def showEvent(self, event):
        super().showEvent(event)
        if not self.session.running:
            self.start_sharing()

    def closeEvent(self, event):
        try:
            self.session.stop()
        except Exception:
            pass
        super().closeEvent(event)

    def _toggle(self):
        if self.session.running:
            self.stop_sharing()
        else:
            self.start_sharing()

    def start_sharing(self):
        try:
            self.session.start()
        except OSError as err:
            self.status_label.setText(
                tf("Could not start the phone share server: {err}", err=err))
            self._refresh_ui()
            return
        self._refresh_ui()

    def stop_sharing(self):
        try:
            self.session.stop()
        except Exception:
            pass
        self._refresh_ui()

    def _refresh_ui(self):
        running = self.session.running
        if running:
            url = self.session.url()
            self.url_edit.setText(url)
            png = self.session.qr_png()
            if png:
                pixmap = QPixmap()
                if pixmap.loadFromData(png, "PNG"):
                    self.qr_label.setPixmap(pixmap.scaled(
                        260, 260, Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation))
                else:
                    self.qr_label.setText(url)
            else:
                self.qr_label.setText(url)
            self.qr_hint.setVisible(True)
            self.copy_btn.setEnabled(True)
            self.toggle_btn.setText(t("Stop sharing"))
            self.status_label.setText(t("Same Wi-Fi, no app and no account needed."))
        else:
            self.qr_label.clear()
            self.qr_label.setText("")
            self.url_edit.setText("")
            self.copy_btn.setEnabled(False)
            self.toggle_btn.setText(t("Start sharing"))
            self.status_label.setText(t("The page stops when this window closes."))

    def copy_url(self):
        url = self.url_edit.text().strip()
        if not url:
            return
        QApplication.clipboard().setText(url)
        self.status_label.setText(t("✓ Link copied"))
