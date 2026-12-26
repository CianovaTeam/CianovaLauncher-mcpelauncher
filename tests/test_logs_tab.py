import os

import pytest

# Qt offscreen: el módulo debe poder correr en entornos sin display.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from src import constants as c
from src.gui.tabs.logs_tab import LogsTab
from src.utils.logger import logger

LOG_NAME = "cianovalauncher-20260819120000.log"
OTHER_LOG_NAME = "cianovalauncher-20260818090000.log"
LOG_TEXT = (
    "2026-08-19 12:00:00 - INFO - arranque del launcher\n"
    "2026-08-19 12:00:01 - INFO - listo\n"
)


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication(["-platform", "offscreen"])
    return app


class MockApp:
    def __init__(self):
        self.config = {
            c.CONFIG_KEY_APPEARANCE: "Dark",
            c.CONFIG_KEY_COLOR_THEME: "blue",
        }


@pytest.fixture
def log_session(tmp_path, monkeypatch):
    """Apunta el directorio de logs y el log actual a un archivo temporal."""
    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    path = log_dir / LOG_NAME
    path.write_text(LOG_TEXT, encoding="utf-8")

    monkeypatch.setattr(logger, "default_log_dir", lambda: str(log_dir))
    monkeypatch.setattr(logger, "_log_dir", str(log_dir))
    monkeypatch.setattr(logger, "_log_file", str(path))
    return log_dir, path


@pytest.fixture
def logs_tab(qapp, log_session):
    tab = LogsTab(None, MockApp())
    tab.resize(500, 400)
    tab.show()
    qapp.processEvents()
    yield tab
    tab._live_timer.stop()
    tab.hide()
    tab.deleteLater()
    qapp.processEvents()


def test_logs_tab_lists_and_shows_current_log(logs_tab):
    assert logs_tab._combo.count() >= 1
    assert logs_tab._combo.currentData() == LOG_NAME
    assert LOG_TEXT.splitlines()[0] in logs_tab._text.toPlainText()
    assert c.t("UI_LOG_LIVE_SESSION") in logs_tab._hint_label.text()
    assert logs_tab._export_btn.text() == c.t("UI_BUTTON_EXPORT_LOG")
    assert logs_tab._user_scrolled_away is False


def test_parse_log_name():
    assert (
        LogsTab._parse_log_name("cianovalauncher-20260819120000.log")
        == "19/08/2026 - 12:00:00"
    )
    assert LogsTab._parse_log_name("random.log") is None
    assert LogsTab._parse_log_name("cianovalauncher-basura.log") is None


def test_read_new_chunk_reads_only_appended_bytes(logs_tab, log_session):
    _, path = log_session

    # El init ya cargó el archivo completo: no debe reenviar nada.
    assert logs_tab._read_new_chunk(LOG_NAME) == ""

    with path.open("a", encoding="utf-8") as f:
        f.write("linea agregada despues\n")

    # La ruta de refresco en vivo agrega solo los bytes nuevos al cuadro.
    logs_tab._load_log(LOG_NAME)
    assert "linea agregada despues" in logs_tab._text.toPlainText()
    assert LOG_TEXT.splitlines()[0] in logs_tab._text.toPlainText()

    # Los offsets ya consumidos no reenvían bytes viejos.
    assert logs_tab._offsets[LOG_NAME] == path.stat().st_size
    assert logs_tab._read_new_chunk(LOG_NAME) == ""


def test_scroll_state_tracks_user_position(logs_tab):
    logs_tab._text.setPlainText("\n".join(f"linea {i}" for i in range(500)))
    sb = logs_tab._text.verticalScrollBar()
    assert sb.maximum() > 0

    logs_tab._on_scroll(sb.maximum())
    assert logs_tab._user_scrolled_away is False

    logs_tab._on_scroll(0)
    assert logs_tab._user_scrolled_away is True


