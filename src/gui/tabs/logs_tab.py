import os
import re
import shutil
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QTextEdit,
                               QPushButton, QComboBox, QLabel, QFrame)
from PySide6.QtCore import Qt, QTimer, QRect
from PySide6.QtGui import QPainter, QPixmap, QFont
from src import constants as c
from src.utils.logger import logger
from src.utils.dialogs import ask_save_filename_native
from src.utils.image_manager import ImageManager
from src.utils.resource_path import resource_path
from src.utils.colors import adjust_color, hex_to_rgba


class LogsTab(QWidget):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self._live_timer = QTimer(self)
        self._live_timer.setInterval(2000)
        self._user_scrolled_away = False
        self._current_log_name = None
        self._log_dir = logger.default_log_dir()
        self._offsets = {}

        self._main_layout = QVBoxLayout(self)
        self._main_layout.setContentsMargins(28, 24, 28, 20)
        self._main_layout.setSpacing(14)

        # ── 1. Header (Brand Badge & Titles) ────────────────────
        row_brand = QHBoxLayout()
        row_brand.setSpacing(14)

        self.badge_log = QLabel()
        self.badge_log.setFixedSize(44, 44)
        self.badge_log.setAlignment(Qt.AlignCenter)
        row_brand.addWidget(self.badge_log, 0, Qt.AlignVCenter)

        col_brand_text = QVBoxLayout()
        col_brand_text.setContentsMargins(0, 0, 0, 0)
        col_brand_text.setSpacing(2)

        self.lbl_brand_title = QLabel(c.t("UI_LOG_VIEWER_LABEL").rstrip(': ').strip().upper() or "LOGS")
        self.lbl_brand_sub = QLabel(c.t("UI_LOG_HEADER_SUB"))
        col_brand_text.addWidget(self.lbl_brand_title)
        col_brand_text.addWidget(self.lbl_brand_sub)
        row_brand.addLayout(col_brand_text, 1)

        self._main_layout.addLayout(row_brand)

        # ── 2. Toolbar (live pill, session selector, export) ────
        row_toolbar = QHBoxLayout()
        row_toolbar.setSpacing(10)

        self.pill_live = QFrame()
        self.pill_live.setObjectName("LivePill")
        pill_layout = QHBoxLayout(self.pill_live)
        pill_layout.setContentsMargins(10, 4, 12, 4)
        pill_layout.setSpacing(7)

        self._indicator = QLabel("●")
        pill_layout.addWidget(self._indicator)

        self._hint_label = QLabel("")
        pill_layout.addWidget(self._hint_label)
        row_toolbar.addWidget(self.pill_live, 0, Qt.AlignVCenter)

        row_toolbar.addStretch(1)

        self._combo = QComboBox()
        self._combo.setMinimumWidth(250)
        self._combo.setFixedHeight(32)
        row_toolbar.addWidget(self._combo, 0, Qt.AlignVCenter)

        self._export_btn = QPushButton(c.t("UI_BUTTON_EXPORT_LOG"))
        self._export_btn.setCursor(Qt.PointingHandCursor)
        self._export_btn.setFixedHeight(32)
        self._export_btn.clicked.connect(self._export_log)
        row_toolbar.addWidget(self._export_btn, 0, Qt.AlignVCenter)

        self._main_layout.addLayout(row_toolbar)

        # ── 3. Log viewer card ──────────────────────────────────
        self.card_log = QFrame()
        self.card_log.setObjectName("LogViewCard")
        card_layout = QVBoxLayout(self.card_log)
        card_layout.setContentsMargins(1, 1, 1, 1)

        self._text = QTextEdit()
        self._text.setReadOnly(True)
        self._text.setObjectName("LogTextEdit")
        mono = QFont()
        mono.setStyleHint(QFont.StyleHint.Monospace)
        mono.setFamilies(["DejaVu Sans Mono", "Consolas", "Menlo", "monospace"])
        mono.setPointSize(10)
        self._text.setFont(mono)
        card_layout.addWidget(self._text)

        self._main_layout.addWidget(self.card_log, 1)

        self._combo.currentIndexChanged.connect(self._on_log_change)
        self._text.verticalScrollBar().valueChanged.connect(self._on_scroll)

        self._live_timer.timeout.connect(self._refresh_live_log)

        self._refresh_log_list()
        self.update_theme_styles()

    # ── Helpers ─────────────────────────────────────────────────

    @staticmethod
    def _parse_log_name(fname):
        """Return 'DD/MM/AAAA - HH:MM:SS' from a log filename, or None."""
        m = re.match(
            r"cianovalauncher-(\d{4})(\d{2})(\d{2})(\d{2})(\d{2})(\d{2})\.log", fname
        )
        if not m:
            return None
        y, mo, d, h, mi, s = m.groups()
        return f"{d}/{mo}/{y} - {h}:{mi}:{s}"

    # ── List building ───────────────────────────────────────────

    def _refresh_log_list(self):
        self._combo.blockSignals(True)
        self._combo.clear()
        self._current_log_name = (
            os.path.basename(logger.log_file) if logger.log_file else None
        )
        log_files = []
        if os.path.isdir(self._log_dir):
            for f in os.listdir(self._log_dir):
                if f.startswith("cianovalauncher-") and f.endswith(".log"):
                    log_files.append(f)
            log_files.sort(reverse=True)
        for f in log_files:
            self._offsets.setdefault(f, 0)
            ts = self._parse_log_name(f)
            label = f"● {ts}" if ts else f
            self._combo.addItem(label, f)
        self._combo.blockSignals(False)

        if log_files:
            idx = 0
            if self._current_log_name and self._current_log_name in log_files:
                idx = log_files.index(self._current_log_name)
            self._combo.setCurrentIndex(idx)
            self._load_log(self._combo.currentData())
            if self.isVisible():
                self._live_timer.start()

        self._update_indicator()

    def showEvent(self, event):
        super().showEvent(event)
        if hasattr(self, "_live_timer") and not self._live_timer.isActive() and self._combo.count() > 0:
            self._live_timer.start()
            self._refresh_live_log()

    def hideEvent(self, event):
        super().hideEvent(event)
        if hasattr(self, "_live_timer") and self._live_timer.isActive():
            self._live_timer.stop()

    # ── Loading ─────────────────────────────────────────────────

    def _load_log(self, fname):
        if not fname:
            return
        if fname == self._current_log_name:
            chunk = self._read_new_chunk(fname)
            if chunk:
                self._append_text(chunk)
            return
        path = os.path.join(self._log_dir, fname)
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                content = f.read()
            self._offsets[fname] = os.path.getsize(path) if os.path.exists(path) else 0
            scroll_at_end = self._is_at_end()
            self._text.setPlainText(content)
            if not self._user_scrolled_away or scroll_at_end:
                self._scroll_to_end()
        except Exception as e:
            self._text.setPlainText(f"Error reading log: {e}")

    def _read_new_chunk(self, fname):
        """Read only the newly appended bytes since the last poll."""
        path = os.path.join(self._log_dir, fname)
        if not os.path.exists(path):
            return ""
        start = self._offsets.get(fname, 0)
        try:
            size = os.path.getsize(path)
            if size < start:
                start = 0
            if size == start:
                return ""
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                f.seek(start)
                chunk = f.read()
            self._offsets[fname] = size
            return chunk
        except OSError:
            return ""

    def _append_text(self, chunk):
        """Append text without resetting the viewport (no flicker)."""
        was_at_end = self._is_at_end() and not self._user_scrolled_away
        cursor = self._text.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        cursor.insertText(chunk)
        if was_at_end:
            self._scroll_to_end()

    def _on_log_change(self, idx):
        if idx >= 0 and idx < self._combo.count():
            fname = self._combo.itemData(idx)
            self._user_scrolled_away = False
            self._offsets[fname] = 0
            self._load_log(fname)
            self._update_indicator()

    def _on_scroll(self, value):
        sb = self._text.verticalScrollBar()
        if sb.maximum() > 0:
            self._user_scrolled_away = value < sb.maximum()

    def _is_at_end(self):
        sb = self._text.verticalScrollBar()
        return sb.maximum() <= 0 or sb.value() >= sb.maximum()

    def _scroll_to_end(self):
        sb = self._text.verticalScrollBar()
        sb.setValue(sb.maximum())

    def _refresh_live_log(self):
        if not self.isVisible():
            return
        sel = self._combo.currentData()
        if sel and sel == self._current_log_name:
            self._load_log(sel)

    # ── Indicator ───────────────────────────────────────────────

    def _update_indicator(self):
        fname = self._combo.currentData()
        is_live = bool(fname) and fname == self._current_log_name
        if is_live:
            self._indicator.setStyleSheet("font-size: 14px; color: #22c55e; background: transparent; border: none;")
            self._hint_label.setText(c.t("UI_LOG_LIVE_SESSION"))
        else:
            self._indicator.setStyleSheet("font-size: 14px; color: #9aa0a6; background: transparent; border: none;")
            ts = self._parse_log_name(fname) if fname else None
            if ts:
                self._hint_label.setText(f"{c.t('UI_LOG_PREV_SESSION')} — {ts}")
            else:
                self._hint_label.setText(c.t("UI_LOG_PREV_SESSION"))
        self._indicator.setToolTip(self._hint_label.text())

    def retranslate_ui(self):
        self.lbl_brand_title.setText(c.t("UI_LOG_VIEWER_LABEL").rstrip(': ').strip().upper() or "LOGS")
        self.lbl_brand_sub.setText(c.t("UI_LOG_HEADER_SUB"))
        self._export_btn.setText(c.t("UI_BUTTON_EXPORT_LOG"))
        self._update_indicator()

    def _export_log(self):
        fname = self._combo.currentData()
        if not fname:
            return
        src = os.path.join(self._log_dir, fname)
        dst = ask_save_filename_native(
            self,
            title=c.t("UI_EXPORT_LOG_TITLE"),
            filetypes=[("Log Files", "*.log"), (c.t("UI_ALL_FILES_TYPE"), "*.*")],
            default_name=fname,
        )
        if dst:
            try:
                shutil.copy2(src, dst)
            except Exception as e:
                from src.gui import custom_dialogs as mbox
                mbox.showerror(self, c.t("UI_ERROR_TITLE"), f"Error exporting log: {e}")

    # ── Theme ───────────────────────────────────────────────────

    def update_theme_styles(self):
        accent = getattr(self.app, "current_accent_color", "#1f6aa5") if self.app else "#1f6aa5"
        is_dark = getattr(self.app, "is_dark_mode", True) if self.app else True
        text_color = "#ffffff" if is_dark else "#18191c"
        muted_color = "#9aa0a6" if is_dark else "#4b5563"

        # Header titles
        self.lbl_brand_title.setStyleSheet(
            f"font-size: 16px; font-weight: 900; letter-spacing: 0.6px; color: {text_color}; background: transparent; border: none;"
        )
        self.lbl_brand_sub.setStyleSheet(
            f"font-size: 13px; font-weight: {'normal' if is_dark else '500'}; color: {'#9aa0a6' if is_dark else '#2c2f36'}; background: transparent; border: none;"
        )

        # Log Badge Icon (matching sidebar badge style)
        self.badge_log.setStyleSheet(f"""
            background-color: {"rgba(255, 255, 255, 0.08)" if is_dark else "rgba(0, 0, 0, 0.06)"};
            border: 1px solid {"rgba(255, 255, 255, 0.12)" if is_dark else "rgba(0, 0, 0, 0.08)"};
            border-radius: 12px;
        """)
        log_icon_path = resource_path("log_pixel.svg")
        if os.path.exists(log_icon_path):
            if is_dark:
                icon = ImageManager.get_icon("log_pixel.svg")
                pix = QPixmap(24, 24)
                pix.fill(Qt.transparent)
                p = QPainter(pix)
                p.setRenderHint(QPainter.Antialiasing)
                p.setRenderHint(QPainter.SmoothPixmapTransform)
                icon.paint(p, QRect(0, 0, 24, 24))
                p.end()
                self.badge_log.setPixmap(pix)
            else:
                try:
                    with open(log_icon_path, "r", encoding="utf-8") as f:
                        svg_content = f.read()
                    svg_light = svg_content.replace('fill="#ffffff"', 'fill="#18191c"').replace('fill="#1e1e24"', 'fill="#f3f4f6"')
                    from PySide6.QtSvg import QSvgRenderer
                    renderer = QSvgRenderer(svg_light.encode("utf-8"))
                    pix = QPixmap(24, 24)
                    pix.fill(Qt.transparent)
                    p = QPainter(pix)
                    renderer.render(p)
                    p.end()
                    self.badge_log.setPixmap(pix)
                except Exception:
                    self.badge_log.setPixmap(ImageManager.get_icon("log_pixel.svg").pixmap(24, 24))

        # Live pill
        live = bool(self._combo.currentData()) and self._combo.currentData() == self._current_log_name
        self.pill_live.setStyleSheet(f"""
            QFrame#LivePill {{
                background-color: {hex_to_rgba('#22c55e', 0.14) if live else ("rgba(255, 255, 255, 0.06)" if is_dark else "rgba(0, 0, 0, 0.05)")};
                border: 1px solid {hex_to_rgba('#22c55e', 0.45) if live else ("rgba(255, 255, 255, 0.10)" if is_dark else "rgba(0, 0, 0, 0.08)")};
                border-radius: 12px;
            }}
            QLabel {{ background: transparent; border: none; }}
        """)
        self._hint_label.setStyleSheet(
            f"font-size: 12px; font-weight: bold; color: {'#4ade80' if live else muted_color}; background: transparent; border: none;"
        )
        self._update_indicator()

        # Combo (session selector)
        self._combo.setStyleSheet(f"""
            QComboBox {{
                background-color: {"rgba(255, 255, 255, 0.06)" if is_dark else "rgba(0, 0, 0, 0.05)"};
                color: {text_color};
                border: 1px solid {"rgba(255, 255, 255, 0.12)" if is_dark else "rgba(0, 0, 0, 0.10)"};
                border-radius: 8px;
                padding: 0 10px;
                font-size: 12px;
            }}
            QComboBox:hover {{
                border: 1px solid {accent};
            }}
            QComboBox::drop-down {{
                border: none;
                width: 24px;
            }}
            QComboBox QAbstractItemView {{
                background-color: {"#1b1d22" if is_dark else "#ffffff"};
                color: {text_color};
                border: 1px solid {"rgba(255, 255, 255, 0.14)" if is_dark else "rgba(0, 0, 0, 0.12)"};
                border-radius: 8px;
                selection-background-color: {hex_to_rgba(accent, 0.35)};
                outline: none;
            }}
        """)

        # Export button (accent primary)
        self._export_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {accent};
                color: #ffffff;
                border: none;
                border-radius: 8px;
                font-size: 12px;
                font-weight: bold;
                padding: 0 16px;
            }}
            QPushButton:hover {{
                background-color: {adjust_color(accent, 1.15)};
            }}
            QPushButton:pressed {{
                background-color: {adjust_color(accent, 0.9)};
            }}
        """)

        # Log viewer card + text edit
        self.card_log.setStyleSheet(f"""
            QFrame#LogViewCard {{
                background-color: {"#0d0e11" if is_dark else "#ffffff"};
                border: 1px solid {"rgba(255, 255, 255, 0.08)" if is_dark else "rgba(0, 0, 0, 0.10)"};
                border-radius: 12px;
            }}
        """)
        self._text.setStyleSheet(f"""
            QTextEdit#LogTextEdit {{
                background: transparent;
                color: {"#c9d1d9" if is_dark else "#24292f"};
                border: none;
                padding: 10px 14px;
                selection-background-color: {hex_to_rgba(accent, 0.40)};
            }}
            QScrollBar:vertical {{
                width: 8px;
                background: transparent;
                border: none;
            }}
            QScrollBar::handle:vertical {{
                background: {"rgba(255, 255, 255, 0.14)" if is_dark else "rgba(0, 0, 0, 0.16)"};
                min-height: 28px;
                border-radius: 4px;
            }}
            QScrollBar::handle:vertical:hover {{
                background: {hex_to_rgba(accent, 0.55)};
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
                height: 0px;
                background: none;
                border: none;
            }}
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
                background: none;
                border: none;
            }}
        """)
