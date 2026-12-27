"""Unit tests for the shared process/Flatpak helpers — no Qt dependency."""
import subprocess

import pytest

from src.utils import process_utils as pu
from src import constants as c


@pytest.fixture(autouse=True)
def _fresh_glxinfo_cache():
    pu.reset_glxinfo_cache()
    pu.reset_which_cache()
    yield
    pu.reset_glxinfo_cache()
    pu.reset_which_cache()


class TestFlatpakDetection:
    def test_is_running_in_flatpak_false(self, monkeypatch):
        monkeypatch.setattr(pu.os.path, "exists", lambda p: False)
        assert pu.is_running_in_flatpak() is False

    def test_is_running_in_flatpak_true(self, monkeypatch):
        monkeypatch.setattr(pu.os.path, "exists",
                            lambda p: p == c.FLATPAK_INFO_FILE)
        assert pu.is_running_in_flatpak() is True

    def test_get_flatpak_app_id_none_outside_sandbox(self, monkeypatch):
        monkeypatch.setattr(pu, "is_running_in_flatpak", lambda: False)
        assert pu.get_flatpak_app_id() is None

    def test_get_flatpak_app_id_parses_app_line(self, monkeypatch, tmp_path):
        info = tmp_path / "flatpak-info"
        info.write_text("[Application]\napp=org.example.App\n")
        monkeypatch.setattr(pu, "is_running_in_flatpak", lambda: True)
        monkeypatch.setattr(c, "FLATPAK_INFO_FILE", str(info))
        assert pu.get_flatpak_app_id() == "org.example.App"


class TestHostCommand:
    def test_host_prefix_none_without_flatpak_spawn(self, monkeypatch):
        monkeypatch.setattr(pu.shutil, "which", lambda name: None)
        assert pu.host_prefix() is None

    def test_host_prefix_present(self, monkeypatch):
        monkeypatch.setattr(pu.shutil, "which", lambda name: "/usr/bin/flatpak-spawn")
        assert pu.host_prefix() == ["/usr/bin/flatpak-spawn", "--host"]

    def test_host_command_unwrapped_without_flatpak_spawn(self, monkeypatch):
        monkeypatch.setattr(pu.shutil, "which", lambda name: None)
        assert pu.host_command(["flatpak", "list"]) == ["flatpak", "list"]

    def test_host_command_wrapped(self, monkeypatch):
        monkeypatch.setattr(pu.shutil, "which", lambda name: "/usr/bin/flatpak-spawn")
        assert pu.host_command(["flatpak", "list"]) == [
            "/usr/bin/flatpak-spawn", "--host", "flatpak", "list",
        ]

    def test_host_command_copies_input(self, monkeypatch):
        monkeypatch.setattr(pu.shutil, "which", lambda name: None)
        original = ["a", "b"]
        result = pu.host_command(original)
        result.append("c")
        assert original == ["a", "b"]


class TestQueryGlxinfo:
    def test_returns_local_output(self, monkeypatch):
        monkeypatch.setattr(pu.subprocess, "check_output",
                            lambda *a, **k: "OpenGL ES profile version: OpenGL ES 3.2 Mesa\n")
        assert pu.query_glxinfo("OpenGL ES profile version") == \
            "OpenGL ES profile version: OpenGL ES 3.2 Mesa"

    def test_returns_unknown_when_not_in_flatpak(self, monkeypatch):
        def boom(*a, **k):
            raise subprocess.SubprocessError()
        monkeypatch.setattr(pu.subprocess, "check_output", boom)
        assert pu.query_glxinfo("x", running_in_flatpak=False) == "Unknown"

    def test_falls_back_to_host_in_flatpak(self, monkeypatch):
        calls = []

        def fake_check_output(cmd, *a, **k):
            calls.append(cmd)
            if len(calls) == 1:
                raise subprocess.SubprocessError()
            return "OpenGL ES profile version: OpenGL ES 3.1 Mesa\n"

        monkeypatch.setattr(pu.subprocess, "check_output", fake_check_output)
        monkeypatch.setattr(pu, "host_prefix",
                            lambda: ["flatpak-spawn", "--host"])
        result = pu.query_glxinfo("OpenGL ES profile version", running_in_flatpak=True)
        assert result == "OpenGL ES profile version: OpenGL ES 3.1 Mesa"
        assert calls[1][:2] == ["flatpak-spawn", "--host"]


