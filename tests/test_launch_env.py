"""Tests del entorno heredado por mcpelauncher-client y mcpelauncher-webview."""
from src.core.app_logic import _prepare_child_env


def test_prepare_child_env_strips_launcher_scale_settings():
    env = {
        "QT_SCALE_FACTOR": "0.9",
        "QT_AUTO_SCREEN_SCALE_FACTOR": "0",
        "QT_SCALE_FACTOR_ROUNDING_POLICY": "PassThrough",
        "LANG": "es_VE.UTF-8",
    }
    result = _prepare_child_env(env)
    assert "QT_SCALE_FACTOR" not in result
    assert "QT_AUTO_SCREEN_SCALE_FACTOR" not in result
    assert "QT_SCALE_FACTOR_ROUNDING_POLICY" not in result
    assert result["LANG"] == "es_VE.UTF-8"


def test_prepare_child_env_forces_utf8_when_locale_is_c():
    env = {"LANG": "C", "LC_ALL": "C", "LC_CTYPE": "C"}
    result = _prepare_child_env(env)
    assert result["LANG"] == "C.UTF-8"
    assert "LC_ALL" not in result
    assert "LC_CTYPE" not in result


def test_prepare_child_env_handles_missing_lang():
    result = _prepare_child_env({})
    assert result["LANG"] == "C.UTF-8"


def test_prepare_child_env_keeps_valid_utf8_locale():
    env = {"LANG": "es_VE.UTF-8", "LC_ALL": "es_VE.UTF-8"}
    result = _prepare_child_env(env)
    assert result["LANG"] == "es_VE.UTF-8"
    assert result["LC_ALL"] == "es_VE.UTF-8"
