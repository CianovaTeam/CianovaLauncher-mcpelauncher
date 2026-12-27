from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel,
                             QLineEdit, QPushButton, QFrame, QRadioButton,
                             QTabWidget, QWidget, QComboBox, QProgressBar,
                             QStackedWidget, QSizePolicy, QScrollArea, QBoxLayout)
from PySide6.QtCore import (Qt, QThread, Signal, QProcess, QTimer, QRectF, QRect,
                           QPoint, Property, QPropertyAnimation, QEasingCurve, QSize)
from PySide6.QtGui import (QDragEnterEvent, QDropEvent, QPainter, QColor, QFont, QPen, QPixmap,
                           QConicalGradient, QImage, QLinearGradient, QIcon, QFontMetrics)
import os
import ssl
import zipfile
import re
import math
import urllib.request
import urllib.error
import json
import threading
import time
from src.gui import custom_dialogs as messagebox
from src.gui.custom_dialogs import _find_theme
from src.utils.dialogs import ask_open_filename_native
from src.utils.logger import logger
from src.utils.colors import hex_to_rgba, blend_colors, adjust_color
from src.utils.resource_path import resource_path
from src import constants as c
from src.utils.image_manager import ImageManager


from src.gui.install_login_widgets import (
    AdaptiveStackedWidget,
    GooglePlayLoginButton,
    SessionCheckWorker,
    Tactile3DActionButton,
    VersionFetcher,
    VersionWarningsFetcher,
    mask_google_email,
)
from src.gui.install_version_widgets import (
    GooglePlayTab,
    SleekCardSelector,
    SleekDropdownPopup,
    SleekDropdownTrigger,
    SleekInstanceNameDialog,
    SleekProgressCard,
    SleekSearchableVersionPopup,
    SleekVersionSelectorCard,
    SteveWatermarkWidget,
    VersionListItemButton,
)
from src.gui.install_apk_widgets import (
    InstallSegmentedTabBar,
    LocalApkTab,
    SleekApkDropzoneCard,
)






