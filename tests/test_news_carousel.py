"""Carousel behaviour with a stubbed app (offscreen Qt)."""
import json
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPixmap
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QVBoxLayout, QWidget

from src import constants as c
from src.core.news_service import NewsService
from src.gui.tabs.play_tab import NewsCarouselCard


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication(["-platform", "offscreen"])
    return app


class StubApp:
    def __init__(self, cache_dir, filter_value="both"):
        self.config = {
            c.CONFIG_KEY_NEWS_FILTER: filter_value,
            c.CONFIG_KEY_LANGUAGE: "es",
        }
        self.is_dark_mode = True
        self.current_accent_color = "#2f6fed"
        self.news_service = NewsService(str(cache_dir))

    def refresh_news(self, fetch_if_needed=False):
        pass


def _index_payload():
    return {
        "schema": 1,
        "items": [
            {
                "id": "cianova-v4.0.0",
                "type": "cianova",
                "title": {"es": "Cianova 4.0"},
                "summary": {"es": "Rediseño."},
                "doc": "news/cianova-v4.0.0.md",
                "published": "2026-11-19",
            },
            {
                "id": "bedrock-26.60",
                "type": "minecraft",
                "title": {"es": "Bedrock 26.60"},
                "summary": {"es": "Cuevas de hielo."},
                "doc": "news/bedrock-26.60.md",
                "published": "2026-10-27",
            },
        ],
    }


@pytest.fixture
def cache_dir(tmp_path):
    cache = tmp_path / "news"
    cache.mkdir()
    (cache / "index.json").write_text(json.dumps(_index_payload()), encoding="utf-8")
    return cache


def test_carousel_loads_cached_items(qapp, cache_dir):
    app = StubApp(cache_dir)
    card = NewsCarouselCard(app=app)
    card.refresh_from_service()

    assert card.isHidden() is False
    assert len(card._items) == 2
    assert card.lbl_title.text() == "Cianova 4.0"
    assert card.lbl_badge.text().startswith("CIANOVA")
    assert card.dots_container.isHidden() is False


def test_carousel_changes_page_and_badge(qapp, cache_dir):
    app = StubApp(cache_dir)
    card = NewsCarouselCard(app=app)
    card.refresh_from_service()

    card.set_page(1)
    assert card.lbl_title.text() == "Bedrock 26.60"
    assert card.lbl_badge.text().startswith("MINECRAFT")


def test_carousel_hides_when_filter_is_none(qapp, cache_dir):
    app = StubApp(cache_dir, filter_value="none")
    card = NewsCarouselCard(app=app)
    card.refresh_from_service()
    assert card.isHidden() is True
    assert card._items == []


def _capture_dialog(monkeypatch):
    from src.gui.news_feed_dialog import NewsFeedDialog

    opened = []
    monkeypatch.setattr(NewsFeedDialog, "_show_body", lambda self, item: None)
    monkeypatch.setattr(
        NewsFeedDialog, "exec",
        lambda self: opened.append(list(self.items)) or 0,
    )
    return opened


def test_carousel_uses_local_fallback_without_cache(qapp, tmp_path, monkeypatch):
    opened = _capture_dialog(monkeypatch)
    app = StubApp(tmp_path / "empty")
    card = NewsCarouselCard(app=app)
    card.refresh_from_service()

    assert card.isHidden() is False
    assert len(card._items) == 4
    assert all(page["item"] is None for page in card._items)

    card.open_feed()
    assert len(opened) == 1
    assert len(opened[0]) == 4
    assert opened[0][0].title == card._items[0]["title"]


def test_carousel_hides_when_cache_is_empty(qapp, tmp_path):
    cache = tmp_path / "news"
    cache.mkdir()
    (cache / "index.json").write_text(json.dumps({"schema": 1, "items": []}), encoding="utf-8")

    app = StubApp(cache)
    card = NewsCarouselCard(app=app)
    card.refresh_from_service()
    assert card.isHidden() is True


