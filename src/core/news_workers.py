"""Qt workers for the news feed (network never blocks the UI thread)."""
from __future__ import annotations

from PySide6.QtCore import QThread, Signal

from src import constants as c
from src.core.news_service import parse_news_index
from src.utils.logger import logger


class NewsIndexWorker(QThread):
    """Download and parse the news index."""

    loaded = Signal(list)  # list[NewsItem]
    failed = Signal(str)

    def __init__(self, service, filter_value: str = "both", lang: str = "es",
                 limit: int = c.NEWS_FEED_ITEMS, parent=None):
        super().__init__(parent)
        self.service = service
        self.filter_value = filter_value
        self.lang = lang
        self.limit = limit

    def run(self):
        try:
            payload = self.service.fetch_index()
            items = parse_news_index(
                payload,
                lang=self.lang,
                filter_value=self.filter_value,
                limit=self.limit,
            )
            self.loaded.emit(items)
        except Exception as exc:  # network, JSON, cache...
            logger.warning(f"No se pudieron cargar las noticias: {exc}")
            self.failed.emit(str(exc))


class NewsDocWorker(QThread):
    """Download (or read from cache) a single Markdown document."""

    loaded = Signal(str)  # markdown body
    failed = Signal(str)

    def __init__(self, service, item, parent=None):
        super().__init__(parent)
        self.service = service
        self.item = item

    def run(self):
        try:
            if self.isInterruptionRequested():
                return
            body = self.service.fetch_doc(self.item)
            if self.isInterruptionRequested():
                return
            if body:
                self.loaded.emit(body)
            else:
                self.failed.emit("documento vacío")
        except Exception as exc:
            logger.warning(f"No se pudo cargar la noticia {getattr(self.item, 'id', '?')}: {exc}")
            self.failed.emit(str(exc))


class NewsImageWorker(QThread):
    """Cache a list of images sequentially, emitting each local path."""

    image_ready = Signal(str, str)  # url, local path ("" on failure)

    def __init__(self, service, urls, parent=None):
        super().__init__(parent)
        self.service = service
        self.urls = [url for url in urls if url]

    def run(self):
        for url in self.urls:
            if self.isInterruptionRequested():
                return
            try:
                path = self.service.fetch_image(url)
            except Exception as exc:
                logger.debug(f"Noticia: imagen no disponible {url}: {exc}")
                path = ""
            if self.isInterruptionRequested():
                return
            self.image_ready.emit(url, path)
