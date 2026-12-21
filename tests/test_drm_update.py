"""Tests for DRM mod update detection and notifications."""
import json
import os
from types import SimpleNamespace

from src import constants as c
from src.core import app_logic as al


class TestIsNewerDrmVersion:
    def test_newer_patch_is_detected(self):
        assert al.is_newer_drm_version("v1.1.1", "v1.1.0") is True

    def test_newer_minor_is_detected(self):
        assert al.is_newer_drm_version("1.2.0", "1.1.9") is True

    def test_same_version_is_not_newer(self):
        assert al.is_newer_drm_version("v1.1.0", "v1.1.0") is False

    def test_older_version_is_not_newer(self):
        assert al.is_newer_drm_version("v1.0.0", "v1.1.0") is False

    def test_missing_tags_are_not_newer(self):
        assert al.is_newer_drm_version(None, "v1.0.0") is False
        assert al.is_newer_drm_version("v1.1.0", None) is False


class TestGetInstalledDrmVersion:
    def _make_app(self, tmp_path):
        return SimpleNamespace(active_path=str(tmp_path))

    def _make_mod(self, tmp_path, tag, filename="libmcpelauncher-updates.so"):
        mod_dir = tmp_path / c.MODS_DIR / "mcpelauncher-updates" / tag / "x86_64"
        mod_dir.mkdir(parents=True)
        (mod_dir / filename).write_bytes(b"\x7fELF")

    def test_returns_tag_folder_of_active_mod(self, tmp_path):
        self._make_mod(tmp_path, "v1.1.0")
        assert al.get_installed_drm_version(self._make_app(tmp_path)) == "v1.1.0"

    def test_accepts_disabled_mod(self, tmp_path):
        self._make_mod(
            tmp_path, "v1.0.0",
            filename="libmcpelauncher-updates.so.disabled",
        )
        assert al.get_installed_drm_version(self._make_app(tmp_path)) == "v1.0.0"

    def test_missing_mod_returns_none(self, tmp_path):
        assert al.get_installed_drm_version(self._make_app(tmp_path)) is None

    def test_no_active_path_returns_none(self):
        assert al.get_installed_drm_version(SimpleNamespace(active_path=None)) is None


class TestDrmUpdateTranslations:
    KEYS = (
        "UI_DRM_UPDATE_TITLE",
        "UI_DRM_UPDATE_AVAILABLE",
        "UI_DRM_UPDATE_NOW",
        "UI_DRM_UPDATE_LATER",
        "UI_MODS_DRM_UPDATE_TEXT",
        "UI_MODS_DRM_UPDATE_BTN",
    )

    def test_all_languages_define_update_strings(self):
        langs_dir = os.path.join(
            os.path.dirname(__file__), "..", "src", "langs"
        )
        for lang in ("en", "es", "fr", "de", "it", "pt", "ca"):
            with open(os.path.join(langs_dir, f"{lang}.json"), encoding="utf-8") as f:
                data = json.load(f)
            for key in self.KEYS:
                assert data.get(key), f"{lang}.json missing {key}"

    def test_available_message_has_placeholders(self):
        assert "{installed}" in c.UI_DRM_UPDATE_AVAILABLE
        assert "{latest}" in c.UI_DRM_UPDATE_AVAILABLE
        assert "{installed}" in c.UI_MODS_DRM_UPDATE_TEXT
        assert "{latest}" in c.UI_MODS_DRM_UPDATE_TEXT
