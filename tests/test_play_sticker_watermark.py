"""Play center-card watermark synced with the Settings > Appearance sticker."""
import os
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication

from src import constants as c
from src.gui.main_window import CianovaLauncherApp
from src.gui.tabs.play_sidebar_widgets import VersionContainerCard


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication(["-platform", "offscreen"])
    return app


class StubApp:
    def __init__(self, config=None):
        self.config = dict(config or {})


def _write_png(path, color="#ff0000", size=64):
    image = QImage(size, size, QImage.Format_ARGB32)
    image.fill(QColor(color))
    assert image.save(str(path), "PNG")
    return str(path)


def test_watermark_defaults_to_builtin_image(qapp):
    card = VersionContainerCard(app=StubApp())
    card.resize(600, 400)
    card.update_watermark_position()

    pixmap = card.watermark.pixmap()
    assert pixmap is not None and not pixmap.isNull()
    assert pixmap.width() == 210
    assert card.watermark.x() == 600 - pixmap.width() - 22
    assert card.watermark.y() == 400 - pixmap.height() - 16
    assert card.watermark.testAttribute(Qt.WA_TransparentForMouseEvents) is True


def test_image_sticker_replaces_builtin_watermark(qapp, tmp_path):
    sticker_path = _write_png(tmp_path / "sticker.png")
    app = StubApp({
        c.CONFIG_KEY_STICKER_MODE: "image",
        c.CONFIG_KEY_STICKER_CONTENT: sticker_path,
        c.CONFIG_KEY_STICKER_CORNER: "top-left",
        c.CONFIG_KEY_STICKER_X: 5,
        c.CONFIG_KEY_STICKER_Y: 7,
        c.CONFIG_KEY_STICKER_ZOOM: 100,
        c.CONFIG_KEY_STICKER_OPACITY: 100,
    })

    card = VersionContainerCard(app=app)
    card.resize(600, 400)
    card.update_watermark_position()

    pixmap = card.watermark.pixmap()
    assert pixmap is not None and not pixmap.isNull()
    assert pixmap.width() == 210
    color = pixmap.toImage().pixelColor(pixmap.width() // 2, pixmap.height() // 2)
    assert color.red() > 200
    assert card.watermark.x() == 5
    assert card.watermark.y() == 7


def test_sticker_zoom_opacity_and_corner_apply_to_watermark(qapp, tmp_path):
    sticker_path = _write_png(tmp_path / "sticker.png")
    app = StubApp({
        c.CONFIG_KEY_STICKER_MODE: "image",
        c.CONFIG_KEY_STICKER_CONTENT: sticker_path,
        c.CONFIG_KEY_STICKER_CORNER: "bottom-right",
        c.CONFIG_KEY_STICKER_X: 10,
        c.CONFIG_KEY_STICKER_Y: 12,
        c.CONFIG_KEY_STICKER_ZOOM: 50,
        c.CONFIG_KEY_STICKER_OPACITY: 50,
    })

    card = VersionContainerCard(app=app)
    card.resize(600, 400)
    card.update_watermark_position()

    pixmap = card.watermark.pixmap()
    assert pixmap.width() == 105
    alpha = pixmap.toImage().pixelColor(0, 0).alpha()
    assert 100 <= alpha <= 160
    assert card.watermark.x() == 600 - 105 - 10
    assert card.watermark.y() == 400 - pixmap.height() - 12


def test_invalid_sticker_path_falls_back_to_builtin(qapp, tmp_path):
    app = StubApp({
        c.CONFIG_KEY_STICKER_MODE: "image",
        c.CONFIG_KEY_STICKER_CONTENT: str(tmp_path / "missing.png"),
        c.CONFIG_KEY_STICKER_CORNER: "top-left",
    })

    card = VersionContainerCard(app=app)
    card.resize(600, 400)
    card.update_watermark_position()

    pixmap = card.watermark.pixmap()
    assert pixmap is not None and not pixmap.isNull()
    assert pixmap.width() == 210
    assert card.watermark.x() == 600 - pixmap.width() - 22
    assert card.watermark.y() == 400 - pixmap.height() - 16


def test_refresh_watermark_picks_up_config_changes(qapp):
    app = StubApp({
        c.CONFIG_KEY_STICKER_MODE: "none",
    })
    card = VersionContainerCard(app=app)
    card.resize(600, 400)
    card.update_watermark_position()
    before = card.watermark.pixmap().cacheKey()

    app.config.update({
        c.CONFIG_KEY_STICKER_MODE: "text",
        c.CONFIG_KEY_STICKER_CONTENT: "HOLA",
        c.CONFIG_KEY_STICKER_ZOOM: 100,
        c.CONFIG_KEY_STICKER_OPACITY: 100,
    })
    card.refresh_watermark()

    after = card.watermark.pixmap().cacheKey()
    assert after != before
    assert card.watermark.width() > 20


def test_floating_sticker_overlay_only_shows_on_tools():
    class DummyLabel:
        visible = None

        def setVisible(self, visible):
            self.visible = visible

    dummy = SimpleNamespace(sticker_label=DummyLabel())
    CianovaLauncherApp.update_sticker_visibility(dummy, 0)
    assert dummy.sticker_label.visible is False
    CianovaLauncherApp.update_sticker_visibility(dummy, 1)
    assert dummy.sticker_label.visible is True
