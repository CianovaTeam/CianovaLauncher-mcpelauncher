"""Tests for self-updates of Portable (tar.gz) and AppImage installs."""
import io
import json
import os
import tarfile
import time
import urllib.error
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from src import constants as c
from src.core import self_update as su


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication(["-platform", "offscreen"])
    return app


def _appimage_bytes(payload=b"", size=2048):
    header = b"\x7fELF\x02\x01\x01\x00AI\x02"
    data = header + payload
    assert len(data) <= size
    return data + b"\0" * (size - len(data))


def _make_portable_tar(root_name, extra_files=None):
    files = {
        "CianovaLauncherMCPE": b"new-bin",
        "CianovaLauncher.sh": b"#!/bin/sh\nexit 0\n",
        "_internal/marker": b"internal",
    }
    if extra_files:
        files.update(extra_files)
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as archive:
        for rel, content in files.items():
            info = tarfile.TarInfo(f"{root_name}/{rel}")
            info.size = len(content)
            info.mode = 0o755 if rel in ("CianovaLauncherMCPE", "CianovaLauncher.sh") else 0o644
            archive.addfile(info, io.BytesIO(content))
    return buf.getvalue()


class FakeResponse:
    def __init__(self, data, content_length=None):
        self._buffer = io.BytesIO(data)
        self.headers = {
            "Content-Length": str(len(data) if content_length is None else content_length)
        }

    def read(self, size=-1):
        return self._buffer.read(size)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class TestVersionAndUrls:
    @pytest.mark.parametrize("raw", ["4.0.0", "v4.0.0", " V4.0.0 "])
    def test_normalize_version(self, raw):
        assert su.normalize_version(raw) == "4.0.0"

    @pytest.mark.parametrize("raw", ["", None, "4.0", "4.0.0.1", "../4.0.0", "v4.0.0-beta"])
    def test_normalize_version_rejects_invalid(self, raw):
        with pytest.raises(su.UpdateError):
            su.normalize_version(raw)

    def test_portable_asset_url(self):
        url = su.build_asset_url("4.0.0", "portable")
        assert url == (
            f"{c.UPDATE_DOWNLOAD_BASE}/v4.0.0/CianovaLauncher-v4.0.0.tar.gz"
        )

    def test_appimage_asset_url_strips_v_prefix(self):
        url = su.build_asset_url("v4.0.0", "appimage")
        assert url.endswith("/v4.0.0/CianovaLauncher-v4.0.0-x86_64.AppImage")

    def test_unsupported_kind_rejected(self):
        with pytest.raises(su.UpdateError):
            su.build_asset_url("4.0.0", "flatpak")


class TestDetectInstallKind:
    def test_flatpak(self, monkeypatch):
        monkeypatch.setattr(su, "is_running_in_flatpak", lambda: True)
        assert su.detect_install_kind() == "flatpak"

    def test_unknown_for_dev_build(self, monkeypatch):
        monkeypatch.setattr(su, "is_running_in_flatpak", lambda: False)
        monkeypatch.delenv("APPIMAGE", raising=False)
        monkeypatch.setattr(su.sys, "frozen", False, raising=False)
        assert su.detect_install_kind() == "unknown"

    def test_appimage_by_env(self, monkeypatch, tmp_path):
        monkeypatch.setattr(su, "is_running_in_flatpak", lambda: False)
        image = tmp_path / "CianovaLauncher.AppImage"
        image.write_bytes(_appimage_bytes())
        monkeypatch.setenv("APPIMAGE", str(image))
        assert su.detect_install_kind() == "appimage"

    def test_portable_frozen_with_wrapper(self, monkeypatch, tmp_path):
        monkeypatch.setattr(su, "is_running_in_flatpak", lambda: False)
        monkeypatch.delenv("APPIMAGE", raising=False)
        app_dir = tmp_path / "CianovaLauncher-v3.1.0"
        app_dir.mkdir()
        (app_dir / "CianovaLauncher.sh").write_text("#!/bin/sh\n", encoding="utf-8")
        (app_dir / "_internal").mkdir()
        exe = app_dir / "CianovaLauncherMCPE"
        exe.write_bytes(b"bin")
        monkeypatch.setattr(su.sys, "frozen", True, raising=False)
        monkeypatch.setattr(su.sys, "executable", str(exe))
        assert su.detect_install_kind() == "portable"


