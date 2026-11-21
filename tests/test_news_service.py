import json
import os
import time

import pytest

from src.core.news_service import (
    FILTER_BOTH,
    FILTER_CIANOVA,
    FILTER_MINECRAFT,
    FILTER_NONE,
    NewsService,
    filter_allows,
    is_allowed_image,
    localized,
    normalize_filter,
    parse_news_index,
    safe_doc_path,
    strip_front_matter,
    strip_markdown_images,
)


def _payload():
    return {
        "schema": 1,
        "items": [
            {
                "id": "cianova-v4.0.0",
                "type": "cianova",
                "title": {"es": "Cianova 4.0", "en": "Cianova 4.0"},
                "summary": {"es": "Rediseño.", "en": "Redesign."},
                "doc": "news/cianova-v4.0.0.md",
                "image": "https://cianovalauncher.org/img/a.webp",
                "url": "https://cianovalauncher.org/",
                "published": "2026-11-19",
                "has_doc": True,
            },
            {
                "id": "bedrock-26.60",
                "type": "minecraft",
                "title": {"es": "Bedrock 26.60", "en": "Bedrock 26.60"},
                "summary": {"es": "Cuevas de hielo.", "en": "Ice caves."},
                "doc": "news/bedrock-26.60.md",
                "image": "https://launchercontent.mojang.com/v2/images/26.60.jpg",
                "url": "https://es.minecraft.wiki/wiki/Bedrock_Edition_26.60",
                "published": "2026-10-27",
                "has_doc": True,
            },
            {
                "id": "bedrock-26.50",
                "type": "minecraft",
                "title": {"es": "Bedrock 26.50"},
                "summary": {"es": "Naturaleza salvaje."},
                "doc": "news/bedrock-26.50.md",
                "published": "2026-09-15",
            },
        ],
    }


def test_normalize_filter_falls_back_to_both():
    assert normalize_filter("minecraft") == FILTER_MINECRAFT
    assert normalize_filter("nope") == FILTER_BOTH
    assert normalize_filter(None) == FILTER_BOTH


def test_filter_allows_matrix():
    assert filter_allows(FILTER_NONE, "minecraft") is False
    assert filter_allows(FILTER_BOTH, "minecraft") is True
    assert filter_allows(FILTER_BOTH, "cianova") is True
    assert filter_allows(FILTER_MINECRAFT, "cianova") is False
    assert filter_allows(FILTER_CIANOVA, "cianova") is True


def test_localized_prefers_language_then_spanish_then_english():
    value = {"es": "Hola", "en": "Hello"}
    assert localized(value, "en") == "Hello"
    assert localized(value, "fr") == "Hola"
    assert localized({"en": "Hello"}, "es") == "Hello"
    assert localized("texto", "es") == "texto"
    assert localized(None, "es") == ""


@pytest.mark.parametrize(
    "doc",
    ["news/bedrock-26.60.md", "news/cianova-v4.0.0.md"],
)
def test_safe_doc_path_accepts_valid_documents(doc):
    assert safe_doc_path(doc).endswith(".md")


@pytest.mark.parametrize(
    "doc",
    [
        "",
        "bedrock-26.60.md",
        "news/../secret.md",
        "news/sub/bedrock.md",
        "/news/bedrock.md",
        "news/bedrock.txt",
        "news/Bedrock.md",
        "news/",
    ],
)
def test_safe_doc_path_rejects_invalid_documents(doc):
    assert safe_doc_path(doc) == ""


@pytest.mark.parametrize(
    "url,expected",
    [
        ("https://launchercontent.mojang.com/v2/images/x.jpg", True),
        ("https://cdn.jsdelivr.net/gh/a/b@main/x.webp", True),
        ("https://cianovalauncher.org/x.png", True),
        ("http://launchercontent.mojang.com/x.jpg", False),
        ("https://evil.example.com/x.jpg", False),
        ("file:///etc/passwd", False),
        ("", False),
    ],
)
def test_is_allowed_image(url, expected):
    assert is_allowed_image(url) is expected


def test_parse_news_index_sorts_and_localizes():
    items = parse_news_index(_payload(), lang="en", today="2026-11-20")
    assert [item.id for item in items] == ["cianova-v4.0.0", "bedrock-26.60", "bedrock-26.50"]
    assert items[1].title == "Bedrock 26.60"
    assert items[1].summary == "Ice caves."


def test_parse_news_index_filters_by_type():
    minecraft = parse_news_index(_payload(), filter_value=FILTER_MINECRAFT, today="2026-11-20")
    assert {item.id for item in minecraft} == {"bedrock-26.60", "bedrock-26.50"}
    none = parse_news_index(_payload(), filter_value=FILTER_NONE, today="2026-11-20")
    assert none == []


