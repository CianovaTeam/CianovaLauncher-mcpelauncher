"""News feed for the PlayTab carousel and the news dialog.

The index lives in ``CianovaTeam/cianova-news`` (``news.json``) and every item
points to a Markdown document (``news/<id>.md``).  This module is Qt-free: it
only normalises, filters and caches data so it can be tested without a display.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import ssl
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import date

from src import constants as c
from src.utils.logger import logger
from src.utils.remote_json import fetch_remote_json_with_cache

FILTER_NONE = "none"
FILTER_MINECRAFT = "minecraft"
FILTER_CIANOVA = "cianova"
FILTER_BOTH = "both"
VALID_FILTERS = (FILTER_NONE, FILTER_MINECRAFT, FILTER_CIANOVA, FILTER_BOTH)

NEWS_TYPES = ("minecraft", "cianova")
ID_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,79}$")
IMAGE_EXTENSIONS = (".jpg", ".jpeg", ".png", ".webp", ".gif")
MARKDOWN_IMAGE_RE = re.compile(r"!\[[^\]]*\]\([^)\s]+(?:\s+\"[^\"]*\")?\)")


@dataclass(frozen=True)
class NewsItem:
    """A normalised news entry ready for the UI."""

    id: str
    type: str
    title: str
    summary: str
    published: str = ""
    image: str = ""
    doc: str = ""
    url: str = ""
    version: str = ""
    source: str = ""
    has_doc: bool = False

    @property
    def is_minecraft(self) -> bool:
        return self.type == "minecraft"


# ── Pure helpers ────────────────────────────────────────────────────────────

def normalize_filter(value) -> str:
    """Return a valid filter, defaulting to ``both``."""
    return value if value in VALID_FILTERS else FILTER_BOTH


def filter_allows(filter_value: str, news_type: str) -> bool:
    """Return True when ``news_type`` is visible under ``filter_value``."""
    filter_value = normalize_filter(filter_value)
    if filter_value == FILTER_NONE:
        return False
    if filter_value == FILTER_BOTH:
        return news_type in NEWS_TYPES
    return news_type == filter_value


def localized(value, lang: str = "es") -> str:
    """Pick a translated field, falling back to Spanish and then English."""
    if isinstance(value, str):
        return value.strip()
    if not isinstance(value, dict):
        return ""
    for key in (lang, "es", "en"):
        text = value.get(key)
        if isinstance(text, str) and text.strip():
            return text.strip()
    for text in value.values():
        if isinstance(text, str) and text.strip():
            return text.strip()
    return ""


def safe_doc_path(doc: str) -> str:
    """Validate ``news/<id>.md`` and return the basename, or ``""``."""
    if not isinstance(doc, str):
        return ""
    doc = doc.strip()
    if not doc.startswith("news/") or "\\" in doc or ".." in doc:
        return ""
    if doc.count("/") != 1:
        return ""
    name = doc[len("news/") :]
    if not name.endswith(".md"):
        return ""
    if not ID_RE.match(name[: -len(".md")]):
        return ""
    return name


def is_allowed_image(url: str) -> bool:
    """Only https images from the configured hosts are downloaded."""
    if not isinstance(url, str) or not url:
        return False
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname:
        return False
    host = parsed.hostname.lower()
    return any(host == allowed or host.endswith("." + allowed) for allowed in c.NEWS_ALLOWED_IMAGE_HOSTS)


def _parse_date(value: str) -> str:
    try:
        return date.fromisoformat(str(value)[:10]).isoformat()
    except (ValueError, TypeError):
        return ""


def parse_news_index(
    payload,
    lang: str = "es",
    filter_value: str = FILTER_BOTH,
    today: str | None = None,
    limit: int | None = None,
) -> list[NewsItem]:
    """Turn a raw ``news.json`` payload into filtered, sorted ``NewsItem``s.

    Malformed entries are skipped instead of failing the whole feed, so a bad
    document in the remote repository never breaks the launcher.
    """
    if not isinstance(payload, dict):
        return []
    raw_items = payload.get("items")
    if not isinstance(raw_items, list):
        return []

    today = today or date.today().isoformat()
    items: list[NewsItem] = []
    seen = set()

    for raw in raw_items:
        if not isinstance(raw, dict):
            continue
        news_id = str(raw.get("id") or "").strip()
        news_type = str(raw.get("type") or "").strip()
        if not ID_RE.match(news_id) or news_id in seen:
            continue
        if news_type not in NEWS_TYPES or not filter_allows(filter_value, news_type):
            continue

        published = _parse_date(raw.get("published", ""))
        if published and published > today:
            continue  # scheduled for the future

        title = localized(raw.get("title"), lang)
        summary = localized(raw.get("summary"), lang)
        if not title or not summary:
            continue

        doc = safe_doc_path(raw.get("doc", ""))
        image = str(raw.get("image") or "").strip()
        if image and not is_allowed_image(image):
            image = ""

        items.append(
            NewsItem(
                id=news_id,
                type=news_type,
                title=title,
                summary=summary,
                published=published,
                image=image,
                doc=("news/" + doc) if doc else "",
                url=str(raw.get("url") or "").strip(),
                version=str(raw.get("version") or "").strip(),
                source=str(raw.get("source") or "").strip(),
                has_doc=bool(doc) and bool(raw.get("has_doc", True)),
            )
        )
        seen.add(news_id)

    items.sort(key=lambda item: (item.published, item.id), reverse=True)
    if limit is not None:
        items = items[: max(0, int(limit))]
    return items


def strip_front_matter(text: str) -> str:
    """Remove the ``---`` front matter block from a news document."""
    if not isinstance(text, str):
        return ""
    if text.startswith("---\n"):
        end = text.find("\n---", 4)
        if end != -1:
            return text[end + 4 :].lstrip("\n")
    return text


def strip_markdown_images(text: str) -> str:
    """Drop inline images; the detail view shows the card image instead."""
    return MARKDOWN_IMAGE_RE.sub("", text or "").strip()


# ── Service ────────────────────────────────────────────────────────────────

class NewsService:
    """Reads the cached index and lazily caches documents and images."""

    def __init__(self, cache_dir: str | None = None):
        self.cache_dir = cache_dir or c.NEWS_CACHE_DIR
        self.index_path = os.path.join(self.cache_dir, "index.json")
        self.docs_dir = os.path.join(self.cache_dir, "docs")
        self.images_dir = os.path.join(self.cache_dir, "images")

    # Index -----------------------------------------------------------------

    def load_raw_index(self):
        try:
            with open(self.index_path, "r", encoding="utf-8") as handle:
                return json.load(handle)
        except FileNotFoundError:
            return None
        except (ValueError, OSError) as exc:
            logger.warning(f"News index cache inválido: {exc}")
            return None

    def has_cached_index(self) -> bool:
        return os.path.isfile(self.index_path)

    def get_items(
        self,
        filter_value: str = FILTER_BOTH,
        lang: str = "es",
        limit: int | None = None,
    ) -> list[NewsItem]:
        return parse_news_index(
            self.load_raw_index(),
            lang=lang,
            filter_value=filter_value,
            limit=limit,
        )

    def fetch_index(self, timeout: int = 8):
        """Download the index (mirror + cache fallback) and return the payload."""
        return fetch_remote_json_with_cache(
            c.NEWS_INDEX_URL,
            "index.json",
            timeout=timeout,
            max_retries=2,
            cache_dir=self.cache_dir,
            mirrors=(c.NEWS_INDEX_MIRROR,),
        )

    # Documents -------------------------------------------------------------

    def doc_cache_path(self, item_or_doc) -> str:
        doc = getattr(item_or_doc, "doc", item_or_doc)
        name = safe_doc_path(doc)
        return os.path.join(self.docs_dir, name) if name else ""

    def load_doc(self, item) -> str:
        """Return the cached Markdown body (front matter stripped) or ``""``."""
        path = self.doc_cache_path(item)
        if not path or not os.path.isfile(path):
            return ""
        try:
            with open(path, "r", encoding="utf-8") as handle:
                return strip_front_matter(handle.read())
        except OSError as exc:
            logger.warning(f"No se pudo leer la noticia {path}: {exc}")
            return ""

    def fetch_doc(self, item) -> str:
        """Download a document, cache it and return its Markdown body."""
        name = safe_doc_path(getattr(item, "doc", ""))
        if not name:
            return ""
        path = os.path.join(self.docs_dir, name)
        if os.path.isfile(path):
            os.utime(path)
            return self.load_doc(item)

        raw = self._download_text(
            c.NEWS_DOC_BASE + "news/" + name,
            c.NEWS_MAX_DOC_BYTES,
            c.NEWS_DOC_TIMEOUT,
            mirrors=(c.NEWS_DOC_MIRROR_BASE + "news/" + name,),
        )
        if not raw:
            return ""
        os.makedirs(self.docs_dir, exist_ok=True)
        try:
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(raw)
        except OSError as exc:
            logger.warning(f"No se pudo cachear la noticia {path}: {exc}")
            return strip_front_matter(raw)
        self.prune_docs()
        return strip_front_matter(raw)

    def prune_docs(self, max_docs: int | None = None) -> None:
        max_docs = max_docs or c.NEWS_MAX_DOCS
        try:
            files = [
                os.path.join(self.docs_dir, name)
                for name in os.listdir(self.docs_dir)
                if name.endswith(".md")
            ]
        except OSError:
            return
        if len(files) <= max_docs:
            return
        files.sort(key=lambda path: os.path.getmtime(path))
        for path in files[: len(files) - max_docs]:
            try:
                os.remove(path)
            except OSError:
                pass

    # Images ----------------------------------------------------------------

    def image_cache_path(self, url: str) -> str:
        digest = hashlib.sha1(url.encode("utf-8")).hexdigest()
        extension = os.path.splitext(urllib.parse.urlparse(url).path)[1].lower()
        if extension not in IMAGE_EXTENSIONS:
            extension = ".img"
        return os.path.join(self.images_dir, digest + extension)

    def has_image(self, url: str) -> bool:
        path = self.image_cache_path(url) if url else ""
        return bool(path) and os.path.isfile(path) and os.path.getsize(path) > 0

    def fetch_image(self, url: str) -> str:
        """Download and cache an image, returning its local path (or ``""``)."""
        if not is_allowed_image(url):
            return ""
        path = self.image_cache_path(url)
        if os.path.isfile(path) and os.path.getsize(path) > 0:
            os.utime(path)  # LRU
            return path

        data = self._download_bytes(url, c.NEWS_MAX_IMAGE_BYTES, c.NEWS_IMAGE_TIMEOUT, expect_image=True)
        if not data:
            return ""
        os.makedirs(self.images_dir, exist_ok=True)
        tmp_path = path + ".part"
        try:
            with open(tmp_path, "wb") as handle:
                handle.write(data)
            os.replace(tmp_path, path)
        except OSError as exc:
            logger.warning(f"No se pudo cachear la imagen {url}: {exc}")
            try:
                os.remove(tmp_path)
            except OSError:
                pass
            return ""
        self.prune_images()
        return path

    def prune_images(self, max_bytes: int | None = None) -> None:
        max_bytes = max_bytes or c.NEWS_MAX_CACHE_BYTES
        try:
            files = [
                os.path.join(self.images_dir, name)
                for name in os.listdir(self.images_dir)
                if not name.endswith(".part")
            ]
        except OSError:
            return
        entries = []
        for path in files:
            try:
                entries.append((os.path.getmtime(path), os.path.getsize(path), path))
            except OSError:
                continue
        total = sum(size for _, size, _ in entries)
        if total <= max_bytes:
            return
        entries.sort()
        for _, size, path in entries:
            if total <= max_bytes:
                break
            try:
                os.remove(path)
                total -= size
            except OSError:
                pass

    # Network ---------------------------------------------------------------

    @staticmethod
    def _headers(expect_image: bool = False) -> dict:
        accept = "image/*,*/*;q=0.8" if expect_image else "text/plain,text/markdown,*/*"
        return {
            "User-Agent": f"CianovaLauncher/{c.VERSION_LAUNCHER} (X11; Linux; +https://cianovalauncher.org)",
            "Accept": accept,
            "Connection": "close",
        }

    def _download_bytes(
        self,
        url: str,
        max_bytes: int,
        timeout: int,
        expect_image: bool = False,
        mirrors=(),
    ) -> bytes:
        urls = [url] + [mirror for mirror in mirrors if mirror and mirror != url]
        context = ssl.create_default_context()
        for target in urls:
            try:
                request = urllib.request.Request(target, headers=self._headers(expect_image))
                with urllib.request.urlopen(request, timeout=timeout, context=context) as response:
                    if response.status != 200:
                        continue
                    content_type = (response.headers.get("Content-Type") or "").lower()
                    if expect_image and content_type and not content_type.startswith("image/"):
                        logger.warning(f"Noticia: {target} no es una imagen ({content_type})")
                        continue
                    length = response.headers.get("Content-Length")
                    if length and int(length) > max_bytes:
                        logger.warning(f"Noticia: {target} supera el límite de {max_bytes} bytes")
                        continue
                    data = response.read(max_bytes + 1)
                    if len(data) > max_bytes:
                        logger.warning(f"Noticia: {target} supera el límite de {max_bytes} bytes")
                        continue
                    return data
            except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError, ValueError) as exc:
                logger.debug(f"Noticia: fallo descargando {target}: {exc}")
        return b""

    def _download_text(self, url: str, max_bytes: int, timeout: int, mirrors=()) -> str:
        data = self._download_bytes(url, max_bytes, timeout, mirrors=mirrors)
        if not data:
            return ""
        try:
            return data.decode("utf-8")
        except UnicodeDecodeError:
            return data.decode("utf-8", errors="replace")