class TestQueryGlxinfoMap:
    def test_multiple_fields_single_run(self, monkeypatch):
        calls = []

        def fake_check_output(cmd, *a, **k):
            calls.append(cmd)
            return ("OpenGL version string: 4.6 (Core Profile) Mesa 24.0\n"
                    "OpenGL ES profile version: OpenGL ES 3.2 Mesa 24.0\n"
                    "some other line\n")

        monkeypatch.setattr(pu.subprocess, "check_output", fake_check_output)
        result = pu.query_glxinfo_map(
            ("OpenGL version string", "OpenGL ES profile version"),
        )
        assert len(calls) == 1
        assert result["OpenGL version string"].startswith("OpenGL version string")
        assert result["OpenGL ES profile version"].startswith("OpenGL ES profile version")

    def test_second_call_uses_session_cache(self, monkeypatch):
        calls = []

        def fake_check_output(cmd, *a, **k):
            calls.append(cmd)
            return "OpenGL ES profile version: OpenGL ES 3.2 Mesa\n"

        monkeypatch.setattr(pu.subprocess, "check_output", fake_check_output)
        first = pu.query_glxinfo("OpenGL ES profile version")
        second = pu.query_glxinfo("OpenGL ES profile version")
        assert first == second == "OpenGL ES profile version: OpenGL ES 3.2 Mesa"
        assert len(calls) == 1

    def test_map_fields_share_one_run(self, monkeypatch):
        calls = []

        def fake_check_output(cmd, *a, **k):
            calls.append(cmd)
            return "OpenGL version string: 4.6\nOpenGL ES profile version: OpenGL ES 3.2\n"

        monkeypatch.setattr(pu.subprocess, "check_output", fake_check_output)
        gpu = pu.query_glxinfo_map(("OpenGL version string", "OpenGL ES profile version"))
        single = pu.query_glxinfo("OpenGL version string")
        assert len(calls) == 1
        assert gpu["OpenGL version string"] == single

    def test_missing_field_maps_to_unknown(self, monkeypatch):
        monkeypatch.setattr(pu.subprocess, "check_output",
                            lambda *a, **k: "unrelated output\n")
        result = pu.query_glxinfo_map(("no-such-field",))
        assert result["no-such-field"] == "Unknown"

    def test_failed_run_not_cached(self, monkeypatch):
        calls = []

        def fake_check_output(cmd, *a, **k):
            calls.append(cmd)
            raise subprocess.SubprocessError()

        monkeypatch.setattr(pu.subprocess, "check_output", fake_check_output)
        assert pu.query_glxinfo("x") == "Unknown"
        assert pu.query_glxinfo("x") == "Unknown"
        assert len(calls) == 2


class TestWhichCache:
    def test_which_lookup_is_memoized(self, monkeypatch):
        calls = []

        def fake_which(binary):
            calls.append(binary)
            return f"/usr/bin/{binary}"

        monkeypatch.setattr(pu.shutil, "which", fake_which)
        assert pu._which("nautilus") == "/usr/bin/nautilus"
        assert pu._which("nautilus") == "/usr/bin/nautilus"
        assert calls == ["nautilus"]

    def test_reset_which_cache_forces_new_lookup(self, monkeypatch):
        monkeypatch.setattr(pu.shutil, "which", lambda b: "/bin/a")
        assert pu._which("xdg-open") == "/bin/a"
        pu.reset_which_cache()
        monkeypatch.setattr(pu.shutil, "which", lambda b: "/bin/b")
        assert pu._which("xdg-open") == "/bin/b"

    def test_host_prefix_uses_cache(self, monkeypatch):
        calls = []

        def fake_which(binary):
            calls.append(binary)
            return "/usr/bin/flatpak-spawn"

        monkeypatch.setattr(pu.shutil, "which", fake_which)
        assert pu.host_prefix() == ["/usr/bin/flatpak-spawn", "--host"]
        assert pu.host_prefix() == ["/usr/bin/flatpak-spawn", "--host"]
        assert calls == ["flatpak-spawn"]
