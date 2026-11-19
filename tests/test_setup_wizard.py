"""Tests de consistencia del theming del asistente de primer arranque."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QWidget

from src import constants as c
from src.core.config_manager import ConfigManager
from src.gui.setup_wizard import SetupWizard


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication(["-platform", "offscreen"])
    return app


class FakeApp(QWidget):
    """Minimal main-window stand-in with a real ConfigManager."""

    def __init__(self, tmp_path, theme="blue", appearance="Dark"):
        super().__init__()
        self.config_manager = ConfigManager(str(tmp_path / "config.json"))
        self.config_manager.set(c.CONFIG_KEY_APPEARANCE, appearance)
        self.config_manager.set(c.CONFIG_KEY_COLOR_THEME, theme)
        self.config = self.config_manager.config
        self.current_accent_color = c.THEME_COLOR_MAP[theme]
        self.is_dark_mode = appearance == "Dark"

    def apply_theme_settings(self):
        theme = self.config_manager.get(c.CONFIG_KEY_COLOR_THEME)
        self.current_accent_color = c.THEME_COLOR_MAP.get(theme, "#1f6aa5")
        self.is_dark_mode = self.config_manager.get(c.CONFIG_KEY_APPEARANCE) == "Dark"


def _selected_theme_button(wizard):
    current = wizard.app.config.get(c.CONFIG_KEY_COLOR_THEME)
    return next(btn for btn, key in wizard.theme_btns if key == current)


def test_gallery_border_matches_palette(qapp, tmp_path):
    app = FakeApp(tmp_path)
    wizard = SetupWizard(app)
    wizard.refresh_theme_gallery_styles()
    assert wizard._palette["border"] in _selected_theme_button(wizard).styleSheet()


def test_selecting_theme_repaints_wizard_accent(qapp, tmp_path):
    app = FakeApp(tmp_path, theme="blue")
    wizard = SetupWizard(app)
    wizard.on_theme_selected("green")
    assert c.THEME_COLOR_MAP["green"] in wizard.styleSheet()


def test_appearance_change_keeps_gallery_in_sync(qapp, tmp_path):
    app = FakeApp(tmp_path)
    wizard = SetupWizard(app)
    wizard.on_appearance_change(c.t("UI_APPEARANCE_MODES")["Light"])
    light_border = wizard._palette["border"]
    assert light_border in _selected_theme_button(wizard).styleSheet()