def test_selecting_previous_log_resets_scroll_and_shows_it(logs_tab, log_session):
    log_dir, _ = log_session
    other = log_dir / OTHER_LOG_NAME
    other.write_text("log de la sesion anterior\n", encoding="utf-8")

    logs_tab._refresh_log_list()
    idx = logs_tab._combo.findData(OTHER_LOG_NAME)
    assert idx >= 0

    logs_tab._user_scrolled_away = True
    logs_tab._combo.setCurrentIndex(idx)

    assert logs_tab._user_scrolled_away is False
    assert logs_tab._combo.currentData() == OTHER_LOG_NAME
    assert "log de la sesion anterior" in logs_tab._text.toPlainText()
    assert c.t("UI_LOG_PREV_SESSION") in logs_tab._hint_label.text()
    assert logs_tab._current_log_name == LOG_NAME


class ThemedMockApp(MockApp):
    """MockApp with the live theme attributes the tab reads."""

    def __init__(self, is_dark=True, accent="#1f6aa5"):
        super().__init__()
        self.is_dark_mode = is_dark
        self.current_accent_color = accent


@pytest.mark.parametrize("is_dark", [True, False])
def test_header_badge_renders_in_both_modes(qapp, log_session, is_dark):
    tab = LogsTab(None, ThemedMockApp(is_dark=is_dark))
    tab.update_theme_styles()
    assert not tab.badge_log.pixmap().isNull()
    tab._live_timer.stop()
    tab.deleteLater()


def test_export_log_writes_gzip(logs_tab, log_session, tmp_path, monkeypatch):
    import gzip
    from src.gui.tabs import logs_tab as logs_module

    dst = tmp_path / "exportado.log.gz"
    monkeypatch.setattr(
        logs_module, "ask_save_filename_native", lambda *a, **k: str(dst)
    )
    logs_tab._export_log()

    assert dst.exists()
    with gzip.open(dst, "rb") as f:
        assert LOG_TEXT.encode("utf-8") in f.read()


def test_theme_uses_accent_for_export_button(qapp, log_session):
    tab = LogsTab(None, ThemedMockApp(accent="#f59e0b"))
    assert "#f59e0b" in tab._export_btn.styleSheet()
    tab._live_timer.stop()
    tab.deleteLater()


def test_visual_active_log_is_green_and_previous_logs_are_grey(logs_tab, log_session):
    from PySide6.QtCore import Qt

    log_dir, _ = log_session
    other = log_dir / OTHER_LOG_NAME
    other.write_text("log de la sesion anterior\n", encoding="utf-8")
    logs_tab._refresh_log_list()

    active_idx = logs_tab._combo.findData(LOG_NAME)
    prev_idx = logs_tab._combo.findData(OTHER_LOG_NAME)
    assert active_idx >= 0 and prev_idx >= 0
    assert logs_tab._combo.itemText(active_idx).startswith("● ")
    assert not logs_tab._combo.itemText(prev_idx).startswith("● ")
    active_brush = logs_tab._combo.itemData(active_idx, Qt.ItemDataRole.ForegroundRole)
    prev_brush = logs_tab._combo.itemData(prev_idx, Qt.ItemDataRole.ForegroundRole)
    assert active_brush.color().name() == "#22c55e"
    assert prev_brush.color().name() == logs_tab._muted_color
    assert "#22c55e" in logs_tab._indicator.styleSheet()
    assert "34, 197, 94" in logs_tab.pill_live.styleSheet()

    # Al seleccionar una sesión anterior, la píldora y el indicador pasan a gris.
    logs_tab._combo.setCurrentIndex(prev_idx)
    assert "#22c55e" not in logs_tab._indicator.styleSheet()
    assert "34, 197, 94" not in logs_tab.pill_live.styleSheet()
    assert c.t("UI_LOG_PREV_SESSION") in logs_tab._hint_label.text()
    # El elemento activo sigue siendo el único con círculo en la lista.
    assert logs_tab._combo.itemText(active_idx).startswith("● ")
    assert not logs_tab._combo.itemText(prev_idx).startswith("● ")


def test_truncated_log_reloads_instead_of_duplicating(logs_tab, log_session):
    _, path = log_session
    new_text = "contenido recortado por el limiter\n"
    path.write_text(new_text, encoding="utf-8")
    logs_tab._offsets[LOG_NAME] = 10_000  # simula offset mayor que el tamaño actual

    logs_tab._load_log(LOG_NAME)

    shown = logs_tab._text.toPlainText()
    assert shown.count(new_text.strip()) == 1
    assert LOG_TEXT.splitlines()[0] not in shown


