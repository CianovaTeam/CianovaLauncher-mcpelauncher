"""Tests del modo de edición masiva de versiones en PlayTab."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QVBoxLayout, QWidget

from src import constants as c
from src.core import install_ops
from src.gui.tabs.play_tab import PlayTab


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication(["-platform", "offscreen"])
    return app


class PlayStub(QWidget):
    """Minimal PlayTab surface using the real mass-edit methods."""

    toggle_edit_mode = PlayTab.toggle_edit_mode
    toggle_select_all_versions = PlayTab.toggle_select_all_versions
    delete_selected_versions = PlayTab.delete_selected_versions

    def __init__(self, app):
        super().__init__()
        self.app = app
        self._is_edit_mode = False
        self._selected = ""
        self.version_list_layout = QVBoxLayout(self)

    def set(self, version):
        self._selected = version

    def get(self):
        return self._selected

    def update_theme_styles(self):
        pass


class FakeApp:
    def __init__(self, tmp_path, style):
        self.active_path = str(tmp_path / "mcpelauncher")
        self.is_dark_mode = True
        self.current_accent_color = "#1f6aa5"
        self.version_cards = {}
        self.config = {
            c.CONFIG_KEY_VERSION_LIST_STYLE: style,
            c.CONFIG_KEY_VERSION_ICON_SIZE: 96,
            c.CONFIG_KEY_VERSION_TITLE_SIZE: 17,
            c.CONFIG_KEY_VERSION_CARD_WIDTH: 220,
            c.CONFIG_KEY_VERSION_CARD_HEIGHT: 220,
        }
        self.play_tab = PlayStub(self)
        app = self

        class _Logic:
            def refresh_version_list(self, _app):
                install_ops.refresh_version_list(app)

        self.logic = _Logic()
        versions_dir = os.path.join(self.active_path, c.VERSIONS_DIR)
        os.makedirs(versions_dir, exist_ok=True)
        for version in ("1.21.80", "1.21.70", "1.21.60"):
            os.makedirs(os.path.join(versions_dir, version), exist_ok=True)

    def get(self, key, default=None):
        return self.config.get(key, default)

    def set(self, key, value):
        self.config[key] = value


def _build(qapp, tmp_path, style):
    app = FakeApp(tmp_path, style)
    install_ops.refresh_version_list(app)
    return app


@pytest.mark.parametrize("style", [c.STYLE_LIST, c.STYLE_GRID])
def test_edit_mode_exposes_checkbox_on_every_card(qapp, tmp_path, style):
    app = _build(qapp, tmp_path, style)
    assert len(app.version_cards) == 3
    for card in app.version_cards.values():
        assert hasattr(card, "cb_select")
        assert card.cb_select.isHidden()

    app.play_tab.toggle_edit_mode()
    for card in app.version_cards.values():
        assert not card.cb_select.isHidden()

    card = next(iter(app.version_cards.values()))
    card.cb_select.setChecked(True)
    app.play_tab.toggle_edit_mode()
    assert card.cb_select.isHidden()
    assert card.cb_select.isChecked() is False


@pytest.mark.parametrize("style", [c.STYLE_LIST, c.STYLE_GRID])
def test_clicking_card_body_toggles_selection_in_edit_mode(qapp, tmp_path, style):
    app = _build(qapp, tmp_path, style)
    app.play_tab.toggle_edit_mode()
    app.play_tab.show()
    qapp.processEvents()

    card = next(iter(app.version_cards.values()))
    QTest.mouseClick(card, Qt.LeftButton)
    qapp.processEvents()
    assert card.cb_select.isChecked() is True

    QTest.mouseClick(card, Qt.LeftButton)
    qapp.processEvents()
    assert card.cb_select.isChecked() is False
    app.play_tab.close()


def test_select_all_handles_cards_and_empty_state(qapp, tmp_path):
    app = _build(qapp, tmp_path, c.STYLE_GRID)
    app.play_tab.toggle_edit_mode()
    app.play_tab.toggle_select_all_versions()
    assert all(card.cb_select.isChecked() for card in app.version_cards.values())
    app.play_tab.toggle_select_all_versions()
    assert not any(card.cb_select.isChecked() for card in app.version_cards.values())

    app.version_cards = {}
    app.play_tab.toggle_select_all_versions()  # should not raise


def test_delete_selected_removes_only_checked_versions(qapp, tmp_path, monkeypatch):
    app = _build(qapp, tmp_path, c.STYLE_GRID)
    app.play_tab.toggle_edit_mode()
    app.version_cards["1.21.70"].cb_select.setChecked(True)

    monkeypatch.setattr("src.gui.tabs.play_tab.messagebox.askyesno", lambda *a, **k: True)
    monkeypatch.setattr("src.gui.tabs.play_tab.messagebox.showinfo", lambda *a, **k: None)
    monkeypatch.setattr("src.gui.tabs.play_tab.messagebox.showwarning", lambda *a, **k: None)

    app.play_tab.delete_selected_versions()

    versions_dir = os.path.join(app.active_path, c.VERSIONS_DIR)
    assert not os.path.exists(os.path.join(versions_dir, "1.21.70"))
    assert os.path.exists(os.path.join(versions_dir, "1.21.80"))
    assert set(app.version_cards) == {"1.21.80", "1.21.60"}
    assert all(not card.cb_select.isChecked() for card in app.version_cards.values())
