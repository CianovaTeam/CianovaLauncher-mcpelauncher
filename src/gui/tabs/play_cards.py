"""Quick preference widgets and news carousel card."""
import os
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                             QComboBox, QScrollArea, QCheckBox, QPushButton, QFrame,
                             QStackedWidget, QGraphicsOpacityEffect, QSizePolicy)
from PySide6.QtCore import (Qt, QRectF, QPointF, Property, QPropertyAnimation, QEasingCurve,
                            QTimer, QSize, QRect, QPoint, QParallelAnimationGroup, QUrl, Signal,
                            QEvent)
from PySide6.QtGui import (QPainter, QColor, QFont, QPen, QConicalGradient, QIcon, QPixmap,
                           QMovie, QImage, QLinearGradient, QDesktopServices, QPainterPath)
from src import constants as c
from src.utils.colors import adjust_color, blend_colors, hex_to_rgba


class QuickToggleSwitch(QCheckBox):
    """
    High-performance, instant-response animated toggle switch for quick preference cards.
    Immune to feedback loops from synchronous UI state callers.
    """
    def __init__(self, parent=None, app=None):
        super().__init__(parent)
        self.app = app
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(44, 24)
        self._thumb_pos = 23.0 if self.isChecked() else 3.0
        self._anim = QPropertyAnimation(self, b"thumbPos", self)
        self._anim.setDuration(120)
        self._anim.setEasingCurve(QEasingCurve.OutQuad)

    def _get_thumb_pos(self):
        return self._thumb_pos

    def _set_thumb_pos(self, val):
        self._thumb_pos = float(val)
        self.update()

    thumbPos = Property(float, _get_thumb_pos, _set_thumb_pos)

    def _start_anim(self, target):
        if abs(self._thumb_pos - target) < 0.2:
            self._thumb_pos = target
            self.update()
            return
        self._anim.stop()
        self._anim.setStartValue(self._thumb_pos)
        self._anim.setEndValue(target)
        self._anim.start()

    def setChecked(self, checked):
        checked = bool(checked)
        if self.isChecked() == checked:
            target = 23.0 if checked else 3.0
            if abs(self._thumb_pos - target) > 0.5:
                self._start_anim(target)
            return
        super().setChecked(checked)
        self._start_anim(23.0 if checked else 3.0)

    def nextCheckState(self):
        super().nextCheckState()
        self._start_anim(23.0 if self.isChecked() else 3.0)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)

        is_dark = getattr(self.app, "is_dark_mode", True) if self.app else True
        w, h = float(self.width()), float(self.height())
        radius = h / 2.0

        accent_hex = getattr(self.app, "current_accent_color", "#1f6aa5") if self.app else "#1f6aa5"
        accent_color = QColor(accent_hex)

        # Track background
        if self.isChecked():
            track_color = accent_color
        else:
            track_color = QColor(255, 255, 255, 45) if is_dark else QColor(0, 0, 0, 50)

        p.setBrush(track_color)
        p.setPen(Qt.NoPen)
        p.drawRoundedRect(QRectF(0, 0, w, h), radius, radius)

        # Thumb
        thumb_d = h - 6.0
        p.setBrush(QColor("#ffffff"))
        p.setPen(Qt.NoPen)
        p.drawEllipse(QRectF(self._thumb_pos, 3.0, thumb_d, thumb_d))
        p.end()


class QuickSubCard(QFrame):
    """Interactive sub-card container for quick actions and preference toggles."""
    def __init__(self, parent=None, on_click=None):
        super().__init__(parent)
        self.setObjectName("QuickSubCard")
        self.setCursor(Qt.PointingHandCursor)
        self._on_click = on_click

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and self._on_click:
            child = self.childAt(event.pos())
            if not isinstance(child, (QCheckBox, QPushButton)):
                self._on_click()
        super().mousePressEvent(event)


class _ClickableFrame(QFrame):
    """QFrame that emits ``clicked`` on left-button release."""

    clicked = Signal()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self.rect().contains(event.position().toPoint()):
            self.clicked.emit()
        super().mouseReleaseEvent(event)


class _ClickableLabel(QLabel):
    """QLabel that emits ``clicked`` on left-button release."""

    clicked = Signal()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self.rect().contains(event.position().toPoint()):
            self.clicked.emit()
        super().mouseReleaseEvent(event)