def test_tail_view_and_load_all(logs_tab, log_session, monkeypatch):
    from src.gui.tabs import logs_tab as logs_module

    _, path = log_session
    lines = [f"linea-{i:03d} contenido de relleno" for i in range(80)]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    logs_tab._tail_bytes = 300

    logs_tab._reload_view(LOG_NAME)

    shown = logs_tab._text.toPlainText()
    assert logs_tab._truncated_view is True
    assert not logs_tab._load_all_btn.isHidden()
    assert "linea-000" not in shown
    assert "linea-079" in shown

    logs_tab._load_all()
    full = logs_tab._text.toPlainText()
    assert logs_tab._truncated_view is False
    assert logs_tab._load_all_btn.isHidden()
    assert "linea-000" in full
    assert "linea-079" in full


def test_search_highlights_and_navigation(logs_tab):
    logs_tab._search_input.setText("listo")
    assert "1" in logs_tab._matches_label.text()
    assert len(logs_tab._text.extraSelections()) >= 1

    logs_tab._find_next()
    assert logs_tab._text.textCursor().selectedText() == "listo"

    logs_tab._search_input.setText("no-existe-xyz")
    assert logs_tab._matches_label.text() == c.t("UI_LOG_SEARCH_NO_MATCHES")


def test_error_lines_are_highlighted(logs_tab, log_session):
    _, path = log_session
    path.write_text(
        "2026-08-19 12:00:00 ERROR fallo\n"
        "2026-08-19 12:00:01 WARNING aviso\n",
        encoding="utf-8",
    )
    logs_tab._search_input.setText("")
    logs_tab._reload_view(LOG_NAME)
    assert len(logs_tab._text.extraSelections()) == 2


def test_copy_log_copies_full_text(logs_tab, qapp):
    logs_tab._copy_log()
    assert "arranque del launcher" in qapp.clipboard().text()


def test_refresh_list_on_show_picks_new_sessions(logs_tab, log_session, qapp):
    log_dir, _ = log_session
    newer = log_dir / "cianovalauncher-20260820120000.log"
    newer.write_text("sesion nueva\n", encoding="utf-8")

    logs_tab.hide()
    logs_tab.show()
    qapp.processEvents()

    assert logs_tab._combo.findData(newer.name) >= 0
    # La sesión activa sigue seleccionada tras refrescar.
    assert logs_tab._combo.currentData() == LOG_NAME


def test_export_diagnostics_creates_redacted_zip(logs_tab, log_session, tmp_path, monkeypatch):
    import json
    import zipfile
    from src.gui.tabs import logs_tab as logs_module

    config = tmp_path / "config.json"
    config.write_text(json.dumps({
        "language": "es",
        "user_email": "secret@example.com",
        "user_token": "supersecret",
        "custom_env_vars": "FOO=bar",
        "app_version": "4.0.0",
    }), encoding="utf-8")
    from src.utils import logger as logger_module
    monkeypatch.setattr(logger_module, "default_config_path", lambda: str(config))

    dst = tmp_path / "diag.zip"
    monkeypatch.setattr(
        logs_module, "ask_save_filename_native", lambda *a, **k: str(dst)
    )
    logs_tab._export_diagnostics()

    assert dst.exists()
    with zipfile.ZipFile(dst) as zf:
        names = set(zf.namelist())
        assert f"logs/{LOG_NAME}" in names
        assert "config.json" in names
        assert "system.txt" in names
        assert "versions.json" in names
        saved_config = zf.read("config.json").decode("utf-8")
        assert "secret@example.com" not in saved_config
        assert "supersecret" not in saved_config
        assert "FOO=bar" not in saved_config
        assert '"language": "es"' in saved_config
        log_content = zf.read(f"logs/{LOG_NAME}").decode("utf-8")
        assert "arranque del launcher" in log_content
        versions = json.loads(zf.read("versions.json").decode("utf-8"))
        assert "launcher" in versions and "python" in versions
