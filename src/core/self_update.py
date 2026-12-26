"""Automatic in-place updates for Portable (tar.gz) and AppImage installs.

Flatpak and development builds are not handled here; the main window keeps
opening the official download page as a fallback for those formats.

Workflow:
  1. ``prepare_update`` downloads the GitHub release asset to a temporary file
     (and extracts/validates the portable package) in a worker thread.
  2. ``apply_update_plan`` swaps the prepared files and relaunches the new
     version. For Portable this is delegated to a tiny detached shell helper
     that waits for the current process to exit before swapping folders.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.error
import urllib.request
from dataclasses import dataclass

from PySide6.QtCore import QThread, Signal

from src import constants as c
from src.utils.logger import logger
from src.utils.process_utils import is_running_in_flatpak

_VERSION_RE = re.compile(r"^\d+\.\d+\.\d+$")
_DOWNLOAD_CHUNK = 64 * 1024
_USER_AGENT = f"CianovaLauncher/{getattr(c, 'VERSION_LAUNCHER', 'dev')}"
_PORTABLE_HELPER_NAME = "CianovaLauncher.sh"


class UpdateError(Exception):
    """Raised when an automatic update cannot be downloaded or prepared."""


@dataclass
class UpdatePlan:
    """Prepared update ready to be swapped into place."""

    kind: str  # "portable" | "appimage"
    version: str
    downloaded_path: str = ""
    appimage_path: str = ""
    target_dir: str = ""
    staged_dir: str = ""
    staging_dir: str = ""
    backup_dir: str = ""


def normalize_version(version):
    """Return ``X.Y.Z`` without a leading ``v``; reject unsafe values."""
    if not isinstance(version, str):
        raise UpdateError("Versión de destino inválida")
    value = version.strip()
    if value[:1] in ("v", "V"):
        value = value[1:]
    if not _VERSION_RE.match(value):
        raise UpdateError(f"Versión inválida: {version!r}")
    return value


def build_asset_url(version, kind):
    """Build the direct GitHub release asset URL for the given install kind."""
    value = normalize_version(version)
    if kind == "portable":
        asset = f"CianovaLauncher-v{value}.tar.gz"
    elif kind == "appimage":
        asset = f"CianovaLauncher-v{value}-x86_64.AppImage"
    else:
        raise UpdateError(f"Formato no soportado para actualización automática: {kind}")
    return f"{c.UPDATE_DOWNLOAD_BASE}/v{value}/{asset}"


def detect_install_kind():
    """Detect the current installation format.

    Returns one of ``flatpak``, ``appimage``, ``portable`` or ``unknown``.
    """
    if is_running_in_flatpak():
        return "flatpak"

    appimage = os.environ.get("APPIMAGE", "")
    if appimage and os.path.isfile(appimage):
        return "appimage"

    if not getattr(sys, "frozen", False):
        return "unknown"

    app_dir = os.path.dirname(os.path.realpath(sys.executable))
    if (
        os.path.isfile(os.path.join(app_dir, _PORTABLE_HELPER_NAME))
        and os.path.isdir(os.path.join(app_dir, "_internal"))
    ):
        return "portable"
    return "unknown"


def download_to_path(url, dest_path, progress=None, timeout=30):
    """Stream ``url`` into ``dest_path``, invoking ``progress(received, total)``."""
    request = urllib.request.Request(url, headers={"User-Agent": _USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            total = int(response.headers.get("Content-Length") or 0)
            received = 0
            with open(dest_path, "wb") as output:
                while True:
                    chunk = response.read(_DOWNLOAD_CHUNK)
                    if not chunk:
                        break
                    output.write(chunk)
                    received += len(chunk)
                    if progress:
                        progress(received, total)
            if progress:
                progress(received, total or received)
            logger.info("Update downloaded: %s (%d bytes)", url, received)
            return received
    except urllib.error.HTTPError as exc:
        raise UpdateError(f"HTTP {exc.code}: {exc.reason}") from exc
    except urllib.error.URLError as exc:
        raise UpdateError(f"Error de red: {exc.reason}") from exc
    except OSError as exc:
        raise UpdateError(str(exc)) from exc


def _emit_status(status, key, **kwargs):
    if status:
        status(c.t(key, **kwargs))


def prepare_portable_update(version, url, app_dir=None, progress=None, status=None):
    """Download and extract the Portable tar.gz next to the current install."""
    value = normalize_version(version)
    if app_dir is None:
        app_dir = os.path.dirname(os.path.realpath(sys.executable))
    app_dir = os.path.abspath(app_dir)
    parent = os.path.dirname(app_dir)
    if not os.path.isdir(parent) or not os.access(parent, os.W_OK | os.X_OK):
        raise UpdateError(c.t("UI_UPDATER_NOT_WRITABLE", path=parent))

    staging_dir = tempfile.mkdtemp(prefix=".cianova-update-", dir=parent)
    archive_path = os.path.join(staging_dir, "update.tar.gz")
    try:
        download_to_path(url, archive_path, progress=progress)
        _emit_status(status, "UI_UPDATER_PREPARING")
        try:
            with tarfile.open(archive_path, "r:gz") as archive:
                if hasattr(tarfile, "data_filter"):
                    archive.extractall(staging_dir, filter="data")
                else:  # pragma: no cover - Python < 3.12 fallback
                    archive.extractall(staging_dir)
        except (tarfile.TarError, OSError) as exc:
            raise UpdateError(c.t("UI_UPDATER_INVALID_ARCHIVE")) from exc

        try:
            os.remove(archive_path)
        except OSError:
            pass

        staged_dir = os.path.join(staging_dir, f"CianovaLauncher-v{value}")
        launcher_bin = os.path.join(staged_dir, "CianovaLauncherMCPE")
        launcher_sh = os.path.join(staged_dir, _PORTABLE_HELPER_NAME)
        internal_dir = os.path.join(staged_dir, "_internal")
        if not (
            os.path.isdir(staged_dir)
            and os.path.isfile(launcher_bin)
            and os.path.isfile(launcher_sh)
            and os.path.isdir(internal_dir)
        ):
            raise UpdateError(c.t("UI_UPDATER_INVALID_ARCHIVE"))

        for executable in (launcher_bin, launcher_sh):
            try:
                os.chmod(executable, os.stat(executable).st_mode | 0o111)
            except OSError:
                pass
    except Exception:
        shutil.rmtree(staging_dir, ignore_errors=True)
        raise

    backup_dir = os.path.join(
        parent, f".{os.path.basename(app_dir)}.backup-{os.getpid()}"
    )
    return UpdatePlan(
        kind="portable",
        version=value,
        target_dir=app_dir,
        staged_dir=staged_dir,
        staging_dir=staging_dir,
        backup_dir=backup_dir,
    )


def validate_appimage_file(path):
    """Check the ELF + AppImage magic bytes of a downloaded file."""
    try:
        with open(path, "rb") as handle:
            header = handle.read(11)
        size = os.path.getsize(path)
    except OSError as exc:
        raise UpdateError(str(exc)) from exc
    if len(header) < 11 or header[:4] != b"\x7fELF" or header[8:10] != b"AI":
        raise UpdateError(c.t("UI_UPDATER_INVALID_APPIMAGE"))
    if size < 1024:
        raise UpdateError(c.t("UI_UPDATER_INVALID_APPIMAGE"))


def prepare_appimage_update(version, url, appimage_path=None, progress=None, status=None):
    """Download the new AppImage next to the running one and validate it."""
    value = normalize_version(version)
    if not appimage_path:
        appimage_path = os.environ.get("APPIMAGE", "")
    if not appimage_path or not os.path.isfile(appimage_path):
        raise UpdateError("No se encontró el archivo AppImage en ejecución")
    target = os.path.realpath(appimage_path)
    parent = os.path.dirname(target)
    if not os.access(parent, os.W_OK | os.X_OK):
        raise UpdateError(c.t("UI_UPDATER_NOT_WRITABLE", path=parent))

    fd, temp_path = tempfile.mkstemp(
        prefix=".cianova-update-", suffix=".AppImage", dir=parent
    )
    os.close(fd)
    try:
        download_to_path(url, temp_path, progress=progress)
        _emit_status(status, "UI_UPDATER_PREPARING")
        validate_appimage_file(temp_path)
        os.chmod(temp_path, 0o755)
    except Exception:
        try:
            os.unlink(temp_path)
        except OSError:
            pass
        raise

    return UpdatePlan(
        kind="appimage",
        version=value,
        downloaded_path=temp_path,
        appimage_path=target,
    )


def prepare_update(kind, version, url, progress=None, status=None):
    """Prepare an update for ``kind`` (used by the worker thread)."""
    if kind == "portable":
        return prepare_portable_update(version, url, progress=progress, status=status)
    if kind == "appimage":
        return prepare_appimage_update(version, url, progress=progress, status=status)
    raise UpdateError(f"Formato no soportado para actualización automática: {kind}")


def cleanup_update_plan(plan):
    """Remove temporary files from an update plan that will not be applied."""
    if not plan:
        return
    if plan.kind == "portable" and plan.staging_dir:
        shutil.rmtree(plan.staging_dir, ignore_errors=True)
    elif plan.kind == "appimage" and plan.downloaded_path:
        try:
            os.unlink(plan.downloaded_path)
        except OSError:
            pass


_PORTABLE_SWAP_SCRIPT = """#!/bin/sh
pid="$1"
target="$2"
staged="$3"
backup="$4"
staging="$5"
self="$0"

