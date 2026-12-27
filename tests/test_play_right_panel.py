"""Collapsible Play right sidebar (news + quick access)."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QPropertyAnimation
from PySide6.QtWidgets import QApplication, QWidget

from src import constants as c
from src.gui.tabs.play_tab import (
    PlayTab,
    SidebarToggleButton,
    _RIGHT_PANEL_COLLAPSED_WIDTH,
    _RIGHT_PANEL_EXPANDED_MAX_WIDTH,
    _RIGHT_PANEL_EXPANDED_MIN_WIDTH,
)


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication(["-platform", "offscreen"])
    return app


class StubConfigManager:
    def __init__(self):
        self.values = {}

    def set(self, key, value):
        self.values[key] = value


class StubApp:
    def __init__(self):
        self.config = {}
        self.config_manager = StubConfigManager()
        self.is_dark_mode = True
        self.current_accent_color = "#2f6fed"


class RightPanelHarness(QWidget):
    """PlayTab minus the heavy widget tree, exercising the real collapse code."""

    rightPanelWidth = PlayTab.rightPanelWidth
    _get_right_panel_width = PlayTab._get_right_panel_width
    _set_right_panel_width = PlayTab._set_right_panel_width
    set_right_panel_collapsed = PlayTab.set_right_panel_collapsed
    toggle_right_panel = PlayTab.toggle_right_panel
    _apply_right_panel_constraints = PlayTab._apply_right_panel_constraints
    _on_right_panel_anim_finished = PlayTab._on_right_panel_anim_finished

    def __init__(self, app):
        super().__init__()
        self.app = app
        self._right_panel_width = _RIGHT_PANEL_EXPANDED_MIN_WIDTH
        self._right_panel_expanded_width = _RIGHT_PANEL_EXPANDED_MIN_WIDTH
        self._right_panel_collapsed = False
        self._right_panel_anim = QPropertyAnimation(self, b"rightPanelWidth", self)
        self._right_panel_anim.finished.connect(self._on_right_panel_anim_finished)

        self.panel_right = QWidget(self)
        self.panel_right.setMinimumWidth(_RIGHT_PANEL_EXPANDED_MIN_WIDTH)
        self.panel_right.setMaximumWidth(_RIGHT_PANEL_EXPANDED_MAX_WIDTH)
        self.panel_right.resize(_RIGHT_PANEL_EXPANDED_MIN_WIDTH, 400)
        self.right_panel_header = QWidget(self.panel_right)
        self.scroll_right = QWidget(self.panel_right)
        self.right_panel_rail = QWidget(self.panel_right)
        self.btn_right_panel_toggle = SidebarToggleButton(
            app=app, parent=self.right_panel_header, side="right"
        )
        self.btn_right_panel_expand = SidebarToggleButton(
            app=app, parent=self.right_panel_rail, side="right"
        )
        self.right_panel_rail.hide()


def test_right_panel_starts_expanded(qapp):
    tab = RightPanelHarness(StubApp())
    assert tab._right_panel_collapsed is False
    assert tab.panel_right.width() == _RIGHT_PANEL_EXPANDED_MIN_WIDTH
    assert tab.right_panel_header.isHidden() is False
    assert tab.scroll_right.isHidden() is False
    assert tab.right_panel_rail.isHidden() is True


def test_collapse_narrows_right_panel_and_shows_expand_rail(qapp):
    app = StubApp()
    tab = RightPanelHarness(app)

    tab.set_right_panel_collapsed(True, animate=False)

    assert tab._right_panel_collapsed is True
    assert tab.panel_right.width() == _RIGHT_PANEL_COLLAPSED_WIDTH
    assert tab.panel_right.minimumWidth() == _RIGHT_PANEL_COLLAPSED_WIDTH
    assert tab.panel_right.maximumWidth() == _RIGHT_PANEL_COLLAPSED_WIDTH
    assert tab.right_panel_header.isHidden() is True
    assert tab.scroll_right.isHidden() is True
    assert tab.right_panel_rail.isHidden() is False
    assert tab.btn_right_panel_toggle._collapsed is True
    assert tab.btn_right_panel_expand._collapsed is True
    assert app.config_manager.values[c.CONFIG_KEY_PLAY_RIGHT_PANEL_COLLAPSED] is True


def test_expand_restores_right_panel_width_and_scroll(qapp):
    app = StubApp()
    tab = RightPanelHarness(app)
    tab.set_right_panel_collapsed(True, animate=False)

    tab.set_right_panel_collapsed(False, animate=False)

    assert tab._right_panel_collapsed is False
    assert tab.panel_right.width() == _RIGHT_PANEL_EXPANDED_MIN_WIDTH
    assert tab.panel_right.minimumWidth() == _RIGHT_PANEL_EXPANDED_MIN_WIDTH
    assert tab.panel_right.maximumWidth() == _RIGHT_PANEL_EXPANDED_MAX_WIDTH
    assert tab.right_panel_header.isHidden() is False
    assert tab.scroll_right.isHidden() is False
    assert tab.right_panel_rail.isHidden() is True
    assert tab.btn_right_panel_toggle._collapsed is False
    assert tab.btn_right_panel_expand._collapsed is False
    assert app.config_manager.values[c.CONFIG_KEY_PLAY_RIGHT_PANEL_COLLAPSED] is False


def test_toggle_right_panel_flips_state(qapp):
    tab = RightPanelHarness(StubApp())
    tab.toggle_right_panel()
    assert tab._right_panel_collapsed is True
    tab.toggle_right_panel()
    assert tab._right_panel_collapsed is False


def test_right_panel_collapsed_defaults_to_false(tmp_config):
    manager, _ = tmp_config
    assert manager.get(c.CONFIG_KEY_PLAY_RIGHT_PANEL_COLLAPSED, None) is False


def test_toggle_button_side_supports_right_sidebar(qapp):
    left = SidebarToggleButton(app=StubApp())
    right = SidebarToggleButton(app=StubApp(), side="right")
    assert left._side == "left"
    assert right._side == "right"
