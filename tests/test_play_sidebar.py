"""Collapsible Play sidebar + UI scale presets."""
import json
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QPropertyAnimation
from PySide6.QtWidgets import QApplication, QFrame, QVBoxLayout, QWidget

from src import constants as c
from src.gui.tabs.play_tab import (
    PlayTab,
    SidebarNavButton,
    SidebarNavGroup,
    SidebarToggleButton,
    SidebarToggleBar,
    _SIDEBAR_COLLAPSED_WIDTH,
    _SIDEBAR_EXPANDED_WIDTH,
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


class HoverFrame(QFrame):
    """QFrame with a controllable underMouse() for offscreen tests."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.hovered = False

    def underMouse(self):
        return self.hovered


class SidebarHarness(QWidget):
    """PlayTab minus the heavy widget tree, exercising the real collapse code."""

    sidebarWidth = PlayTab.sidebarWidth
    _get_sidebar_width = PlayTab._get_sidebar_width
    _set_sidebar_width = PlayTab._set_sidebar_width
    set_sidebar_collapsed = PlayTab.set_sidebar_collapsed
    toggle_sidebar = PlayTab.toggle_sidebar
    _on_sidebar_anim_finished = PlayTab._on_sidebar_anim_finished
    _set_sidebar_secondary_visible = PlayTab._set_sidebar_secondary_visible
    _update_sidebar_toggle_visibility = PlayTab._update_sidebar_toggle_visibility

    def __init__(self, app):
        super().__init__()
        self.app = app
        self._sidebar_width = _SIDEBAR_EXPANDED_WIDTH
        self._sidebar_collapsed = False
        self._sidebar_anim = QPropertyAnimation(self, b"sidebarWidth", self)
        self._sidebar_anim.finished.connect(self._on_sidebar_anim_finished)

        self.panel_left = HoverFrame(self)
        self.panel_left.setFixedWidth(_SIDEBAR_EXPANDED_WIDTH)
        self.sidebar_nav_group = SidebarNavGroup(app=app, parent=self.panel_left)
        self.btn_sidebar_toggle = SidebarToggleButton(app=app, parent=self.panel_left)
        self.card_dual_status = QFrame(self.panel_left)
        self.btn_discord = QFrame(self.panel_left)
        self.btn_web = QFrame(self.panel_left)
        self.btn_github = QFrame(self.panel_left)


def test_sidebar_starts_expanded(qapp):
    tab = SidebarHarness(StubApp())
    assert tab._sidebar_width == _SIDEBAR_EXPANDED_WIDTH
    assert tab.panel_left.width() == _SIDEBAR_EXPANDED_WIDTH
    assert tab.card_dual_status.isHidden() is False


def test_collapse_narrows_sidebar_and_hides_secondary_widgets(qapp):
    app = StubApp()
    tab = SidebarHarness(app)

    tab.set_sidebar_collapsed(True, animate=False)

    assert tab._sidebar_width == _SIDEBAR_COLLAPSED_WIDTH
    assert tab.panel_left.width() == _SIDEBAR_COLLAPSED_WIDTH
    assert tab.sidebar_nav_group.width() == _SIDEBAR_COLLAPSED_WIDTH - 20
    for widget in (tab.card_dual_status, tab.btn_discord, tab.btn_web, tab.btn_github):
        assert widget.isHidden() is True
    assert tab.btn_sidebar_toggle.isHidden() is True
    assert app.config_manager.values[c.CONFIG_KEY_PLAY_SIDEBAR_COLLAPSED] is True


def test_expand_restores_width_and_widgets(qapp):
    app = StubApp()
    tab = SidebarHarness(app)
    tab.set_sidebar_collapsed(True, animate=False)

    tab.set_sidebar_collapsed(False, animate=False)

    assert tab._sidebar_width == _SIDEBAR_EXPANDED_WIDTH
    assert tab.card_dual_status.isHidden() is False
    assert tab.btn_discord.isHidden() is False
    assert tab.btn_sidebar_toggle.isHidden() is False
    assert app.config_manager.values[c.CONFIG_KEY_PLAY_SIDEBAR_COLLAPSED] is False


def test_collapsed_toggle_only_appears_on_hover(qapp):
    tab = SidebarHarness(StubApp())
    tab.set_sidebar_collapsed(True, animate=False)
    assert tab.btn_sidebar_toggle.isHidden() is True

    tab.panel_left.hovered = True
    tab._update_sidebar_toggle_visibility()
    assert tab.btn_sidebar_toggle.isHidden() is False

    tab.panel_left.hovered = False
    tab._update_sidebar_toggle_visibility()
    assert tab.btn_sidebar_toggle.isHidden() is True


def test_toggle_bar_keeps_height_when_button_hidden(qapp):
    """Hiding the toggle must not reflow the nav buttons below its header row."""
    container = QWidget()
    layout = QVBoxLayout(container)
    layout.setContentsMargins(10, 14, 10, 16)
    layout.setSpacing(8)

    bar = SidebarToggleBar(app=StubApp())
    nav_placeholder = QFrame()
    layout.addWidget(bar)
    layout.addWidget(nav_placeholder)
    layout.addStretch(1)

    container.show()
    qapp.processEvents()
    baseline_y = nav_placeholder.y()
    baseline_height = bar.height()
    assert baseline_height == SidebarToggleBar.HEIGHT

    bar.button.hide()
    qapp.processEvents()
    assert bar.height() == baseline_height
    assert nav_placeholder.y() == baseline_y

    bar.button.show()
    qapp.processEvents()
    assert bar.height() == baseline_height
    assert nav_placeholder.y() == baseline_y


def test_toggle_flips_collapsed_state(qapp):
    tab = SidebarHarness(StubApp())
    tab.toggle_sidebar()
    assert tab._sidebar_collapsed is True
    tab.toggle_sidebar()
    assert tab._sidebar_collapsed is False


def test_nav_group_resizes_its_buttons(qapp):
    app = StubApp()
    group = SidebarNavGroup(app=app)
    button = SidebarNavButton("Home", "home_pixel.svg", app=app)
    group.addButton(button)

    group.setSidebarWidth(52)
    assert group.width() == 52
    assert button.width() == 52

    group.setSidebarWidth(260)
    assert button.width() == 260


def test_nav_button_keeps_label_in_tooltip(qapp):
    button = SidebarNavButton("Mundos", app=StubApp())
    assert button.toolTip() == "Mundos"
    button.setText("Worlds")
    assert button.toolTip() == "Worlds"


def test_sidebar_collapsed_defaults_to_false(tmp_config):
    manager, _ = tmp_config
    assert manager.get(c.CONFIG_KEY_PLAY_SIDEBAR_COLLAPSED, None) is False


def test_ui_scale_presets_include_sub_100_percent():
    from src.gui.tabs.settings_tab import UI_SCALE_OPTIONS

    values = [value for _, value in UI_SCALE_OPTIONS]
    for expected in ("0.75", "0.8", "0.9", "1.0", "1.25", "2.0"):
        assert expected in values
    assert values == sorted(values, key=float)
    assert len(values) == len(set(values))


def test_main_enables_fractional_scale_rounding():
    path = os.path.join(os.path.dirname(__file__), "..", "src", "main.py")
    with open(path, encoding="utf-8") as handle:
        text = handle.read()
    assert "QT_SCALE_FACTOR_ROUNDING_POLICY" in text
    assert "PassThrough" in text


def test_sidebar_toggle_strings_exist_in_every_language():
    langs_dir = os.path.join(os.path.dirname(__file__), "..", "src", "langs")
    for name in os.listdir(langs_dir):
        if not name.endswith(".json"):
            continue
        with open(os.path.join(langs_dir, name), encoding="utf-8") as handle:
            data = json.load(handle)
        for key in ("UI_TOOLTIP_COLLAPSE_SIDEBAR", "UI_TOOLTIP_EXPAND_SIDEBAR"):
            assert data.get(key), f"{name}: falta {key}"
