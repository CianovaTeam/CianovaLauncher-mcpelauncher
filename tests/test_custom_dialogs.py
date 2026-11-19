"""Tests del theming compartido de diálogos (custom_dialogs)."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QPushButton, QWidget

from src import constants as c
from src.gui.custom_dialogs import CustomDialog, TextInputDialog, _find_theme, ask_text


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication(["-platform", "offscreen"])
    return app


class Host(QWidget):
    """Parent that behaves like the main window for theme lookups."""

    def __init__(self, accent=None, theme="blue", appearance="Dark"):
        super().__init__()
        self.config = {
            c.CONFIG_KEY_APPEARANCE: appearance,
            c.CONFIG_KEY_COLOR_THEME: theme,
        }
        if accent is not None:
            self.current_accent_color = accent


def test_find_theme_prefers_live_custom_accent(qapp):
    host = Host(accent="#f59e0b", theme="blue")
    mode, accent = _find_theme(host)
    assert mode == "Dark"
    assert accent == "#f59e0b"


def test_find_theme_falls_back_to_theme_map_without_live_accent(qapp):
    host = Host(accent=None, theme="ocean")
    _, accent = _find_theme(host)
    assert accent == c.THEME_COLOR_MAP["ocean"]


def test_positive_button_uses_accent_not_legacy_green(qapp):
    host = Host(accent="#f59e0b")
    dlg = CustomDialog(host, "t", "m", options=[c.t("UI_YES"), c.t("UI_NO")])
    yes = next(b for b in dlg.findChildren(QPushButton) if b.text() == c.t("UI_YES"))
    assert "#f59e0b" in yes.styleSheet()
    assert c.COLOR_PRIMARY_GREEN not in yes.styleSheet()


def test_text_input_dialog_accepts_trimmed_text(qapp):
    host = Host(accent="#f59e0b")
    dlg = TextInputDialog(host, "t", "label", default="  valor  ")
    assert dlg.line_edit.text() == "  valor  "
    dlg._accept_input()
    assert dlg.result_value == "valor"
    assert dlg.result() == dlg.DialogCode.Accepted


def test_text_input_dialog_rejects_empty_input(qapp):
    host = Host(accent="#f59e0b")
    dlg = TextInputDialog(host, "t", "label", default="   ")
    dlg._accept_input()
    assert dlg.result() != dlg.DialogCode.Accepted


def test_ask_text_contract_returns_text_and_ok(qapp, monkeypatch):
    """ask_text must mirror QInputDialog.getText's (text, ok) contract."""
    calls = {}

    class FakeDialog:
        def __init__(self, parent, title, label, default=""):
            calls["args"] = (title, label, default)
            self.result_value = "nuevo"

        def exec(self):
            return TextInputDialog.DialogCode.Accepted

    monkeypatch.setattr("src.gui.custom_dialogs.TextInputDialog", FakeDialog)
    text, ok = ask_text(Host(), "titulo", "etiqueta", default="viejo")
    assert (text, ok) == ("nuevo", True)
    assert calls["args"] == ("titulo", "etiqueta", "viejo")


def test_ask_text_returns_false_on_cancel(qapp, monkeypatch):
    class FakeDialog:
        def __init__(self, *a, **kw):
            self.result_value = None

        def exec(self):
            return TextInputDialog.DialogCode.Rejected

    monkeypatch.setattr("src.gui.custom_dialogs.TextInputDialog", FakeDialog)
    assert ask_text(Host(), "t", "l") == ("", False)


def test_first_option_is_primary_and_rest_are_secondary(qapp):
    host = Host(accent="#f59e0b")
    dlg = CustomDialog(host, "t", "m", options=["Actualizar", "Cerrar"])
    update, close = dlg.findChildren(QPushButton)

    assert "background-color: #f59e0b" in update.styleSheet()
    assert "background-color: transparent" in close.styleSheet()
    assert "#f59e0b" not in close.styleSheet().split("QPushButton:hover")[0]


def test_negative_option_is_red_regardless_of_position(qapp):
    host = Host(accent="#f59e0b")
    dlg = CustomDialog(host, "t", "m", options=["Cerrar", "No"])
    _, no = dlg.findChildren(QPushButton)

    assert c.COLOR_RED_BUTTON in no.styleSheet()
    assert "background-color: #f59e0b" not in no.styleSheet()
