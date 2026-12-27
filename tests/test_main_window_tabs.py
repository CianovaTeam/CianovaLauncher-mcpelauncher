"""Deferred creation of the heavy main-window tabs (Settings/About/Logs)."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QTimer
from PySide6.QtGui import QHideEvent, QShowEvent
from PySide6.QtWidgets import QApplication, QMainWindow, QTabWidget, QWidget

from src import constants as c
from src.gui import main_window as mw


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication(["-platform", "offscreen"])
    return app


class _TabsStub:
    def __init__(self):
        self.tab_widget = QTabWidget()
        self.tab_widget.addTab(QWidget(), c.t("UI_TAB_PLAY"))
        self.tab_widget.addTab(QWidget(), c.t("UI_TAB_TOOLS"))
        self.settings_tab = None
        self.about_tab = None
        self.logs_tab = None
        self.floating_updates = 0

    def update_floating_labels(self):
        self.floating_updates += 1


def test_create_secondary_tabs_builds_once_in_order(qapp, monkeypatch):
    built = []

    class FakeTab(QWidget):
        def __init__(self, parent, app):
            super().__init__(parent)
            built.append("create")

        def update_theme_styles(self):
            built.append("theme")

        def retranslate_ui(self):
            built.append("lang")

    monkeypatch.setattr(mw, "SettingsTab", FakeTab)
    monkeypatch.setattr(mw, "AboutTab", FakeTab)
    monkeypatch.setattr(mw, "LogsTab", FakeTab)

    stub = _TabsStub()
    mw.CianovaLauncherApp._create_secondary_tabs(stub)

    # Se crean en orden y reciben tema + traducción (se saltaron el pase inicial).
    assert built == ["create"] * 3 + ["theme", "lang"] * 3
    assert stub.tab_widget.count() == 5
    assert stub.tab_widget.tabText(2) == c.t("UI_TAB_SETTINGS")
    assert stub.tab_widget.tabText(3) == c.t("UI_TAB_ABOUT")
    assert stub.tab_widget.tabText(4) == c.t("UI_TAB_LOGS")
    assert stub.settings_tab is not None
    assert stub.about_tab is not None
    assert stub.logs_tab is not None
    assert stub.floating_updates == 1

    # Una segunda llamada no recrea nada.
    mw.CianovaLauncherApp._create_secondary_tabs(stub)
    assert stub.tab_widget.count() == 5
    assert built.count("create") == 3
    assert stub.floating_updates == 1


class _PollApp(mw.CianovaLauncherApp):
    def __init__(self):
        QMainWindow.__init__(self)
        self._update_poll_timer = QTimer(self)
        self._news_poll_timer = QTimer(self)
        self.layout_calls = 0

    def _handle_first_show_layout(self):
        self.layout_calls += 1


def test_poll_timers_pause_when_hidden_and_resume_on_show(qapp):
    app = _PollApp()
    app._update_poll_timer.start()
    app._news_poll_timer.start()
    assert app._update_poll_timer.isActive()
    assert app._news_poll_timer.isActive()

    app.hideEvent(QHideEvent())
    assert not app._update_poll_timer.isActive()
    assert not app._news_poll_timer.isActive()

    app.showEvent(QShowEvent())
    assert app._update_poll_timer.isActive()
    assert app._news_poll_timer.isActive()

    # Sin timers creados todavía (primer show antes de check_version_update).
    stub = object()
    mw.CianovaLauncherApp._set_poll_timers_active(stub, False)
    mw.CianovaLauncherApp._set_poll_timers_active(stub, True)
