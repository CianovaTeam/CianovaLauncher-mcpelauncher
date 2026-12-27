"""Screenshot discovery: sorted capture times with a single metadata read."""
import json
import os

from src.gui.tabs import screenshots_tab as st


def _make_shot(base_dir, name, capture_time):
    base_dir.mkdir(parents=True, exist_ok=True)
    img = base_dir / name
    img.write_bytes(b"not-a-real-image")
    meta = base_dir / (os.path.splitext(name)[0] + ".json")
    meta.write_text(json.dumps({"captureTime": capture_time}), encoding="utf-8")
    return img, meta


def test_collect_returns_tuples_newest_first(tmp_path, monkeypatch):
    shots = tmp_path / "Screenshots"
    shots.mkdir()
    monkeypatch.setattr(st, "_screenshot_base_dirs", lambda ap=None: [str(shots)])

    _make_shot(shots, "a.png", 100.0)
    _make_shot(shots, "b.png", 300.0)
    _make_shot(shots, "c.png", 200.0)

    result = st._collect_screenshot_files(str(tmp_path))
    assert [os.path.basename(p) for p, _t in result] == ["b.png", "c.png", "a.png"]
    assert [t for _p, t in result] == [300.0, 200.0, 100.0]

    app = type("App", (), {"active_path": str(tmp_path)})()
    paths = st.get_screenshot_files(app)
    assert [os.path.basename(p) for p in paths] == ["b.png", "c.png", "a.png"]


def test_scan_reads_metadata_json_only_once(tmp_path, monkeypatch):
    shots = tmp_path / "Screenshots"
    shots.mkdir()
    monkeypatch.setattr(st, "_screenshot_base_dirs", lambda ap=None: [str(shots)])
    _img, meta = _make_shot(shots, "shot.png", 150.0)

    real_open = open
    opens = []

    def counting_open(path, *args, **kwargs):
        opens.append(str(path))
        return real_open(path, *args, **kwargs)

    monkeypatch.setattr("builtins.open", counting_open)

    entries = st._scan_screenshot_entries(str(tmp_path))

    assert sum(1 for p in opens if p == str(meta)) == 1
    assert len(entries) == 1
    assert entries[0]["path"].endswith("shot.png")
