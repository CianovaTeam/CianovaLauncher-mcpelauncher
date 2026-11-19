"""Render pixel-art SVG badges for tab headers.

Pixel icons use ``#ffffff`` as the main fill and ``#1e1e24`` for the inner
cut-outs, which only works on dark surfaces. In light mode both colors are
swapped for dark ink so the badge keeps its contrast.

This helper is the single source of truth for that logic; tabs should call it
instead of re-implementing the dark/light rendering.
"""
import os

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QPainter, QPixmap

from src.utils.image_manager import ImageManager
from src.utils.resource_path import resource_path

_DARK_INK = "#18191c"
_LIGHT_INK = "#f3f4f6"


def render_pixel_badge(label, icon_name, size=24, is_dark=True):
    """Render ``icon_name`` into ``label`` as a pixel badge.

    Returns True when the icon was rendered, False when the asset is missing
    (the label is then left untouched).
    """
    path = resource_path(icon_name)
    if not os.path.exists(path):
        return False

    if is_dark:
        icon = ImageManager.get_icon(icon_name)
        pix = QPixmap(size, size)
        pix.fill(Qt.transparent)
        painter = QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        icon.paint(painter, QRect(0, 0, size, size))
        painter.end()
        label.setPixmap(pix)
        return True

    try:
        with open(path, "r", encoding="utf-8") as f:
            svg = f.read()
        svg = (
            svg.replace('fill="#ffffff"', f'fill="{_DARK_INK}"')
            .replace('fill="#1e1e24"', f'fill="{_LIGHT_INK}"')
        )
        from PySide6.QtSvg import QSvgRenderer

        renderer = QSvgRenderer(svg.encode("utf-8"))
        pix = QPixmap(size, size)
        pix.fill(Qt.transparent)
        painter = QPainter(pix)
        renderer.render(painter)
        painter.end()
        label.setPixmap(pix)
        return True
    except Exception:
        label.setPixmap(ImageManager.get_icon(icon_name).pixmap(size, size))
        return True
