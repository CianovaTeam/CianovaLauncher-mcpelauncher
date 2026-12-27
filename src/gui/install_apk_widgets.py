"""Local APK widgets and the install segmented tab bar."""
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel,
                             QLineEdit, QPushButton, QFrame, QRadioButton,
                             QTabWidget, QWidget, QComboBox, QProgressBar,
                             QStackedWidget, QSizePolicy, QScrollArea, QBoxLayout)
from PySide6.QtCore import (Qt, QThread, Signal, QProcess, QTimer, QRectF, QRect,
                           QPoint, Property, QPropertyAnimation, QEasingCurve, QSize)
from PySide6.QtGui import (QDragEnterEvent, QDropEvent, QPainter, QColor, QFont, QPen, QPixmap,
                           QConicalGradient, QImage, QLinearGradient, QIcon, QFontMetrics)
import os
import zipfile
import re
from src.gui import custom_dialogs as messagebox
from src.utils.dialogs import ask_open_filename_native
from src.utils.colors import hex_to_rgba, blend_colors, adjust_color
from src.utils.resource_path import resource_path
from src import constants as c
from src.gui.install_login_widgets import Tactile3DActionButton
from src.gui.install_version_widgets import SteveWatermarkWidget


class SleekApkDropzoneCard(QFrame):
    """
    Sleek theme-aware APK selection card matching the Google Login Card layout,
    with an APK vector icon badge, header text, and an inner dashed dropzone with
    upload icon, drop hint, and 'Examinar' file browser button.
    """
    apkSelected = Signal(str)

    def __init__(self, app=None, parent=None):
        super().__init__(parent)
        self.app = app
        self.setObjectName("SleekApkCard")
        self._selected_apk = ""
        self._is_drag_over = False
        self.setAcceptDrops(True)

        self._main_layout = QVBoxLayout(self)
        self._main_layout.setContentsMargins(16, 14, 16, 14)
        self._main_layout.setSpacing(12)

        # 1. Header row (Icon Badge + Title / Subtitle)
        row_header = QHBoxLayout()
        row_header.setContentsMargins(0, 0, 0, 0)
        row_header.setSpacing(14)

        self.badge_icon = QLabel()
        self.badge_icon.setFixedSize(44, 44)
        self.badge_icon.setAlignment(Qt.AlignCenter)

        col_title = QVBoxLayout()
        col_title.setContentsMargins(0, 0, 0, 0)
        col_title.setSpacing(3)

        self.lbl_title = QLabel(c.t("UI_INSTALL_APK_TITLE"))
        self.lbl_title.setWordWrap(True)
        self.lbl_sub = QLabel(c.t("UI_INSTALL_APK_SUB"))
        self.lbl_sub.setWordWrap(True)
        col_title.addWidget(self.lbl_title)
        col_title.addWidget(self.lbl_sub)

        row_header.addWidget(self.badge_icon, 0, Qt.AlignVCenter)
        row_header.addLayout(col_title, 1)
        self._main_layout.addLayout(row_header)

        # 2. Inner Dashed Dropzone
        self.dropzone = QFrame()
        self.dropzone.setObjectName("ApkDashedDropzone")
        self.dropzone.setMinimumHeight(74)

        dropzone_layout = QHBoxLayout(self.dropzone)
        dropzone_layout.setContentsMargins(14, 8, 14, 8)
        dropzone_layout.setSpacing(0)

        # Left slot (Balanced spacer or Mini Clear Button on left)
        self.box_left = QWidget()
        self.box_left_layout = QHBoxLayout(self.box_left)
        self.box_left_layout.setContentsMargins(0, 0, 6, 0)
        self.box_left_layout.setSpacing(0)

        self.btn_clear = QPushButton(c.t("UI_INSTALL_APK_BTN_CLEAR"))
        self.btn_clear.setCursor(Qt.PointingHandCursor)
        self.btn_clear.setFixedHeight(34)
        self.btn_clear.setFixedWidth(86)
        self.btn_clear.setToolTip(c.t("UI_INSTALL_APK_CLEAR_TIP"))
        self.btn_clear.clicked.connect(self.clearApk)
        self.btn_clear.hide()
        self.box_left_layout.addWidget(self.btn_clear, 0, Qt.AlignLeft | Qt.AlignVCenter)
        self.box_left.hide()

        dropzone_layout.addWidget(self.box_left, 0, Qt.AlignVCenter)

        # Middle slot: Upload icon directly next to the centered text
        row_center = QHBoxLayout()
        row_center.setContentsMargins(0, 0, 6, 0)
        row_center.setSpacing(10)

        self.lbl_upload_icon = QLabel()
        self.lbl_upload_icon.setFixedSize(36, 36)
        self.lbl_upload_icon.setAlignment(Qt.AlignCenter)
        row_center.addWidget(self.lbl_upload_icon, 0, Qt.AlignVCenter)

        col_drop_text = QVBoxLayout()
        col_drop_text.setContentsMargins(0, 0, 0, 0)
        col_drop_text.setSpacing(2)

        self.lbl_drop_main = QLabel(c.t("UI_INSTALL_APK_DROP_MAIN"))
        self.lbl_drop_main.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.lbl_drop_main.setWordWrap(True)
        self.lbl_drop_sub = QLabel(c.t("UI_INSTALL_APK_DROP_SUB"))
        self.lbl_drop_sub.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.lbl_drop_sub.setWordWrap(True)
        col_drop_text.addWidget(self.lbl_drop_main)
        col_drop_text.addWidget(self.lbl_drop_sub)
        row_center.addLayout(col_drop_text, 1)

        dropzone_layout.addLayout(row_center, 1)

        # Right slot: Botón Examinar con tamaño elástico
        self.btn_browse = QPushButton(c.t("UI_INSTALL_BTN_BROWSE"))
        self.btn_browse.setCursor(Qt.PointingHandCursor)
        self.btn_browse.setFixedHeight(34)
        self.btn_browse.setMinimumWidth(86)
        self.btn_browse.setMaximumWidth(110)
        self.btn_browse.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        self.btn_browse.clicked.connect(self._on_browse_clicked)
        dropzone_layout.addWidget(self.btn_browse, 0, Qt.AlignRight | Qt.AlignVCenter)

        self._main_layout.addWidget(self.dropzone)

        self.update_theme_styles()

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                if url.toLocalFile().lower().endswith(".apk"):
                    event.acceptProposedAction()
                    self._is_drag_over = True
                    self.update_theme_styles()
                    return

    def dragLeaveEvent(self, event):
        self._is_drag_over = False
        self.update_theme_styles()

    def dropEvent(self, event: QDropEvent):
        self._is_drag_over = False
        for url in event.mimeData().urls():
            path = url.toLocalFile()
            if path.lower().endswith(".apk"):
                self.setApkPath(path)
                return
        self.update_theme_styles()

    def _on_browse_clicked(self):
        path = ask_open_filename_native(self, title=c.t("UI_SELECT_APK_TITLE"), filetypes=[(c.t("UI_APK_FILES_TYPE"), "*.apk")])
        if path:
            self.setApkPath(path)

    def clearApk(self):
        self._selected_apk = ""
        self.lbl_drop_main.setText(c.t("UI_INSTALL_APK_DROP_MAIN"))
        self.lbl_drop_sub.setText(c.t("UI_INSTALL_APK_DROP_SUB"))
        if hasattr(self, "btn_clear"):
            self.btn_clear.hide()
        if hasattr(self, "box_left"):
            self.box_left.hide()
        self.update_theme_styles()
        self.apkSelected.emit("")

    def setApkPath(self, path):
        if not path:
            self.clearApk()
            return
        self._selected_apk = path
        base = os.path.basename(path)
        self.lbl_drop_main.setText(base)
        self.lbl_drop_sub.setText(path)
        if hasattr(self, "btn_clear"):
            self.btn_clear.show()
        if hasattr(self, "box_left"):
            self.box_left.show()
        self.update_theme_styles()
        self.apkSelected.emit(path)

    def getApkPath(self):
        return self._selected_apk

    def update_theme_styles(self):
        accent = getattr(self.app, "current_accent_color", "#1f6aa5") if self.app else "#1f6aa5"
        is_dark = getattr(self.app, "is_dark_mode", True) if self.app else True

        # Card container styling (matching Google Play selector cards)
        self.setStyleSheet(f"""
            QFrame#SleekApkCard {{
                background-color: {"rgba(255, 255, 255, 0.055)" if is_dark else "rgba(0, 0, 0, 0.04)"};
                border: 1px solid {hex_to_rgba(accent, 0.45) if is_dark else hex_to_rgba(accent, 0.35)};
                border-radius: 14px;
            }}
        """)

        # Badge APK icon (matching Google Play icon badges)
        self.badge_icon.setStyleSheet(f"""
            background-color: {"rgba(255, 255, 255, 0.08)" if is_dark else "rgba(0, 0, 0, 0.06)"};
            border: 1px solid {"rgba(255, 255, 255, 0.12)" if is_dark else "rgba(0, 0, 0, 0.08)"};
            border-radius: 10px;
        """)
        # Tint icon
        apk_icon_path = resource_path("apk_file_icon.svg")
        if os.path.exists(apk_icon_path):
            pix = QIcon(apk_icon_path).pixmap(24, 24)
            tinted = QPixmap(pix.size())
            tinted.fill(Qt.transparent)
            p = QPainter(tinted)
            p.drawPixmap(0, 0, pix)
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
            p.fillRect(tinted.rect(), QColor(accent if is_dark else "#111214"))
            p.end()
            self.badge_icon.setPixmap(tinted)

        # Header titles (enlarged)
        self.lbl_title.setStyleSheet(f"font-size: 15px; font-weight: bold; color: {'#ffffff' if is_dark else '#18191c'}; background: transparent; border: none;")
        self.lbl_sub.setStyleSheet(f"font-size: 12px; font-weight: 500; color: {'#8ea3b0' if is_dark else '#4b5563'}; background: transparent; border: none;")

        # Dropzone styling
        if self._is_drag_over:
            bg_dz = hex_to_rgba(accent, 0.22 if is_dark else 0.16)
            border_dz = accent
        else:
            bg_dz = hex_to_rgba(accent, 0.05 if is_dark else 0.03)
            border_dz = hex_to_rgba(accent, 0.45 if is_dark else 0.35)

        self.dropzone.setStyleSheet(f"""
            QFrame#ApkDashedDropzone {{
                background-color: {bg_dz};
                border: 1.5px dashed {border_dz};
                border-radius: 10px;
            }}
        """)

        # Upload icon (enlarged and tinted)
        up_icon_path = resource_path("upload_cloud_icon.svg")
        if os.path.exists(up_icon_path):
            pix_up = QIcon(up_icon_path).pixmap(30, 30)
            tinted_up = QPixmap(pix_up.size())
            tinted_up.fill(Qt.transparent)
            p = QPainter(tinted_up)
            p.drawPixmap(0, 0, pix_up)
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
            p.fillRect(tinted_up.rect(), QColor(accent))
            p.end()
            self.lbl_upload_icon.setPixmap(tinted_up)

        # Drop text (centered)
        self.lbl_drop_main.setStyleSheet(f"font-size: 12px; font-weight: bold; color: {'#ffffff' if is_dark else '#18191c'}; background: transparent; border: none;")
        self.lbl_drop_sub.setStyleSheet(f"font-size: 11px; color: {'#8ea3b0' if is_dark else '#6b7280'}; background: transparent; border: none;")

        # Mini Button "✕ Quitar"
        if hasattr(self, "btn_clear"):
            self.btn_clear.setStyleSheet(f"""
                QPushButton {{
                    background-color: {"rgba(244, 67, 54, 0.12)" if is_dark else "rgba(239, 68, 68, 0.10)"};
                    color: {"#ff6b6b" if is_dark else "#dc2626"};
                    border: 1px solid {"rgba(244, 67, 54, 0.40)" if is_dark else "rgba(239, 68, 68, 0.35)"};
                    border-radius: 8px;
                    padding: 0 10px;
                    font-size: 11px;
                    font-weight: bold;
                }}
                QPushButton:hover {{
                    background-color: {"rgba(244, 67, 54, 0.25)" if is_dark else "rgba(239, 68, 68, 0.22)"};
                    border: 1px solid {"#ff6b6b" if is_dark else "#dc2626"};
                }}
                QPushButton:pressed {{
                    background-color: {"rgba(244, 67, 54, 0.35)" if is_dark else "rgba(239, 68, 68, 0.30)"};
                }}
            """)

        # Button "Examinar"
        folder_icon_path = resource_path("folder_browse_icon.svg")
        if os.path.exists(folder_icon_path):
            self.btn_browse.setIcon(QIcon(folder_icon_path))
            self.btn_browse.setIconSize(QSize(16, 16))

        self.btn_browse.setStyleSheet(f"""
            QPushButton {{
                background-color: {accent};
                color: #ffffff;
                border: none;
                border-radius: 8px;
                padding: 0 16px;
                font-size: 12px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: {adjust_color(accent, 1.12)};
            }}
            QPushButton:pressed {{
                background-color: {adjust_color(accent, 0.88)};
            }}
        """)

    def retranslate_ui(self):
        if hasattr(self, "lbl_title"):
            self.lbl_title.setText(c.t("UI_INSTALL_APK_TITLE"))
        if hasattr(self, "lbl_sub"):
            self.lbl_sub.setText(c.t("UI_INSTALL_APK_SUB"))
        if hasattr(self, "btn_clear"):
            self.btn_clear.setText(c.t("UI_INSTALL_APK_BTN_CLEAR"))
            self.btn_clear.setToolTip(c.t("UI_INSTALL_APK_CLEAR_TIP"))
        if hasattr(self, "btn_browse"):
            self.btn_browse.setText(c.t("UI_INSTALL_BTN_BROWSE"))
        if not self._selected_apk:
            if hasattr(self, "lbl_drop_main"):
                self.lbl_drop_main.setText(c.t("UI_INSTALL_APK_DROP_MAIN"))
            if hasattr(self, "lbl_drop_sub"):
                self.lbl_drop_sub.setText(c.t("UI_INSTALL_APK_DROP_SUB"))


