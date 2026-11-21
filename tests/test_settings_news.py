"""Settings integration for the news filter."""
from src import constants as c


def test_news_filter_defaults_to_both(tmp_config):
    manager, _ = tmp_config
    assert manager.get(c.CONFIG_KEY_NEWS_FILTER, None) == "both"
    assert manager.get(c.CONFIG_KEY_NEWS_LAST_CHECK, None) == 0


def test_news_filter_persists(tmp_config):
    manager, path = tmp_config
    manager.set(c.CONFIG_KEY_NEWS_FILTER, "minecraft")
    manager.flush()
    reloaded = manager.load_config()
    assert reloaded[c.CONFIG_KEY_NEWS_FILTER] == "minecraft"


def test_news_filter_options_cover_all_valid_values():
    from src.core.news_service import VALID_FILTERS

    assert set(c.t("UI_NEWS_FILTERS").keys()) == set(VALID_FILTERS)


def test_news_filter_options_are_translated_in_every_language():
    import json
    import os

    langs_dir = os.path.join(os.path.dirname(__file__), "..", "src", "langs")
    for name in os.listdir(langs_dir):
        if not name.endswith(".json"):
            continue
        with open(os.path.join(langs_dir, name), encoding="utf-8") as handle:
            data = json.load(handle)
        assert "UI_NEWS_FILTERS" in data, name
        assert set(data["UI_NEWS_FILTERS"]) == {"none", "minecraft", "cianova", "both"}, name
        for key in (
            "UI_NEWS_SETTINGS_TITLE",
            "UI_NEWS_SETTINGS_SUBTITLE",
            "UI_NEWS_FILTER_LABEL",
            "UI_NEWS_DIALOG_TITLE",
            "UI_NEWS_READ_MORE",
            "UI_NEWS_CLOSE",
            "UI_NEWS_EMPTY",
            "UI_NEWS_COUNT",
        ):
            assert data.get(key), f"{name}: falta {key}"
