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


def test_install_step_opens_modal_installer(qapp, tmp_path, monkeypatch):
    """El paso de instalación no puede depender de la vista embebida del Play tab.

    El wizard es modal: cambiar de tab en la ventana principal queda detrás del
    diálogo, así que el botón debe abrir el instalador como diálogo modal.
    """
    opened = []

    class FakeInstallDialog:
        def __init__(self, parent, dialog_parent=None):
            opened.append((parent, dialog_parent))

        def exec(self):
            opened.append("exec")
            return 1

    monkeypatch.setattr("src.gui.setup_wizard.InstallDialog", FakeInstallDialog)
    app = FakeApp(tmp_path)
    wizard = SetupWizard(app)
    wizard.btn_install_wiz.click()
    assert opened[1] == "exec"
    parent_app, dialog_parent = opened[0]
    assert parent_app is app
    assert dialog_parent is wizard


def test_summary_renders_every_section(qapp, tmp_path):
    """Los <br> del texto rompían setMarkdown y dejaban el resumen en blanco."""
    wizard = SetupWizard(FakeApp(tmp_path))
    markdown = wizard._summary_markdown()
    assert "<br" not in markdown.lower()
    wizard.txt_sum_sub.setMarkdown(markdown)
    assert len(wizard.txt_sum_sub.toPlainText()) > 400


def test_changelog_step_keeps_current_version_section(qapp, tmp_path):
    wizard = SetupWizard(FakeApp(tmp_path))
    version = c.VERSION_LAUNCHER
    content = (
        f"# Changelog\n\n## [{version}] - Ahora\n\n- cambio nuevo\n\n"
        "## [1.0.0] - Antiguo\n\n- cambio viejo\n"
    )
    rendered = wizard._changelog_markdown(content)
    assert "cambio nuevo" in rendered
    assert "cambio viejo" not in rendered


def test_language_change_keeps_combo_selections(qapp, tmp_path):
    app = FakeApp(tmp_path)
    app.config_manager.set(c.CONFIG_KEY_VERSION_LIST_STYLE, c.STYLE_GRID)
    wizard = SetupWizard(app)
    wizard.on_lang_change("English")
    expected = c.t("UI_LIST_STYLES")[c.STYLE_GRID]
    assert wizard.combo_list_style.currentText() == expected
    assert app.config.get(c.CONFIG_KEY_VERSION_LIST_STYLE) == c.STYLE_GRID


def test_wizard_completes_all_steps_and_saves(qapp, tmp_path):
    from types import SimpleNamespace

    from PySide6.QtWidgets import QVBoxLayout, QWidget

    app = FakeApp(tmp_path)
    app.active_path = None
    holder = QWidget()
    app.play_tab = SimpleNamespace(version_list_layout=QVBoxLayout(holder))
    wizard = SetupWizard(app)
    wizard.cb_accept.setChecked(True)
    for _ in range(wizard.total_steps - 1):
        wizard.next_step()
    assert wizard.current_step == wizard.total_steps - 1
    wizard.next_step()
    assert app.config[c.CONFIG_KEY_ACCEPTED_TERMS] is True
    assert app.config[c.CONFIG_KEY_VERSION] == c.VERSION_LAUNCHER
    assert wizard.result() == SetupWizard.Accepted
