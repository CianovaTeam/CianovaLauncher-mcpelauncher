"""After a successful copy/export, cards restore only their icon instead of
re-applying the whole stylesheet via update_theme_styles()."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QIcon, QImage
from PySide6.QtWidgets import QApplication

from src.gui.tabs import packs_tab, screenshots_tab, worlds_tab


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication(["-platform", "offscreen"])
    return app


class _App:
    is_dark_mode = True
    current_accent_color = "#1f6aa5"


class _TimerStub:
    callbacks = []

    @staticmethod
    def singleShot(_ms, callback):
        _TimerStub.callbacks.append(callback)


def _forbid_theme_update(monkeypatch, card):
    def boom():
        raise AssertionError("update_theme_styles should not be called")

    monkeypatch.setattr(card, "update_theme_styles", boom)


def _recording_tinted_icon(monkeypatch, module):
    calls = []

    def fake(path, color, size=14):
        calls.append((path, color, size))
        return QIcon()

    monkeypatch.setattr(module.ImageManager, "get_tinted_icon", staticmethod(fake))
    return calls


def _patch_timer(monkeypatch, module):
    _TimerStub.callbacks = []
    monkeypatch.setattr(module, "QTimer", _TimerStub)
    return _TimerStub.callbacks


def test_pack_export_restores_only_export_icon(qapp, tmp_path, monkeypatch):
    pack_dir = tmp_path / "pack"
    pack_dir.mkdir()
    card = packs_tab.PackCardWidget(
        {"name": "P", "desc": "d", "version": "1", "type": "rp",
         "path": str(pack_dir), "enabled": True},
        app=_App(),
    )
    _forbid_theme_update(monkeypatch, card)
    monkeypatch.setattr(packs_tab, "ask_save_filename_native",
                        lambda *a, **k: str(tmp_path / "out.mcpack"))
    monkeypatch.setattr(packs_tab.addon_manager, "export_addon",
                        lambda app, info, dest: None, raising=False)
    calls = _patch_timer(monkeypatch, packs_tab)
    icons = _recording_tinted_icon(monkeypatch, packs_tab)

    card._export_pack()

    assert calls == [card._restore_export_icon]
    card._restore_export_icon()
    assert any("export_download_icon.svg" in path for path, _c, _s in icons)


def test_world_export_restores_only_export_icon(qapp, tmp_path, monkeypatch):
    world_dir = tmp_path / "world"
    world_dir.mkdir()
    (world_dir / "level.dat").write_bytes(b"data")
    card = worlds_tab.WorldCardWidget(
        {"name": "W", "folder_path": str(world_dir), "folder_name": "world"},
        app=_App(),
    )
    _forbid_theme_update(monkeypatch, card)
    monkeypatch.setattr(worlds_tab, "ask_save_filename_native",
                        lambda *a, **k: str(tmp_path / "out.mcworld"))

    class _SyncWorker(QObject):
        finished = Signal(object)
        error = Signal(str)

        def __init__(self, action):
            super().__init__()
            self._action = action

        def start(self):
            self.finished.emit(self._action())

    monkeypatch.setattr(worlds_tab, "WorldFileWorker", _SyncWorker)
    calls = _patch_timer(monkeypatch, worlds_tab)
    icons = _recording_tinted_icon(monkeypatch, worlds_tab)

    card._export_world()

    assert calls == [card._restore_export_icon]
    card._restore_export_icon()
    assert any("export_download_icon.svg" in path for path, _c, _s in icons)


def test_screenshot_copy_and_export_restore_only_their_icon(qapp, tmp_path, monkeypatch):
    img_path = tmp_path / "shot.png"
    img = QImage(8, 8, QImage.Format_ARGB32)
    img.fill(0xFF112233)
    assert img.save(str(img_path))

    card = screenshots_tab.ScreenshotCardWidget(str(img_path), app=_App())
    _forbid_theme_update(monkeypatch, card)
    monkeypatch.setattr(screenshots_tab, "ask_save_filename_native",
                        lambda *a, **k: str(tmp_path / "copy.png"))
    calls = _patch_timer(monkeypatch, screenshots_tab)
    icons = _recording_tinted_icon(monkeypatch, screenshots_tab)

    card._copy_to_clipboard()
    assert calls == [card._restore_copy_icon]
    card._restore_copy_icon()
    assert any("copy_clipboard_icon.svg" in path for path, _c, _s in icons)

    calls.clear()
    card._export_image()
    assert calls == [card._restore_export_icon]
    card._restore_export_icon()
    assert any("export_download_icon.svg" in path for path, _c, _s in icons)
    assert os.path.exists(tmp_path / "copy.png")
