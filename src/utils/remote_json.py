"""Resilient JSON fetching with disk cache and CDN mirror fallback.

Extracted from ``install_dialog`` so the version manifests, version warnings
and the news index share the same behaviour: retries, mirror fallback and an
automatic local cache when the network is unavailable.
"""
from __future__ import annotations

import json
import os
import ssl
import time
import urllib.error
import urllib.request

from src import constants as c
from src.utils.logger import logger

RAW_VERSIONDB_PREFIX = "raw.githubusercontent.com/PlaGaPlusDev/mcpelauncher-versiondb/master/"
RAW_VERSIONDB_MIRROR = "cdn.jsdelivr.net/gh/PlaGaPlusDev/mcpelauncher-versiondb@master/"

DEFAULT_CACHE_DIR = os.path.join(c.HOME_DIR, ".cache", "mcpelauncher", "manifests")


def default_headers() -> dict:
    return {
        "User-Agent": (
            f"CianovaLauncher/{c.VERSION_LAUNCHER} (X11; Linux; "
            "+https://github.com/PlaGaPlusDev/CianovaLauncher-mcpelauncher)"
        ),
        "Accept": "application/json, text/plain, */*",
        "Connection": "close",
    }


def build_url_list(url: str, mirrors=()) -> list[str]:
    """Return the URL plus explicit mirrors and the automatic jsDelivr fallback."""
    urls = [url]
    for mirror in mirrors:
        if mirror and mirror not in urls:
            urls.append(mirror)
    if RAW_VERSIONDB_PREFIX in url:
        mirror_url = url.replace(RAW_VERSIONDB_PREFIX, RAW_VERSIONDB_MIRROR)
        if mirror_url not in urls:
            urls.append(mirror_url)
    return urls


def fetch_remote_json_with_cache(
    url: str,
    cache_filename: str,
    timeout: int = 6,
    max_retries: int = 2,
    cache_dir: str | None = None,
    mirrors=(),
    headers: dict | None = None,
):
    """Fetch JSON from ``url`` with retries, mirrors and disk-cache fallback.

    Returns the decoded JSON payload. Raises the last network error when no
    cache is available.
    """
    cache_dir = cache_dir or DEFAULT_CACHE_DIR
    cache_path = os.path.join(cache_dir, cache_filename)
    request_headers = headers or default_headers()
    urls_to_try = build_url_list(url, mirrors)

    last_error = None
    for target_url in urls_to_try:
        for attempt in range(1, max_retries + 1):
            try:
                req = urllib.request.Request(target_url, headers=request_headers)
                ctx = ssl.create_default_context()
                with urllib.request.urlopen(req, timeout=timeout, context=ctx) as response:
                    if response.status == 200:
                        raw_content = response.read().decode("utf-8")
                        data = json.loads(raw_content)
                        try:
                            os.makedirs(cache_dir, exist_ok=True)
                            with open(cache_path, "w", encoding="utf-8") as f:
                                f.write(raw_content)
                        except Exception as cache_err:
                            logger.warning(f"Failed writing cache to {cache_path}: {cache_err}")
                        return data
                    raise urllib.error.HTTPError(
                        target_url,
                        response.status,
                        f"HTTP {response.status}",
                        response.headers,
                        None,
                    )
            except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, OSError) as e:
                last_error = e
                if isinstance(e, urllib.error.HTTPError) and e.code == 404:
                    break
                if attempt < max_retries:
                    time.sleep(0.4 * attempt)
            except Exception as e:  # malformed JSON, decoding errors, ...
                last_error = e
                break

    if os.path.isfile(cache_path):
        try:
            with open(cache_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            logger.info(
                f"Loaded cached manifest '{cache_filename}' due to network issue: {last_error}"
            )
            return data
        except Exception as read_err:
            logger.warning(f"Could not load fallback cache '{cache_path}': {read_err}")

    if last_error:
        raise last_error
    raise RuntimeError(f"Failed to fetch {url}")
