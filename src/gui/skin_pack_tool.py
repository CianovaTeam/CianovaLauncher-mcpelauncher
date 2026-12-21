from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel,
                             QLineEdit, QPushButton, QFrame, QScrollArea, QWidget,
                             QSizePolicy)
from PySide6.QtCore import Qt
from PySide6.QtGui import QDragEnterEvent, QDropEvent, QPixmap
from src.gui import custom_dialogs as messagebox
from src.gui.custom_dialogs import _find_theme
from src.gui.dialog_theme import build_dialog_palette, build_dialog_qss
import os
import shutil
import tempfile
import zipfile
import json
import uuid
from src.utils.dialogs import ask_open_filenames_native, ask_save_filename_native
from src import constants as c


class SkinPackTool(QDialog):
    """Dialog for creating a Minecraft skin pack (.mcpack) from PNG images."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle(c.t("UI_SKIN_PACK_CREATOR_TITLE"))
        self.setObjectName("SkinPackTool")
        self.resize(720, 600)
        self.setMinimumSize(560, 480)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)
        self.setAcceptDrops(True)

        mode, self.accent = _find_theme(parent)
        self._palette = build_dialog_palette(mode, self.accent)
        self.light = self._palette["light"]
        self.frame_bg = self._palette["frame_bg"]
        self.item_bg = self._palette["item_bg"]
        self.text_color = self._palette["text_color"]
        self.muted_color = self._palette["muted_color"]
        self.danger_color = self._palette["danger"]

        self.skins = []
        self._dropzone = None
        self.setup_ui()

    # ───────────────────────── UI Build ─────────────────────────

    def setup_ui(self):
        """Build the dialog with pack name entry, skin list, and add/export buttons."""
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(0)

        # Header
        header = QFrame()
        header.setObjectName("DialogHeader")
        hl = QVBoxLayout(header)
        hl.setContentsMargins(28, 16, 28, 14)
        hl.setSpacing(4)
        lbl_title = QLabel(c.t("UI_SKIN_PACK_CREATOR_TITLE"))
        lbl_title.setObjectName("DialogTitle")
        hl.addWidget(lbl_title)
        self.main_layout.addWidget(header)

        # Content
        content = QWidget()
        cl = QVBoxLayout(content)
        cl.setContentsMargins(28, 18, 28, 18)
        cl.setSpacing(14)
        self.main_layout.addWidget(content, 1)

        # Pack name card
        name_card = QFrame()
        name_card.setObjectName("DialogCard")
        nc_layout = QHBoxLayout(name_card)
        nc_layout.setContentsMargins(16, 12, 16, 12)
        nc_layout.setSpacing(14)
        lbl_name = QLabel(c.t("UI_PACK_NAME_LABEL"))
        lbl_name.setObjectName("CardTitle")
        nc_layout.addWidget(lbl_name)
        self.entry_pack_name = QLineEdit()
        self.entry_pack_name.setPlaceholderText(c.t("UI_PACK_NAME_LABEL").rstrip(":"))
        self.entry_pack_name.setMinimumHeight(38)
        nc_layout.addWidget(self.entry_pack_name, 1)
        cl.addWidget(name_card)

        # List header
        list_head = QHBoxLayout()
        list_head.setContentsMargins(2, 2, 2, 0)
        list_head.setSpacing(10)
        self.lbl_skins = QLabel(c.t("UI_SKINS_ADDED_LABEL"))
        self.lbl_skins.setObjectName("SectionTitle")
        list_head.addWidget(self.lbl_skins)
        self.lbl_count = QLabel("0")
        self.lbl_count.setObjectName("StepPill")
        list_head.addWidget(self.lbl_count)
        list_head.addStretch()
        cl.addLayout(list_head)

        # Scroll Area
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.NoFrame)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        self.scroll_content = QWidget()
        self.scroll_layout = QVBoxLayout(self.scroll_content)
        self.scroll_layout.setContentsMargins(0, 0, 6, 0)
        self.scroll_layout.setSpacing(8)
        self.scroll_layout.setAlignment(Qt.AlignTop)
        self.scroll_area.setWidget(self.scroll_content)
        cl.addWidget(self.scroll_area, 1)

        # Footer
        footer = QFrame()
        footer.setObjectName("DialogFooter")
        footer.setFixedHeight(80)
        fl = QHBoxLayout(footer)
        fl.setContentsMargins(28, 0, 28, 0)
        fl.setSpacing(12)

        self.btn_add = QPushButton(c.t("UI_BUTTON_ADD_SKINS_PNG"))
        self.btn_add.setObjectName("SecondaryButton")
        self.btn_add.setMinimumSize(190, 38)
        self.btn_add.setCursor(Qt.PointingHandCursor)
        self.btn_add.clicked.connect(self.add_skins_multi)
        fl.addWidget(self.btn_add)

        fl.addStretch()

        self.btn_export = QPushButton(c.t("UI_BUTTON_EXPORT_MCPACK"))
        self.btn_export.setObjectName("ActionButton")
        self.btn_export.setMinimumSize(180, 38)
        self.btn_export.setCursor(Qt.PointingHandCursor)
        self.btn_export.clicked.connect(self.export_pack)
        fl.addWidget(self.btn_export)

        self.main_layout.addWidget(footer)

        self.apply_styles()
        self.refresh_list()

    def apply_styles(self):
        p = self._palette
        qss = build_dialog_qss(p)
        qss += f"""
            QFrame#SkinRow {{
                background-color: {p['card']};
                border: 1px solid {p['border']};
                border-radius: 10px;
            }}
            QFrame#SkinRow:hover {{
                background-color: {p['card_hover']};
                border-color: {p['accent_border']};
            }}
            QFrame#DropZone, QFrame#DropZoneActive {{
                background-color: {p['input_readonly']};
                border: 1.5px dashed {p['border']};
                border-radius: 12px;
            }}
            QFrame#DropZoneActive {{
                background-color: {p['accent_soft']};
                border: 1.5px dashed {p['accent']};
            }}
            QPushButton#IconDangerButton {{
                background-color: transparent;
                color: {p['danger']};
                border: 1px solid {p['border']};
                border-radius: 8px;
                padding: 0;
                font-size: 14px;
                font-weight: 800;
            }}
            QPushButton#IconDangerButton:hover {{
                background-color: {p['danger_soft']};
                border-color: {p['danger']};
            }}
        """
        self.setStyleSheet(qss)

    def _set_drop_active(self, active):
        if self._dropzone is None:
            return
        try:
            self._dropzone.setObjectName("DropZoneActive" if active else "DropZone")
            self._dropzone.style().unpolish(self._dropzone)
            self._dropzone.style().polish(self._dropzone)
            self._dropzone.update()
        except RuntimeError:
            self._dropzone = None

    # ───────────────────────── Skins ─────────────────────────

    def _add_skin_from_path(self, path):
        name = os.path.splitext(os.path.basename(path))[0]
        self.skins.append({"name": name, "path": path})
        self.refresh_list()

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                if url.toLocalFile().lower().endswith(".png"):
                    event.acceptProposedAction()
                    self._set_drop_active(True)
                    return

    def dragLeaveEvent(self, event):
        self._set_drop_active(False)
        super().dragLeaveEvent(event)

    def dropEvent(self, event: QDropEvent):
        self._set_drop_active(False)
        for url in event.mimeData().urls():
            path = url.toLocalFile()
            if path.lower().endswith(".png"):
                self._add_skin_from_path(path)

    def add_skins_multi(self):
        """Open a file picker to select multiple PNG files and add them to the skin list."""
        paths = ask_open_filenames_native(self, filetypes=[("PNG Files", "*.png")])
        if paths:
            for path in paths:
                self._add_skin_from_path(path)

    def _make_dropzone(self):
        zone = QFrame()
        zone.setObjectName("DropZone")
        zone.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        zone.setMinimumHeight(180)
        layout = QVBoxLayout(zone)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(12)
        layout.setAlignment(Qt.AlignCenter)

        icon = QLabel("🖼")
        icon.setObjectName("IconBadge")
        icon.setFixedSize(64, 64)
        icon.setAlignment(Qt.AlignCenter)
        icon.setStyleSheet("font-size: 28px;")
        layout.addWidget(icon, 0, Qt.AlignHCenter)

        hint = QLabel(c.t("UI_SKIN_DROP_HINT"))
        hint.setObjectName("PageSubtitle")
        hint.setWordWrap(True)
        hint.setAlignment(Qt.AlignCenter)
        hint.setMaximumWidth(420)
        layout.addWidget(hint, 0, Qt.AlignHCenter)

        self._dropzone = zone
        return zone

    def refresh_list(self):
        """Rebuild the skin list UI showing editable names and delete buttons."""
        self._dropzone = None
        while self.scroll_layout.count():
            item = self.scroll_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()

        self.lbl_count.setText(str(len(self.skins)))
        self.btn_export.setEnabled(bool(self.skins))

        if not self.skins:
            self.scroll_layout.addWidget(self._make_dropzone(), 1)
            return

        for i, skin in enumerate(self.skins):
            row = QFrame()
            row.setObjectName("SkinRow")
            l = QHBoxLayout(row)
            l.setContentsMargins(12, 8, 12, 8)
            l.setSpacing(12)

            thumb = QLabel()
            thumb.setObjectName("IconBadge")
            thumb.setFixedSize(38, 38)
            thumb.setAlignment(Qt.AlignCenter)
            pixmap = QPixmap(skin["path"]) if skin.get("path") else QPixmap()
            if not pixmap.isNull():
                thumb.setPixmap(pixmap.scaled(30, 30, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            else:
                thumb.setText("🖼")
                thumb.setStyleSheet("font-size: 17px;")
            l.addWidget(thumb)

            e = QLineEdit(skin["name"])
            e.setMinimumWidth(150)
            e.setAccessibleName(c.t("UI_PACK_NAME_LABEL"))
            e.textChanged.connect(lambda text, idx=i: self.update_skin_name(idx, text))
            l.addWidget(e, 1)

            file_lbl = QLabel(os.path.basename(skin["path"]))
            file_lbl.setObjectName("PageSubtitle")
            file_lbl.setToolTip(skin["path"])
            file_lbl.setMaximumWidth(190)
            file_lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
            l.addWidget(file_lbl)

            btn_del = QPushButton("✕")
            btn_del.setObjectName("IconDangerButton")
            btn_del.setFixedSize(34, 34)
            btn_del.setCursor(Qt.PointingHandCursor)
            btn_del.setToolTip(c.t("UI_BUTTON_DELETE"))
            btn_del.setAccessibleName(c.t("UI_BUTTON_DELETE"))
            btn_del.clicked.connect(lambda checked=False, idx=i: self.remove_skin(idx))
            l.addWidget(btn_del)

            self.scroll_layout.addWidget(row)

    def update_skin_name(self, idx, text):
        """Update the internal skin name when the user edits the text field."""
        self.skins[idx]["name"] = text

    def remove_skin(self, idx):
        """Remove a skin from the list by its index."""
        del self.skins[idx]
        self.refresh_list()

    def export_pack(self):
        """Generate a .mcpack file with manifest, skins.json, and textures."""
        pack_name = self.entry_pack_name.text().strip()
        if not pack_name or not self.skins:
            messagebox.showwarning(self, c.t("UI_ERROR_TITLE"), c.t("UI_ERROR_MISSING_NAME_OR_SKINS"))
            return

        save_path = ask_save_filename_native(self, filetypes=[(c.t("UI_MCPACK_FILES_TYPE"), "*.mcpack")], default_name=f"{pack_name}.mcpack")
        if not save_path: return

        temp_dir = tempfile.mkdtemp(prefix="skin_pack_")
        try:
            skins_json = {"skins": [], "serialize_name": pack_name, "localization_name": pack_name}
            for skin in self.skins:
                safe_name = "".join(x for x in skin["name"] if x.isalnum())
                filename = f"{safe_name}.png"
                shutil.copy(skin["path"], os.path.join(temp_dir, filename))
                skins_json["skins"].append({
                    "localization_name": skin["name"],
                    "geometry": "geometry.humanoid.custom",
                    "texture": filename,
                    "type": "free"
                })

            manifest = {
                "format_version": 1,
                "header": {"name": pack_name, "uuid": str(uuid.uuid4()), "version": [1, 0, 0]},
                "modules": [{"type": "skin_pack", "uuid": str(uuid.uuid4()), "version": [1, 0, 0]}]
            }

            with open(os.path.join(temp_dir, "manifest.json"), "w") as f: json.dump(manifest, f, indent=4)
            with open(os.path.join(temp_dir, "skins.json"), "w") as f: json.dump(skins_json, f, indent=4)

            texts_dir = os.path.join(temp_dir, "texts")
            os.makedirs(texts_dir)
            with open(os.path.join(texts_dir, "en_US.lang"), "w") as f:
                f.write(f"skinpack.{pack_name}={pack_name}\n")
                for skin in self.skins: f.write(f"skin.{pack_name}.{skin['name']}={skin['name']}\n")

            with zipfile.ZipFile(save_path, "w") as zipf:
                for root, _, files in os.walk(temp_dir):
                    for file in files:
                        zipf.write(os.path.join(root, file), os.path.relpath(os.path.join(root, file), temp_dir))

            messagebox.showinfo(self, c.t("UI_SUCCESS_TITLE"), c.t("UI_PACK_SAVED_SUCCESS", save_path=save_path))
        except Exception as e: messagebox.showerror(self, c.t("UI_ERROR_TITLE"), str(e))
        finally:
            if os.path.exists(temp_dir): shutil.rmtree(temp_dir)