class LocalApkTab(QWidget):
    """Tab widget for installing Minecraft from a local APK file."""

    def __init__(self, parent_dialog):
        super().__init__()
        self.dialog = parent_dialog
        self.app = getattr(parent_dialog, 'parent_app', None) or getattr(parent_dialog, 'app', None)
        self.setAcceptDrops(True)
        self.setup_ui()

    def _set_apk_path(self, path):
        if hasattr(self, "card_apk"):
            self.card_apk.setApkPath(path)
        else:
            self.entry_apk.setText(path)
            base = os.path.basename(path)
            match = re.search(r"(\d+\.\d+(\.\d+)?)", base)
            if match:
                self.entry_name.setText(match.group(1))
            self.check_architecture(path)

    def _on_apk_selected(self, path):
        if not path:
            self.entry_apk.setText("")
            self.entry_name.setText("")
            self.lbl_arch.setText("")
            self.lbl_arch.hide()
            self.btn_install.setEnabled(False)
            return
        self.entry_apk.setText(path)
        base = os.path.basename(path)
        match = re.search(r"(\d+\.\d+(\.\d+)?)", base)
        if match:
            self.entry_name.setText(match.group(1))
        self.check_architecture(path)

    def setup_ui(self):
        """Build the UI layout for the local APK installation tab."""
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(0, 2, 0, 2)
        self.layout.setSpacing(10)

        # 1. Selección de APK (Sleek Card con Icono, Dashed Dropzone y Botón Examinar)
        self.card_apk = SleekApkDropzoneCard(app=self.app)
        self.card_apk.apkSelected.connect(self._on_apk_selected)
        self.layout.addWidget(self.card_apk)

        # Hidden entry_apk for compatibility
        self.entry_apk = QLineEdit()
        self.entry_apk.hide()

        # Label de Estado de Arquitectura
        self.lbl_arch = QLabel("")
        self.lbl_arch.setWordWrap(True)
        self.lbl_arch.setAlignment(Qt.AlignCenter)
        self.lbl_arch.setStyleSheet("font-weight: bold; font-size: 11px;")
        self.lbl_arch.hide()
        self.layout.addWidget(self.lbl_arch)

        # 2. Nombre de la Versión Card
        self.frame_name = QFrame()
        self.frame_name.setObjectName("FrameVersionName")
        name_layout = QVBoxLayout(self.frame_name)
        name_layout.setContentsMargins(14, 8, 14, 8)
        name_layout.setSpacing(4)

        self.lbl_name_title = QLabel(c.t("UI_VERSION_NAME_LABEL"))
        name_layout.addWidget(self.lbl_name_title)

        self.entry_name = QLineEdit()
        self.entry_name.setPlaceholderText(c.t("UI_VERSION_NAME_PLACEHOLDER"))
        self.entry_name.setFixedHeight(34)
        name_layout.addWidget(self.entry_name)

        self.layout.addWidget(self.frame_name)

        # Watermark illustration of Steve with Diamond Ore (on the right)
        self.watermark = SteveWatermarkWidget(app=self.app)
        self.layout.addWidget(self.watermark, 1)

        # Botón de Acción
        self.btn_install = Tactile3DActionButton(text=c.t("UI_BUTTON_INSTALL_NOW"), app=self.app)
        self.btn_install.setEnabled(False)
        self.btn_install.clicked.connect(self.start_install)
        self.layout.addWidget(self.btn_install)

        self.update_theme_styles()

    def update_theme_styles(self):
        """Update styling of Local APK Tab elements based on current theme."""
        accent = getattr(self.app, "current_accent_color", "#1f6aa5") if self.app else "#1f6aa5"
        is_dark = getattr(self.app, "is_dark_mode", True) if self.app else True

        if hasattr(self, "card_apk"):
            self.card_apk.update_theme_styles()

        if hasattr(self, "frame_name"):
            self.frame_name.setStyleSheet(f"""
                QFrame#FrameVersionName {{
                    background-color: {"rgba(255, 255, 255, 0.055)" if is_dark else "rgba(0, 0, 0, 0.04)"};
                    border: 1px solid {hex_to_rgba(accent, 0.45) if is_dark else hex_to_rgba(accent, 0.35)};
                    border-radius: 14px;
                }}
            """)

        if hasattr(self, "lbl_name_title"):
            self.lbl_name_title.setStyleSheet(
                f"font-size: 13px; font-weight: bold; color: {'#ffffff' if is_dark else '#18191c'}; background: transparent; border: none;"
            )

        if hasattr(self, "entry_name"):
            input_bg = hex_to_rgba("#000000", 0.25) if is_dark else hex_to_rgba("#000000", 0.05)
            self.entry_name.setStyleSheet(f"""
                QLineEdit {{
                    background-color: {input_bg};
                    color: {'#ffffff' if is_dark else '#1a1a1a'};
                    border: 1px solid {hex_to_rgba(accent, 0.40) if is_dark else hex_to_rgba(accent, 0.30)};
                    border-radius: 8px;
                    padding: 0 10px;
                    font-size: 12px;
                }}
                QLineEdit:focus {{
                    border: 1.5px solid {accent};
                }}
            """)

        if hasattr(self, "watermark"):
            self.watermark.update()

        if hasattr(self, "btn_install"):
            self.btn_install.update()

    def browse_apk(self):
        """Open a file picker to select an APK and analyze its architecture."""
        if hasattr(self, "card_apk"):
            self.card_apk._on_browse_clicked()
        else:
            path = ask_open_filename_native(self, title=c.t("UI_SELECT_APK_TITLE"), filetypes=[(c.t("UI_APK_FILES_TYPE"), "*.apk")])
            if path:
                self._set_apk_path(path)

    def check_architecture(self, apk_path):
        """Inspect the APK to determine x86, ARM support and compatibility."""
        found_x86 = False
        found_x64 = False
        found_arm = False
        has_assets = False
        has_lib = False

        try:
            with zipfile.ZipFile(apk_path, "r") as z:
                for n in z.namelist():
                    if n.startswith("assets/"):
                        has_assets = True
                    if n.startswith("lib/"):
                        has_lib = True
                    if "lib/x86/" in n:
                        found_x86 = True
                    if "lib/x86_64/" in n:
                        found_x64 = True
                    if "lib/armeabi" in n or "lib/arm64" in n:
                        found_arm = True
        except Exception as e:
            self.lbl_arch.setText(c.t("UI_ERROR_READING_APK", e=e))
            self.lbl_arch.show()
            self.lbl_arch.setStyleSheet("color: red; font-weight: bold;")
            self.btn_install.setEnabled(False)
            return

        is_compatible = False
        msg = ""
        color = "gray"

        if not has_assets or not has_lib:
            msg = c.t("UI_APK_INVALID")
            color = "red"
        elif found_x86 or found_x64:
            msg = c.t("UI_APK_COMPATIBLE_X86")
            color = "green"
            is_compatible = True
        elif found_arm:
            msg = c.t("UI_APK_INCOMPATIBLE_ARM")
            color = "red"
        else:
            msg = c.t("UI_APK_INVALID")
            color = "orange"

        self.lbl_arch.setText(msg)
        self.lbl_arch.setVisible(bool(msg))
        self.lbl_arch.setStyleSheet(f"color: {color}; font-weight: bold;")
        self.btn_install.setEnabled(is_compatible)

    def start_install(self):
        """Validate inputs and trigger APK installation via the app logic."""
        apk = self.entry_apk.text().strip()
        name = self.entry_name.text().strip()
        if not apk or not os.path.exists(apk):
            messagebox.showerror(self, c.t("UI_ERROR_TITLE"), c.t("UI_ERROR_SELECT_VALID_APK"))
            return
        if not name:
            messagebox.showerror(self, c.t("UI_ERROR_TITLE"), c.t("UI_ERROR_WRITE_VERSION_NAME"))
            return

        warning = self.dialog.get_warning_for_version(name)
        if warning:
            messagebox.showwarning(
                self,
                c.t("UI_INSTALL_COMPAT_WARN_TITLE"),
                c.t("UI_INSTALL_COMPAT_WARN_MSG", version=name, warning=warning)
            )

        target_root = self.dialog.get_target_root()
        is_target_flatpak = (self.dialog.target_mode_val == c.MODE_INSTALL_FLATPAK)
        f_id = self.dialog.entry_flatpak_id.text().strip() if is_target_flatpak else None

        self.dialog.parent_app.logic.process_apk(
            self.dialog.parent_app, apk, name, target_root=target_root,
            is_target_flatpak=is_target_flatpak, flatpak_id=f_id
        )
        self.dialog.accept()

    def retranslate_ui(self):
        if hasattr(self, "card_apk") and hasattr(self.card_apk, "retranslate_ui"):
            self.card_apk.retranslate_ui()
        if hasattr(self, "lbl_name_title"):
            self.lbl_name_title.setText(c.t("UI_VERSION_NAME_LABEL"))
        if hasattr(self, "entry_name"):
            self.entry_name.setPlaceholderText(c.t("UI_VERSION_NAME_PLACEHOLDER"))
        if hasattr(self, "btn_install") and not self.btn_install.is_cancel_mode():
            self.btn_install.setText(c.t("UI_BUTTON_INSTALL_NOW"))


