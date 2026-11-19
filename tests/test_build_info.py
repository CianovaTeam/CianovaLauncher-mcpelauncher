"""Tests del versionado estampado en build (tag como fuente de verdad)."""
import importlib.util
import pathlib
import re

import pytest

from src import build_info, constants as c

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "stamp_version.py"


def _load_stamp_module():
    spec = importlib.util.spec_from_file_location("stamp_version", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def stamp():
    return _load_stamp_module()


def test_constants_read_version_from_build_info():
    assert c.VERSION_LAUNCHER == build_info.VERSION
    assert c.UPDATE_NAME == (build_info.RELEASE_NAME or "UI Update")
    assert build_info.VERSION in c.CHANGELOG


def test_clean_checkout_reports_dev_version():
    generated = REPO_ROOT / "src" / "_build_info_generated.py"
    if generated.exists():
        pytest.skip("build estampado presente (corre en CI, no en checkout limpio)")
    assert build_info.VERSION == "0.0.0-dev"
    assert build_info.CHANNEL == "dev"


def test_normalize_version_accepts_tag_and_plain(stamp):
    assert stamp.normalize_version("v4.0.0") == "4.0.0"
    assert stamp.normalize_version(" 4.1.2 ") == "4.1.2"


@pytest.mark.parametrize("raw", ["", "4.0", "v4", "cuatro", "4.0.0-beta", None])
def test_normalize_version_rejects_invalid(stamp, raw):
    with pytest.raises(ValueError):
        stamp.normalize_version(raw)


def test_stamped_module_imports_with_expected_values(stamp, tmp_path):
    out = tmp_path / "_build_info_generated.py"
    stamp.stamp(
        out,
        "v4.0.0",
        release_name="UI Update",
        channel="stable",
        commit="abc1234",
        build_date="2026-11-19T00:00:00Z",
    )

    spec = importlib.util.spec_from_file_location("stamped_build_info", out)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    assert module.VERSION == "4.0.0"
    assert module.RELEASE_NAME == "UI Update"
    assert module.CHANNEL == "stable"
    assert module.COMMIT == "abc1234"
    assert module.BUILD_DATE == "2026-11-19T00:00:00Z"


def test_stamped_version_is_three_numeric_parts(stamp, tmp_path):
    """El update checker compara exactamente 3 componentes numéricos."""
    out = tmp_path / "_build_info_generated.py"
    stamp.stamp(out, "v4.0.0")
    assert re.match(r"^\d+\.\d+\.\d+$", stamp.normalize_version("v4.0.0"))
    assert "VERSION = \"4.0.0\"" in out.read_text(encoding="utf-8")
