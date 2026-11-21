"""News feed dialog: list of recent items + Markdown detail view."""
from __future__ import annotations

import os

from PySide6.QtCore import Qt, QSize, QUrl
from PySide6.QtGui import QDesktopServices, QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QScrollArea,
    QSplitter,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from src import constants as c
from src.core.news_service import strip_markdown_images
from src.core.news_workers import NewsDocWorker, NewsImageWorker
from src.gui.custom_dialogs import _find_theme


def _cover_pixmap(path: str, width: int, height: int) -> QPixmap:
    """Scale an image to fill ``width x height`` cropping the overflow."""
    pixmap = QPixmap(path)
    if pixmap.isNull():
        return pixmap
    scaled = pixmap.scaled(
        width,
        height,
        Qt.KeepAspectRatioByExpanding,
        Qt.SmoothTransformation,
    )
    x = max(0, (scaled.width() - width) // 2)
    y = max(0, (scaled.height() - height) // 2)
    return scaled.copy(x, y, width, height)


class NewsFeedDialog(QDialog):
    """Two-pane feed: selectable list on the left, Markdown detail on the right."""

    def __init__(self, parent, service, items, lang="es"):
        super().__init__(parent)
        self.service = service
        self.items = list(items or [])
        self.lang = lang
        self._mode, self.accent = _find_theme(parent)
        self._current = None
        self._image_worker = None
        self._doc_worker = None

        self.setWindowTitle(c.t("UI_NEWS_DIALOG_TITLE"))
        self.resize(920, 640)
        self.setMinimumSize(560, 420)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)

        self._build_ui()
        if self.items:
            self.list_widget.setCurrentRow(0)

    # UI --------------------------------------------------------------------

    def _build_ui(self):
        light = self._mode != "Dark"
        self._title_color = "#0f172a" if light else "#ffffff"
        self._muted_color = "#475569" if light else "#94a3b8"
        self._card_bg = "#ffffff" if light else "#1e1e1e"
        self._panel_bg = "#f3f5f8" if light else "#161a20"
        self._line_color = "#d8dee7" if light else "#2c333d"
        self._text_color = "#1a1a1a" if light else "#d4d4d4"

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)

        header = QHBoxLayout()
        title = QLabel(c.t("UI_NEWS_DIALOG_TITLE"))
        title.setStyleSheet(f"font-size: 20px; font-weight: 800; color: {self._title_color};")
        header.addWidget(title)
        header.addStretch()
        self.lbl_count = QLabel("")
        self.lbl_count.setStyleSheet(f"font-size: 11.5px; color: {self._muted_color};")
        header.addWidget(self.lbl_count)
        layout.addLayout(header)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setChildrenCollapsible(False)
        splitter.setHandleWidth(8)

        # Left: list
        self.list_widget = QListWidget()
        self.list_widget.setObjectName("NewsList")
        self.list_widget.setMinimumWidth(210)
        self.list_widget.setMaximumWidth(340)
        self.list_widget.setSpacing(2)
        self.list_widget.setStyleSheet(
            f"""
            QListWidget#NewsList {{
                background: {self._panel_bg};
                border: 1px solid {self._line_color};
                border-radius: 10px;
                padding: 6px;
                outline: none;
            }}
            QListWidget#NewsList::item {{
                padding: 8px 8px;
                border-radius: 8px;
                color: {self._title_color};
            }}
            QListWidget#NewsList::item:selected {{
                background: {self.accent};
                color: #ffffff;
            }}
            QListWidget#NewsList::item:hover {{
                background: rgba(127, 127, 127, 0.14);
            }}
            """
        )
        self.list_widget.currentItemChanged.connect(self._on_selection_changed)
        splitter.addWidget(self.list_widget)

        # Right: detail
        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(0)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        self.scroll.viewport().setStyleSheet("background: transparent;")

        self.detail = QWidget()
        detail_layout = QVBoxLayout(self.detail)
        detail_layout.setContentsMargins(16, 12, 16, 12)
        detail_layout.setSpacing(10)

        self.lbl_image = QLabel()
        self.lbl_image.setAlignment(Qt.AlignCenter)
        self.lbl_image.setMinimumHeight(0)
        self.lbl_image.setStyleSheet("background: transparent; border: none;")
        self.lbl_image.hide()
        detail_layout.addWidget(self.lbl_image)

        self.lbl_title = QLabel()
        self.lbl_title.setWordWrap(True)
        self.lbl_title.setStyleSheet(
            f"font-size: 19px; font-weight: 800; color: {self._title_color}; background: transparent;"
        )
        detail_layout.addWidget(self.lbl_title)

        self.lbl_meta = QLabel()
        self.lbl_meta.setStyleSheet(f"font-size: 11.5px; color: {self._muted_color}; background: transparent;")
        detail_layout.addWidget(self.lbl_meta)

        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setFixedHeight(1)
        line.setStyleSheet(f"background-color: {self._line_color};")
        detail_layout.addWidget(line)

        self.txt_body = QTextBrowser()
        self.txt_body.setReadOnly(True)
        self.txt_body.setOpenExternalLinks(True)
        self.txt_body.setFrameShape(QFrame.NoFrame)
        self.txt_body.setStyleSheet(
            f"background: transparent; border: none; color: {self._text_color}; font-size: 13px;"
        )
        detail_layout.addWidget(self.txt_body, 1)

        self.scroll.setWidget(self.detail)
        right_layout.addWidget(self.scroll)
        splitter.addWidget(right)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([260, 640])
        layout.addWidget(splitter, 1)

        # Footer
        footer = QHBoxLayout()
        self.btn_source = QPushButton(c.t("UI_NEWS_READ_MORE"))
        self.btn_source.setCursor(Qt.PointingHandCursor)
        self.btn_source.setFixedHeight(34)
        self.btn_source.setStyleSheet(
            f"QPushButton {{ background: transparent; color: {self.accent}; border: 1px solid {self.accent}; "
            f"border-radius: 8px; padding: 0 14px; font-weight: 600; }}"
            f"QPushButton:hover {{ background: rgba(127, 127, 127, 0.12); }}"
        )
        self.btn_source.clicked.connect(self._open_source)
        self.btn_source.hide()
        footer.addWidget(self.btn_source)
        footer.addStretch()

        self.btn_close = QPushButton(c.t("UI_NEWS_CLOSE"))
        self.btn_close.setCursor(Qt.PointingHandCursor)
        self.btn_close.setFixedHeight(34)
        self.btn_close.setFixedWidth(120)
        self.btn_close.setStyleSheet(
            f"QPushButton {{ background: {self.accent}; color: #ffffff; border: none; "
            f"border-radius: 8px; font-weight: 700; }}"
        )
        self.btn_close.clicked.connect(self.accept)
        footer.addWidget(self.btn_close)
        layout.addLayout(footer)

        self._populate_list()

    def _populate_list(self):
        self.list_widget.clear()
        for item in self.items:
            row = QListWidgetItem(f"{item.title}\n{item.published}")
            row.setData(Qt.UserRole, item)
            row.setSizeHint(QSize(0, 58))
            if item.image:
                path = self.service.image_cache_path(item.image)
                if os.path.isfile(path):
                    icon = _cover_pixmap(path, 56, 40)
                    if not icon.isNull():
                        row.setIcon(icon)
            self.list_widget.addItem(row)
        self.lbl_count.setText(c.t("UI_NEWS_COUNT", count=len(self.items)))
        if not self.items:
            self.txt_body.setPlainText(c.t("UI_NEWS_EMPTY"))

    # Selection -------------------------------------------------------------

    def _on_selection_changed(self, current, _previous):
        if current is None:
            return
        item = current.data(Qt.UserRole)
        if item is None:
            return
        self._current = item
        self.lbl_title.setText(item.title)
        meta = " · ".join(part for part in (item.published, item.version) if part)
        self.lbl_meta.setText(meta)
        self.btn_source.setVisible(bool(item.url))
        self._show_image(item)
        self._show_body(item)

    def _stop_worker(self, attribute):
        worker = getattr(self, attribute, None)
        if worker is not None and worker.isRunning():
            worker.requestInterruption()
            worker.wait(9000)

    def _show_image(self, item):
        self._stop_worker("_image_worker")
        self.lbl_image.hide()
        self.lbl_image.setPixmap(QPixmap())
        if not item.image:
            return
        path = self.service.image_cache_path(item.image)
        if os.path.isfile(path):
            self._apply_image(path)
            return
        worker = NewsImageWorker(self.service, [item.image], self)
        worker.image_ready.connect(self._on_image_ready)
        self._image_worker = worker
        worker.start()

    def _on_image_ready(self, url, path):
        if not self._current or url != self._current.image or not path:
            return
        self._apply_image(path)

    def _apply_image(self, path):
        pixmap = _cover_pixmap(path, max(320, self.scroll.viewport().width() - 40), 190)
        if pixmap.isNull():
            return
        self.lbl_image.setPixmap(pixmap)
        self.lbl_image.setMinimumHeight(190)
        self.lbl_image.show()

    def _show_body(self, item):
        self._stop_worker("_doc_worker")
        body = self.service.load_doc(item)
        if body:
            self._render(body)
            return
        self.txt_body.setMarkdown(c.t("UI_NEWS_LOADING"))
        if not item.doc:
            self.txt_body.setPlainText(item.summary)
            return
        worker = NewsDocWorker(self.service, item, self)
        worker.loaded.connect(self._on_doc_loaded)
        worker.failed.connect(lambda _err: self.txt_body.setPlainText(item.summary))
        self._doc_worker = worker
        worker.start()

    def _on_doc_loaded(self, body):
        if self._current is None:
            return
        self._render(body)

    def _render(self, markdown: str):
        self.txt_body.setMarkdown(strip_markdown_images(markdown))

    def _open_source(self):
        if self._current and self._current.url:
            QDesktopServices.openUrl(QUrl(self._current.url))

    def done(self, result):
        """Stop background workers before the dialog is destroyed."""
        for attribute in ("_image_worker", "_doc_worker"):
            self._stop_worker(attribute)
        super().done(result)

    def closeEvent(self, event):
        for attribute in ("_image_worker", "_doc_worker"):
            self._stop_worker(attribute)
        super().closeEvent(event)