n=0
while kill -0 "$pid" 2>/dev/null; do
    n=$((n + 1))
    if [ "$n" -ge 600 ]; then
        rm -rf "$staging"
        rm -f "$self"
        exit 1
    fi
    sleep 0.1
done

rm -rf "$backup"
if mv "$target" "$backup" 2>/dev/null; then
    if mv "$staged" "$target" 2>/dev/null; then
        rm -rf "$backup" "$staging"
        nohup "$target/CianovaLauncher.sh" </dev/null >/dev/null 2>&1 &
        rm -f "$self"
        exit 0
    fi
    mv "$backup" "$target" 2>/dev/null
fi
rm -rf "$staging"
if [ -x "$target/CianovaLauncher.sh" ]; then
    nohup "$target/CianovaLauncher.sh" </dev/null >/dev/null 2>&1 &
fi
rm -f "$self"
exit 1
"""


def _write_swap_script():
    fd, script_path = tempfile.mkstemp(prefix="cianova-update-", suffix=".sh")
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(_PORTABLE_SWAP_SCRIPT)
    os.chmod(script_path, 0o700)
    return script_path


def apply_update_plan(plan, wait_pid=None):
    """Swap the prepared update into place and relaunch the new version.

    For Portable, a detached shell helper waits for the current process to exit
    (``wait_pid``, default ``os.getpid()``), swaps folders atomically, and
    launches the new ``CianovaLauncher.sh``. The caller must quit the app right
    after this returns.
    """
    if plan.kind == "portable":
        script_path = _write_swap_script()
        log_path = os.path.join(tempfile.gettempdir(), "cianovalauncher-update.log")
        cmd = [
            "/bin/sh",
            script_path,
            str(os.getpid() if wait_pid is None else wait_pid),
            plan.target_dir,
            plan.staged_dir,
            plan.backup_dir,
            plan.staging_dir,
        ]
        logger.log_helper_command("update-swap", cmd)
        try:
            with open(log_path, "ab") as log_file:
                proc = subprocess.Popen(
                    cmd,
                    stdin=subprocess.DEVNULL,
                    stdout=log_file,
                    stderr=subprocess.STDOUT,
                    start_new_session=True,
                    cwd="/",
                    close_fds=True,
                )
            logger.info(
                "Portable update helper started (PID: %s, log: %s)",
                getattr(proc, "pid", None), log_path,
            )
        except OSError:
            try:
                os.unlink(script_path)
            except OSError:
                pass
            cleanup_update_plan(plan)
            raise
        return

    if plan.kind == "appimage":
        try:
            os.chmod(plan.downloaded_path, 0o755)
            os.replace(plan.downloaded_path, plan.appimage_path)
        except OSError:
            cleanup_update_plan(plan)
            raise
        env = os.environ.copy()
        for key in ("APPIMAGE", "APPDIR", "OWD", "ARGV0"):
            env.pop(key, None)
        proc = subprocess.Popen(
            [plan.appimage_path],
            cwd=os.path.expanduser("~"),
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            close_fds=True,
        )
        logger.info(
            "Relaunching updated AppImage (PID: %s): %s",
            getattr(proc, "pid", None), plan.appimage_path,
        )
        return

    raise UpdateError(f"Tipo de actualización no soportado: {plan.kind}")


class LauncherUpdateWorker(QThread):
    """Download and prepare a self-update without blocking the UI."""

    progress = Signal(object, object)  # received bytes, total bytes
    status = Signal(str)
    prepared = Signal(object)  # UpdatePlan
    failed = Signal(str)

    def __init__(self, kind, version, url, parent=None):
        super().__init__(parent)
        self.kind = kind
        self.version = version
        self.url = url

    def run(self):
        try:
            plan = prepare_update(
                self.kind,
                self.version,
                self.url,
                progress=lambda received, total: self.progress.emit(received, total),
                status=lambda text: self.status.emit(text),
            )
        except Exception as exc:
            logger.warning(f"Actualización automática fallida: {exc}")
            self.failed.emit(str(exc))
            return
        logger.info("Actualización v%s preparada para aplicar (%s)", self.version, self.kind)
        self.prepared.emit(plan)