class InstallSegmentedTabBar(QWidget):
    """
    Segmented tab bar with smooth sliding pill animation, theme glow,
    press sink compression, and hover highlights. Spans full width of the card.
    """
    def __init__(self, parent_widget=None, app=None):
        super().__init__(parent_widget)
        self.app = app
        self.setFixedHeight(38)
        self.setMinimumWidth(240)
        self.setMaximumWidth(560)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self._tabs = [c.t("UI_INSTALL_TAB_LOCAL"), c.t("UI_INSTALL_TAB_GOOGLE")]
        self._current_index = 0
        self._indicator_x = 4.0
        self._hover_index = -1
        self._hover_opacity = 0.0
        self._sink_factor = 0.0
        self.on_tab_clicked = None
        self.setCursor(Qt.PointingHandCursor)
        self.setMouseTracking(True)

        self._anim_pos = QPropertyAnimation(self, b"indicatorX", self)
        self._anim_pos.setDuration(200)
        self._anim_pos.setEasingCurve(QEasingCurve.OutCubic)

        self._anim_hover = QPropertyAnimation(self, b"hoverOpacity", self)
        self._anim_hover.setDuration(120)

        self._anim_sink = QPropertyAnimation(self, b"sinkFactor", self)
        self._anim_sink.setDuration(90)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if 0 <= self._current_index < len(self._tabs):
            self._indicator_x = self._get_tab_rect(self._current_index).x()
            self.update()

    @Property(float)
    def indicatorX(self):
        return self._indicator_x

    @indicatorX.setter
    def indicatorX(self, val):
        self._indicator_x = float(val)
        self.update()

    @Property(float)
    def hoverOpacity(self):
        return self._hover_opacity

    @hoverOpacity.setter
    def hoverOpacity(self, val):
        self._hover_opacity = float(val)
        self.update()

    @Property(float)
    def sinkFactor(self):
        return self._sink_factor

    @sinkFactor.setter
    def sinkFactor(self, val):
        self._sink_factor = float(val)
        self.update()

    def _get_tab_rect(self, index):
        w = (self.width() - 8) / len(self._tabs)
        return QRectF(4 + index * w, 4, w, self.height() - 8)

    tabChanged = Signal(int)

    def setCurrentIndex(self, index, emit_signal=True):
        if index < 0 or index >= len(self._tabs):
            return
        self._current_index = index
        target_rect = self._get_tab_rect(index)
        self._anim_pos.stop()
        self._anim_pos.setStartValue(self._indicator_x)
        self._anim_pos.setEndValue(target_rect.x())
        self._anim_pos.start()
        if emit_signal:
            self.tabChanged.emit(index)
            if self.on_tab_clicked:
                self.on_tab_clicked(index)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._anim_sink.stop()
            self._anim_sink.setStartValue(self._sink_factor)
            self._anim_sink.setEndValue(1.0)
            self._anim_sink.start()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        self._anim_sink.stop()
        self._anim_sink.setStartValue(self._sink_factor)
        self._anim_sink.setEndValue(0.0)
        self._anim_sink.start()
        for i in range(len(self._tabs)):
            if self._get_tab_rect(i).contains(event.position()):
                self.setCurrentIndex(i, emit_signal=True)
                break
        super().mouseReleaseEvent(event)

    def mouseMoveEvent(self, event):
        pos = event.position()
        old_hover = self._hover_index
        new_hover = -1
        for i in range(len(self._tabs)):
            if self._get_tab_rect(i).contains(pos):
                new_hover = i
                break
        if new_hover != old_hover:
            self._hover_index = new_hover
            self._anim_hover.stop()
            self._anim_hover.setStartValue(self._hover_opacity)
            self._anim_hover.setEndValue(1.0 if new_hover >= 0 and new_hover != self._current_index else 0.0)
            self._anim_hover.start()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event):
        self._hover_index = -1
        self._anim_hover.stop()
        self._anim_hover.setStartValue(self._hover_opacity)
        self._anim_hover.setEndValue(0.0)
        self._anim_hover.start()
        super().leaveEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)

        accent = getattr(self.app, "current_accent_color", "#1f6aa5") if self.app else "#1f6aa5"
        is_dark = getattr(self.app, "is_dark_mode", True) if self.app else True
        accent_qcolor = QColor(accent)

        bg_rect = QRectF(0, 0, self.width(), self.height())
        track_color = QColor(255, 255, 255, 14) if is_dark else QColor(0, 0, 0, 10)
        painter.setBrush(track_color)
        painter.setPen(QPen(QColor(255, 255, 255, 20) if is_dark else QColor(0, 0, 0, 15), 1))
        painter.drawRoundedRect(bg_rect, 10.0, 10.0)

        if self._hover_index >= 0 and self._hover_index != self._current_index and self._hover_opacity > 0:
            h_rect = self._get_tab_rect(self._hover_index)
            h_color = QColor(255, 255, 255, int(22 * self._hover_opacity)) if is_dark else QColor(0, 0, 0, int(15 * self._hover_opacity))
            painter.setBrush(h_color)
            painter.setPen(Qt.NoPen)
            painter.drawRoundedRect(h_rect, 8.0, 8.0)

        w_tab = (self.width() - 8) / len(self._tabs)
        sink_inset = self._sink_factor * 1.5
        draw_rect = QRectF(self._indicator_x + sink_inset, 4 + sink_inset, w_tab - (sink_inset * 2), self.height() - 8 - (sink_inset * 2))
        radius = 8.0

        if is_dark:
            steps = 10
            max_expand = 6.0
            max_alpha = 32
            for i in range(steps, 0, -1):
                t = i / steps
                alpha = int(max_alpha * ((1.0 - t) ** 1.7))
                if alpha <= 0:
                    continue
                exp = max_expand * t
                glow_rect = draw_rect.adjusted(-exp, -exp, exp, exp)
                glow_color = QColor(accent_qcolor)
                glow_color.setAlpha(alpha)
                painter.setBrush(glow_color)
                painter.setPen(Qt.NoPen)
                painter.drawRoundedRect(glow_rect, radius + exp * 0.5, radius + exp * 0.5)

            painter.setBrush(accent_qcolor)
            painter.setPen(Qt.NoPen)
            painter.drawRoundedRect(draw_rect, radius, radius)
        else:
            shadow_steps = 8
            for i in range(shadow_steps, 0, -1):
                t = i / shadow_steps
                alpha = int(22 * ((1.0 - t) ** 1.6))
                if alpha <= 0:
                    continue
                s_rect = draw_rect.adjusted(0, 1.0 * t, 0, 3.5 * t)
                painter.setBrush(QColor(0, 0, 0, alpha))
                painter.setPen(Qt.NoPen)
                painter.drawRoundedRect(s_rect, radius, radius)

            painter.setBrush(accent_qcolor)
            painter.setPen(Qt.NoPen)
            painter.drawRoundedRect(draw_rect, radius, radius)

        font = painter.font()
        font.setBold(True)
        font.setPointSize(10)
        painter.setFont(font)

        for i, title in enumerate(self._tabs):
            tab_rect = self._get_tab_rect(i)
            if i == self._current_index:
                text_color = QColor("#ffffff")
            else:
                text_color = QColor("#c2c6cf" if is_dark else "#2a2d34")
            painter.setPen(text_color)
            painter.drawText(tab_rect, Qt.AlignCenter, title)

        painter.end()

    def retranslate_ui(self):
        self._tabs = [c.t("UI_INSTALL_TAB_LOCAL"), c.t("UI_INSTALL_TAB_GOOGLE")]
        if 0 <= self._current_index < len(self._tabs):
            self._indicator_x = self._get_tab_rect(self._current_index).x()
        self.update()
