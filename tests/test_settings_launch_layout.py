"""Layout checks for the Settings → Launch page spacing and scrolling."""
import json
import os
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QScrollArea, QWidget

from src.core.config_manager import ConfigManager
from src.gui.tabs.settings_tab import SettingsTab


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication(["-platform", "offscreen"])
    return app


class _StubLogic:
    def get_profiles(self, app):
        return []


class _StubApp:
    def __init__(self, cm):
        self.config = cm.config
        self.config_manager = cm
        self.logic = _StubLogic()
        self.is_dark_mode = True
        self.current_accent_color = "#2f6fed"
        self.running_in_flatpak = False
        self.active_path = ""
        self.compiled_path = "/tmp"
        self.personalization_timer = None

    def __getattr__(self, name):
        return lambda *a, **k: None


@pytest.fixture
def launch_tab(qapp):
    tmp = tempfile.NamedTemporaryFile(suffix=".json", delete=False, mode="w")
    json.dump({}, tmp)
    tmp.close()
    cm = ConfigManager(config_file=tmp.name)
    tab = SettingsTab(None, _StubApp(cm))
    tab.show()
    tab._switch_category("launch")
    yield tab
    tab.close()
    os.unlink(tmp.name)


def test_launch_binary_rows_have_breathing_room(launch_tab):
    rows = [
        widget
        for widget in launch_tab.binary_rows_container.findChildren(QWidget)
        if widget.layout() is not None and widget.parent() is launch_tab.binary_rows_container
    ]
    assert len(rows) >= 8
    for row in rows:
        assert row.minimumHeight() >= 38
    rows_layout = launch_tab.binary_rows_container.layout()
    assert rows_layout.spacing() >= 6
    perf_layout = launch_tab.perf_checkboxes_container.layout()
    assert perf_layout.spacing() >= 6


def test_launch_page_scrolls_when_window_is_short(launch_tab, qapp):
    launch_tab.resize(700, 550)
    qapp.processEvents()
    scroll = launch_tab.findChild(QScrollArea, "SettingsCategoryPage_launch")
    assert scroll is not None
    assert scroll.widgetResizable()
    assert scroll.horizontalScrollBarPolicy() == Qt.ScrollBarAlwaysOff
    assert scroll.verticalScrollBar().maximum() > 0


def test_switching_category_resets_scroll(launch_tab, qapp):
    launch_tab.resize(700, 550)
    qapp.processEvents()
    scroll = launch_tab.findChild(QScrollArea, "SettingsCategoryPage_launch")
    scroll.verticalScrollBar().setValue(50)
    launch_tab._switch_category("general")
    launch_tab._switch_category("launch")
    assert scroll.verticalScrollBar().value() == 0


def test_settings_pages_share_uniform_spacing(launch_tab):
    for key in ("general", "launch", "appearance"):
        _, layout = launch_tab._pages[key]
        assert layout.spacing() == 12
        assert layout.contentsMargins().left() == 4