class TestDownload:
    def test_download_streams_and_reports_progress(self, monkeypatch, tmp_path):
        payload = b"x" * 150000
        monkeypatch.setattr(su.urllib.request, "urlopen", lambda *a, **k: FakeResponse(payload))
        dest = tmp_path / "asset.bin"
        calls = []
        written = su.download_to_path("https://example.test/a", str(dest),
                                      progress=lambda r, t: calls.append((r, t)))
        assert written == len(payload)
        assert dest.read_bytes() == payload
        assert calls[-1] == (len(payload), len(payload))

    def test_http_error_is_wrapped(self, monkeypatch, tmp_path):
        def fail(*args, **kwargs):
            raise urllib.error.HTTPError("https://example.test/a", 404, "Not Found", {}, None)

        monkeypatch.setattr(su.urllib.request, "urlopen", fail)
        with pytest.raises(su.UpdateError, match="HTTP 404"):
            su.download_to_path("https://example.test/a", str(tmp_path / "x"))

    def test_network_error_is_wrapped(self, monkeypatch, tmp_path):
        def fail(*args, **kwargs):
            raise urllib.error.URLError("offline")

        monkeypatch.setattr(su.urllib.request, "urlopen", fail)
        with pytest.raises(su.UpdateError, match="Error de red"):
            su.download_to_path("https://example.test/a", str(tmp_path / "x"))


class TestPortablePrepare:
    def _fake_download(self, monkeypatch, payload):
        def fake(url, dest_path, progress=None, timeout=30):
            Path(dest_path).write_bytes(payload)
            if progress:
                progress(len(payload), len(payload))
            return len(payload)

        monkeypatch.setattr(su, "download_to_path", fake)

    def _current_app(self, tmp_path):
        app_dir = tmp_path / "CianovaLauncher-v3.1.0"
        app_dir.mkdir()
        (app_dir / "CianovaLauncherMCPE").write_bytes(b"old-bin")
        (app_dir / "CianovaLauncher.sh").write_text("#!/bin/sh\n", encoding="utf-8")
        (app_dir / "_internal").mkdir()
        return app_dir

    def test_prepare_extracts_and_validates(self, monkeypatch, tmp_path):
        app_dir = self._current_app(tmp_path)
        self._fake_download(monkeypatch, _make_portable_tar("CianovaLauncher-v4.0.0"))
        statuses = []
        plan = su.prepare_portable_update(
            "v4.0.0", "https://example.test/a.tar.gz",
            app_dir=str(app_dir), status=statuses.append,
        )
        assert plan.kind == "portable"
        assert plan.version == "4.0.0"
        assert plan.target_dir == str(app_dir)
        assert plan.staged_dir == str(Path(plan.staging_dir) / "CianovaLauncher-v4.0.0")
        assert Path(plan.staged_dir, "CianovaLauncherMCPE").read_bytes() == b"new-bin"
        assert os.access(Path(plan.staged_dir, "CianovaLauncher.sh"), os.X_OK)
        assert not Path(plan.staging_dir, "update.tar.gz").exists()
        assert c.t("UI_UPDATER_PREPARING") in statuses
        su.cleanup_update_plan(plan)
        assert not Path(plan.staging_dir).exists()

    def test_invalid_archive_is_rejected_and_cleaned(self, monkeypatch, tmp_path):
        app_dir = self._current_app(tmp_path)
        # Build a tar with an unexpected root (not CianovaLauncher-v4.0.0).
        bad_tar = _make_portable_tar("WrongRoot")
        self._fake_download(monkeypatch, bad_tar)
        with pytest.raises(su.UpdateError):
            su.prepare_portable_update("4.0.0", "url", app_dir=str(app_dir))
        assert list(tmp_path.glob(".cianova-update-*")) == []

    def test_not_writable_reports_clear_error(self, monkeypatch, tmp_path):
        app_dir = self._current_app(tmp_path)
        monkeypatch.setattr(su.os, "access", lambda path, mode: False)
        with pytest.raises(su.UpdateError):
            su.prepare_portable_update("4.0.0", "url", app_dir=str(app_dir))

    def test_apply_swaps_folders_and_launches_new_launcher(self, monkeypatch, tmp_path):
        app_dir = tmp_path / "CianovaLauncher-v3.1.0"
        app_dir.mkdir()
        (app_dir / "CianovaLauncherMCPE").write_bytes(b"old-bin")
        (app_dir / "CianovaLauncher.sh").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        (app_dir / "_internal").mkdir()
        launch_script = (
            b"#!/bin/sh\nprintf new > \"$(dirname \"$0\")/launched.txt\"\n"
        )
        payload = _make_portable_tar(
            "CianovaLauncher-v4.0.0",
            {"CianovaLauncher.sh": launch_script},
        )
        monkeypatch.setattr(
            su, "download_to_path",
            lambda url, dest_path, progress=None, timeout=30: Path(dest_path).write_bytes(payload),
        )
        plan = su.prepare_portable_update("4.0.0", "url", app_dir=str(app_dir))

        su.apply_update_plan(plan, wait_pid=99999999)

        deadline = time.time() + 3
        marker = app_dir / "launched.txt"
        while time.time() < deadline and not marker.exists():
            time.sleep(0.02)
        assert marker.read_text(encoding="utf-8") == "new"
        assert (app_dir / "CianovaLauncherMCPE").read_bytes() == b"new-bin"
        assert not Path(plan.backup_dir).exists()
        assert not Path(plan.staging_dir).exists()


