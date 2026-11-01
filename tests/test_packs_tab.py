"""Tests for packs_tab pack-item normalization (scan → UI contract)."""

from src.gui.tabs.packs_tab import normalize_pack_items


def _addon(folder, name="Test Pack", enabled=True):
    return {
        "name": name,
        "description": f"Desc of {name}" if name else "",
        "version": "1.0.0",
        "min_engine": "1.21.0",
        "icon_path": f"/tmp/{name}/pack_icon.png",
        "is_valid": True,
        "real_type": folder,
        "type_label": "x",
        "folder": folder,
        "enabled": enabled,
        "path": f"/games/com.mojang/{folder}/{name}",
    }


def test_rp_and_bp_mapped_with_aliases():
    addons = [_addon("resource_packs"), _addon("behavior_packs")]
    out = normalize_pack_items(addons)
    types = sorted(p["type"] for p in out)
    assert types == ["bp", "rp"]
    for p in out:
        assert p["desc"] == p["description"]
        assert p["icon"] == p["icon_path"]
        assert "path" in p and "enabled" in p and "version" in p


def test_worlds_and_skins_excluded():
    addons = [
        _addon("minecraftWorlds"),
        _addon("skin_packs"),
        _addon("custom_skins"),
        _addon("resource_packs"),
    ]
    out = normalize_pack_items(addons)
    assert [p["type"] for p in out] == ["rp"]


def test_empty_desc_defaults_to_empty_string():
    addons = [{**_addon("resource_packs"), "description": None}]
    out = normalize_pack_items(addons)
    assert len(out) == 1 and out[0]["desc"] == ""


def test_empty_input():
    assert normalize_pack_items([]) == []


def test_disabled_pack_keeps_flag():
    addons = [_addon("behavior_packs", enabled=False)]
    out = normalize_pack_items(addons)
    assert out[0]["enabled"] is False
    assert out[0]["type"] == "bp"
