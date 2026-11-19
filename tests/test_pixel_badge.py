"""Tests del helper compartido de badges pixel-art."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QLabel

from src import constants as c


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication(["-platform", "offscreen"])
    return app


def test_render_pixel_badge_dark_mode(qapp):
    from src.utils.pixel_badge import render_pixel_badge

    label = QLabel()
    ok = render_pixel_badge(label, "log_pixel.svg", size=24, is_dark=True)
    assert ok is True
    assert not label.pixmap().isNull()
    assert label.pixmap().width() == 24


def test_render_pixel_badge_light_mode_uses_dark_ink(qapp):
    from src.utils.pixel_badge import render_pixel_badge

    label = QLabel()
    ok = render_pixel_badge(label, "log_pixel.svg", size=24, is_dark=False)
    assert ok is True
    assert not label.pixmap().isNull()
    img = label.pixmap().toImage()
    # El trazo del icono en modo claro debe ser oscuro (ink #18191c), no blanco.
    opaque = [img.pixelColor(x, y) for x in range(24) for y in range(24) if img.pixelColor(x, y).alpha() > 200]
    assert opaque, "el badge quedó vacío"
    assert min(px.lightness() for px in opaque) < 80


def test_render_pixel_badge_missing_icon_returns_false(qapp):
    from src.utils.pixel_badge import render_pixel_badge

    label = QLabel()
    assert render_pixel_badge(label, "no_existe_pixel.svg", size=16, is_dark=True) is False