class TestAppImage:
    def _target(self, tmp_path):
        target = tmp_path / "CianovaLauncher-v3.1.0-x86_64.AppImage"
        target.write_bytes(_appimage_bytes(b"old"))
        return target

    def test_prepare_and_apply_replaces_and_relaunches(self, monkeypatch, tmp_path):
        target = self._target(tmp_path)
        new_bytes = _appimage_bytes(b"new-payload")
        monkeypatch.setattr(
            su, "download_to_path",
            lambda url, dest_path, progress=None, timeout=30: Path(dest_path).write_bytes(new_bytes),
        )
        plan = su.prepare_appimage_update("4.0.0", "url", appimage_path=str(target))
        assert plan.kind == "appimage"
        assert plan.appimage_path == str(target.resolve())
        assert Path(plan.downloaded_path).parent == target.parent
        assert os.access(plan.downloaded_path, os.X_OK)
        assert target.read_bytes() == _appimage_bytes(b"old")

        calls = []
        monkeypatch.setenv("APPIMAGE", str(target))
        monkeypatch.setenv("APPDIR", "/tmp/.mount_old")
        monkeypatch.setattr(su.subprocess, "Popen", lambda *a, **k: calls.append((a, k)))

        su.apply_update_plan(plan)

        assert target.read_bytes() == new_bytes
        assert os.access(target, os.X_OK)
        assert not Path(plan.downloaded_path).exists()
        assert len(calls) == 1
        argv = calls[0][0][0]
        kwargs = calls[0][1]
        assert argv == [str(target.resolve())]
        assert kwargs["start_new_session"] is True
        assert "APPIMAGE" not in kwargs["env"]
        assert "APPDIR" not in kwargs["env"]

    def test_invalid_appimage_is_rejected_and_cleaned(self, monkeypatch, tmp_path):
        target = self._target(tmp_path)
        monkeypatch.setattr(
            su, "download_to_path",
            lambda url, dest_path, progress=None, timeout=30: Path(dest_path).write_bytes(b"not-an-appimage" * 100),
        )
        with pytest.raises(su.UpdateError):
            su.prepare_appimage_update("4.0.0", "url", appimage_path=str(target))
        assert target.read_bytes() == _appimage_bytes(b"old")
        assert list(tmp_path.glob(".cianova-update-*")) == []

    def test_apply_failure_on_replace_cleans_temp_file(self, monkeypatch, tmp_path):
        target = self._target(tmp_path)
        new_bytes = _appimage_bytes(b"new-payload")
        monkeypatch.setattr(
            su, "download_to_path",
            lambda url, dest_path, progress=None, timeout=30: Path(dest_path).write_bytes(new_bytes),
        )
        plan = su.prepare_appimage_update("4.0.0", "url", appimage_path=str(target))
        temp_path = plan.downloaded_path

        def fail_replace(*args):
            raise OSError("disk full")

        monkeypatch.setattr(su.os, "replace", fail_replace)
        with pytest.raises(OSError):
            su.apply_update_plan(plan)
        assert not Path(temp_path).exists()


class TestWorkerAndDialog:
    def test_worker_emits_prepared(self, monkeypatch, qapp):
        sentinel = su.UpdatePlan(kind="appimage", version="4.0.0")
        monkeypatch.setattr(su, "prepare_update", lambda *a, **k: sentinel)
        worker = su.LauncherUpdateWorker("appimage", "4.0.0", "url")
        got = []
        worker.prepared.connect(got.append)
        worker.run()
        assert got == [sentinel]

    def test_worker_emits_failed(self, monkeypatch):
        def boom(*args, **kwargs):
            raise su.UpdateError("sin red")

        monkeypatch.setattr(su, "prepare_update", boom)
        worker = su.LauncherUpdateWorker("portable", "4.0.0", "url")
        errors = []
        worker.failed.connect(errors.append)
        worker.run()
        assert errors == ["sin red"]

    def test_progress_dialog_supports_determinate_progress(self, qapp):
        from src.gui.progress_dialog import ProgressDialog

        dialog = ProgressDialog(None, "t", "m")
        dialog.set_progress(50, 200)
        assert dialog.progressbar.minimum() == 0
        assert dialog.progressbar.maximum() == 200
        assert dialog.progressbar.value() == 50
        assert dialog.progressbar.format() == "%p%"
        dialog.set_progress(10, 0)
        assert dialog.progressbar.maximum() == 0
        dialog.close()