def test_parse_news_index_skips_future_and_malformed_entries():
    payload = _payload()
    payload["items"].append({"id": "future-1", "type": "cianova", "title": {"es": "x"},
                             "summary": {"es": "y"}, "published": "2027-01-01"})
    payload["items"].append({"id": "../evil", "type": "cianova", "title": {"es": "x"},
                             "summary": {"es": "y"}, "published": "2026-01-01"})
    payload["items"].append("not a dict")
    items = parse_news_index(payload, today="2026-11-20")
    ids = {item.id for item in items}
    assert "future-1" not in ids
    assert "../evil" not in ids
    assert len(items) == 3


def test_parse_news_index_drops_images_from_unknown_hosts():
    payload = _payload()
    payload["items"][0]["image"] = "https://evil.example.com/x.png"
    items = parse_news_index(payload, today="2026-11-20")
    assert items[0].image == ""


def test_parse_news_index_limit_and_invalid_payload():
    assert len(parse_news_index(_payload(), today="2026-11-20", limit=2)) == 2
    assert parse_news_index(None) == []
    assert parse_news_index({"items": "nope"}) == []


def test_strip_front_matter_and_images():
    document = "---\nid: \"x\"\n---\n\n# Título\n\n![img](https://x/y.png)\nTexto.\n"
    body = strip_front_matter(document)
    assert body.startswith("# Título")
    assert "![img]" not in strip_markdown_images(body)
    assert strip_front_matter("sin front matter") == "sin front matter"


def test_service_reads_cached_index(tmp_path):
    cache = tmp_path / "news"
    cache.mkdir()
    (cache / "index.json").write_text(json.dumps(_payload()), encoding="utf-8")

    service = NewsService(str(cache))
    assert service.has_cached_index()
    items = service.get_items(FILTER_BOTH, "es", limit=2)
    assert [item.id for item in items] == ["cianova-v4.0.0", "bedrock-26.60"]


def test_service_ignores_corrupt_cache(tmp_path):
    cache = tmp_path / "news"
    cache.mkdir()
    (cache / "index.json").write_text("{not json", encoding="utf-8")
    service = NewsService(str(cache))
    assert service.get_items() == []


def test_service_reads_cached_doc_without_front_matter(tmp_path):
    cache = tmp_path / "news"
    docs = cache / "docs"
    docs.mkdir(parents=True)
    (docs / "bedrock-26.60.md").write_text(
        "---\nid: \"bedrock-26.60\"\n---\n\n# Bedrock 26.60\n\nCuerpo.\n",
        encoding="utf-8",
    )
    service = NewsService(str(cache))
    item = parse_news_index(_payload(), today="2026-11-20")[1]
    body = service.load_doc(item)
    assert body.startswith("# Bedrock 26.60")
    assert "id:" not in body


def test_service_rejects_traversal_documents(tmp_path):
    service = NewsService(str(tmp_path / "news"))

    class FakeItem:
        doc = "news/../../etc/passwd.md"

    assert service.doc_cache_path(FakeItem()) == ""
    assert service.load_doc(FakeItem()) == ""
    assert service.fetch_doc(FakeItem()) == ""


def test_service_prunes_documents(tmp_path):
    cache = tmp_path / "news"
    docs = cache / "docs"
    docs.mkdir(parents=True)
    for index in range(5):
        path = docs / f"bedrock-{index}.md"
        path.write_text("x", encoding="utf-8")
        os.utime(path, (1000 + index, 1000 + index))
    service = NewsService(str(cache))
    service.prune_docs(max_docs=2)
    assert sorted(name for name in os.listdir(docs)) == ["bedrock-3.md", "bedrock-4.md"]


def test_service_prunes_images_by_size(tmp_path):
    cache = tmp_path / "news"
    images = cache / "images"
    images.mkdir(parents=True)
    for index in range(4):
        path = images / f"img{index}.jpg"
        path.write_bytes(b"x" * 100)
        os.utime(path, (1000 + index, 1000 + index))
    service = NewsService(str(cache))
    service.prune_images(max_bytes=150)
    remaining = os.listdir(images)
    assert len(remaining) == 1
    assert remaining[0] == "img3.jpg"


def test_service_image_cache_path_is_deterministic(tmp_path):
    service = NewsService(str(tmp_path / "news"))
    url = "https://launchercontent.mojang.com/v2/images/26.60.jpg"
    first = service.image_cache_path(url)
    assert first == service.image_cache_path(url)
    assert first.endswith(".jpg")
    assert service.has_image(url) is False