class InstallViewWidget(QWidget):
    """Reusable widget for installing Minecraft versions from APK or Google Play."""
    
    def __init__(self, parent_app, parent=None, is_embedded=False):
        super().__init__(parent)
        self.parent_app = parent_app
        self.is_embedded = is_embedded
        self.dialog_parent = parent if isinstance(parent, QDialog) else None

        mode, self.accent = _find_theme(parent_app)
        self.light = mode != "Dark"
        self.bg = "#f4f5f7" if self.light else "#242424"
        self.frame_bg = "#e8e8e8" if self.light else "#333333"
        self.drop_highlight = "#d6dade" if self.light else "#3a3a3a"
        self.text_color = "#1a1a1a" if self.light else "white"
        self.muted_color = "#666666" if self.light else "#888888"

        self.target_mode_val = c.MODE_INSTALL_FLATPAK if parent_app.running_in_flatpak else c.MODE_INSTALL_LOCAL
        self.warnings_data = []
        self._warnings_fetcher = None
        self._fetch_warnings()
        self.setup_ui()

    def setup_ui(self):
        """Build the full installer UI with animated segmented tabs, mode selection, and styling."""
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(14, 10, 14, 10)
        self.main_layout.setSpacing(10)

        # 1. Custom Animated Segmented Tab Bar (APK Local / Google Play) Centered
        tab_bar_row = QHBoxLayout()
        tab_bar_row.setContentsMargins(0, 0, 0, 0)
        tab_bar_row.setAlignment(Qt.AlignCenter)
        self.tab_bar = InstallSegmentedTabBar(self, app=self.parent_app)
        tab_bar_row.addWidget(self.tab_bar)
        self.main_layout.addLayout(tab_bar_row)

        # 2. Stacked Content Area for the two install sources
        self.tab_stack = AdaptiveStackedWidget()
        self.local_tab = LocalApkTab(self)
        self.google_tab = GooglePlayTab(self)

        self.tab_stack.addWidget(self.local_tab)
        self.tab_stack.addWidget(self.google_tab)

        def _on_tab_changed(idx):
            self.tab_stack.setCurrentIndex(idx)
            self.tab_stack.updateGeometry()
            self.updateGeometry()

        self.tab_bar.tabChanged.connect(_on_tab_changed)

        self.main_layout.addWidget(self.tab_stack, 1)

        # 3. Modo de Instalación (Global para ambas pestañas)
        self.frame_mode = QFrame()
        self.frame_mode.setObjectName("FrameMode")
        mode_layout = QVBoxLayout(self.frame_mode)
        mode_layout.setContentsMargins(14, 8, 14, 8)
        mode_layout.setSpacing(4)

        self.lbl_mode_title = QLabel(c.t("UI_INSTALL_MODE_DEST_LABEL"))
        mode_layout.addWidget(self.lbl_mode_title)

        if self.parent_app.running_in_flatpak:
            modes_available = [
                (c.MODE_INSTALL_OWN, c.t("UI_INSTALL_MODE_OWN")),
                (c.MODE_INSTALL_SHARED, c.t("UI_INSTALL_MODE_SHARED")),
                (c.MODE_INSTALL_FLATPAK, c.t("UI_INSTALL_MODE_FLATPAK_DESC")),
            ]
            default_mode = c.MODE_INSTALL_OWN
        else:
            modes_available = [
                (c.MODE_INSTALL_LOCAL, c.t("UI_INSTALL_MODE_LOCAL")),
                (c.MODE_INSTALL_FLATPAK, c.t("UI_INSTALL_MODE_FLATPAK_DESC")),
            ]
            default_mode = c.MODE_INSTALL_LOCAL

        self.target_mode_val = default_mode
        self.radio_buttons = []

        for mode_key, mode_display in modes_available:
            rb = QRadioButton(mode_display if mode_key != c.MODE_INSTALL_FLATPAK else c.t("UI_FLATPAK_CUSTOM_ID_LABEL"))
            rb.setChecked(mode_key == default_mode)
            rb.toggled.connect(lambda checked, k=mode_key: self.set_target_mode(k) if checked else None)
            mode_layout.addWidget(rb)
            self.radio_buttons.append((rb, mode_key))

            if mode_key == c.MODE_INSTALL_FLATPAK:
                self.frame_flatpak_container = QWidget()
                fp_layout = QHBoxLayout(self.frame_flatpak_container)
                fp_layout.setContentsMargins(24, 2, 0, 4)
                fp_layout.setSpacing(6)

                self.entry_flatpak_id = QLineEdit()
                self.entry_flatpak_id.setText(self.parent_app.config.get(c.CONFIG_KEY_FLATPAK_ID, c.DEFAULT_FLATPAK_ID))
                self.entry_flatpak_id.setPlaceholderText(c.t("UI_FLATPAK_ID_PLACEHOLDER"))
                self.entry_flatpak_id.setFixedHeight(34)
                fp_layout.addWidget(self.entry_flatpak_id)
                mode_layout.addWidget(self.frame_flatpak_container)
                self.frame_flatpak_container.setVisible(default_mode == c.MODE_INSTALL_FLATPAK)

        self.main_layout.addWidget(self.frame_mode)
        self.update_theme_styles()

    def set_target_mode(self, mode_key):
        """Update the selected installation mode and toggle the Flatpak ID field."""
        self.target_mode_val = mode_key
        if hasattr(self, 'frame_flatpak_container'):
            self.frame_flatpak_container.setVisible(mode_key == c.MODE_INSTALL_FLATPAK)
        if hasattr(self, 'entry_flatpak_id'):
            self.entry_flatpak_id.setEnabled(mode_key == c.MODE_INSTALL_FLATPAK)

    def _fetch_warnings(self):
        self._warnings_fetcher = VersionWarningsFetcher()
        self._warnings_fetcher.finished.connect(self._on_warnings_fetched)
        self._warnings_fetcher.start()

    def _on_warnings_fetched(self, warnings):
        self.warnings_data = warnings

    def get_warning_for_version(self, version_name):
        if not version_name or not self.warnings_data:
            return None
        for entry in self.warnings_data:
            if entry.get("version") == version_name:
                return entry.get("reason")
        return None

    def accept(self):
        """Triggered on successful installation."""
        try:
            if hasattr(self.parent_app, 'load_installed_versions'):
                self.parent_app.load_installed_versions()
        except Exception as e:
            logger.warning(f"Failed to reload installed versions: {e}")
        if self.dialog_parent:
            self.dialog_parent.accept()

    def _safe_stop_thread(self, thread):
        """Stop a background fetch thread without freezing the UI or throwing deleted C++ object errors."""
        if thread is None:
            return
        try:
            import shiboken6
            if not shiboken6.isValid(thread):
                return
        except Exception:
            pass
        try:
            if not thread.isRunning():
                return
            thread.requestInterruption()
            if thread.wait(250):
                return
            thread.finished.connect(thread.deleteLater)
            thread.setParent(None)
        except (RuntimeError, ReferenceError, TypeError):
            pass

    def cleanup(self):
        self._safe_stop_thread(self._warnings_fetcher)
        if hasattr(self, 'google_tab'):
            self._safe_stop_thread(self.google_tab.fetcher)

    def update_theme_styles(self):
        """Update inner tabs, tab bar, and mode card when theme switches."""
        is_dark = getattr(self.parent_app, "is_dark_mode", True) if self.parent_app else True
        accent = getattr(self.parent_app, "current_accent_color", "#1f6aa5") if self.parent_app else "#1f6aa5"

        if hasattr(self, 'tab_bar'):
            self.tab_bar.update()
        if hasattr(self, 'local_tab') and hasattr(self.local_tab, 'update_theme_styles'):
            self.local_tab.update_theme_styles()
        if hasattr(self, 'google_tab') and hasattr(self.google_tab, 'update_theme_styles'):
            self.google_tab.update_theme_styles()

        if hasattr(self, 'frame_mode'):
            self.frame_mode.setStyleSheet(f"""
                QFrame#FrameMode {{
                    background-color: {"rgba(255, 255, 255, 0.055)" if is_dark else "rgba(0, 0, 0, 0.04)"};
                    border: 1px solid {hex_to_rgba(accent, 0.45) if is_dark else hex_to_rgba(accent, 0.35)};
                    border-radius: 14px;
                }}
                QRadioButton {{
                    color: {'#d1d5db' if is_dark else '#2c2f36'};
                    font-size: 12px;
                    spacing: 8px;
                }}
                QRadioButton::indicator {{
                    width: 16px;
                    height: 16px;
                    border-radius: 8px;
                    border: 1.5px solid {hex_to_rgba(accent, 0.60) if is_dark else hex_to_rgba(accent, 0.50)};
                    background-color: {"rgba(0, 0, 0, 0.20)" if is_dark else "rgba(0, 0, 0, 0.05)"};
                }}
                QRadioButton::indicator:checked {{
                    background-color: {accent};
                    border: 1.5px solid {accent};
                }}
            """)

        if hasattr(self, 'lbl_mode_title'):
            self.lbl_mode_title.setStyleSheet(
                f"font-size: 13px; font-weight: bold; color: {'#ffffff' if is_dark else '#18191c'}; background: transparent; border: none;"
            )

        if hasattr(self, 'entry_flatpak_id'):
            input_bg = hex_to_rgba("#000000", 0.25) if is_dark else hex_to_rgba("#000000", 0.05)
            self.entry_flatpak_id.setStyleSheet(f"""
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

    def get_target_root(self):
        """Resolve the installation root path based on the selected mode."""
        mode_key = self.target_mode_val
        if mode_key == c.MODE_INSTALL_FLATPAK:
            custom_id = self.entry_flatpak_id.text().strip() or c.DEFAULT_FLATPAK_ID
            return os.path.join(self.parent_app.home, f".var/app/{custom_id}/data/mcpelauncher")
        elif mode_key == c.MODE_INSTALL_OWN:
            return self.parent_app.our_data_path if self.parent_app.running_in_flatpak else self.parent_app.compiled_path
        elif mode_key == c.MODE_INSTALL_SHARED:
            return os.path.join(self.parent_app.home, c.LOCAL_SHARE_DIR)
        else: # MODE_INSTALL_LOCAL
            return self.parent_app.compiled_path

    def retranslate_ui(self):
        if hasattr(self, "tab_bar") and hasattr(self.tab_bar, "retranslate_ui"):
            self.tab_bar.retranslate_ui()
        if hasattr(self, "local_tab") and hasattr(self.local_tab, "retranslate_ui"):
            self.local_tab.retranslate_ui()
        if hasattr(self, "google_tab") and hasattr(self.google_tab, "retranslate_ui"):
            self.google_tab.retranslate_ui()
        if hasattr(self, "lbl_mode_title"):
            self.lbl_mode_title.setText(c.t("UI_INSTALL_MODE_DEST_LABEL"))
        if hasattr(self, "radio_buttons"):
            for rb, mode_key in self.radio_buttons:
                if mode_key == c.MODE_INSTALL_FLATPAK:
                    rb.setText(c.t("UI_FLATPAK_CUSTOM_ID_LABEL"))
                elif mode_key == c.MODE_INSTALL_OWN:
                    rb.setText(c.t("UI_INSTALL_MODE_OWN"))
                elif mode_key == c.MODE_INSTALL_SHARED:
                    rb.setText(c.t("UI_INSTALL_MODE_SHARED"))
                elif mode_key == c.MODE_INSTALL_LOCAL:
                    rb.setText(c.t("UI_INSTALL_MODE_LOCAL"))
        if hasattr(self, "entry_flatpak_id"):
            self.entry_flatpak_id.setPlaceholderText(c.t("UI_FLATPAK_ID_PLACEHOLDER"))


class InstallDialog(QDialog):
    """Dialog for installing new Minecraft versions from APK files or Google Play."""

    def __init__(self, parent, dialog_parent=None):
        """``parent`` is the main app; ``dialog_parent`` is the window to attach to.

        The setup wizard passes itself as ``dialog_parent`` so the installer is
        stacked above the modal wizard instead of behind it.
        """
        super().__init__(dialog_parent or parent)
        self.parent_app = parent
        self.setWindowTitle(c.t("UI_INSTALL_NEW_VERSION_TITLE"))
        self.resize(600, 700)

        self.widget = InstallViewWidget(parent, self, is_embedded=False)
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.addWidget(self.widget)

        mode, accent = _find_theme(parent)
        bg = "#f4f5f7" if mode != "Dark" else "#242424"
        text_color = "#1a1a1a" if mode != "Dark" else "white"
        self.setStyleSheet(f"""
            QDialog {{
                background-color: {bg};
                color: {text_color};
            }}
            QLabel {{
                background-color: transparent;
            }}
        """)

    def retranslate_ui(self):
        self.setWindowTitle(c.t("UI_INSTALL_NEW_VERSION_TITLE"))
        if hasattr(self, "widget") and hasattr(self.widget, "retranslate_ui"):
            self.widget.retranslate_ui()

    def closeEvent(self, event):
        self.widget.cleanup()
        super().closeEvent(event)

    def __getattr__(self, name):
        """Proxy missing attributes to the inner widget for full backward compatibility."""
        return getattr(self.widget, name)