class TestMainWindowIntegration:
    def test_update_dialog_starts_self_update(self, monkeypatch):
        from src.gui import main_window as mw

        calls = []

        class FakeDialog:
            def __init__(self, *args, **kwargs):
                self.result_value = c.t("UI_HOTFIX_UPDATE")

            def exec(self):
                return 1

        monkeypatch.setattr(mw.messagebox, "CustomDialog", FakeDialog)

        class Stub:
            config = {}
            config_manager = None

            def _start_self_update(self, version):
                calls.append(version)

        mw.CianovaLauncherApp._on_remote_check(Stub(), True, "4.0.0", None, "", "")
        assert calls == ["4.0.0"]

    def test_hotfix_receives_target_version(self):
        from src.gui.main_window import CianovaLauncherApp

        calls = []

        class Stub:
            config = {c.CONFIG_KEY_UPDATE_LAST_CHECK: 0}
            config_manager = None

            def _handle_hotfix(self, hotfix, target_version=""):
                calls.append((hotfix, target_version))

        hotfix = {"id": "hf-1", "title": "x"}
        CianovaLauncherApp._on_remote_check(Stub(), False, "4.0.0", hotfix, "", "")
        assert calls == [(hotfix, "4.0.0")]

    def test_start_self_update_falls_back_to_web_for_flatpak(self, monkeypatch):
        from src.gui.main_window import CianovaLauncherApp

        monkeypatch.setattr(su, "detect_install_kind", lambda: "flatpak")
        calls = []

        class Stub:
            def _open_update_page(self):
                calls.append("page")

        CianovaLauncherApp._start_self_update(Stub(), "4.0.0")
        assert calls == ["page"]

    def test_start_self_update_creates_worker_for_portable(self, monkeypatch, qapp):
        from src.gui import main_window as mw

        monkeypatch.setattr(su, "detect_install_kind", lambda: "portable")
        created = []

        class DummySignal:
            def connect(self, *args):
                pass

        class FakeProgressDialog:
            def __init__(self, parent, title, message):
                self.title = title
                self.message = message
                self.modal = False
                self.shown = False

            def setModal(self, value):
                self.modal = value

            def show(self):
                self.shown = True

            def close(self):
                pass

            def set_progress(self, received, total):
                pass

            def set_message(self, text):
                pass

        class FakeWorker:
            def __init__(self, kind, version, url, parent=None):
                self.kind = kind
                self.version = version
                self.url = url
                self.progress = DummySignal()
                self.status = DummySignal()
                self.prepared = DummySignal()
                self.failed = DummySignal()
                self.started = False
                created.append(self)

            def start(self):
                self.started = True

            def isRunning(self):
                return self.started

        CianovaLauncherApp = mw.CianovaLauncherApp
        monkeypatch.setattr(mw, "ProgressDialog", FakeProgressDialog, raising=False)
        # ProgressDialog is imported locally by _start_self_update from this module.
        import src.gui.progress_dialog as progress_module
        monkeypatch.setattr(progress_module, "ProgressDialog", FakeProgressDialog)
        monkeypatch.setattr(su, "LauncherUpdateWorker", FakeWorker)

        class Stub:
            _open_update_page = lambda self: None
            _on_update_prepared = lambda self, plan: None
            _on_update_failed = lambda self, error: None

        mw.CianovaLauncherApp._start_self_update(Stub(), "v4.0.0")
        assert len(created) == 1
        worker = created[0]
        assert worker.kind == "portable"
        assert worker.version == "4.0.0"
        assert worker.url.endswith("/v4.0.0/CianovaLauncher-v4.0.0.tar.gz")
        assert worker.started is True


def test_updater_strings_exist_in_every_language():
    langs_dir = Path(__file__).resolve().parent.parent / "src" / "langs"
    keys = [
        "UI_UPDATER_TITLE",
        "UI_UPDATER_DOWNLOADING",
        "UI_UPDATER_PREPARING",
        "UI_UPDATER_ERROR_TITLE",
        "UI_UPDATER_ERROR_MSG",
        "UI_UPDATER_NOT_WRITABLE",
        "UI_UPDATER_INVALID_APPIMAGE",
        "UI_UPDATER_INVALID_ARCHIVE",
    ]
    for path in sorted(langs_dir.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        for key in keys:
            assert data.get(key), f"{path.name}: falta {key}"