_NEWS_BANNER_MIN_HEIGHT = 110
_NEWS_BANNER_MAX_HEIGHT = 150
_NEWS_TITLE_LINES = 2
_NEWS_DESC_LINES = 3
_NEWS_TITLE_MAX_CHARS = 72
_NEWS_DESC_MAX_CHARS = 150


def _truncate_text(text, limit):
    """Collapse whitespace and cut on a word boundary with an ellipsis."""
    value = " ".join(str(text or "").split())
    if len(value) <= limit:
        return value
    cut = value[:limit].rstrip()
    if " " in cut:
        cut = cut.rsplit(" ", 1)[0]
    return cut + "…"


class NewsCarouselCard(QFrame):
    """
    Data-driven news carousel for the PlayTab right column.

    - Uppercase section header + type badge
    - Banner image (downloaded/cached asynchronously)
    - Title, short summary and pagination dots
    - Auto-slide every 7 s (paused when hidden or when there is one item)
    - Click on the image/title opens the news feed dialog
    """
    def __init__(self, parent=None, app=None):
        super().__init__(parent)
        self.setObjectName("RightTopCard")
        self.app = app
        self._current_index = 0
        self._items = []
        self._current_image_path = ""
        self._painted_key = None
        self._image_worker = None
        self._prefetch_worker = None

        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(14, 12, 14, 12)
        self._layout.setSpacing(8)

        # 1. Header + type badge
        header_row = QHBoxLayout()
        header_row.setContentsMargins(0, 0, 0, 0)
        header_row.setSpacing(8)
        header_text = c.t("UI_NEWS_HEADER") if hasattr(c, "t") else "NEWS"
        self.lbl_header = QLabel(header_text)
        self.lbl_header.setObjectName("NewsPanelHeader")
        header_row.addWidget(self.lbl_header, 0)
        header_row.addStretch(1)
        self.lbl_badge = QLabel("")
        self.lbl_badge.setObjectName("NewsTypeBadge")
        self.lbl_badge.hide()
        header_row.addWidget(self.lbl_badge, 0)
        self._layout.addLayout(header_row)

        # 2. Image banner
        self.frame_image = _ClickableFrame()
        self.frame_image.setObjectName("NewsImagePlaceholder")
        self.frame_image.setMinimumHeight(_NEWS_BANNER_MIN_HEIGHT)
        self.frame_image.setMaximumHeight(_NEWS_BANNER_MAX_HEIGHT)
        self.frame_image.setCursor(Qt.PointingHandCursor)
        self.frame_image.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        image_layout = QVBoxLayout(self.frame_image)
        image_layout.setContentsMargins(0, 0, 0, 0)
        self.lbl_image = QLabel()
        self.lbl_image.setAlignment(Qt.AlignCenter)
        self.lbl_image.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.lbl_image.setMinimumSize(0, 0)
        self.lbl_image.setStyleSheet("background: transparent; border: none;")
        image_layout.addWidget(self.lbl_image)
        self.frame_image.clicked.connect(self.open_feed)
        self._layout.addWidget(self.frame_image, 1)

        # 3. Title
        self.lbl_title = _ClickableLabel("")
        self.lbl_title.setObjectName("NewsItemTitle")
        self.lbl_title.setWordWrap(True)
        self.lbl_title.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.lbl_title.setCursor(Qt.PointingHandCursor)
        self.lbl_title.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        self.lbl_title.clicked.connect(self.open_feed)
        self._layout.addWidget(self.lbl_title, 0)

        # 4. Description
        self.lbl_desc = _ClickableLabel("")
        self.lbl_desc.setObjectName("NewsItemDesc")
        self.lbl_desc.setWordWrap(True)
        self.lbl_desc.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.lbl_desc.setCursor(Qt.PointingHandCursor)
        self.lbl_desc.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        self.lbl_desc.clicked.connect(self.open_feed)
        self._layout.addWidget(self.lbl_desc, 0)

        # 5. Dots
        self.dots_container = QWidget()
        self.dots_container.setStyleSheet("background: transparent; border: none;")
        self.row_dots = QHBoxLayout(self.dots_container)
        self.row_dots.setContentsMargins(0, 0, 0, 2)
        self.row_dots.setSpacing(7)
        self.row_dots.setAlignment(Qt.AlignCenter)
        self.dots = []
        self._layout.addWidget(self.dots_container, 0)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._auto_next)

        self.update_theme_styles()
        self.hide()

    # Data ------------------------------------------------------------------

    def _current_filter(self):
        from src.core.news_service import normalize_filter
        value = self.app.config.get(c.CONFIG_KEY_NEWS_FILTER, "both") if self.app else "both"
        return normalize_filter(value)

    def _current_lang(self):
        return self.app.config.get(c.CONFIG_KEY_LANGUAGE, "en") if self.app else "en"

    def _fallback_items(self):
        """Local blurbs used before the first successful remote fetch."""
        keys = (
            ("UI_NEWS_TITLE_1", "Spring to Life", "UI_NEWS_DESC_1", "Discover new features and improvements in the latest update."),
            ("UI_NEWS_TITLE_2", "Updates & Changes", "UI_NEWS_DESC_2", "Explore full release notes and new features in Minecraft Bedrock."),
            ("UI_NEWS_TITLE_3", "Mods & Performance", "UI_NEWS_DESC_3", "Optimize smoothness and manage addons easily from the launcher."),
            ("UI_NEWS_TITLE_4", "Screenshots Gallery", "UI_NEWS_DESC_4", "View, edit with filters, and share your in-game screenshots."),
        )
        items = []
        for title_key, title_fb, desc_key, desc_fb in keys:
            items.append(
                {
                    "title": c.t(title_key) if hasattr(c, "t") else title_fb,
                    "desc": c.t(desc_key) if hasattr(c, "t") else desc_fb,
                    "image": "",
                    "type": "",
                    "published": "",
                    "item": None,
                }
            )
        return items

    @staticmethod
    def _page_from_item(item):
        return {
            "title": item.title,
            "desc": item.summary,
            "image": item.image,
            "type": item.type,
            "published": item.published,
            "item": item,
        }

    def refresh_from_service(self):
        """Reload the carousel from the local cache (never blocks on network)."""
        service = getattr(self.app, "news_service", None) if self.app else None
        if self._current_filter() == "none" or service is None:
            self.set_items([])
            return
        items = service.get_items(
            self._current_filter(),
            self._current_lang(),
            limit=c.NEWS_CAROUSEL_ITEMS,
        )
        if items:
            self.set_items(items)
        elif not service.has_cached_index():
            self.set_items(self._fallback_items())
        else:
            self.set_items([])

    def set_items(self, items):
        """Replace the carousel pages. ``items`` may be NewsItems or page dicts."""
        pages = [item if isinstance(item, dict) else self._page_from_item(item) for item in (items or [])]
        self._items = pages
        self._current_index = 0
        self._rebuild_dots()

        if not pages:
            self._timer.stop()
            self.hide()
            return

        self.show()
        self.set_page(0)
        if len(pages) > 1 and self.isVisible():
            self._timer.start(7000)
        else:
            self._timer.stop()

    # Paging ----------------------------------------------------------------

    def _rebuild_dots(self):
        while self.row_dots.count():
            child = self.row_dots.takeAt(0)
            widget = child.widget()
            if widget is not None:
                widget.deleteLater()
        self.dots = []
        for index in range(len(self._items)):
            dot = QPushButton()
            dot.setFixedSize(8, 8)
            dot.setCursor(Qt.PointingHandCursor)
            dot.clicked.connect(lambda _, idx=index: self.set_page(idx))
            self.dots.append(dot)
            self.row_dots.addWidget(dot)
        self.dots_container.setVisible(len(self._items) > 1)
        self._update_dots_style()

    def _auto_next(self):
        if len(self._items) < 2:
            return
        self.set_page((self._current_index + 1) % len(self._items))

    def set_page(self, index):
        if not (0 <= index < len(self._items)):
            return
        self._current_index = index
        page = self._items[index]
        title = _truncate_text(page["title"], _NEWS_TITLE_MAX_CHARS)
        desc = _truncate_text(page["desc"], _NEWS_DESC_MAX_CHARS)
        self.lbl_title.setText(title)
        self.lbl_desc.setText(desc)
        self.lbl_title.setToolTip(page["title"] if title != page["title"] else "")
        self.lbl_desc.setToolTip(page["desc"] if desc != page["desc"] else "")
        self._update_badge(page.get("type", ""), page.get("published", ""))
        self._update_dots_style()
        self._load_page_image(page)
        if len(self._items) > 1 and self._timer.isActive():
            self._timer.start(7000)
        self._prefetch_next()

    def _update_badge(self, news_type, published):
        labels = {
            "minecraft": c.t("UI_NEWS_TYPE_MINECRAFT"),
            "cianova": c.t("UI_NEWS_TYPE_CIANOVA"),
        }
        text = labels.get(news_type, "")
        if published and text:
            text = f"{text} · {published}"
        elif published:
            text = published
        self.lbl_badge.setText(text)
        self.lbl_badge.setVisible(bool(text))
        self._style_badge(news_type)

    # Images ----------------------------------------------------------------

    def _load_page_image(self, page):
        self._current_image_path = ""
        self._painted_key = None
        self.lbl_image.setPixmap(QPixmap())
        url = page.get("image") or ""
        if not url:
            return
        service = getattr(self.app, "news_service", None) if self.app else None
        if service is None:
            return
        cached = service.image_cache_path(url)
        if os.path.isfile(cached):
            self._apply_image(cached)
            return
        if self._image_worker is not None and self._image_worker.isRunning():
            return
        from src.core.news_workers import NewsImageWorker
        worker = NewsImageWorker(service, [url], self)
        worker.image_ready.connect(self._on_image_ready)
        self._image_worker = worker
        worker.start()

    def _on_image_ready(self, url, path):
        if not path or not (0 <= self._current_index < len(self._items)):
            return
        if self._items[self._current_index].get("image") != url:
            return
        self._apply_image(path)

    def _apply_image(self, path):
        pixmap = QPixmap(path)
        if pixmap.isNull():
            return
        self._current_image_path = path
        self._painted_key = None
        self._paint_current_image()

    def _paint_current_image(self):
        if not self._current_image_path:
            return
        target = self.lbl_image.size()
        width = max(1, target.width())
        height = max(1, target.height())
        if width < 20 or height < 20:
            return
        key = (self._current_image_path, width, height)
        if key == self._painted_key:
            return
        pixmap = QPixmap(self._current_image_path)
        if pixmap.isNull():
            return
        scaled = pixmap.scaled(
            width, height, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation
        )
        x = max(0, (scaled.width() - width) // 2)
        y = max(0, (scaled.height() - height) // 2)
        self.lbl_image.setPixmap(scaled.copy(x, y, width, height))
        self._painted_key = key

    def _prefetch_next(self):
        if len(self._items) < 2:
            return
        service = getattr(self.app, "news_service", None) if self.app else None
        if service is None:
            return
        if self._prefetch_worker is not None and self._prefetch_worker.isRunning():
            return
        next_page = self._items[(self._current_index + 1) % len(self._items)]
        url = next_page.get("image") or ""
        if not url or service.has_image(url):
            return
        from src.core.news_workers import NewsImageWorker
        worker = NewsImageWorker(service, [url], self)
        worker.image_ready.connect(lambda *_: None)
        self._prefetch_worker = worker
        worker.start()

    # Actions ---------------------------------------------------------------

    def _fallback_feed_items(self):
        """Build dialog items from the currently shown pages (local placeholders)."""
        from src.core.news_service import NewsItem

        items = []
        for index, page in enumerate(self._items):
            item = page.get("item")
            if item is not None:
                items.append(item)
                continue
            title = str(page.get("title") or "").strip()
            summary = str(page.get("desc") or "").strip()
            if not title or not summary:
                continue
            items.append(
                NewsItem(
                    id=f"local-{index}",
                    type=str(page.get("type") or ""),
                    title=title,
                    summary=summary,
                    published=str(page.get("published") or ""),
                    image=str(page.get("image") or ""),
                )
            )
        return items

    def open_feed(self):
        if not self._items:
            return
        service = getattr(self.app, "news_service", None) if self.app else None
        if service is None:
            return
        from src.gui.news_feed_dialog import NewsFeedDialog

        items = service.get_items(
            self._current_filter(),
            self._current_lang(),
            limit=c.NEWS_FEED_ITEMS,
        )
        if not items:
            items = self._fallback_feed_items()
        if not items:
            return
        self._timer.stop()
        try:
            NewsFeedDialog(self.window(), service, items, self._current_lang()).exec()
        finally:
            if len(self._items) > 1 and self.isVisible():
                self._timer.start(7000)

    # Lifecycle -------------------------------------------------------------

    def stop_workers(self):
        """Stop background image downloads (called on app shutdown)."""
        for attribute in ("_image_worker", "_prefetch_worker"):
            worker = getattr(self, attribute, None)
            if worker is not None and worker.isRunning():
                worker.requestInterruption()
                worker.wait(2000)

    def showEvent(self, event):
        super().showEvent(event)
        self._lock_text_heights()
        self._paint_current_image()
        if len(self._items) > 1:
            self._timer.start(7000)

    def hideEvent(self, event):
        self._timer.stop()
        super().hideEvent(event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._paint_current_image()

    # Styling ---------------------------------------------------------------

    def _update_dots_style(self):
        is_dark = getattr(self.app, "is_dark_mode", True) if self.app else True
        accent = getattr(self.app, "current_accent_color", "#1f6aa5") if self.app else "#1f6aa5"
        active_color = "#00c0f0" if is_dark else accent
        inactive_color = "rgba(255, 255, 255, 0.18)" if is_dark else "rgba(0, 0, 0, 0.20)"

        for index, dot in enumerate(self.dots):
            if index == self._current_index:
                dot.setStyleSheet(
                    f"QPushButton {{ background-color: {active_color}; border: none; border-radius: 4px; }}"
                )
            else:
                dot.setStyleSheet(
                    f"""
                    QPushButton {{
                        background-color: {inactive_color};
                        border: none;
                        border-radius: 4px;
                    }}
                    QPushButton:hover {{
                        background-color: {"rgba(255, 255, 255, 0.35)" if is_dark else "rgba(0, 0, 0, 0.35)"};
                    }}
                    """
                )

    def _style_badge(self, news_type):
        is_dark = getattr(self.app, "is_dark_mode", True) if self.app else True
        accent = getattr(self.app, "current_accent_color", "#1f6aa5") if self.app else "#1f6aa5"
        if news_type == "minecraft":
            color = "#3fb950" if is_dark else "#1a7f37"
        elif news_type == "cianova":
            color = accent
        else:
            color = "#94a3b8"
        background = hex_to_rgba(color, 0.16) if color.startswith("#") else "rgba(148,163,184,0.16)"
        self.lbl_badge.setStyleSheet(
            f"font-size: 9px; font-weight: 800; letter-spacing: 0.6px; color: {color}; "
            f"background: {background}; border: none; border-radius: 6px; padding: 2px 6px;"
        )

    def update_theme_styles(self):
        is_dark = getattr(self.app, "is_dark_mode", True) if self.app else True

        self.lbl_header.setStyleSheet(
            f"font-size: 11px; font-weight: 800; letter-spacing: 0.8px; color: {'#94a3b8' if is_dark else '#475569'}; background: transparent; border: none; padding-left: 2px;"
        )
        self.frame_image.setStyleSheet(
            f"""
            QFrame#NewsImagePlaceholder {{
                background-color: {"rgba(255, 255, 255, 0.035)" if is_dark else "rgba(0, 0, 0, 0.03)"};
                border: 1px solid {"rgba(255, 255, 255, 0.07)" if is_dark else "rgba(0, 0, 0, 0.08)"};
                border-radius: 10px;
            }}
            """
        )
        self.lbl_title.setStyleSheet(
            f"font-size: 14px; font-weight: 700; color: {'#ffffff' if is_dark else '#0f172a'}; background: transparent; border: none;"
        )
        self.lbl_desc.setStyleSheet(
            f"font-size: 11.5px; color: {'#94a3b8' if is_dark else '#64748b'}; background: transparent; border: none;"
        )
        self._lock_text_heights()
        self._update_dots_style()
        if self._items:
            self._style_badge(self._items[self._current_index].get("type", ""))

    def _lock_text_heights(self):
        """Reserve a fixed number of text lines so paging never resizes the card."""
        for label, lines in (
            (self.lbl_title, _NEWS_TITLE_LINES),
            (self.lbl_desc, _NEWS_DESC_LINES),
        ):
            label.ensurePolished()
            label.setFixedHeight(label.fontMetrics().lineSpacing() * lines + 2)

    def retranslate_ui(self):
        self.lbl_header.setText(c.t("UI_NEWS_HEADER") if hasattr(c, "t") else "NEWS")
        if self.app is not None and hasattr(self.app, "refresh_news"):
            QTimer.singleShot(0, self.app.refresh_news)
        elif not self._items:
            self.set_items(self._fallback_items())
        if self._items:
            self._update_badge(
                self._items[self._current_index].get("type", ""),
                self._items[self._current_index].get("published", ""),
            )