LONG_PAGES = [
    {
        "title": "Short",
        "desc": "One line.",
        "image": "",
        "type": "minecraft",
        "published": "2026-01-01",
        "item": None,
    },
    {
        "title": "A much longer title that wraps over two lines and keeps going",
        "desc": (
            "A longer description that should wrap over multiple lines and therefore "
            "change the height of the card when it is displayed in the carousel. " * 2
        ),
        "image": "",
        "type": "cianova",
        "published": "2026-02-02",
        "item": None,
    },
    {
        "title": "Mid",
        "desc": "Two lines maybe, let us see what happens with this text.",
        "image": "",
        "type": "minecraft",
        "published": "2026-03-03",
        "item": None,
    },
]


def _hosted_card(qapp, cache_dir):
    card = NewsCarouselCard(app=StubApp(cache_dir))
    host = QWidget()
    layout = QVBoxLayout(host)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.addWidget(card)
    layout.addStretch(1)
    host.resize(360, 700)
    host.show()
    qapp.processEvents()
    return card, host


def test_carousel_height_stays_fixed_across_pages(qapp, cache_dir):
    card, host = _hosted_card(qapp, cache_dir)
    card.set_items(LONG_PAGES)
    for _ in range(6):
        qapp.processEvents()

    heights = []
    text_heights = []
    for index in range(len(LONG_PAGES)):
        card.set_page(index)
        for _ in range(4):
            qapp.processEvents()
        heights.append(card.height())
        text_heights.append((card.lbl_title.height(), card.lbl_desc.height()))

    assert len(set(heights)) == 1
    assert len(set(text_heights)) == 1
    assert card.frame_image.height() <= card.frame_image.maximumHeight()
    host.close()


def test_carousel_pixmap_does_not_change_its_size(qapp, cache_dir):
    card, host = _hosted_card(qapp, cache_dir)
    card.set_items(LONG_PAGES)
    for _ in range(6):
        qapp.processEvents()
    before = (card.height(), card.sizeHint().height())

    pixmap = QPixmap(900, 400)
    pixmap.fill(QColor("#335577"))
    card.lbl_image.setPixmap(pixmap)
    for _ in range(4):
        qapp.processEvents()

    assert (card.height(), card.sizeHint().height()) == before
    host.close()


def test_carousel_truncates_long_text_and_keeps_it_in_the_tooltip(qapp, cache_dir):
    card, host = _hosted_card(qapp, cache_dir)
    card.set_items(
        [
            {
                "title": "T" * 200,
                "desc": "descripcion " * 60,
                "image": "",
                "type": "cianova",
                "published": "2026-04-04",
                "item": None,
            }
        ]
    )
    for _ in range(4):
        qapp.processEvents()

    assert card.lbl_title.text().endswith("…")
    assert card.lbl_desc.text().endswith("…")
    assert len(card.lbl_title.text()) <= 73
    assert card.lbl_title.toolTip()
    assert card.lbl_desc.toolTip()
    host.close()


def test_carousel_click_opens_feed_dialog_with_cached_items(qapp, cache_dir, monkeypatch):
    opened = _capture_dialog(monkeypatch)
    card, host = _hosted_card(qapp, cache_dir)
    card.refresh_from_service()
    for _ in range(4):
        qapp.processEvents()

    QTest.mouseClick(card.lbl_title, Qt.LeftButton)
    for _ in range(4):
        qapp.processEvents()

    assert len(opened) == 1
    assert [item.id for item in opened[0]] == ["cianova-v4.0.0", "bedrock-26.60"]
    host.close()


def test_carousel_click_opens_feed_dialog_with_fallback_items(qapp, tmp_path, monkeypatch):
    opened = _capture_dialog(monkeypatch)
    app = StubApp(tmp_path / "empty")
    card = NewsCarouselCard(app=app)
    host = QWidget()
    layout = QVBoxLayout(host)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.addWidget(card)
    layout.addStretch(1)
    host.resize(360, 700)
    host.show()
    card.refresh_from_service()
    for _ in range(4):
        qapp.processEvents()

    QTest.mouseClick(card.lbl_title, Qt.LeftButton)
    for _ in range(4):
        qapp.processEvents()

    assert len(opened) == 1
    assert len(opened[0]) == 4
    assert opened[0][0].title == card._items[0]["title"]
    host.close()
