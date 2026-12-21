"""Tests de estructura y theming de los diálogos rediseñados."""
import json
import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QFrame, QWidget

from src import constants as c
from src.core.config_manager import ConfigManager
from src.gui.dialog_theme import (
    StepProgressBar,
    _coerce_qcolor,
    build_dialog_palette,
    build_dialog_qss,
    contrast_text,
)
from src.gui.game_config_dialog import GameConfigDialog
from src.gui.migration_wizard import MigrationWizard
from src.gui.skin_pack_tool import SkinPackTool


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication(["-platform", "offscreen"])
    return app


class FakeLogic:
    def get_profiles(self, app):
        return ["Default", "Hardcore"]

    def check_shader_status(self, app):
        pass

    def refresh_version_list(self, app):
        pass


class FakeApp(QWidget):
    def __init__(self, tmp_path, theme="blue", appearance="Dark"):
        super().__init__()
        self.config_manager = ConfigManager(str(tmp_path / "config.json"))
        self.config_manager.set(c.CONFIG_KEY_APPEARANCE, appearance)
        self.config_manager.set(c.CONFIG_KEY_COLOR_THEME, theme)
        self.config = self.config_manager.config
        self.current_accent_color = c.THEME_COLOR_MAP[theme]
        self.is_dark_mode = appearance == "Dark"
        self.active_path = str(tmp_path / "mcpelauncher")
        self.logic = FakeLogic()

    def apply_theme_settings(self):
        pass


def _write_options(tmp_path):
    options_dir = tmp_path / "mcpelauncher" / "games" / "com.mojang" / "minecraftpe"
    options_dir.mkdir(parents=True, exist_ok=True)
    (options_dir / "options.txt").write_text(
        'gfx_viewdistance:256\ngfx_max_framerate:120\ngfx_vsync:1\ngfx_gamma:0.500000\n'
        'graphics_mode:1\ngame_language:"es_ES"\naudio_sound:0.500000\n',
        encoding="utf-8",
    )


def test_palette_and_qss_follow_mode_and_accent():
    dark = build_dialog_palette("Dark", "#22c55e")
    light = build_dialog_palette("Light", "#22c55e")
    assert dark["window"] != light["window"]
    assert "#22c55e" in build_dialog_qss(dark)
    assert "#22c55e" in build_dialog_qss(light)
    assert contrast_text("#ffffff") != contrast_text("#111111")


def test_step_progress_bar_accepts_rgba_byte_alpha(qapp):
    color = _coerce_qcolor("rgba(0, 0, 0, 30)", None)
    assert color.alpha() == 30
    bar = StepProgressBar(accent="#1f6aa5", track="rgba(255, 255, 255, 30)")
    bar.set_colors("#1f6aa5", "rgba(0, 0, 0, 30)")
    assert bar._track.alpha() == 30


def test_game_config_dialog_uses_shared_theme_and_cards(qapp, tmp_path):
    _write_options(tmp_path)
    app = FakeApp(tmp_path)
    dialog = GameConfigDialog(app)
    assert dialog.tab_widget.objectName() == "ConfigTabs"
    assert dialog.accent in dialog.styleSheet()
    assert dialog.max_fps.text() == "120"
    assert dialog.vsync.isChecked()
    assert len(dialog.scroll_content.findChildren(QFrame, "DialogCard")) == 5

    dialog.tab_widget.setCurrentIndex(1)
    assert dialog.btn_save.text() == c.t("UI_BUTTON_SAVE_FILE")
    dialog.tab_widget.setCurrentIndex(0)
    assert dialog.btn_save.text() == c.t("UI_BUTTON_SAVE_SETTINGS")

    dialog.view_distance[0].setValue(12)
    dialog.sync_data_from_ui()
    assert dialog.options_data["gfx_viewdistance"] == "192"


def test_skin_pack_tool_switches_empty_state_and_rows(qapp, tmp_path):
    app = FakeApp(tmp_path)
    dialog = SkinPackTool(app)
    assert dialog._dropzone is not None
    assert dialog.lbl_count.text() == "0"
    assert not dialog.btn_export.isEnabled()

    image = tmp_path / "steve.png"
    image.write_bytes(b"")
    dialog._add_skin_from_path(str(image))
    assert dialog._dropzone is None
    assert dialog.lbl_count.text() == "1"
    assert dialog.btn_export.isEnabled()
    assert len(dialog.scroll_content.findChildren(QFrame, "SkinRow")) == 1

    dialog.remove_skin(0)
    assert dialog._dropzone is not None
    assert dialog.lbl_count.text() == "0"


def test_migration_wizard_builds_steps_and_summary(qapp, tmp_path):
    app = FakeApp(tmp_path)
    wizard = MigrationWizard(app)
    assert wizard.total_steps == 5
    assert wizard.btn_back.isEnabled() is False
    wizard._on_source_selected("custom")
    assert wizard.btn_browse_src.isVisibleTo(wizard)
    assert wizard.btn_next.isEnabled() is False
    wizard.source_path = "/tmp/origen"
    wizard.current_step = 2
    wizard.stack.setCurrentIndex(2)
    wizard._on_content_mode("custom")
    wizard.cb_versions.setChecked(True)
    assert wizard.btn_next.isEnabled() is True
    wizard._on_method_selected("copy")
    wizard.migrate_versions = True
    wizard._update_summary()
    assert wizard.summary_labels["items"].text() == c.t("UI_MIGRATE_VERSIONS_SIMPLE")


def test_drop_hint_translated_in_all_languages():
    langs_dir = Path(__file__).resolve().parent.parent / "src" / "langs"
    for code in ("en", "es", "fr", "it", "pt", "ca", "de"):
        data = json.loads((langs_dir / f"{code}.json").read_text(encoding="utf-8"))
        assert data.get("UI_SKIN_DROP_HINT"), f"missing UI_SKIN_DROP_HINT in {code}.json"
