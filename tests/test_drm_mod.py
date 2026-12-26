"""Tests for the cached single-walk DRM mod scanner."""
import os
from types import SimpleNamespace

import pytest

from src import constants as c
from src.core import addon_manager
from src.core import app_logic as al
from src.core import drm_mod


@pytest.fixture(autouse=True)
def _fresh_drm_cache():
    drm_mod.invalidate()
    yield
    drm_mod.invalidate()


def _make_app(tmp_path):
    return SimpleNamespace(active_path=str(tmp_path))


def _make_mod(tmp_path, tag, filename=drm_mod.ACTIVE_SO):
    mod_dir = tmp_path / c.MODS_DIR / "mcpelauncher-updates" / tag / "x86_64"
    mod_dir.mkdir(parents=True)
    (mod_dir / filename).write_bytes(b"\x7fELF")
    return mod_dir


def _counting_walk(monkeypatch):
    walks = []
    real_walk = os.walk

    def counting_walk(path, *args, **kwargs):
        walks.append(path)
        return real_walk(path, *args, **kwargs)

    monkeypatch.setattr(drm_mod.os, "walk", counting_walk)
    return walks


class TestScan:
    def test_active_mod_reports_installed(self, tmp_path):
        mod_dir = _make_mod(tmp_path, "1.26.32.2")
        result = drm_mod.scan(_make_app(tmp_path))
        assert result["status"] == "installed"
        assert result["version"] == "1.26.32.2"
        assert result["active_dir"] == str(mod_dir)

    def test_disabled_only_mod(self, tmp_path):
        _make_mod(tmp_path, "1.0.0", filename=drm_mod.DISABLED_SO)
        result = drm_mod.scan(_make_app(tmp_path))
        assert result["status"] == "disabled"
        assert result["version"] == "1.0.0"
        assert result["active_dir"] is None

    def test_missing_dir(self, tmp_path):
        result = drm_mod.scan(_make_app(tmp_path))
        assert result == {"status": "missing", "version": None, "active_dir": None}

    def test_no_active_path(self):
        result = drm_mod.scan(SimpleNamespace(active_path=None))
        assert result["status"] == "missing"


class TestCache:
    def test_repeated_scans_reuse_one_walk(self, tmp_path, monkeypatch):
        _make_mod(tmp_path, "1.0.0")
        walks = _counting_walk(monkeypatch)
        app = _make_app(tmp_path)
        first = drm_mod.scan(app)
        second = drm_mod.scan(app)
        assert len(walks) == 1
        assert first == second

    def test_app_logic_helpers_share_one_walk(self, tmp_path, monkeypatch):
        mod_dir = _make_mod(tmp_path, "1.0.0")
        walks = _counting_walk(monkeypatch)
        app = _make_app(tmp_path)
        assert al.check_drm_mod_installed(app) is True
        assert al.get_drm_mod_status(app) == "installed"
        assert al.get_installed_drm_version(app) == "1.0.0"
        assert al._find_drm_mod_dir(app) == str(mod_dir)
        assert len(walks) == 1

    def test_invalidate_forces_rescan(self, tmp_path):
        app = _make_app(tmp_path)
        assert drm_mod.scan(app)["status"] == "missing"
        _make_mod(tmp_path, "1.0.0")
        drm_mod.invalidate()
        assert drm_mod.scan(app)["status"] == "installed"

    def test_ttl_expiry_rescans(self, tmp_path):
        app = _make_app(tmp_path)
        assert drm_mod.scan(app)["status"] == "missing"
        _make_mod(tmp_path, "1.0.0")
        drm_mod._cache["ts"] -= drm_mod.SCAN_TTL_SECONDS + 1
        assert drm_mod.scan(app)["status"] == "installed"

    def test_toggle_mod_invalidates(self, tmp_path):
        app = _make_app(tmp_path)
        mod_dir = _make_mod(tmp_path, "1.0.0")
        assert al.get_drm_mod_status(app) == "installed"
        addon_manager.toggle_mod(app, {
            "path": str(mod_dir / drm_mod.ACTIVE_SO),
            "name": drm_mod.ACTIVE_SO,
            "enabled": True,
        })
        assert al.get_drm_mod_status(app) == "disabled"

    def test_delete_mod_invalidates(self, tmp_path):
        app = _make_app(tmp_path)
        mod_dir = _make_mod(tmp_path, "1.0.0")
        assert al.check_drm_mod_installed(app) is True
        addon_manager.delete_mod(str(mod_dir / drm_mod.ACTIVE_SO))
        assert al.check_drm_mod_installed(app) is False

    def test_force_bypasses_cache(self, tmp_path):
        app = _make_app(tmp_path)
        assert drm_mod.scan(app)["status"] == "missing"
        _make_mod(tmp_path, "1.0.0")
        assert drm_mod.scan(app, force=True)["status"] == "installed"
