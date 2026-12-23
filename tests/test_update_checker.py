"""Unit tests for src.core.update_checker — version comparison / reply parsing.

These exercise UpdateChecker._on_reply with a stub reply object, avoiding any
real network access.
"""
import json

import pytest

from PySide6.QtNetwork import QNetworkReply

from src.core.update_checker import UpdateChecker
from src.gui.main_window import CianovaLauncherApp
from src import constants as c


class FakeData:
    def __init__(self, payload):
        self._payload = payload

    def data(self):
        return self._payload.encode("utf-8")


class FakeReply:
    """Minimal stand-in for QNetworkReply used by UpdateChecker._on_reply."""

    def __init__(self, payload="", error=QNetworkReply.NetworkError.NoError,
                 error_string="boom"):
        self._payload = payload
        self._error = error
        self._error_string = error_string

    def error(self):
        return self._error

    def errorString(self):
        return self._error_string

    def readAll(self):
        return FakeData(self._payload)


@pytest.fixture
def checker(qapp):
    return UpdateChecker()


@pytest.fixture(scope="module")
def qapp():
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    return app


def _run(checker, reply):
    results = {}

    def cb(available, latest, hotfix, error):
        results["available"] = available
        results["latest"] = latest
        results["hotfix"] = hotfix
        results["error"] = error

    checker._check_callback = cb
    checker._on_reply(reply)
    return results


class TestOnReply:
    def test_network_error_reports_failure(self, checker):
        reply = FakeReply(error=QNetworkReply.NetworkError.HostNotFoundError,
                          error_string="host not found")
        res = _run(checker, reply)
        assert res["available"] is False
        assert "host not found" in res["error"]

    def test_newer_version_available(self, checker):
        payload = json.dumps({"latest_version": "999.0.0"})
        res = _run(checker, FakeReply(payload=payload))
        assert res["available"] is True
        assert res["latest"] == "999.0.0"
        assert res["error"] == ""

    def test_same_version_not_available(self, checker):
        payload = json.dumps({"latest_version": c.VERSION_LAUNCHER})
        res = _run(checker, FakeReply(payload=payload))
        assert res["available"] is False

    def test_older_version_not_available(self, checker, monkeypatch):
        # La versión local en desarrollo es 0.0.0-dev; fijamos una release para
        # expresar la intención del test (remota más antigua que la actual).
        monkeypatch.setattr(c, "VERSION_LAUNCHER", "4.0.0")
        payload = json.dumps({"latest_version": "0.0.1"})
        res = _run(checker, FakeReply(payload=payload))
        assert res["available"] is False

    def test_version_with_v_prefix(self, checker):
        payload = json.dumps({"latest_version": "v999.0.0"})
        res = _run(checker, FakeReply(payload=payload))
        assert res["available"] is True

    def test_prerelease_skipped(self, checker):
        payload = json.dumps({"latest_version": "999.0.0", "prerelease": True})
        res = _run(checker, FakeReply(payload=payload))
        assert res["available"] is False
        assert "pre-release" in res["error"]

    def test_missing_latest_version_field(self, checker):
        payload = json.dumps({"foo": "bar"})
        res = _run(checker, FakeReply(payload=payload))
        assert res["available"] is False
        assert "latest_version" in res["error"]

    def test_invalid_json_reports_parse_error(self, checker):
        res = _run(checker, FakeReply(payload="{not json"))
        assert res["available"] is False
        assert "Parse error" in res["error"]


class TestCallback:
    def test_no_callback_is_noop(self, checker):
        checker._check_callback = None
        # Should not raise
        checker._call_callback(True, "1.0", None, "")

    def test_hotfix_passthrough(self, checker):
        hotfix = {"id": "hf-1", "title": "Urgent fix", "force": True}
        res = _run(checker, FakeReply(payload=json.dumps({
            "latest_version": c.VERSION_LAUNCHER, "hotfix": hotfix})))
        assert res["hotfix"] == hotfix


class TestShouldNotifyHotfix:
    def test_valid_hotfix_is_shown(self):
        from src.core.update_checker import should_notify_hotfix

        assert should_notify_hotfix({"id": "hf-1", "title": "x"}) is True

    def test_ignored_id_is_not_shown_again(self):
        from src.core.update_checker import should_notify_hotfix

        assert should_notify_hotfix({"id": "hf-1"}, "hf-1") is False

    def test_other_id_is_still_shown(self):
        from src.core.update_checker import should_notify_hotfix

        assert should_notify_hotfix({"id": "hf-2"}, "hf-1") is True

    def test_payload_without_id_is_skipped(self):
        from src.core.update_checker import should_notify_hotfix

        assert should_notify_hotfix({"title": "sin id"}) is False

    @pytest.mark.parametrize("payload", [None, "", [], "hf-1"])
    def test_non_dict_payload_is_skipped(self, payload):
        from src.core.update_checker import should_notify_hotfix

        assert should_notify_hotfix(payload) is False


def test_update_check_settings_are_sane():
    """El aviso debe ser accionable y llegar el mismo día."""
    assert c.UPDATE_PAGE_URL.startswith("https://")
    assert 0 < c.UPDATE_CHECK_INTERVAL <= 6 * 3600


def test_retryable_update_errors_only_cover_failed_fetches():
    from src.core.update_checker import is_retryable_update_error

    assert is_retryable_update_error("Network error: Timeout") is True
    assert is_retryable_update_error("Parse error: bad json") is True
    # Una respuesta válida (aunque sea pre-release) no debe reintentarse cada 30 min.
    assert is_retryable_update_error("Version 4.0.0 is a pre-release, skipped") is False
    assert is_retryable_update_error("") is False
    assert is_retryable_update_error(None) is False


class _ConfigManagerRecorder:
    def __init__(self):
        self.saved = []

    def set(self, key, value):
        self.saved.append((key, value))


class _UpdateWindowStub:
    _on_remote_check = CianovaLauncherApp._on_remote_check

    def __init__(self):
        self.config = {c.CONFIG_KEY_UPDATE_LAST_CHECK: 0}
        self.config_manager = _ConfigManagerRecorder()


def test_network_error_clears_last_check_so_next_poll_retries():
    win = _UpdateWindowStub()
    CianovaLauncherApp._on_remote_check(
        win, False, "", None, "", "Network error: Connection timed out"
    )
    assert (c.CONFIG_KEY_UPDATE_LAST_CHECK, 0) in win.config_manager.saved


def test_valid_manifest_response_keeps_last_check():
    win = _UpdateWindowStub()
    CianovaLauncherApp._on_remote_check(
        win, False, "4.0.0", None, "", "Version 4.0.0 is a pre-release, skipped"
    )
    assert win.config_manager.saved == []


def test_check_remote_update_callback_can_clear_timestamp(monkeypatch):
    from src.gui.main_window import CianovaLauncherApp

    monkeypatch.setattr(c, "VERSION_LAUNCHER", "4.0.0")

    class FakeChecker:
        def check(self, on_result):
            self.callback = on_result

    win = _UpdateWindowStub()
    win._update_checker = FakeChecker()
    CianovaLauncherApp._check_remote_update(win)
    assert win.config_manager.saved[0][0] == c.CONFIG_KEY_UPDATE_LAST_CHECK
    assert win.config_manager.saved[0][1] > 0

    win._update_checker.callback(False, "", None, "Network error: Host not found")
    assert win.config_manager.saved[-1] == (c.CONFIG_KEY_UPDATE_LAST_CHECK, 0)
