import os
import json
import io
import shutil
import zipfile
import urllib.request
import urllib.error
from PySide6.QtCore import QThread, Signal
from src import constants as c
from src.utils.logger import logger
from src.utils.safe_archive import safe_extractall


MODDB_URL = "https://github.com/minecraft-linux/mcpelauncher-moddb/raw/main/moddb.json"
MODDB_CACHE_FILE = "moddb_cache.json"


def _moddb_cache_path(active_path):
    return os.path.join(active_path, c.MODS_DIR, MODDB_CACHE_FILE)


def fetch_moddb():
    """Fetch the full mod database from GitHub."""
    req = urllib.request.Request(MODDB_URL, headers={"User-Agent": "CianovaLauncher/3.2"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_latest_drm_release(arch):
    """Return (tag, download_url) for the latest mcpelauncher-updates release.

    Uses the GitHub releases API so the launcher always installs the newest
    published build instead of a hardcoded tag.
    """
    req = urllib.request.Request(
        c.DRM_MOD_LATEST_RELEASE_API,
        headers={
            "User-Agent": "CianovaLauncher/3.2",
            "Accept": "application/vnd.github+json",
        },
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        release = json.loads(resp.read().decode("utf-8"))

    tag = (release.get("tag_name") or "").strip()
    if not tag:
        raise ValueError("El release más reciente no tiene tag_name")

    asset_name = f"mcpelauncher-updates-{arch}-release.zip"
    for asset in release.get("assets", []):
        if asset.get("name") == asset_name and asset.get("browser_download_url"):
            return tag, asset["browser_download_url"]
    raise ValueError(f"El release {tag} no incluye el archivo {asset_name}")


def _download_url_bytes(url, timeout=120):
    req = urllib.request.Request(url, headers={"User-Agent": "CianovaLauncher/3.2"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _extract_mod_zip_bytes(data, dest_dir):
    """Extract a mod ZIP into dest_dir and make native libraries executable."""
    os.makedirs(dest_dir, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        safe_extractall(zf, dest_dir)
    for root, dirs, files in os.walk(dest_dir):
        for f in files:
            if f.endswith(".so"):
                os.chmod(os.path.join(root, f), 0o755)


def _cleanup_old_drm_versions(mods_base, keep_tag):
    """Remove all installed DRM mod version directories except keep_tag."""
    if not os.path.isdir(mods_base):
        return
    for entry in os.listdir(mods_base):
        if entry == keep_tag:
            continue
        path = os.path.join(mods_base, entry)
        try:
            if os.path.isdir(path) and not os.path.islink(path):
                shutil.rmtree(path)
            else:
                os.remove(path)
            logger.info(f"Mod DRM: versión anterior eliminada: {path}")
        except OSError as e:
            logger.warning(f"No se pudo eliminar la versión anterior del mod DRM {path}: {e}")


def get_cached_moddb(active_path):
    """Read cached moddb from disk."""
    if not active_path:
        return None
    path = _moddb_cache_path(active_path)
    if os.path.exists(path):
        try:
            with open(path, "r") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError) as e:
            logger.warning(f"Could not read moddb cache at {path}: {e}")
    return None


def cache_moddb(active_path, data):
    """Write moddb cache to disk."""
    if not active_path:
        return
    path = _moddb_cache_path(active_path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    try:
        with open(path, "w") as f:
            json.dump(data, f, indent=2)
    except OSError as e:
        logger.warning(f"Failed to cache moddb: {e}")


def get_mod_info(moddb, name):
    """Find a specific mod by name in moddb list."""
    if not isinstance(moddb, list):
        return None
    for entry in moddb:
        if entry.get("name") == name:
            return entry
    return None


def find_asset_for_arch(mod_entry, arch):
    """Find the best-matching download URL and version for a given arch.

    Returns (download_url, version_str) or (None, None).
    """
    versions = mod_entry.get("versions", [])
    for ver_entry in versions:
        assets = ver_entry.get("assets", {})
        if arch in assets:
            return assets[arch], ver_entry.get("version")
    if versions:
        fallback_assets = versions[0].get("assets", {})
        if fallback_assets:
            return list(fallback_assets.values())[0], versions[0].get("version")
    return None, None


def is_mod_installed(active_path, mod_name):
    """Check if a mod's directory exists in the mods folder."""
    if not active_path:
        return False
    return os.path.isdir(os.path.join(active_path, c.MODS_DIR, mod_name))


def get_installed_mod_dirs(active_path):
    """Return set of installed mod directory names under mods/."""
    if not active_path:
        return set()
    mods_dir = os.path.join(active_path, c.MODS_DIR)
    if not os.path.isdir(mods_dir):
        return set()
    return {d for d in os.listdir(mods_dir)
            if os.path.isdir(os.path.join(mods_dir, d))
            and d != "__pycache__"}


def detect_architecture():
    """Detect the system architecture and return the moddb asset key.

    Returns e.g. "x86_64", "arm64-v8a", "x86", "armeabi-v7a", or None.
    """
    import platform as _platform
    machine = _platform.machine()
    if machine in ("x86_64", "amd64"):
        return "x86_64"
    elif machine in ("aarch64", "arm64"):
        return "arm64-v8a"
    elif machine in ("i386", "i686", "x86"):
        return "x86"
    elif machine.startswith("arm"):
        return "armeabi-v7a"
    return None


# ── Background workers ──

class ModInstallWorker(QThread):
    """Background worker for downloading and installing any mod from a ZIP URL."""
    progress = Signal(str)
    error = Signal(str)
    finished = Signal(str)  # destination directory path

    def __init__(self, mod_name, download_url, dest_dir):
        super().__init__()
        self.mod_name = mod_name
        self.download_url = download_url
        self.dest_dir = dest_dir

    def run(self):
        try:
            self.progress.emit(f"Descargando {self.mod_name}...")
            data = _download_url_bytes(self.download_url)

            if not data:
                self.error.emit(c.t("UI_DOWNLOAD_EMPTY"))
                return

            self.progress.emit(c.t("UI_STATUS_EXTRACTING"))
            _extract_mod_zip_bytes(data, self.dest_dir)
            self.finished.emit(self.dest_dir)

        except urllib.error.HTTPError as e:
            self.error.emit(f"HTTP {e.code}: {e.reason}")
        except urllib.error.URLError as e:
            self.error.emit(f"Error de red: {e.reason}")
        except Exception as e:
            self.error.emit(str(e))


class DRMInstallWorker(QThread):
    """Resolve the latest mcpelauncher-updates release, download and install it.

    Any previously installed version directory is removed after a successful
    install so only the newest DRM mod is loaded when launching the game.
    """
    progress = Signal(str)
    error = Signal(str)
    finished = Signal(str)  # destination directory path

    def __init__(self, mods_base, arch, parent=None):
        super().__init__(parent)
        self.mods_base = mods_base
        self.arch = arch
        self.release_tag = ""

    def run(self):
        try:
            self.progress.emit(c.t("UI_DRM_CHECKING_LATEST"))
            tag, download_url = fetch_latest_drm_release(self.arch)
            self.release_tag = tag

            self.progress.emit(c.t("UI_DRM_DOWNLOADING_LATEST", tag=tag))
            data = _download_url_bytes(download_url)
            if not data:
                self.error.emit(c.t("UI_DOWNLOAD_EMPTY"))
                return

            dest_dir = os.path.join(self.mods_base, tag, self.arch)
            self.progress.emit(c.t("UI_STATUS_EXTRACTING"))
            _extract_mod_zip_bytes(data, dest_dir)
            _cleanup_old_drm_versions(self.mods_base, tag)
            logger.info(f"Mod DRM {tag} instalado en {dest_dir}")
            self.finished.emit(dest_dir)

        except urllib.error.HTTPError as e:
            self.error.emit(f"HTTP {e.code}: {e.reason}")
        except urllib.error.URLError as e:
            self.error.emit(f"Error de red: {e.reason}")
        except Exception as e:
            self.error.emit(str(e))


class DRMUpdateCheckWorker(QThread):
    """Resolve the latest published DRM mod release in the background."""
    result = Signal(str, str)  # (tag, download_url)
    error = Signal(str)

    def __init__(self, arch, parent=None):
        super().__init__(parent)
        self.arch = arch

    def run(self):
        try:
            tag, url = fetch_latest_drm_release(self.arch)
            self.result.emit(tag, url)
        except urllib.error.HTTPError as e:
            self.error.emit(f"HTTP {e.code}: {e.reason}")
        except urllib.error.URLError as e:
            self.error.emit(f"Error de red: {e.reason}")
        except Exception as e:
            self.error.emit(str(e))


class ModDBFetchWorker(QThread):
    """Background worker that fetches and caches moddb.json."""
    finished = Signal(list)
    error = Signal(str)

    def __init__(self, active_path, parent=None):
        super().__init__(parent)
        self.active_path = active_path

    def run(self):
        try:
            data = fetch_moddb()
            cache_moddb(self.active_path, data)
            self.finished.emit(data)
        except Exception as e:
            self.error.emit(str(e))
