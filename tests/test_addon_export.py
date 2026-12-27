"""Export of resource/behavior packs to .mcpack archives."""
import json
import os
import zipfile

import pytest

from src.core import addon_manager as am


def _make_manifest(pack_dir, name="My Pack"):
    manifest = {
        "format_version": 2,
        "header": {
            "name": name,
            "description": "desc",
            "version": [1, 2, 3],
            "min_engine_version": [1, 21, 0],
        },
        "modules": [{"type": "resources", "version": [1, 2, 3]}],
    }
    (pack_dir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")


def test_export_addon_directory_to_mcpack(tmp_path):
    pack_dir = tmp_path / "com.mojang" / "resource_packs" / "MyPack"
    pack_dir.mkdir(parents=True)
    _make_manifest(pack_dir)
    (pack_dir / "pack_icon.png").write_bytes(b"icon")
    (pack_dir / "textures").mkdir()
    (pack_dir / "textures" / "a.png").write_bytes(b"a")

    dest = tmp_path / "out" / "My Pack.mcpack"
    result = am.export_addon(
        None, {"path": str(pack_dir), "folder": "resource_packs"}, str(dest)
    )

    assert result == os.path.abspath(str(dest))
    assert zipfile.is_zipfile(dest)
    with zipfile.ZipFile(dest) as zf:
        assert set(zf.namelist()) == {
            "manifest.json", "pack_icon.png", "textures/a.png"
        }
        data = json.loads(zf.read("manifest.json"))
        assert data["header"]["name"] == "My Pack"
    assert am.validate_zip(str(dest))
    info = am.get_addon_info(str(dest), "resource_packs")
    assert info["name"] == "My Pack"
    assert info["version"] == "1.2.3"


def test_export_addon_nested_manifest_flattens_root(tmp_path):
    pack_dir = tmp_path / "MyPack"
    nested = pack_dir / "InnerPack"
    nested.mkdir(parents=True)
    _make_manifest(nested, "Inner Pack")
    (nested / "data.txt").write_text("x", encoding="utf-8")
    (pack_dir / "junk.txt").write_text("outside", encoding="utf-8")

    dest = tmp_path / "inner.mcpack"
    am.export_addon(None, {"path": str(pack_dir)}, str(dest))

    with zipfile.ZipFile(dest) as zf:
        assert set(zf.namelist()) == {"manifest.json", "data.txt"}


def test_export_addon_packed_file_copies(tmp_path):
    source = tmp_path / "orig.mcpack"
    with zipfile.ZipFile(source, "w") as zf:
        zf.writestr("manifest.json", "{}")
    dest = tmp_path / "copy.mcpack"

    am.export_addon(None, {"path": str(source)}, str(dest))

    assert dest.read_bytes() == source.read_bytes()


def test_export_addon_inside_pack_excludes_itself(tmp_path):
    pack_dir = tmp_path / "Pack"
    pack_dir.mkdir()
    _make_manifest(pack_dir)
    (pack_dir / "a.txt").write_text("a", encoding="utf-8")
    dest = pack_dir / "export.mcpack"

    am.export_addon(None, {"path": str(pack_dir)}, str(dest))

    with zipfile.ZipFile(dest) as zf:
        names = set(zf.namelist())
    assert "manifest.json" in names
    assert "a.txt" in names
    assert "export.mcpack" not in names
    assert "export.mcpack.tmp" not in names


def test_export_addon_missing_source_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        am.export_addon(None, {"path": str(tmp_path / "nope")}, str(tmp_path / "x.mcpack"))
