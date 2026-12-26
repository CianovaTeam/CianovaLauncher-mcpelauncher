"""Single-scan DRM mod state with caching.

Every caller that used to walk ``mods/mcpelauncher-updates`` separately
(status, version, install check, launch check) now shares one ``os.walk``
whose result is cached until a mutation invalidates it or the TTL expires.
"""
import os
import time

from src import constants as c

ACTIVE_SO = "libmcpelauncher-updates.so"
DISABLED_SO = "libmcpelauncher-updates.so.disabled"

# Refresh even without explicit invalidation, so manual edits while the
# launcher is running eventually show up. Launcher-side mutations call
# invalidate() directly and refresh immediately.
SCAN_TTL_SECONDS = 3.0

_cache = {"key": None, "result": None, "ts": 0.0}


def invalidate():
    """Drop the cached scan; call after install/toggle/delete operations."""
    _cache["key"] = None
    _cache["result"] = None
    _cache["ts"] = 0.0


def mods_base_dir(app):
    """Return the ``mods/mcpelauncher-updates`` path for *app*, or None."""
    if not getattr(app, "active_path", None):
        return None
    return os.path.join(app.active_path, c.MODS_DIR, "mcpelauncher-updates")


def _cache_key(mods_base):
    """Key the cache by path plus inode, so profile symlink switches miss."""
    try:
        st = os.stat(mods_base)
        return (mods_base, st.st_dev, st.st_ino)
    except OSError:
        return (mods_base, None, None)


def scan(app, force=False):
    """Walk the DRM mod tree once and return its state.

    Returns a dict with:
      ``status``     — "installed" | "disabled" | "missing"
      ``version``    — version tag (first folder found), or None
      ``active_dir`` — first directory holding the active ``.so``, or None
    """
    base = mods_base_dir(app)
    if not base:
        return {"status": "missing", "version": None, "active_dir": None}

    key = _cache_key(base)
    now = time.monotonic()
    if (
        not force
        and _cache["key"] == key
        and _cache["result"] is not None
        and (now - _cache["ts"]) < SCAN_TTL_SECONDS
    ):
        return _cache["result"]

    found_active = False
    found_disabled = False
    first_match_dir = None
    active_dir = None

    if os.path.isdir(base):
        for root, dirs, files in os.walk(base):
            has_active = ACTIVE_SO in files
            has_disabled = DISABLED_SO in files
            found_active = found_active or has_active
            found_disabled = found_disabled or has_disabled
            if (has_active or has_disabled) and first_match_dir is None:
                first_match_dir = root
            if has_active and active_dir is None:
                active_dir = root

    if found_active:
        status = "installed"
    elif found_disabled:
        status = "disabled"
    else:
        status = "missing"

    version = None
    if first_match_dir is not None:
        rel = os.path.relpath(first_match_dir, base)
        parts = rel.split(os.sep)
        if parts and parts[0] not in (".", ""):
            version = parts[0]

    result = {"status": status, "version": version, "active_dir": active_dir}
    _cache["key"] = key
    _cache["result"] = result
    _cache["ts"] = time.monotonic()
    return result
