from PySide6.QtNetwork import QNetworkAccessManager, QNetworkRequest, QNetworkReply
from PySide6.QtCore import QUrl
from src import constants as c
from src.utils.logger import logger
from src.utils.versions import version_tuple
import json
import time


def should_notify_hotfix(hotfix, ignored_id=""):
    """Return True when a hotfix payload must be shown to the user.

    A hotfix is identified by ``id``; once the user ignores it, the same id is
    never shown again. Payloads without an id are ignored (cannot be deduped).
    """
    if not isinstance(hotfix, dict):
        return False
    hotfix_id = hotfix.get("id", "")
    if not hotfix_id:
        return False
    return hotfix_id != ignored_id


def is_retryable_update_error(error):
    """Return True when a check failure should not lock out the next attempt.

    Network/parse failures mean the manifest was not actually evaluated. The
    caller can clear the last-check timestamp so the next poll retries instead
    of waiting the full UPDATE_CHECK_INTERVAL (6 h).
    """
    return isinstance(error, str) and error.startswith(("Network error:", "Parse error:"))


class UpdateChecker(QNetworkAccessManager):
    """Async launcher update checker using GitHub Pages version.json."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self._check_callback = None

    def check(self, on_result=None, custom_url=None):
        """Fetch version.json from GitHub Pages and compare versions.

        Args:
            on_result: callable(available: bool, latest_version: str, hotfix: dict|None, error: str)
            custom_url: optional override URL (used by test window)
        """
        self._check_callback = on_result
        url = QUrl(custom_url or c.UPDATE_CHECK_URL)
        logger.info("Checking updates: %s", url.toString())
        req = QNetworkRequest(url)
        req.setTransferTimeout(10000)
        reply = self.get(req)
        reply.finished.connect(lambda: self._on_reply(reply))

    def _on_reply(self, reply):
        try:
            if reply.error() != QNetworkReply.NetworkError.NoError:
                err = reply.errorString()
                logger.warning(f"Update check network error: {err}")
                self._call_callback(False, "", None, f"Network error: {err}")
                return

            data = reply.readAll().data().decode("utf-8")
            info = json.loads(data)

            remote_ver = info.get("latest_version", "")
            is_prerelease = info.get("prerelease", False)
            hotfix = info.get("hotfix")

            if not remote_ver:
                logger.warning("Update check: response missing latest_version")
                self._call_callback(False, "", hotfix, "Response missing 'latest_version' field")
                return

            if is_prerelease:
                logger.info("Update check result: remote=%s prerelease=true (skipped)", remote_ver)
                self._call_callback(False, remote_ver, hotfix, f"Version {remote_ver} is a pre-release, skipped")
                return

            remote_tuple = version_tuple(remote_ver)
            local_tuple = version_tuple(c.VERSION_LAUNCHER)
            available = remote_tuple > local_tuple
            logger.info(
                "Update check result: remote=%s local=%s available=%s hotfix=%s",
                remote_ver, c.VERSION_LAUNCHER, available, bool(hotfix),
            )

            if available:
                self._call_callback(True, remote_ver, hotfix, "")
            else:
                self._call_callback(False, remote_ver, hotfix, "")

        except Exception as e:
            logger.error(f"Update check failed: {e}")
            self._call_callback(False, "", None, f"Parse error: {e}")

    def _call_callback(self, *args):
        if self._check_callback:
            self._check_callback(*args)
