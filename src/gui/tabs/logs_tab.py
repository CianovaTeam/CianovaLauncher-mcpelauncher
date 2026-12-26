import gzip
import os
import re
import shutil
from datetime import datetime

from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QTextEdit,
                               QPushButton, QComboBox, QLabel, QFrame, QLineEdit,
                               QApplication)
from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import (QFont, QColor, QBrush, QTextCharFormat, QTextCursor,
                           QDesktopServices)

from src import constants as c
from src.utils.logger import logger
from src.utils.dialogs import ask_save_filename_native
from src.utils.pixel_badge import render_pixel_badge
from src.utils.colors import adjust_color, hex_to_rgba


VIEW_TAIL_BYTES = 2 * 1024 * 1024  # show the newest 2 MB first; "Load all" expands
MAX_SCAN_BLOCKS = 20000
MAX_ERROR_HIGHLIGHTS = 2000
MAX_SEARCH_HIGHLIGHTS = 1000
LIVE_COLOR = "#22c55e"
LIVE_TEXT_COLOR = "#4ade80"


class LogsTab(QWidget):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self._is_dark = getattr(app, "is_dark_mode", True) if app else True
        self._accent = getattr(app, "current_accent_color", "#1f6aa5") if app else "#1f6aa5"
        self._text_color = "#ffffff" if self._is_dark else "#18191c"
        self._muted_color = "#9aa0a6" if self._is_dark else "#4b5563"

        self._live_timer = QTimer(self)
        self._live_timer.setInterval(2000)
        self._highlight_timer = QTimer(self)
        self._highlight_timer.setSingleShot(True)
        self._highlight_timer.setInterval(200)
        self._user_scrolled_away = False
        self._current_log_name = None
        self._viewing_fname = None
        self._truncated_view = False
        self._log_dir = logger.log_dir
        self._offsets = {}
        self._tail_bytes = VIEW_TAIL_BYTES

        self._main_layout = QVBoxLayout(self)
        self._main_layout.setContentsMargins(28, 24, 28, 20)
        self._main_layout.setSpacing(12)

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

        # ── 2. Toolbar row 1 (live pill, session selector, tools) ─
        row_toolbar = QHBoxLayout()
        row_toolbar.setSpacing(8)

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
        self._combo.setMinimumWidth(200)
        self._combo.setFixedHeight(32)
        row_toolbar.addWidget(self._combo, 0, Qt.AlignVCenter)

        self._open_folder_btn = QPushButton(c.t("UI_LOG_BUTTON_OPEN_FOLDER"))
        self._open_folder_btn.setCursor(Qt.PointingHandCursor)
        self._open_folder_btn.setFixedHeight(32)
        self._open_folder_btn.clicked.connect(self._open_log_folder)
        row_toolbar.addWidget(self._open_folder_btn, 0, Qt.AlignVCenter)

        self._diagnostics_btn = QPushButton(c.t("UI_LOG_BUTTON_DIAGNOSTICS"))
        self._diagnostics_btn.setCursor(Qt.PointingHandCursor)
        self._diagnostics_btn.setFixedHeight(32)
        self._diagnostics_btn.clicked.connect(self._export_diagnostics)
        row_toolbar.addWidget(self._diagnostics_btn, 0, Qt.AlignVCenter)

        self._main_layout.addLayout(row_toolbar)

        # ── 3. Toolbar row 2 (search, copy, export) ─────────────
        row_actions = QHBoxLayout()
        row_actions.setSpacing(8)

        self._search_input = QLineEdit()
        self._search_input.setPlaceholderText(c.t("UI_LOG_SEARCH_PLACEHOLDER"))
        self._search_input.setClearButtonEnabled(True)
        self._search_input.setFixedHeight(32)
        self._search_input.setMinimumWidth(100)
        row_actions.addWidget(self._search_input, 1)

        self._search_next_btn = QPushButton(c.t("UI_LOG_SEARCH_NEXT"))
        self._search_next_btn.setCursor(Qt.PointingHandCursor)
        self._search_next_btn.setFixedHeight(32)
        self._search_next_btn.clicked.connect(self._find_next)
        row_actions.addWidget(self._search_next_btn, 0, Qt.AlignVCenter)

        self._matches_label = QLabel("")
        row_actions.addWidget(self._matches_label, 0, Qt.AlignVCenter)

        row_actions.addStretch(1)

        self._load_all_btn = QPushButton(c.t("UI_LOG_BUTTON_LOAD_ALL"))
        self._load_all_btn.setCursor(Qt.PointingHandCursor)
        self._load_all_btn.setFixedHeight(32)
        self._load_all_btn.clicked.connect(self._load_all)
        self._load_all_btn.setVisible(False)
        row_actions.addWidget(self._load_all_btn, 0, Qt.AlignVCenter)

        self._copy_btn = QPushButton(c.t("UI_LOG_BUTTON_COPY"))
        self._copy_btn.setCursor(Qt.PointingHandCursor)
        self._copy_btn.setFixedHeight(32)
        self._copy_btn.clicked.connect(self._copy_log)
        row_actions.addWidget(self._copy_btn, 0, Qt.AlignVCenter)

        self._export_btn = QPushButton(c.t("UI_BUTTON_EXPORT_LOG"))
        self._export_btn.setCursor(Qt.PointingHandCursor)
        self._export_btn.setFixedHeight(32)
        self._export_btn.clicked.connect(self._export_log)
        row_actions.addWidget(self._export_btn, 0, Qt.AlignVCenter)

        self._main_layout.addLayout(row_actions)

        # ── 4. Log viewer card ──────────────────────────────────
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
        self._search_input.textChanged.connect(self._apply_highlights)
        self._search_input.returnPressed.connect(self._find_next)
        self._live_timer.timeout.connect(self._refresh_live_log)
        self._highlight_timer.timeout.connect(self._apply_highlights)

        self._refresh_log_list()
        self.update_theme_styles()

    # ── Helpers ─────────────────────────────────────────────────

    @staticmethod
    def _parse_log_name(fname):
        """Return 'DD/MM/AAAA - HH:MM:SS' from a log filename, or None."""
        m = re.match(
            r"cianovalauncher-(\d{4})(\d{2})(\d{2})(\d{2})(\d{2})(\d{2})"
            r"\.log(?:\.gz)?$",
            fname,
        )
        if not m:
            return None
        y, mo, d, h, mi, s = m.groups()
        return f"{d}/{mo}/{y} - {h}:{mi}:{s}"

    def _is_live_file(self, fname):
        return bool(fname) and fname == self._current_log_name

    # ── List building ───────────────────────────────────────────

    def _refresh_log_list(self, preserve_selection=False):
        selected_before = self._combo.currentData() if preserve_selection else None
        self._log_dir = logger.log_dir
        self._current_log_name = (
            os.path.basename(logger.log_file) if logger.log_file else None
        )
        log_files = []
        if os.path.isdir(self._log_dir):
            for f in os.listdir(self._log_dir):
                if f.startswith("cianovalauncher-") and (
                    f.endswith(".log") or f.endswith(".log.gz")
                ):
                    log_files.append(f)
            log_files.sort(reverse=True)

        self._combo.blockSignals(True)
        self._combo.clear()
        for f in log_files:
            self._offsets.setdefault(f, 0)
            ts = self._parse_log_name(f)
            if self._is_live_file(f) and ts:
                label = f"● {ts}"
            elif ts:
                label = ts
            else:
                label = f
            self._combo.addItem(label, f)
        self._combo.blockSignals(False)

        if log_files:
            if selected_before in log_files:
                idx = log_files.index(selected_before)
            elif self._current_log_name in log_files:
                idx = log_files.index(self._current_log_name)
            else:
                idx = 0
            self._combo.blockSignals(True)
            self._combo.setCurrentIndex(idx)
            self._combo.blockSignals(False)
            selected = log_files[idx]
            if self._viewing_fname != selected or not self._text.toPlainText():
                self._reload_view(selected)
            if self.isVisible():
                if not self._live_timer.isActive():
                    self._live_timer.start()
        else:
            self._viewing_fname = None
            self._text.clear()

        self._update_indicator()

    def showEvent(self, event):
        super().showEvent(event)
        if hasattr(self, "_live_timer"):
            # Refresh the session list every time the tab becomes visible so
            # sessions created while the launcher was open show up.
            self._refresh_log_list(preserve_selection=True)
            if self._combo.count() > 0:
                if not self._live_timer.isActive():
                    self._live_timer.start()
                self._refresh_live_log()

    def hideEvent(self, event):
        super().hideEvent(event)
        if hasattr(self, "_live_timer") and self._live_timer.isActive():
            self._live_timer.stop()

    # ── Reading / loading ───────────────────────────────────────

    def _read_log_text(self, path, tail_bytes=None):
        """Return (text, truncated). Reads only the newest *tail_bytes* if set."""
        if path.endswith(".gz"):
            with gzip.open(path, "rb") as f:
                raw = f.read()
            truncated = False
            if tail_bytes is not None and len(raw) > tail_bytes:
                raw = raw[-tail_bytes:]
                nl = raw.find(b"\n")
                if nl != -1:
                    raw = raw[nl + 1:]
                truncated = True
            return raw.decode("utf-8", errors="replace"), truncated

        with open(path, "rb") as f:
            if tail_bytes is None:
                return f.read().decode("utf-8", errors="replace"), False
            f.seek(0, os.SEEK_END)
            size = f.tell()
            if size <= tail_bytes:
                f.seek(0)
                return f.read().decode("utf-8", errors="replace"), False
            f.seek(size - tail_bytes)
            raw = f.read()
            nl = raw.find(b"\n")
            if nl != -1:
                raw = raw[nl + 1:]
            return raw.decode("utf-8", errors="replace"), True

    def _reload_view(self, fname, load_all=False):
        path = os.path.join(self._log_dir, fname)
        try:
            content, truncated = self._read_log_text(
                path, None if load_all else self._tail_bytes
            )
            size = os.path.getsize(path)
        except OSError as e:
            content = f"Error reading log: {e}"
            truncated = False
            size = 0

        self._viewing_fname = fname
        self._truncated_view = truncated
        self._offsets[fname] = size
        self._load_all_btn.setVisible(truncated and not load_all)

        sb = self._text.verticalScrollBar()
        old_value = sb.value()
        self._text.setPlainText(content)
        if self._user_scrolled_away:
            sb.setValue(min(old_value, sb.maximum()))
        else:
            self._scroll_to_end()
        self._apply_highlights()

    def _is_truncated(self, fname):
        """True when the file shrank (e.g. the game log limiter trimmed it)."""
        if fname.endswith(".gz"):
            return False
        path = os.path.join(self._log_dir, fname)
        try:
            return os.path.getsize(path) < self._offsets.get(fname, 0)
        except OSError:
            return False

    def _load_log(self, fname, force_reload=False):
        if not fname:
            return
        if force_reload:
            self._reload_view(fname)
            return
        if self._is_live_file(fname) and fname.endswith(".log"):
            if self._viewing_fname != fname:
                self._reload_view(fname)
                return
            if self._is_truncated(fname):
                # Limiter rewrote the same inode: reload instead of appending
                # the whole file again (which would duplicate the content).
                self._reload_view(fname)
                return
            chunk = self._read_new_chunk(fname)
            if chunk:
                self._append_text(chunk)
                self._highlight_timer.start()
            return
        if self._viewing_fname != fname:
            self._reload_view(fname)

    def _read_new_chunk(self, fname):
        """Read only the newly appended bytes since the last poll."""
        if fname.endswith(".gz"):
            return ""
        path = os.path.join(self._log_dir, fname)
        if not os.path.exists(path):
            return ""
        start = self._offsets.get(fname, 0)
        try:
            size = os.path.getsize(path)
            if size < start:
                # Truncated/rewritten; caller handles the reload.
                return ""
            if size == start:
                return ""
            with open(path, "rb") as f:
                f.seek(start)
                raw = f.read(size - start)
            self._offsets[fname] = size
            return raw.decode("utf-8", errors="replace")
        except OSError:
            return ""

    def _append_text(self, chunk):
        """Append text without resetting the viewport (no flicker)."""
        was_at_end = self._is_at_end() and not self._user_scrolled_away
        cursor = self._text.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        cursor.insertText(chunk)
        if was_at_end:
            self._scroll_to_end()

    def _load_all(self):
        if self._viewing_fname:
            self._reload_view(self._viewing_fname, load_all=True)

    def _on_log_change(self, idx):
        if idx >= 0 and idx < self._combo.count():
            fname = self._combo.itemData(idx)
            self._user_scrolled_away = False
            self._reload_view(fname)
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

    # ── Search & highlights ─────────────────────────────────────

    def _apply_highlights(self):
        if not hasattr(self, "_text") or not hasattr(self, "_search_input"):
            return
        selections = []
        doc = self._text.document()

        err_fmt = QTextCharFormat()
        err_fmt.setBackground(QColor(239, 68, 68, 55))
        warn_fmt = QTextCharFormat()
        warn_fmt.setBackground(QColor(245, 158, 11, 45))

        block = doc.begin()
        scanned = 0
        found_errors = 0
        while (
            block.isValid()
            and scanned < MAX_SCAN_BLOCKS
            and found_errors < MAX_ERROR_HIGHLIGHTS
        ):
            line = block.text()
            fmt = None
            if (
                "ERROR" in line
                or "CRITICAL" in line
                or "Traceback (most recent call last)" in line
            ):
                fmt = err_fmt
            elif "WARNING" in line:
                fmt = warn_fmt
            if fmt is not None:
                cur = QTextCursor(doc)
                cur.setPosition(block.position())
                cur.setPosition(block.position() + len(line), QTextCursor.MoveMode.KeepAnchor)
                sel = QTextEdit.ExtraSelection()
                sel.cursor = cur
                sel.format = fmt
                selections.append(sel)
                found_errors += 1
            block = block.next()
            scanned += 1

        query = self._search_input.text().strip()
        total = 0
        if query:
            search_fmt = QTextCharFormat()
            col = QColor(self._accent)
            col.setAlpha(110 if self._is_dark else 80)
            search_fmt.setBackground(col)
            pos = 0
            while True:
                found = doc.find(query, pos)
                if found.isNull():
                    break
                total += 1
                if total <= MAX_SEARCH_HIGHLIGHTS:
                    sel = QTextEdit.ExtraSelection()
                    sel.cursor = found
                    sel.format = search_fmt
                    selections.append(sel)
                else:
                    break
                pos = found.selectionEnd()
                if pos <= found.selectionStart():
                    pos += 1

        self._text.setExtraSelections(selections)
        if not query:
            self._matches_label.setText("")
        elif total == 0:
            self._matches_label.setText(c.t("UI_LOG_SEARCH_NO_MATCHES"))
        elif total > MAX_SEARCH_HIGHLIGHTS:
            self._matches_label.setText(
                c.t("UI_LOG_SEARCH_MATCHES", count=f"{MAX_SEARCH_HIGHLIGHTS}+")
            )
        else:
            self._matches_label.setText(c.t("UI_LOG_SEARCH_MATCHES", count=total))

    def _find_next(self):
        query = self._search_input.text().strip()
        if not query:
            return
        doc = self._text.document()
        cursor = self._text.textCursor()
        start = cursor.selectionEnd() if cursor.hasSelection() else cursor.position()
        found = doc.find(query, start)
        if found.isNull() and start > 0:
            found = doc.find(query, 0)
        if not found.isNull():
            self._text.setTextCursor(found)
            self._text.ensureCursorVisible()

    # ── Actions ─────────────────────────────────────────────────

    def _copy_log(self):
        cursor = self._text.textCursor()
        if cursor.hasSelection():
            text = cursor.selectedText().replace("\u2029", "\n")
        else:
            text = self._text.toPlainText()
        QApplication.clipboard().setText(text)

    def _open_log_folder(self):
        try:
            os.makedirs(self._log_dir, exist_ok=True)
        except OSError:
            pass
        QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.abspath(self._log_dir)))

    # ── Indicator ───────────────────────────────────────────────

    def _apply_item_styles(self):
        live_brush = QBrush(QColor("#22c55e" if self._is_dark else "#16a34a"))
        prev_brush = QBrush(QColor(self._muted_color))
        for i in range(self._combo.count()):
            fname = self._combo.itemData(i)
            brush = live_brush if self._is_live_file(fname) else prev_brush
            self._combo.setItemData(i, brush, Qt.ItemDataRole.ForegroundRole)

    def _combo_style(self, current_color):
        accent = self._accent
        return f"""
            QComboBox {{
                background-color: {"rgba(255, 255, 255, 0.06)" if self._is_dark else "rgba(0, 0, 0, 0.05)"};
                color: {current_color};
                border: 1px solid {"rgba(255, 255, 255, 0.12)" if self._is_dark else "rgba(0, 0, 0, 0.10)"};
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
                background-color: {"#1b1d22" if self._is_dark else "#ffffff"};
                border: 1px solid {"rgba(255, 255, 255, 0.14)" if self._is_dark else "rgba(0, 0, 0, 0.12)"};
                border-radius: 8px;
                selection-background-color: {hex_to_rgba(accent, 0.35)};
                outline: none;
            }}
        """

    def _update_indicator(self):
        fname = self._combo.currentData()
        is_live = self._is_live_file(fname)
        indicator_color = LIVE_COLOR if is_live else self._muted_color
        self._indicator.setStyleSheet(
            f"font-size: 14px; color: {indicator_color}; background: transparent; border: none;"
        )
        if is_live:
            self._hint_label.setText(c.t("UI_LOG_LIVE_SESSION"))
        else:
            ts = self._parse_log_name(fname) if fname else None
            if ts:
                self._hint_label.setText(f"{c.t('UI_LOG_PREV_SESSION')} — {ts}")
            else:
                self._hint_label.setText(c.t("UI_LOG_PREV_SESSION"))
        self._hint_label.setToolTip(self._hint_label.text())

        # Pill mirrors the selected session: green for live, muted grey otherwise.
        bg = (
            hex_to_rgba(LIVE_COLOR, 0.14) if is_live
            else ("rgba(255, 255, 255, 0.06)" if self._is_dark else "rgba(0, 0, 0, 0.05)")
        )
        border = (
            hex_to_rgba(LIVE_COLOR, 0.45) if is_live
            else ("rgba(255, 255, 255, 0.10)" if self._is_dark else "rgba(0, 0, 0, 0.08)")
        )
        self.pill_live.setStyleSheet(f"""
            QFrame#LivePill {{
                background-color: {bg};
                border: 1px solid {border};
                border-radius: 12px;
            }}
            QLabel {{ background: transparent; border: none; }}
        """)
        self._hint_label.setStyleSheet(
            "font-size: 12px; font-weight: bold; "
            f"color: {LIVE_TEXT_COLOR if is_live else self._muted_color}; "
            "background: transparent; border: none;"
        )
        if hasattr(self, "_combo"):
            current_color = LIVE_TEXT_COLOR if is_live else self._muted_color
            self._combo.setStyleSheet(self._combo_style(current_color))
            self._apply_item_styles()

    def retranslate_ui(self):
        self.lbl_brand_title.setText(c.t("UI_LOG_VIEWER_LABEL").rstrip(': ').strip().upper() or "LOGS")
        self.lbl_brand_sub.setText(c.t("UI_LOG_HEADER_SUB"))
        self._export_btn.setText(c.t("UI_BUTTON_EXPORT_LOG"))
        self._diagnostics_btn.setText(c.t("UI_LOG_BUTTON_DIAGNOSTICS"))
        self._open_folder_btn.setText(c.t("UI_LOG_BUTTON_OPEN_FOLDER"))
        self._search_input.setPlaceholderText(c.t("UI_LOG_SEARCH_PLACEHOLDER"))
        self._search_next_btn.setText(c.t("UI_LOG_SEARCH_NEXT"))
        self._copy_btn.setText(c.t("UI_LOG_BUTTON_COPY"))
        self._load_all_btn.setText(c.t("UI_LOG_BUTTON_LOAD_ALL"))
        self._update_indicator()
        self._apply_highlights()

    def _export_log(self):
        fname = self._combo.currentData()
        if not fname:
            return
        src = os.path.join(self._log_dir, fname)
        is_gz = fname.endswith(".gz")
        default_name = fname if is_gz else fname + ".gz"
        dst = ask_save_filename_native(
            self,
            title=c.t("UI_EXPORT_LOG_TITLE"),
            filetypes=[("Log comprimido (*.log.gz)", "*.log.gz"), (c.t("UI_ALL_FILES_TYPE"), "*.*")],
            default_name=default_name,
        )
        if dst:
            if not is_gz and not dst.endswith(".gz"):
                dst += ".gz"
            try:
                if is_gz:
                    shutil.copyfile(src, dst)
                else:
                    with open(src, "rb") as f_in, gzip.open(dst, "wb", compresslevel=6) as f_out:
                        shutil.copyfileobj(f_in, f_out)
            except Exception as e:
                from src.gui import custom_dialogs as mbox
                mbox.showerror(self, c.t("UI_ERROR_TITLE"), f"Error exporting log: {e}")

    def _export_diagnostics(self):
        default_name = (
            f"cianovalauncher-diagnostics-{datetime.now().strftime('%Y%m%d-%H%M%S')}.zip"
        )
        dst = ask_save_filename_native(
            self,
            title=c.t("UI_LOG_EXPORT_DIAGNOSTICS_TITLE"),
            filetypes=[("ZIP (*.zip)", "*.zip"), (c.t("UI_ALL_FILES_TYPE"), "*.*")],
            default_name=default_name,
        )
        if not dst:
            return
        if not dst.lower().endswith(".zip"):
            dst += ".zip"
        fname = self._combo.currentData() or self._current_log_name
        log_path = os.path.join(self._log_dir, fname) if fname else logger.log_file
        config_path = getattr(getattr(self.app, "config_manager", None), "config_file", None) or None
        try:
            logger.build_diagnostics_zip(dst, log_path=log_path, config_path=config_path)
            logger.debug("Diagnostics exported: %s", dst)
        except Exception as e:
            from src.gui import custom_dialogs as mbox
            mbox.showerror(
                self, c.t("UI_ERROR_TITLE"),
                c.t("UI_LOG_DIAGNOSTICS_ERROR", error=str(e)),
            )

    # ── Theme ───────────────────────────────────────────────────

    def _secondary_button_style(self):
        border = "rgba(255, 255, 255, 0.12)" if self._is_dark else "rgba(0, 0, 0, 0.10)"
        bg = "rgba(255, 255, 255, 0.06)" if self._is_dark else "rgba(0, 0, 0, 0.05)"
        return f"""
            QPushButton {{
                background-color: {bg};
                color: {self._text_color};
                border: 1px solid {border};
                border-radius: 8px;
                font-size: 12px;
                font-weight: 500;
                padding: 0 10px;
            }}
            QPushButton:hover {{
                border: 1px solid {self._accent};
            }}
            QPushButton:pressed {{
                background-color: {hex_to_rgba(self._accent, 0.18)};
            }}
        """

    def update_theme_styles(self):
        accent = getattr(self.app, "current_accent_color", "#1f6aa5") if self.app else "#1f6aa5"
        is_dark = getattr(self.app, "is_dark_mode", True) if self.app else True
        self._accent = accent
        self._is_dark = is_dark
        self._text_color = "#ffffff" if is_dark else "#18191c"
        self._muted_color = "#9aa0a6" if is_dark else "#4b5563"

        # Header titles
        self.lbl_brand_title.setStyleSheet(
            f"font-size: 16px; font-weight: 900; letter-spacing: 0.6px; color: {self._text_color}; background: transparent; border: none;"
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
        render_pixel_badge(self.badge_log, "log_pixel.svg", size=24, is_dark=is_dark)

        # Secondary buttons (open folder, diagnostics, search next, load all, copy)
        secondary_qss = self._secondary_button_style()
        for btn in (
            self._open_folder_btn, self._diagnostics_btn, self._search_next_btn,
            self._load_all_btn, self._copy_btn,
        ):
            btn.setStyleSheet(secondary_qss)

        # Search input
        self._search_input.setStyleSheet(f"""
            QLineEdit {{
                background-color: {"rgba(255, 255, 255, 0.06)" if is_dark else "rgba(0, 0, 0, 0.05)"};
                color: {self._text_color};
                border: 1px solid {"rgba(255, 255, 255, 0.12)" if is_dark else "rgba(0, 0, 0, 0.10)"};
                border-radius: 8px;
                padding: 0 10px;
                font-size: 12px;
                selection-background-color: {hex_to_rgba(accent, 0.45)};
            }}
            QLineEdit:focus {{
                border: 1px solid {accent};
            }}
        """)
        self._matches_label.setStyleSheet(
            f"font-size: 11px; color: {self._muted_color}; background: transparent; border: none;"
        )

        # Export button (accent primary)
        self._export_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {accent};
                color: #ffffff;
                border: none;
                border-radius: 8px;
                font-size: 12px;
                font-weight: bold;
                padding: 0 12px;
            }}
            QPushButton:hover {{
                background-color: {adjust_color(accent, 1.15)};
            }}
            QPushButton:pressed {{
                background-color: {adjust_color(accent, 0.9)};
            }}
        """)

        # Live pill / combo / item colors
        self._update_indicator()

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
        if hasattr(self, "_search_input"):
            self._apply_highlights()
