from PySide6.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
                             QLabel, QTabWidget, QTabBar, QPushButton, QFrame, QScrollArea,
                             QComboBox, QApplication, QSystemTrayIcon, QMenu,
                             QGraphicsDropShadowEffect, QGraphicsOpacityEffect)
from PySide6.QtCore import (Qt, QTimer, QPropertyAnimation, QParallelAnimationGroup,
                            QEasingCurve, Property, QRectF, QRect, QSize, QPoint, QThread, QUrl)
from PySide6.QtGui import (QIcon, QPixmap, QPainter, QColor, QPainterPath, QAction, QPen,
                           QFontMetrics, QFont, QPalette, QDesktopServices)
import os
import re
import sys
import time



from src import constants as c
from src.utils.resource_path import resource_path
from src.utils.image_manager import ImageManager
from src.utils.colors import hex_to_rgba, adjust_color, blend_colors
from src.core.config_manager import ConfigManager
from src.core import language_manager
from src.gui import custom_dialogs as messagebox
from src.gui.install_dialog import InstallDialog
from src.gui.skin_pack_tool import SkinPackTool
from src.gui.addon_manager_dialog import AddonManagerDialog
from src.gui.migration_wizard import MigrationWizard
from src.gui.game_config_dialog import GameConfigDialog
from src.core import app_logic
from src.core.discord_rpc import DiscordRPC
from src.core.update_checker import UpdateChecker, should_notify_hotfix, is_retryable_update_error
from src.core.moddb_service import DRMUpdateCheckWorker, detect_architecture
from src.core.news_service import NewsService, FILTER_NONE
from src.core.news_workers import NewsIndexWorker
from src.gui.tabs.play_tab import PlayTab
from src.gui.tabs.tools_tab import ToolsTab
from src.gui.tabs.settings_tab import SettingsTab
from src.gui.tabs.about_tab import AboutTab
from src.gui.tabs.logs_tab import LogsTab
from src.utils.logger import logger
from src.utils.versions import is_dev_build, version_tuple

from src.gui.nav_widgets import (
    AnimatedTabBar,
    AnimatedTabWidget,
    HamburgerNavMenu,
    VisualLabel,
)


class CianovaLauncherApp(QMainWindow):
    """Main application window managing tabs, theming, and top-level logic."""
    def __init__(self, launcher_path=".", force_flatpak_ui=False, force_nvidia_ui=False):
        super().__init__()

        logger.info("Initializing Main Window...")
        self.logic = app_logic
        self.launcher_path = launcher_path
        self.home = c.HOME_DIR
        self.force_flatpak_ui = force_flatpak_ui
        self.force_nvidia_ui = force_nvidia_ui

        self.running_in_flatpak = self.logic.is_running_in_flatpak() or self.force_flatpak_ui

        self.our_flatpak_id = self.logic.get_flatpak_app_id() if self.running_in_flatpak else None

        if self.running_in_flatpak:
            app_id = self.our_flatpak_id if self.our_flatpak_id else c.DEFAULT_FLATPAK_ID
            self.our_data_path = os.path.join(self.home, f"{c.FLATPAK_DATA_DIR}/{app_id}/{c.MCPELAUNCHER_DATA_SUBDIR}")
            self.compiled_path = self.our_data_path
            self.flatpak_path = os.path.join(self.home, f"{c.FLATPAK_DATA_DIR}/{c.MCPELAUNCHER_FLATPAK_ID}/{c.MCPELAUNCHER_DATA_SUBDIR}")
        else:
            self.flatpak_path = os.path.join(self.home, f"{c.FLATPAK_DATA_DIR}/{c.MCPELAUNCHER_FLATPAK_ID}/{c.MCPELAUNCHER_DATA_SUBDIR}")
            self.compiled_path = os.path.join(self.home, c.LOCAL_SHARE_DIR)

        self.active_path = None
        self.is_flatpak = False
        self.version_cards = {}
        self._bg_cache = {"path": None, "pixmap": None}
        self._sticker_cache = {"path": None, "pixmap": None, "zoom": None}
        self._last_qss_params = None
        self._arrow_cache_key = None

        # Config
        if self.running_in_flatpak:
            app_id = self.our_flatpak_id if self.our_flatpak_id else c.DEFAULT_FLATPAK_ID
            data_dir = os.path.join(self.home, f"{c.FLATPAK_DATA_DIR}/{app_id}/data")
            config_path = os.path.join(data_dir, c.CONFIG_FILE_NAME)
            old_config_path = os.path.join(self.compiled_path, c.OLD_CONFIG_FILE_NAME)
        else:
            config_path = os.path.join(self.compiled_path, c.CONFIG_FILE_NAME)
            old_config_path = os.path.join(self.compiled_path, c.OLD_CONFIG_FILE_NAME)

        self.config_manager = ConfigManager(config_path, old_config_file=old_config_path)
        self.config = self.config_manager.config

        # News feed (cached index; network is fetched asynchronously later)
        self.news_service = NewsService()

        # Lang
        lang = self.config.get(c.CONFIG_KEY_LANGUAGE, "en")
        language_manager.load_language(lang)

        # UI Setup
        self.setWindowTitle(c.t("UI_TITLE_VERSION"))
        size_str = self.config.get(c.CONFIG_KEY_WINDOW_SIZE, "700x550")
        try:
            w, h = map(int, size_str.split('x'))
            self.resize(w, h)
        except (ValueError, AttributeError) as e:
            logger.debug(f"Invalid window size '{size_str}', using default: {e}")
            self.resize(700, 550)
        self.setMinimumSize(600, 450)

        self.setWindowIcon(ImageManager.get_icon("icon.png"))

        self.central_widget = QWidget()
        self.central_widget.setObjectName("centralWidget")
        self.setCentralWidget(self.central_widget)
        self.main_layout = QVBoxLayout(self.central_widget)
        self.main_layout.setContentsMargins(10, 18, 10, 16)
        self.main_layout.setSpacing(12)

        self.tab_widget = AnimatedTabWidget()
        self.tab_widget.setObjectName("MainTabs")
        self.tab_widget.setDocumentMode(True)
        # Native drawBase line renders as a dark horizontal line above the
        # tab bar in light mode; the QSS already styles the tabs, so disable it.
        self.tab_widget.tabBar().setDrawBase(False)
        self.main_layout.addWidget(self.tab_widget)

        # Play and Tools are built synchronously: detect_installation() runs
        # later in __init__ and updates their status labels. The remaining
        # tabs (Settings is the heaviest) are deferred to the first
        # event-loop iteration so the window appears sooner.
        self.play_tab = PlayTab(self.tab_widget, self)
        self.play_tab.setObjectName("PlayTab")
        self.tools_tab = ToolsTab(self.tab_widget, self)
        self.tools_tab.setObjectName("ToolsTab")
        self.settings_tab = None
        self.about_tab = None
        self.logs_tab = None

        self.tab_widget.addTab(self.play_tab, c.t("UI_TAB_PLAY"))
        self.tab_widget.addTab(self.tools_tab, c.t("UI_TAB_TOOLS"))
        QTimer.singleShot(0, self._create_secondary_tabs)

        # Visuals (BG and Sticker)
        self.bg_label = VisualLabel(self.central_widget)
        self.bg_label.setScaledContents(True)
        self.sticker_label = VisualLabel(self.central_widget)
        self.game_status_label = VisualLabel(self.central_widget)
        self.game_status_label.setStyleSheet(
            "background-color: rgba(0,0,0,0.75); color: #4CAF50; "
            "font-size: 12px; font-weight: bold; padding: 4px 10px; "
            "border-radius: 10px;"
        )
        self.game_status_label.hide()
        self.tab_widget.currentChanged.connect(self.on_tab_changed)

        # Debounce timer for personalization and resizing
        self.personalization_timer = QTimer()
        self.personalization_timer.setSingleShot(True)
        self.personalization_timer.setInterval(50) # 50ms debounce
        self.personalization_timer.timeout.connect(self._apply_debounced_personalization)

        self.resize_timer = QTimer()
        self.resize_timer.setSingleShot(True)
        self.resize_timer.setInterval(50) # 50ms for resize debounce (smoother tracking)
        self.resize_timer.timeout.connect(self._handle_resize_finished)

        # Logic init
        self.logic.detect_installation(self)
        if self.running_in_flatpak:
            self.logic.setup_flatpak_environment(self)
            self.logic.check_migration_needed(self)

        # Discord Rich Presence (lazy start on first show)
        self._discord_rpc = DiscordRPC(self)
        if self.config.get(c.CONFIG_KEY_DISCORD_RPC_ENABLED, False):
            self._discord_rpc.start()
            self._discord_rpc.set_idle()

        # Game process monitoring
        self._game_process = None
        self._game_monitor = QTimer()
        self._game_monitor.setInterval(500)
        self._game_monitor.timeout.connect(self._check_game_process)

        # System Tray
        self._tray_icon = None
        self._setup_tray_icon()

        # Apply initial theme settings
        self.apply_theme_settings()
        self.update_floating_labels()

        # Process args
        if "--version" in sys.argv:
            try:
                idx = sys.argv.index("--version")
                if idx + 1 < len(sys.argv):
                    target_version = sys.argv[idx + 1]
                    QTimer.singleShot(500, lambda: self.logic.launch_from_args(self, target_version))
            except Exception as e:
                logger.warning(f"Failed to handle --version argument: {e}")

    def resizeEvent(self, event):
        self.resize_timer.start()
        super().resizeEvent(event)

    def showEvent(self, event):
        super().showEvent(event)
        self._set_poll_timers_active(True)
        QTimer.singleShot(0, self._handle_first_show_layout)

    def hideEvent(self, event):
        self._set_poll_timers_active(False)
        super().hideEvent(event)

    def _set_poll_timers_active(self, active):
        """Pause background network polling while hidden (tray) and resume on show."""
        for attr in ("_update_poll_timer", "_news_poll_timer"):
            timer = getattr(self, attr, None)
            if timer is None:
                continue
            if active:
                if not timer.isActive():
                    timer.start()
            elif timer.isActive():
                timer.stop()

    def _handle_first_show_layout(self):
        """Recompute the tab bar alignment once the window is laid out on first show."""
        self._update_tab_bar_qss()
        self.update_background()
        self.update_sticker()
        self.update_floating_labels()

    def _handle_resize_finished(self):
        size = f"{self.width()}x{self.height()}"
        self.config_manager.set(c.CONFIG_KEY_WINDOW_SIZE, size)
        self.update_background()
        self.update_sticker()
        self.update_floating_labels()
        self._update_tab_bar_qss()
        if self.game_status_label.isVisible():
            w = self.width() - self.game_status_label.width() - 20
            y = self.tab_widget.tabBar().height() + 14
            self.game_status_label.move(w, y)

    def _update_tab_bar_qss(self):
        """Recompute the tab bar width so it stays aligned after a resize."""
        inset = c.SECTION_PADDING
        width = max(120, self.tab_widget.width() - 2 * inset)
        block = (
            f"QTabWidget#MainTabs::tab-bar {{\n"
            f"                top: 0px;\n"
            f"                left: {inset}px;\n"
            f"                width: {width}px;\n"
            f"                border: none;\n"
            f"            }}"
        )
        # Per-widget stylesheet: same effect as injecting into the app-wide
        # sheet, but the repolish only touches this widget subtree instead of
        # re-applying ~600 lines of QSS to every widget on each resize tick.
        self.tab_widget.setStyleSheet(block)

    def update_sticker_visibility(self, index):
        """Show or hide the floating sticker based on the current tab index."""
        # On Play the configured sticker replaces the center-card watermark;
        # the floating overlay is only used by Tools.
        self.sticker_label.setVisible(index == 1)

    def on_tab_changed(self, index):
        """Handle tab change - update sticker visibility"""
        self.update_sticker_visibility(index)

        # Clear some caches to save RAM when not in specific tabs
        if index != 0: # Not in Play tab
            # We don't clear version_cards yet as they are recreated on refresh anyway,
            # but we could potentially hide them or clear their pixmaps if RAM is critical.
            pass

    def _create_secondary_tabs(self):
        """Build Settings, About and Logs once the window is on screen.

        These three tabs are not touched by the startup path, so creating
        them on the first event-loop iteration (instead of inside __init__)
        keeps the time-to-window short. Tab indices stay stable because they
        are appended in the same order retranslate_all() expects.
        """
        if self.settings_tab is not None:
            return
        self.settings_tab = SettingsTab(self.tab_widget, self)
        self.settings_tab.setObjectName("SettingsTab")
        self.about_tab = AboutTab(self.tab_widget, self)
        self.about_tab.setObjectName("AboutTab")
        self.logs_tab = LogsTab(self.tab_widget, self)
        self.logs_tab.setObjectName("LogsTab")

        self.tab_widget.addTab(self.settings_tab, c.t("UI_TAB_SETTINGS"))
        self.tab_widget.addTab(self.about_tab, c.t("UI_TAB_ABOUT"))
        self.tab_widget.addTab(self.logs_tab, c.t("UI_TAB_LOGS"))

        # They missed the initial theme pass in apply_theme_settings().
        for tab in (self.settings_tab, self.about_tab, self.logs_tab):
            if hasattr(tab, "update_theme_styles"):
                tab.update_theme_styles()
            if hasattr(tab, "retranslate_ui"):
                tab.retranslate_ui()
        self.update_floating_labels()

    def update_background(self):
        """Update the background image position, zoom, and opacity from config."""
        bg_path = self.config.get(c.CONFIG_KEY_BG_PATH)
        if not bg_path or not os.path.exists(bg_path):
            self.bg_label.clear()
            self.bg_label.hide()
            # Drop the cached full-res pixmap: otherwise it stays resident
            # after the background is removed/replaced (and a new image saved
            # at the same path would never be reloaded).
            self._bg_cache = {"path": None, "pixmap": None}
            return

        try:
            if self._bg_cache["path"] == bg_path:
                pix = self._bg_cache["pixmap"]
            else:
                pix = QPixmap(bg_path)
                if pix.isNull(): return
                self._bg_cache["path"] = bg_path
                self._bg_cache["pixmap"] = pix

            zoom = self.config.get(c.CONFIG_KEY_BG_ZOOM, 100) / 100.0
            opacity = self.config.get(c.CONFIG_KEY_BG_OPACITY, 100) / 100.0
            x_off = self.config.get(c.CONFIG_KEY_BG_X, 0)
            y_off = self.config.get(c.CONFIG_KEY_BG_Y, 0)

            w, h = int(pix.width() * zoom), int(pix.height() * zoom)
            if self.bg_label.pixmap() != pix:
                self.bg_label.setPixmap(pix)

            if self.bg_label.width() != w or self.bg_label.height() != h:
                self.bg_label.setFixedSize(w, h)

            self.bg_label.move(x_off, y_off)
            if self.bg_label.isHidden():
                self.bg_label.show()

            # Opacity - avoid creating new effect if possible
            from PySide6.QtWidgets import QGraphicsOpacityEffect
            effect = self.bg_label.graphicsEffect()
            if not isinstance(effect, QGraphicsOpacityEffect):
                effect = QGraphicsOpacityEffect(self.bg_label)
                self.bg_label.setGraphicsEffect(effect)

            if effect.opacity() != opacity:
                effect.setOpacity(opacity)

            self.bg_label.lower()
        except Exception as e:
            logger.debug(f"Failed to apply background opacity effect: {e}")

    def update_sticker(self):
        """Update the sticker (image or text) based on current configuration."""
        # PlayTab renders the configured sticker as the center-card watermark.
        if hasattr(self, "play_tab") and hasattr(self.play_tab, "refresh_sticker_watermark"):
            self.play_tab.refresh_sticker_watermark()

        mode = self.config.get(c.CONFIG_KEY_STICKER_MODE, "none")
        if mode == "none":
            self.sticker_label.clear()
            self.sticker_label.hide()
            return

        content = self.config.get(c.CONFIG_KEY_STICKER_CONTENT, "")
        opacity = self.config.get(c.CONFIG_KEY_STICKER_OPACITY, 100) / 100.0
        corner = self.config.get(c.CONFIG_KEY_STICKER_CORNER, "bottom-right")
        x_dist = self.config.get(c.CONFIG_KEY_STICKER_X, 10)
        y_dist = self.config.get(c.CONFIG_KEY_STICKER_Y, 10)
        zoom = self.config.get(c.CONFIG_KEY_STICKER_ZOOM, 100) / 100.0

        if mode == "image":
            if not os.path.exists(content):
                self.sticker_label.clear()
                self.sticker_label.hide()
                return

            if (self._sticker_cache["path"] == content and
                self._sticker_cache["zoom"] == zoom and
                self._sticker_cache["pixmap"] is not None):
                pix = self._sticker_cache["pixmap"]
            else:
                pix = QPixmap(content)
                if not pix.isNull():
                    if zoom != 1.0:
                        pix = pix.scaled(int(pix.width() * zoom), int(pix.height() * zoom),
                                        Qt.KeepAspectRatio, Qt.SmoothTransformation)
                    self._sticker_cache["path"] = content
                    self._sticker_cache["zoom"] = zoom
                    self._sticker_cache["pixmap"] = pix

            if pix and not pix.isNull():
                if self.sticker_label.pixmap() != pix:
                    self.sticker_label.setPixmap(pix)
                if self.sticker_label.size() != pix.size():
                    self.sticker_label.setFixedSize(pix.size())
                self.sticker_label.show()
            else:
                self.sticker_label.hide()
                return
        elif mode == "text":
            self.sticker_label.clear()
            self.sticker_label.setText(content)
            self.sticker_label.setStyleSheet(f"color: white; font-weight: bold; font-size: {int(16 * zoom)}px; background: transparent; border: none;")
            self.sticker_label.adjustSize()
            self.sticker_label.show()
        else:
            self.sticker_label.hide()
            return

        self.update_sticker_visibility(self.tab_widget.currentIndex())

        # Position based on corner
        w, h = self.width(), self.height()
        sw, sh = self.sticker_label.width(), self.sticker_label.height()

        if corner == "top-left": self.sticker_label.move(x_dist, y_dist)
        elif corner == "top-right": self.sticker_label.move(w - sw - x_dist, y_dist)
        elif corner == "bottom-left": self.sticker_label.move(x_dist, h - sh - y_dist)
        else: self.sticker_label.move(w - sw - x_dist, h - sh - y_dist)

        # Opacity - reuse effect
        from PySide6.QtWidgets import QGraphicsOpacityEffect
        effect = self.sticker_label.graphicsEffect()
        if not isinstance(effect, QGraphicsOpacityEffect):
            effect = QGraphicsOpacityEffect(self.sticker_label)
            self.sticker_label.setGraphicsEffect(effect)

        if effect.opacity() != opacity:
            effect.setOpacity(opacity)

        self.sticker_label.raise_()

    def restore_default_settings(self):
        """Restore all settings to factory defaults after user confirmation."""
        if messagebox.askyesno(self, c.t("UI_CONFIRM_TITLE"), c.t("UI_RESTORE_DEFAULTS_CONFIRM")):
            self.config_manager.restore_defaults()
            messagebox.showinfo(self, c.t("UI_RESTORE_DEFAULTS_SUCCESS_TITLE"), c.t("UI_RESTORE_DEFAULTS_SUCCESS_MSG"))
            self.close()

    def change_appearance(self, type_change, value):
        """Change a visual setting (e.g. color theme) and update the UI."""
        if type_change == "color":
            self.config_manager.set(c.CONFIG_KEY_COLOR_THEME, value)
            self.config_manager.save_config()
            self.apply_theme_settings()
            if getattr(self.settings_tab, "_refresh_per_widget_styles", None):
                self.settings_tab._refresh_per_widget_styles()
            return
        self.config_manager.save_config()
        self.apply_theme_settings()

    def apply_theme_settings(self):
        """Apply global theme settings using selectors to avoid re-applying QSS on tab change."""
        mode = self.config.get(c.CONFIG_KEY_APPEARANCE, "Dark")
        theme_color = self.config.get(c.CONFIG_KEY_COLOR_THEME, "blue")
        accent = c.THEME_COLOR_MAP.get(theme_color, "#1f6aa5")
        section_opacity_val = self.config.get(c.CONFIG_KEY_SECTION_OPACITY, 100)
        bg_path = self.config.get(c.CONFIG_KEY_BG_PATH)
        has_bg = bool(bg_path and os.path.exists(bg_path))

        # Update visuals regardless of QSS cache
        self.update_background()
        self.update_sticker()

        # Save theme state for custom painted animated widgets
        self.current_accent_color = accent
        self.is_dark_mode = (mode == "Dark")
        self._style_tray_menu()
        if hasattr(self, "tab_widget") and self.tab_widget.tabBar():
            self.tab_widget.tabBar().update()

        # Optimization: skip reapplying the exact same QSS
        params = (mode, theme_color, section_opacity_val, has_bg)
        if self._last_qss_params == params:
            return
        self._last_qss_params = params

        if mode == "Dark":
            bg = blend_colors("#0e0e0e", accent, 0.035)
            frame_bg_base = blend_colors("#171717", accent, 0.065)
            tab_bg = blend_colors("#141414", accent, 0.050)
            input_bg = blend_colors("#1f1f1f", accent, 0.085)
            input_border = blend_colors("#303030", accent, 0.12)
            text = "#dedede"
            input_text = "#ffffff"
        else:
            bg = blend_colors("#f5f6f8", accent, 0.02)
            frame_bg_base = blend_colors("#ffffff", accent, 0.04)
            tab_bg = blend_colors("#e9ecf0", accent, 0.04)
            input_bg = blend_colors("#ffffff", accent, 0.04)
            input_border = blend_colors("#d5d9e0", accent, 0.10)
            text = "#212121"
            input_text = "#212121"

        # Tab bar inset to match the content panels below (SECTION_PADDING each side)
        tab_inset = c.SECTION_PADDING
        tab_bar_width = max(120, self.tab_widget.width() - 2 * tab_inset)

        section_opacity = section_opacity_val / 100.0
        frame_bg_opaque = hex_to_rgba(frame_bg_base, 1.0)
        
        # Section opacity should only affect Settings and Tools tabs
        frame_bg_transparent = hex_to_rgba(frame_bg_base, section_opacity)

        # Tool cards get a more solid background so they read as buttons even
        # when section opacity is low, plus an accent-tinted hover "illumination"
        # in both themes so the accent color clearly shows on mouse over.
        tool_card_bg = hex_to_rgba(frame_bg_base, max(section_opacity, 0.94))
        _base = QColor(frame_bg_base)
        _acc = QColor(accent)
        if mode == "Dark":
            # Dark: keep most of the base but add a clear accent glow.
            _hr = int(_base.red() * 0.80 + _acc.red() * 0.20)
            _hg = int(_base.green() * 0.80 + _acc.green() * 0.20)
            _hb = int(_base.blue() * 0.80 + _acc.blue() * 0.20)
        else:
            # Light: a softer accent tint so it reads as a warm highlight.
            _hr = int(_base.red() * 0.88 + _acc.red() * 0.12)
            _hg = int(_base.green() * 0.88 + _acc.green() * 0.12)
            _hb = int(_base.blue() * 0.88 + _acc.blue() * 0.12)
        tool_card_hover_bg = QColor(_hr, _hg, _hb).name()
        tool_card_hover_border = hex_to_rgba(accent, 0.85)

        if has_bg:
            bg_qss = f"background: transparent;"
        else:
            bg_qss = f"background-color: {bg};"

        # The configured background is rendered once by `bg_label` (behind
        # every widget). Play/Tools scroll content must stay transparent so
        # that single image shows through, without re-painting a duplicate.
        if has_bg:
            scroll_content_bg = "background: transparent;"
        else:
            scroll_content_bg = f"background-color: {bg};"

        # Generate down-arrow pixmap for QComboBox (stylesheets suppress native arrow).
        # Regenerated only when the color changes: apply_theme_settings runs on
        # every debounced personalization tick and the PNG round-trip is I/O
        # on the UI thread.
        arrow_size = 12
        arrow_path = os.path.join(c.HOME_DIR, ".local", "share", "cianovalauncher", "combo_arrow.png")
        arrow_key = str(input_text)
        if getattr(self, "_arrow_cache_key", None) == arrow_key and os.path.exists(arrow_path):
            pass
        else:
            os.makedirs(os.path.dirname(arrow_path), exist_ok=True)
            arrow_pixmap = QPixmap(arrow_size, arrow_size)
            arrow_pixmap.fill(Qt.GlobalColor.transparent)
            painter = QPainter(arrow_pixmap)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            path = QPainterPath()
            path.moveTo(arrow_size // 2, arrow_size - 1)
            path.lineTo(1, 2)
            path.lineTo(arrow_size - 1, 2)
            path.closeSubpath()
            painter.fillPath(path, QColor(input_text))
            painter.end()
            arrow_pixmap.save(arrow_path)
            self._arrow_cache_key = arrow_key

        # Fixed semi-transparent background for floating labels
        floating_label_bg = hex_to_rgba("#353542" if mode == "Dark" else "#e2e6ed", 0.85)
        floating_label_border = f"1px solid {hex_to_rgba('#ffffff' if mode == 'Dark' else '#000000', 0.15)}"

        # Accent-tinted "pill" style for header indicators (status, profile,
        # installation, mode, section titles). Reads clearly in both themes.
        pill_bg = hex_to_rgba(accent, 0.18) if mode == "Dark" else hex_to_rgba(accent, 0.12)
        pill_border = f"1px solid {hex_to_rgba(accent, 0.50)}"
        pill_text = text if mode == "Dark" else "#1a1a1a"

        qss = f"""
            QMainWindow, QWidget#centralWidget {{
                {bg_qss}
                color: {text};
                font-family: 'Segoe UI', 'Roboto', -apple-system, sans-serif;
            }}
            QLabel {{
                color: {text};
            }}
            QDialog {{
                background-color: {bg};
                color: {text};
            }}
            #VersionManagerDialog, #InstallDialog, #AddonManagerDialog, #MigrationDialog, #GameConfigDialog {{
                background-color: {bg};
            }}
            QTabWidget::pane {{
                border: none;
                background: transparent;
            }}
            QTabBar {{
                alignment: center;
                background: transparent;
                border: none;
                min-height: 52px;
                padding: 0px;
            }}
            QTabBar::tab {{
                background: transparent;
                color: {text};
                padding: 0px 18px;
                min-height: 38px;
                border-radius: 19px;
                font-weight: bold;
                font-size: 13px;
                margin: 2px 6px;
                border: none;
                outline: none;
            }}
            QTabBar::tab:selected {{
                background: transparent;
                color: #ffffff;
            }}
            QTabBar::tab:hover:!selected {{
                background: transparent;
            }}
            QTabBar QToolButton, QTabBar::scroller {{
                width: 0px;
                height: 0px;
                border: none;
                background: transparent;
                padding: 0px;
                margin: 0px;
                qproperty-icon: none;
            }}
            QTabWidget#MainTabs::tab-bar {{
                top: 0px;
                left: {tab_inset}px;
                width: {tab_bar_width}px;
                border: none;
            }}
            QToolTip {{
                background-color: {"#181a1f" if mode == "Dark" else "#ffffff"};
                color: {"#ffffff" if mode == "Dark" else "#18191c"};
                border: 1px solid {"rgba(255, 255, 255, 0.18)" if mode == "Dark" else "rgba(0, 0, 0, 0.16)"};
                border-radius: 6px;
                padding: 5px 9px;
                font-size: 11px;
                font-weight: 500;
            }}
            QPushButton {{
                background-color: {accent};
                color: #ffffff;
                border: 1px solid {accent};
                border-radius: {c.RADIUS_BUTTON}px;
                padding: 7px 16px;
                font-size: 13px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: {adjust_color(accent, 20)};
                border: 1px solid {adjust_color(accent, 20)};
            }}
            QPushButton:pressed {{
                background-color: {adjust_color(accent, -18)};
                border: 1px solid {adjust_color(accent, -18)};
            }}
            QPushButton:disabled {{
                background-color: {"#363640" if mode == "Dark" else "#e2e5ea"};
                color: {"#6c6c78" if mode == "Dark" else "#989ea8"};
                border: 1px solid {"#363640" if mode == "Dark" else "#d0d5dd"};
            }}
            QPushButton:flat {{
                background-color: {accent};
                color: white;
                border: none;
            }}
            QPushButton:flat:disabled {{
                background-color: {"#363640" if mode == "Dark" else "#e2e5ea"};
                color: {"#6c6c78" if mode == "Dark" else "#989ea8"};
                border: none;
            }}
            QLineEdit, QComboBox, QSpinBox, QTextEdit {{
                background-color: {input_bg};
                color: {input_text};
                border: 1px solid {input_border};
                border-radius: {c.RADIUS_INPUT}px;
                padding: 6px 10px;
                font-size: 13px;
            }}
            QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QTextEdit:focus {{
                border: 1px solid {accent};
            }}
            QComboBox::drop-down {{ 
                border: none; 
                width: 26px; 
                border-top-right-radius: {c.RADIUS_INPUT}px;
                border-bottom-right-radius: {c.RADIUS_INPUT}px;
                background: transparent;
            }}
            QComboBox::down-arrow {{
                image: url("{arrow_path}");
                width: {arrow_size}px;
                height: {arrow_size}px;
                margin-right: 6px;
            }}
            QComboBox QAbstractItemView {{
                background-color: {input_bg};
                color: {input_text};
                border: 1px solid {input_border};
                selection-background-color: {accent};
                selection-color: white;
                border-radius: {c.RADIUS_INPUT}px;
                padding: 4px;
                outline: none;
            }}
            QComboBox QAbstractItemView::item {{
                min-height: 30px;
                padding: 5px 10px;
                border-radius: {c.RADIUS_TINY}px;
            }}
            QComboBox QAbstractItemView::item:hover {{
                background-color: {hex_to_rgba(accent, 0.25)};
            }}
            QCheckBox, QRadioButton {{
                color: {text};
                spacing: 8px;
                font-size: 13px;
            }}
            QCheckBox::indicator, QRadioButton::indicator {{
                width: 18px; height: 18px; border-radius: {c.RADIUS_TINY}px;
                border: 2px solid {accent}; background: {input_bg};
            }}
            QCheckBox::indicator:checked, QRadioButton::indicator:checked {{
                background: {accent};
            }}
            QPushButton#PlayButton, QPushButton#SaveButton, QPushButton#ActionButton {{
                background-color: {accent};
                color: #ffffff;
                border-radius: {c.CORNER_RADIUS}px;
                font-size: 16px;
                font-weight: bold;
                letter-spacing: 0.5px;
                border: 1px solid rgba(255, 255, 255, 0.25);
                padding: 8px 16px;
            }}
            QPushButton#PlayButton:hover, QPushButton#SaveButton:hover, QPushButton#ActionButton:hover {{
                background-color: {adjust_color(accent, 22)};
                border: 1px solid rgba(255, 255, 255, 0.4);
            }}
            QPushButton#PlayButton:pressed, QPushButton#SaveButton:pressed, QPushButton#ActionButton:pressed {{
                background-color: {adjust_color(accent, -18)};
            }}
            QPushButton#PlayButton:disabled, QPushButton#SaveButton:disabled, QPushButton#ActionButton:disabled {{
                background-color: {"#363640" if mode == "Dark" else "#e2e5ea"};
                color: {"#6c6c78" if mode == "Dark" else "#989ea8"};
                border: 1px solid {"#363640" if mode == "Dark" else "#d0d5dd"};
            }}
            QPushButton#ToolButton {{
                background-color: {accent};
                color: white;
                border: none;
                border-radius: {c.RADIUS_BUTTON}px;
                font-weight: bold;
                min-width: 24px;
                min-height: 24px;
            }}
            QPushButton#ToolButton:hover {{
                background-color: {adjust_color(accent, 20)};
            }}
            QPushButton#ToolButton:disabled {{
                background-color: {"#363640" if mode == "Dark" else "#e2e5ea"};
                color: {"#6c6c78" if mode == "Dark" else "#989ea8"};
            }}
            QFrame#ToolCard, QFrame#GroupFrame, QFrame#VersionCard, QFrame#VersionContainerCard, QFrame#LaunchControlCard, QFrame#RightTopCard, QFrame#RightBottomCard {{
                border-radius: {c.CORNER_RADIUS}px;
                border: 1px solid {hex_to_rgba(input_border, 0.45)};
                background-color: {frame_bg_opaque};
            }}

            /* Version Container Card & Launch Control Card & Right Panel Cards Styling */
            QFrame#VersionContainerCard, QFrame#LaunchControlCard, QFrame#RightTopCard, QFrame#RightBottomCard {{
                border-radius: {c.CORNER_RADIUS}px;
                border: 1px solid {hex_to_rgba(input_border, 0.45)};
                background-color: {frame_bg_opaque};
            }}
            QWidget#RightPanelContainer {{
                background: transparent;
                border: none;
            }}
            QFrame#VersionCard {{
                border: 1px solid {hex_to_rgba(input_border, 0.45)};
                background-color: {frame_bg_opaque};
            }}
            QFrame#VersionCard:hover {{
                border: 1px solid {hex_to_rgba(accent, 0.75)};
                background-color: {hex_to_rgba(accent, 0.08) if mode == "Dark" else hex_to_rgba(accent, 0.05)};
            }}
            QFrame#VersionCard[selected="true"] {{
                border: 2px solid {accent};
                background-color: {hex_to_rgba(accent, 0.22) if mode == "Dark" else hex_to_rgba(accent, 0.14)};
            }}

            /* Wireframe Mockup Panels */
            QFrame#WireframePanel {{
                border-radius: {c.CORNER_RADIUS}px;
                border: 1.5px dashed {hex_to_rgba(input_border, 0.65)};
                background-color: {hex_to_rgba(frame_bg_base, 0.40)};
            }}
            QFrame#WireframeBox {{
                border-radius: 10px;
                border: 1px dashed {hex_to_rgba(input_border, 0.50)};
                background-color: {hex_to_rgba(input_bg, 0.45)};
            }}
            #PlayTab QFrame#DualStatusCard, QFrame#DualStatusCard {{
                border-radius: 12px;
                border: 1.5px solid {hex_to_rgba(input_border, 0.65)};
                background-color: transparent;
                background: transparent;
            }}
            QFrame#DualCardDivider {{
                background-color: {hex_to_rgba(input_border, 0.40)};
                border: none;
                max-height: 1px;
            }}
            QFrame#QuickSubCard {{
                background-color: {"rgba(255, 255, 255, 0.04)" if mode == "Dark" else "rgba(0, 0, 0, 0.03)"};
                border: 1px solid {"rgba(255, 255, 255, 0.08)" if mode == "Dark" else "rgba(0, 0, 0, 0.08)"};
                border-radius: 10px;
            }}
            QFrame#QuickSubCard:hover {{
                background-color: {"rgba(255, 255, 255, 0.075)" if mode == "Dark" else "rgba(0, 0, 0, 0.055)"};
                border: 1px solid {"rgba(255, 255, 255, 0.16)" if mode == "Dark" else "rgba(0, 0, 0, 0.15)"};
            }}
            QFrame#QuickSubCardIcon {{
                background-color: {"rgba(255, 255, 255, 0.06)" if mode == "Dark" else "rgba(0, 0, 0, 0.04)"};
                border: 1px solid {"rgba(255, 255, 255, 0.08)" if mode == "Dark" else "rgba(0, 0, 0, 0.08)"};
                border-radius: 8px;
            }}
            QPushButton#QuickActionBtn {{
                background-color: {"rgba(255, 255, 255, 0.08)" if mode == "Dark" else "rgba(0, 0, 0, 0.05)"};
                color: {"#ffffff" if mode == "Dark" else "#1a1c22"};
                border: 1px solid {"rgba(255, 255, 255, 0.14)" if mode == "Dark" else "rgba(0, 0, 0, 0.12)"};
                border-radius: 7px;
                padding: 5px 14px;
                font-size: 12px;
                font-weight: 600;
            }}
            QPushButton#QuickActionBtn:hover {{
                background-color: {hex_to_rgba(accent, 0.25) if mode == "Dark" else hex_to_rgba(accent, 0.15)};
                color: {"#ffffff" if mode == "Dark" else accent};
                border: 1px solid {accent};
            }}
            QPushButton#QuickActionBtn:pressed {{
                background-color: {accent};
                color: #ffffff;
            }}
            QPushButton#SidebarHomeButton {{
                background-color: {hex_to_rgba(accent, 0.22) if mode == "Dark" else hex_to_rgba(accent, 0.14)};
                color: {"#ffffff" if mode == "Dark" else "#111111"};
                border: 1.5px solid {hex_to_rgba(accent, 0.50)};
                border-radius: 10px;
                padding-left: 14px;
                text-align: left;
                font-size: 13px;
                font-weight: bold;
            }}
            QPushButton#SidebarHomeButton:hover {{
                background-color: {hex_to_rgba(accent, 0.35) if mode == "Dark" else hex_to_rgba(accent, 0.24)};
                border: 1.5px solid {accent};
            }}
            QPushButton#SidebarHomeButton:pressed {{
                background-color: {hex_to_rgba(accent, 0.48) if mode == "Dark" else hex_to_rgba(accent, 0.38)};
            }}
            QLabel#ModeValueLabel {{
                color: {accent};
                font-weight: bold;
                font-size: 12px;
                background: transparent;
                border: none;
            }}
            QComboBox#CleanModeCombo {{
                background: transparent;
                border: none;
                padding: 0px;
                margin: 0px;
                font-size: 13px;
                font-weight: bold;
                color: {accent};
            }}
            QComboBox#CleanModeCombo::drop-down {{
                border: none;
                width: 14px;
                background: transparent;
            }}
            QComboBox#CleanModeCombo::down-arrow {{
                image: url("{arrow_path}");
                width: 10px;
                height: 10px;
            }}
            QComboBox#CleanModeCombo QAbstractItemView {{
                background-color: {input_bg};
                color: {input_text};
                border: 1px solid {input_border};
                selection-background-color: {accent};
                selection-color: white;
                border-radius: {c.RADIUS_INPUT}px;
                padding: 4px;
                outline: none;
            }}

            /* Floating-style Launch Action Dropdown Card */
            QFrame#LaunchComboCard {{
                border-radius: 10px;
                border: 1px solid {hex_to_rgba(input_border, 0.55)};
                background-color: {hex_to_rgba(input_bg, 0.70)};
            }}
            QFrame#LaunchComboCard:hover {{
                border: 1px solid {hex_to_rgba(accent, 0.85)};
                background-color: {hex_to_rgba(input_bg, 0.95)};
            }}
            QComboBox#LaunchSubCombo {{
                background: transparent;
                border: none;
                padding: 0px;
                margin: 0px;
                font-size: 13px;
                font-weight: bold;
                color: {text};
            }}
            QComboBox#LaunchSubCombo::drop-down {{
                border: none;
                width: 14px;
                background: transparent;
            }}
            QComboBox#LaunchSubCombo::down-arrow {{
                image: url("{arrow_path}");
                width: 10px;
                height: 10px;
            }}
            QComboBox#LaunchSubCombo QAbstractItemView {{
                background-color: {input_bg};
                color: {input_text};
                border: 1px solid {input_border};
                selection-background-color: {accent};
                selection-color: white;
                border-radius: {c.RADIUS_INPUT}px;
                padding: 4px;
                outline: none;
            }}

            #PlayTab QFrame#GroupFrame, #PlayTab QFrame#VersionCard, #PlayTab QFrame#VersionContainerCard, #PlayTab QFrame#LaunchControlCard, #PlayTab QFrame#RightTopCard, #PlayTab QFrame#RightBottomCard, #AboutTab QFrame#GroupFrame {{
                background-color: {frame_bg_opaque};
            }}

            #SettingsTab, #LogsTab {{
                background-color: {bg};
            }}
            #PlayTab, #ToolsTab, #AboutTab {{
                background-color: transparent;
            }}
            #SettingsTab QStackedWidget, #SettingsTab QStackedWidget > QWidget {{
                background-color: {bg};
            }}

            #ToolsTab QFrame#GroupFrame, #ToolsTab QFrame#ToolCard,
            #SettingsTab QFrame#GroupFrame {{
                background-color: {frame_bg_transparent};
            }}

            #ToolsTab QFrame#ToolCard {{
                background-color: {tool_card_bg};
            }}

            QScrollArea#GroupFrame {{
                background-color: transparent;
                border: none;
            }}
            QScrollArea > QWidget > QWidget#SettingsPageContent {{
                background-color: {bg};
            }}
            #PlayTab QScrollArea > QWidget > QWidget#VersionList,
            #ToolsTab QScrollArea > QWidget > QWidget#ScrollContent {{
                {scroll_content_bg}
            }}
            #AboutTab QScrollArea {{
                background-color: transparent;
            }}
            #AboutTab QScrollArea > QWidget > QWidget#ScrollContent {{
                background-color: transparent;
            }}
            #SettingsTab QScrollArea {{
                background-color: {bg};
            }}
            #ToolsTab QFrame#ToolCard:hover,
            #ToolsTab QFrame#GroupFrame:hover {{
                border: 1px solid {tool_card_hover_border};
            }}
            #ToolsTab QFrame#ToolCard:hover {{
                background-color: {tool_card_hover_bg};
                border: 1px solid {accent};
            }}
            QLabel#HeaderLabel {{
                color: {accent};
                font-size: 18px;
                font-weight: bold;
                background: transparent;
                margin-bottom: 5px;
            }}
            QLabel#FloatingLabel {{
                background-color: {floating_label_bg};
                color: {text};
                padding: 5px 15px;
                border-radius: 6px;
                border: {floating_label_border};
                qproperty-alignment: 'AlignCenter';
            }}
            QLabel#IndicatorPill {{
                background-color: {pill_bg};
                color: {pill_text};
                padding: 5px 14px;
                border-radius: 14px;
                border: {pill_border};
                font-weight: bold;
                font-size: 12px;
                qproperty-alignment: 'AlignCenter';
            }}
            QSlider:horizontal {{
                min-height: 24px;
            }}
            QSlider::groove:horizontal {{
                background: {"#3e3e4c" if mode == "Dark" else "#d0d5dd"};
                height: 6px;
                border-radius: 3px;
                margin: 2px 0;
            }}
            QSlider::handle:horizontal {{
                background: {accent};
                border: 2px solid {"#ffffff" if mode == "Dark" else "#ffffff"};
                width: 16px;
                height: 16px;
                margin: -5px 0;
                border-radius: 8px;
            }}
            QSlider::handle:horizontal:hover {{
                background: {adjust_color(accent, 25)};
            }}
            QSlider::sub-page:horizontal {{
                background: {accent};
                border-radius: 3px;
            }}
            QComboBox::item:selected {{
                background-color: {accent};
                color: white;
            }}
            /* Sleek modern scrollbars */
            QScrollBar:vertical {{
                background: transparent;
                width: 11px;
                margin: 2px 0px 2px 0px;
                border-radius: 5px;
            }}
            QScrollBar::handle:vertical {{
                background: {hex_to_rgba(accent, 0.65)};
                min-height: 28px;
                border-radius: 5px;
            }}
            QScrollBar::handle:vertical:hover {{
                background: {accent};
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
                height: 0px;
            }}
            QScrollBar::horizontal {{
                background: transparent;
                height: 8px;
                margin: 0px 2px 0px 2px;
                border-radius: 4px;
            }}
            QScrollBar::handle:horizontal {{
                background: {hex_to_rgba(accent, 0.65)};
                min-width: 24px;
                border-radius: 4px;
            }}
            QScrollBar::handle:horizontal:hover {{
                background: {accent};
            }}
            QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
                width: 0px;
            }}
            /* ── Settings sidebar ── */
            QFrame#SettingsSidebar {{
                background-color: {hex_to_rgba(frame_bg_base, 0.55)};
                border-right: 1px solid {hex_to_rgba(input_border, 0.35)};
                border-top-left-radius: {c.CORNER_RADIUS}px;
                border-bottom-left-radius: {c.CORNER_RADIUS}px;
            }}
            QPushButton#SidebarButton {{
                background: transparent;
                color: {"#333333" if mode == "Light" else "#cccccc"};
                border: none;
                border-radius: 6px;
                padding: 10px 14px;
                font-size: 13px;
                font-weight: bold;
                text-align: left;
                min-width: 35px;
                min-height: 42px;
                margin: 2px 4px;
            }}
            QPushButton#SidebarButton:hover {{
                background: {hex_to_rgba(accent, 0.12)};
                color: {"#000000" if mode == "Light" else "white"};
            }}
            QPushButton#SidebarButton:disabled {{
                background: transparent;
                color: {"#9a9aa0" if mode == "Light" else "#666666"};
            }}
            QPushButton#SidebarButton[active="true"] {{
                background: {hex_to_rgba(accent, 0.20)};
                color: {accent};
                border-left: 4px solid {accent};
                border-radius: 4px;
            }}
            QPushButton#SidebarToggle {{
                background: transparent;
                color: {"#333333" if mode == "Light" else "#cccccc"};
                border: none;
                border-radius: 6px;
                font-size: 16px;
                font-weight: bold;
                min-height: 38px;
                margin: 2px 4px;
            }}
            QPushButton#SidebarToggle:hover {{
                background: {hex_to_rgba(accent, 0.12)};
                color: {"#000000" if mode == "Light" else "white"};
            }}
            QPushButton#SidebarToggle:disabled {{
                background: transparent;
                color: {"#9a9aa0" if mode == "Light" else "#666666"};
            }}
            /* ── QGroupBox in Settings ── */
            #SettingsTab QGroupBox {{
                border: 1px solid {hex_to_rgba(input_border, 0.35)};
                border-radius: 8px;
                margin-top: 1.5ex;
                padding: 18px 12px 12px 12px;
                background-color: {frame_bg_transparent};
            }}
            #SettingsTab QGroupBox::title {{
                subcontrol-origin: margin;
                subcontrol-position: top left;
                padding: 0 8px;
                color: {text};
                font-weight: bold;
            }}
            #SettingsTab QGroupBox:hover {{
                border: 1px solid {accent};
            }}
            /* ── Settings footer bar ── */
            QFrame#SettingsFooterBar {{
                background-color: {frame_bg_opaque};
                border-top: 1px solid {hex_to_rgba(input_border, 0.4)};
            }}
            /* Generic scroll areas remain transparent */
            QScrollArea, QScrollArea > QWidget {{
                background: transparent;
                border: none;
            }}
            /* ── Modern Fallback QFileDialog Styling ── */
            QFileDialog {{
                background-color: {bg};
                color: {text};
            }}
            QFileDialog QTreeView, QFileDialog QListView, QFileDialog QTableView {{
                background-color: {input_bg};
                color: {text};
                border: 1px solid {hex_to_rgba(input_border, 0.5)};
                border-radius: 8px;
                padding: 4px;
                outline: none;
            }}
            QFileDialog QTreeView::item, QFileDialog QListView::item {{
                padding: 4px 6px;
                border-radius: 4px;
            }}
            QFileDialog QTreeView::item:hover, QFileDialog QListView::item:hover {{
                background-color: {hex_to_rgba(accent, 0.20)};
            }}
            QFileDialog QTreeView::item:selected, QFileDialog QListView::item:selected {{
                background-color: {accent};
                color: #ffffff;
            }}
            QFileDialog QHeaderView, QFileDialog QHeaderView::section, QFileDialog QTableCornerButton::section {{
                background-color: {frame_bg_opaque};
                color: {text};
                padding: 5px 8px;
                border: none;
                border-right: 1px solid {hex_to_rgba(input_border, 0.3)};
                border-bottom: 1px solid {hex_to_rgba(input_border, 0.3)};
                font-weight: bold;
                font-size: 11px;
            }}
            QFileDialog QToolButton {{
                background-color: {hex_to_rgba(frame_bg_base, 0.6)};
                color: {text};
                border: 1px solid {hex_to_rgba(input_border, 0.4)};
                border-radius: 6px;
                padding: 4px;
                margin: 2px;
            }}
            QFileDialog QToolButton:hover {{
                background-color: {hex_to_rgba(accent, 0.3)};
                border: 1px solid {accent};
            }}
            QFileDialog QToolButton:pressed {{
                background-color: {hex_to_rgba(accent, 0.5)};
            }}
            QFileDialog QSplitter::handle {{
                background-color: {hex_to_rgba(input_border, 0.3)};
            }}
        """
        try:
            QApplication.instance().setStyleSheet(qss)
            palette = QApplication.instance().palette()
            if mode == "Dark":
                palette.setColor(QPalette.ToolTipBase, QColor("#181a1f"))
                palette.setColor(QPalette.ToolTipText, QColor("#ffffff"))
            else:
                palette.setColor(QPalette.ToolTipBase, QColor("#ffffff"))
                palette.setColor(QPalette.ToolTipText, QColor("#18191c"))
            QApplication.instance().setPalette(palette)
        except Exception as e:
            logger.warning(f"Failed to apply global stylesheet: {e}")

        if getattr(self.settings_tab, "_refresh_per_widget_styles", None):
            self.settings_tab._refresh_per_widget_styles()

        if hasattr(self, "play_tab") and hasattr(self.play_tab, "update_theme_styles"):
            self.play_tab.update_theme_styles()
        if hasattr(self, "tools_tab") and hasattr(self.tools_tab, "update_theme_styles"):
            self.tools_tab.update_theme_styles()
        if getattr(self.about_tab, "update_theme_styles", None):
            self.about_tab.update_theme_styles()
        if getattr(self.logs_tab, "update_theme_styles", None):
            self.logs_tab.update_theme_styles()

        from src.core.install_ops import refresh_version_cards_theme
        try:
            refresh_version_cards_theme(self)
        except Exception:
            pass

        # Apply drop shadow to all card-type frames
        shadow_color = QColor(0, 0, 0, 60) if mode == "Dark" else QColor(0, 0, 0, 30)
        for frame in self.findChildren(QFrame):
            if frame.objectName() in ("GroupFrame", "ToolCard", "VersionCard", "VersionContainerCard", "LaunchControlCard", "RightTopCard", "RightBottomCard"):
                existing = frame.graphicsEffect()
                if existing is None:
                    shadow = QGraphicsDropShadowEffect()
                    shadow.setBlurRadius(12)
                    shadow.setOffset(0, 2)
                    shadow.setColor(shadow_color)
                    frame.setGraphicsEffect(shadow)

        self.update_top_profile_badge()

    def open_profile_manager(self):
        """Open the profile manager dialog."""
        from src.gui.profile_manager_dialog import ProfileManagerDialog
        dialog = ProfileManagerDialog(self, self)
        dialog.exec()

    def update_top_profile_badge(self):
        """Trigger repaint of AnimatedTabBar to update profile indicator."""
        if hasattr(self, "tab_widget") and self.tab_widget and self.tab_widget.tabBar():
            self.tab_widget.tabBar().update()

    def _apply_debounced_personalization(self):
        self.apply_theme_settings()

    def update_floating_labels(self):
        """Hide or show floating status labels based on their text content."""
        # In PySide6, we can iterate over widgets to hide empty FloatingLabels
        for widget in self.findChildren(QLabel, "FloatingLabel") + self.findChildren(QLabel, "IndicatorPill"):
            text = widget.text().strip()
            # If it's a profile or install label, it might have icons/prefixes
            if not text or text in ["●", "👤", "● Searching...", "● Buscando..."]:
                if "Searching" not in text and "Buscando" not in text:
                    widget.hide()
                else:
                    widget.show()
            else:
                widget.show()

    def retranslate_all(self):
        self.setWindowTitle(c.t("UI_TITLE_VERSION"))
        self.tab_widget.setTabText(0, c.t("UI_TAB_PLAY"))
        self.tab_widget.setTabText(1, c.t("UI_TAB_TOOLS"))
        self.tab_widget.setTabText(2, c.t("UI_TAB_SETTINGS"))
        self.tab_widget.setTabText(3, c.t("UI_TAB_ABOUT"))
        self.tab_widget.setTabText(4, c.t("UI_TAB_LOGS"))
        for tab in (self.play_tab, self.tools_tab, self.settings_tab, self.about_tab, self.logs_tab):
            if hasattr(tab, "retranslate_ui"):
                tab.retranslate_ui()
        if hasattr(self, "_tray_show_act") and hasattr(self, "_tray_quit_act"):
            self._tray_show_act.setText(c.t("UI_TRAY_SHOW"))
            self._tray_quit_act.setText(c.t("UI_TRAY_QUIT"))
        self.update_floating_labels()
        self.update_top_profile_badge()

    def show_info(self, title, msg):
        """Show an information dialog with the given title and message."""
        messagebox.showinfo(self, title, msg)

    # Tool openers
    def install_apk_dialog(self):
        """Switch to the embedded installation view in the play tab sidebar."""
        self.tab_widget.setCurrentIndex(0)
        self.play_tab.show_install_view()
    def open_skin_tool(self):
        """Open the skin pack creator tool."""
        SkinPackTool(self).exec()
    def open_migration_tool(self):
        """Open the data migration tool dialog."""
        try: MigrationWizard(self).exec()
        except Exception as e: messagebox.showerror(self, c.t("UI_ERROR_TITLE"), f"Error: {e}")
    def open_game_config_tool(self):
        """Open the Minecraft game options editor dialog."""
        try: GameConfigDialog(self).exec()
        except Exception as e: messagebox.showerror(self, c.t("UI_ERROR_TITLE"), f"Error: {e}")
    def open_addon_manager(self):
        """Open the addon (worlds, resource packs, behavior packs) manager dialog."""
        try: AddonManagerDialog(self).exec()
        except Exception as e: messagebox.showerror(self, c.t("UI_ERROR_TITLE"), f"Error: {e}")

    def open_version_manager(self, version=None):
        """Open the version manager dialog for renaming, customizing, and shortcuts."""
        from src.gui.version_manager_dialog import SleekVersionEditDialog
        try:
            SleekVersionEditDialog(self, target_version=version).exec()
        except Exception as e:
            messagebox.showerror(self, c.t("UI_ERROR_TITLE"), f"Error: {e}")

    def sync_gamemode_ui(self, value):
        """Synchronize the gamemode toggle between Play and Settings tabs."""
        self.config_manager.set(c.CONFIG_KEY_GAMEMODE_ENABLED, value)
        if hasattr(self.play_tab, "check_gamemode"):
            self.play_tab.check_gamemode.blockSignals(True)
            self.play_tab.check_gamemode.setChecked(value)
            self.play_tab.check_gamemode.blockSignals(False)
        if hasattr(self.settings_tab, "checks"):
            cb = self.settings_tab.checks.get(c.CONFIG_KEY_GAMEMODE_ENABLED)
            if cb:
                cb.blockSignals(True)
                cb.setChecked(value)
                cb.blockSignals(False)

    def sync_discord_rpc_ui(self, value):
        """Synchronize the Discord RPC toggle between Play and Settings tabs."""
        self.config_manager.set(c.CONFIG_KEY_DISCORD_RPC_ENABLED, value)
        self._sync_discord_play(value)
        self._sync_discord_settings(value)
        if value:
            self._discord_rpc.start()
            self._discord_rpc.set_idle()
        else:
            self._discord_rpc.stop()

    def _sync_discord_play(self, value):
        if hasattr(self.play_tab, "check_discord"):
            blocked = self.play_tab.check_discord.blockSignals(True)
            self.play_tab.check_discord.setChecked(value)
            self.play_tab.check_discord.blockSignals(blocked)

    def _sync_discord_settings(self, value):
        if hasattr(self.settings_tab, "check_discord_rpc"):
            blocked = self.settings_tab.check_discord_rpc.blockSignals(True)
            self.settings_tab.check_discord_rpc.setChecked(value)
            self.settings_tab.check_discord_rpc.blockSignals(blocked)

    def sync_launch_action_ui(self, action_key):
        """Synchronize the launch-action combo between Play and Settings tabs."""
        self.config_manager.set(c.CONFIG_KEY_LAUNCH_ACTION, action_key)
        for tab in (self.play_tab, self.settings_tab):
            if tab is None:
                continue
            if hasattr(tab, "box_launch_action") and hasattr(tab.box_launch_action, "setCurrentAction"):
                tab.box_launch_action.setCurrentAction(action_key)
            elif hasattr(tab, "combo_launch_action"):
                blocked = tab.combo_launch_action.blockSignals(True)
                if hasattr(tab.combo_launch_action, "setCurrentAction"):
                    tab.combo_launch_action.setCurrentAction(action_key)
                elif hasattr(tab.combo_launch_action, "findData"):
                    idx = tab.combo_launch_action.findData(action_key)
                    if idx >= 0:
                        tab.combo_launch_action.setCurrentIndex(idx)
                tab.combo_launch_action.blockSignals(blocked)

    def _setup_tray_icon(self):
        self._tray_icon = QSystemTrayIcon(self)
        self._tray_icon.setIcon(self.windowIcon())
        self._tray_icon.setToolTip(c.t("UI_TITLE_VERSION"))
        self._tray_menu = QMenu()
        self._tray_show_act = QAction(c.t("UI_TRAY_SHOW"), self)
        self._tray_show_act.triggered.connect(self.show)
        self._tray_quit_act = QAction(c.t("UI_TRAY_QUIT"), self)
        self._tray_quit_act.triggered.connect(self.close)
        self._tray_menu.addAction(self._tray_show_act)
        self._tray_menu.addAction(self._tray_quit_act)
        self._tray_icon.setContextMenu(self._tray_menu)
        self._tray_icon.activated.connect(self._on_tray_activated)
        self._style_tray_menu()

    def _style_tray_menu(self):
        """Style the tray context menu with the same palette as the main window."""
        menu = getattr(self, "_tray_menu", None)
        if menu is None:
            return
        accent = getattr(self, "current_accent_color", "#1f6aa5")
        if getattr(self, "is_dark_mode", True):
            bg = blend_colors("#171717", accent, 0.065)
            text = "#dedede"
            hover = hex_to_rgba(accent, 0.28)
            border = blend_colors("#303030", accent, 0.12)
        else:
            bg = blend_colors("#ffffff", accent, 0.04)
            text = "#212121"
            hover = hex_to_rgba(accent, 0.18)
            border = blend_colors("#d5d9e0", accent, 0.10)
        menu.setStyleSheet(f"""
            QMenu {{
                background-color: {bg};
                color: {text};
                border: 1px solid {border};
                border-radius: 8px;
                padding: 4px;
            }}
            QMenu::item {{
                padding: 6px 22px;
                border-radius: 6px;
            }}
            QMenu::item:selected {{
                background-color: {hover};
            }}
            QMenu::separator {{
                height: 1px;
                background-color: {border};
                margin: 4px 8px;
            }}
        """)

    def _on_tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self.show()
            self.activateWindow()
            self.raise_()

    def hide_to_tray(self):
        self._tray_icon.show()
        self.hide()
        self._game_monitor.start()

    def on_game_launched(self):
        self._game_monitor.start()
        self._set_persistent_game_indicator(True)
        if hasattr(self.play_tab, "set_game_status"):
            self.play_tab.set_game_status(True)

    def _set_persistent_game_indicator(self, running):
        """Global badge suppressed in favor of dedicated PlayTab status card."""
        if hasattr(self, "game_status_label") and self.game_status_label:
            self.game_status_label.hide()

    def _log_game_exit(self, pid, returncode, duration):
        """Record how and when the game process ended."""
        import signal
        dur = f"{duration:.1f}s" if duration is not None else "unknown"
        if returncode < 0:
            sig_num = -returncode
            try:
                sig_name = signal.Signals(sig_num).name
            except ValueError:
                sig_name = str(sig_num)
            logger.warning(
                "Minecraft process exited (PID: %s, signal: %s/%s, duration: %s)",
                pid, sig_num, sig_name, dur,
            )
        elif returncode == 0:
            logger.info(
                "Minecraft process exited (PID: %s, code: 0, duration: %s)", pid, dur,
            )
        else:
            logger.warning(
                "Minecraft process exited (PID: %s, code: %s, duration: %s)",
                pid, returncode, dur,
            )

    def _check_game_process(self):
        if self._game_process is None:
            self._game_monitor.stop()
            return
        rc = self._game_process.poll()
        if rc is not None:
            proc = self._game_process
            pid = getattr(proc, "pid", None) or getattr(self, "_game_pid", None)
            started = getattr(self, "_game_started_at", None)
            duration = (time.monotonic() - started) if started is not None else None
            self._game_process = None
            self._game_started_at = None
            self._game_monitor.stop()
            if hasattr(self, "_log_game_exit"):
                self._log_game_exit(pid, rc, duration)
            else:
                CianovaLauncherApp._log_game_exit(self, pid, rc, duration)
            if hasattr(self, '_tray_icon') and self._tray_icon and self.isHidden():
                self._tray_icon.hide()
                self.show()
                self.activateWindow()
                self.raise_()
            if hasattr(self.play_tab, "set_game_status"):
                self.play_tab.set_game_status(False)
            self._set_persistent_game_indicator(False)
            # Reset Discord presence when game ends
            if hasattr(self, '_discord_rpc') and self._discord_rpc:
                self._discord_rpc.set_idle()

    def manage_desktop_shortcut(self):
        """Open the version manager to manage desktop shortcuts."""
        self.open_version_manager()

    def closeEvent(self, event):
        self._game_monitor.stop()
        self.config_manager.flush()
        if self._tray_icon:
            self._tray_icon.hide()
        if hasattr(self, '_discord_rpc') and self._discord_rpc:
            self._discord_rpc.stop()

        # Stop background worker threads cleanly
        workers = []
        if hasattr(self, '_update_checker') and self._update_checker:
            t = getattr(self._update_checker, '_thread', None)
            if t and isinstance(t, QThread) and t.isRunning():
                workers.append(t)
        for attr in ('_drm_update_worker', '_drm_worker', '_launcher_update_worker'):
            w = getattr(self, attr, None)
            if w and isinstance(w, QThread) and w.isRunning():
                workers.append(w)
        if hasattr(self, 'play_tab') and self.play_tab:
            for subview_name in ['view_screenshots', 'view_worlds', 'view_packs', 'view_mods']:
                subview = getattr(self.play_tab, subview_name, None)
                if subview:
                    for attr in ['_scan_worker', '_world_scan_worker', '_pack_scan_worker', '_worker']:
                        w = getattr(subview, attr, None)
                        if w and isinstance(w, QThread) and w.isRunning():
                            workers.append(w)
        # Installer view (fetched at startup: versions + warnings) and the
        # async google-session checker — parentless QThreads; without waiting
        # they crash with "QThread: Destroyed while thread is still running"
        # on exit.
        installer = getattr(self.play_tab, 'installer_widget', None) if hasattr(self, 'play_tab') else None
        if installer:
            for attr in ['fetcher', '_warnings_fetcher', '_warnings_worker', '_session_worker', '_fetch_worker']:
                w = getattr(installer, attr, None)
                if w and isinstance(w, QThread) and w.isRunning():
                    workers.append(w)

        # News: index fetch + carousel image downloads.
        news_worker = getattr(self, "_news_worker", None)
        if news_worker and isinstance(news_worker, QThread) and news_worker.isRunning():
            workers.append(news_worker)
        news_card = getattr(getattr(self, "play_tab", None), "card_right_top", None)
        if news_card is not None and hasattr(news_card, "stop_workers"):
            news_card.stop_workers()
        for w in workers:
            try:
                w.requestInterruption()
                w.quit()
                w.wait(200)
            except Exception:
                pass

        super().closeEvent(event)

    def check_version_update(self):
        """Compare stored version with current launcher version and show changelog on update.
        Also schedules a remote update check if enough time has passed."""
        config_ver = self.config.get(c.CONFIG_KEY_VERSION, "0.0.0")
        current_ver = c.VERSION_LAUNCHER

        try:
            cv_tuple = version_tuple(config_ver)
            rv_tuple = version_tuple(current_ver)

            if rv_tuple > cv_tuple:
                logger.info(f"Update detected: {config_ver} -> {current_ver}")
                self.show_update_changelog(current_ver)
            elif rv_tuple < cv_tuple:
                # Dev builds report 0.0.0-dev; a downgrade warning there would be
                # noise (0.0.0-dev < any stored release) and is not actionable.
                if current_ver.endswith("-dev"):
                    logger.info(f"Dev build {current_ver} ignores downgrade from {config_ver}")
                else:
                    logger.warning(f"Downgrade detected: {config_ver} -> {current_ver}")
                    messagebox.showwarning(self, c.t("UI_DOWNGRADE_WARNING_TITLE"),
                                         c.t("UI_DOWNGRADE_WARNING_MSG", old=config_ver))

            self.config_manager.set(c.CONFIG_KEY_VERSION, current_ver)
        except Exception as e:
            logger.error(f"Error comparing versions: {e}")

        QTimer.singleShot(3000, self._check_remote_update)

        # Re-check while the app stays open: the timer only fires the network
        # request when UPDATE_CHECK_INTERVAL has actually elapsed.
        if not getattr(self, "_update_poll_timer", None):
            self._update_poll_timer = QTimer(self)
            self._update_poll_timer.setInterval(30 * 60 * 1000)
            self._update_poll_timer.timeout.connect(self._check_remote_update)
            if self.isVisible():
                self._update_poll_timer.start()

        # News: first fetch after the update check, then poll every 30 min
        # (the 6 h interval is enforced inside _check_news).
        QTimer.singleShot(4500, self._check_news)
        if not getattr(self, "_news_poll_timer", None):
            self._news_poll_timer = QTimer(self)
            self._news_poll_timer.setInterval(30 * 60 * 1000)
            self._news_poll_timer.timeout.connect(self._check_news)
            if self.isVisible():
                self._news_poll_timer.start()

        # DRM mod update check (runs in a worker thread, never blocks the UI).
        QTimer.singleShot(5500, self._check_drm_mod_update)

    def _check_remote_update(self):
        """Fetch version.json from GitHub Pages and notify if a newer version exists."""
        if is_dev_build(c.VERSION_LAUNCHER):
            # A local/dev build (0.0.0-dev) sorts below every release, so the
            # remote check would always report an update. Skip it entirely.
            logger.debug("Build de desarrollo: se omite la comprobación remota de actualizaciones.")
            return

        last_check = self.config.get(c.CONFIG_KEY_UPDATE_LAST_CHECK, 0)
        ignored = self.config.get(c.CONFIG_KEY_UPDATE_IGNORE, "")
        now = int(time.time())

        if now - last_check < c.UPDATE_CHECK_INTERVAL:
            return

        # Reuse a single checker: creating one per check leaked QObjects.
        if getattr(self, "_update_checker", None) is None:
            self._update_checker = UpdateChecker(self)
        self._update_checker.check(on_result=lambda ok, ver, hf, err: self._on_remote_check(ok, ver, hf, ignored, err))

        self.config_manager.set(c.CONFIG_KEY_UPDATE_LAST_CHECK, now)

    def _on_remote_check(self, available, remote_ver, hotfix, ignored, error=""):
        """Handle the remote check result. Show the update and/or hotfix dialog.

        A hotfix is a re-release of the same version (same version string) that
        must reach users even though their version number already matches.
        """
        if is_retryable_update_error(error):
            # The manifest was not evaluated (offline, DNS, timeout, bad JSON):
            # allow the next 30-minute poll (or next start) to retry.
            logger.warning(f"Comprobación de actualización fallida: {error}")
            self.config_manager.set(c.CONFIG_KEY_UPDATE_LAST_CHECK, 0)

        if hotfix:
            self._handle_hotfix(hotfix, remote_ver or c.VERSION_LAUNCHER)

        if available and remote_ver != ignored:
            dialog = messagebox.CustomDialog(
                self, c.t("UI_INFO_TITLE"),
                c.t("UI_UPDATE_AVAILABLE", version=remote_ver),
                options=[c.t("UI_HOTFIX_UPDATE"), c.t("UI_BUTTON_CLOSE")])
            dialog.exec()
            if dialog.result_value == c.t("UI_HOTFIX_UPDATE"):
                self._start_self_update(remote_ver)

    def _open_update_page(self):
        """Open the official download page (fallback for Flatpak/dev/errors)."""
        QDesktopServices.openUrl(QUrl(c.UPDATE_PAGE_URL))

    def _start_self_update(self, target_version):
        """Download and apply the update in place for Portable/AppImage.

        Flatpak and development builds keep using the official download page.
        """
        from src.core import self_update
        from src.gui.progress_dialog import ProgressDialog

        kind = self_update.detect_install_kind()
        if kind not in ("portable", "appimage"):
            self._open_update_page()
            return

        worker = getattr(self, "_launcher_update_worker", None)
        if worker is not None and isinstance(worker, QThread) and worker.isRunning():
            return

        try:
            version = self_update.normalize_version(target_version)
            url = self_update.build_asset_url(version, kind)
        except self_update.UpdateError as exc:
            logger.warning(f"No se pudo iniciar la actualización automática: {exc}")
            self._open_update_page()
            return

        logger.info(f"Iniciando actualización automática a v{version} ({kind}): {url}")

        dialog = ProgressDialog(
            self,
            c.t("UI_UPDATER_TITLE"),
            c.t("UI_UPDATER_DOWNLOADING", version=f"v{version}"),
        )
        dialog.setModal(True)
        dialog.show()
        self._launcher_update_dialog = dialog

        worker = self_update.LauncherUpdateWorker(kind, version, url, parent=self)
        self._launcher_update_worker = worker
        worker.progress.connect(lambda received, total: dialog.set_progress(received, total))
        worker.status.connect(dialog.set_message)
        worker.prepared.connect(self._on_update_prepared)
        worker.failed.connect(self._on_update_failed)
        worker.start()

    def _close_update_dialog(self):
        dialog = getattr(self, "_launcher_update_dialog", None)
        if dialog is not None:
            try:
                dialog.close()
            except Exception:
                pass
            self._launcher_update_dialog = None

    def _release_update_worker(self):
        worker = getattr(self, "_launcher_update_worker", None)
        if worker is not None:
            try:
                worker.wait(1000)
            except Exception:
                pass
            self._launcher_update_worker = None

    def _on_update_prepared(self, plan):
        from src.core import self_update

        self._close_update_dialog()
        self._release_update_worker()
        try:
            self_update.apply_update_plan(plan)
        except Exception as exc:
            logger.error(f"No se pudo aplicar la actualización: {exc}")
            messagebox.showerror(
                self,
                c.t("UI_UPDATER_ERROR_TITLE"),
                c.t("UI_UPDATER_ERROR_MSG", error=str(exc), url=c.UPDATE_PAGE_URL),
            )
            return
        logger.info(f"Actualización {plan.version} preparada; reiniciando CianovaLauncher.")
        QTimer.singleShot(0, self._quit_for_update)

    def _quit_for_update(self):
        self.close()
        app = QApplication.instance()
        if app is not None:
            app.quit()

    def _on_update_failed(self, error):
        self._close_update_dialog()
        self._release_update_worker()
        logger.error(f"Error en la actualización automática: {error}")
        messagebox.showerror(
            self,
            c.t("UI_UPDATER_ERROR_TITLE"),
            c.t("UI_UPDATER_ERROR_MSG", error=error, url=c.UPDATE_PAGE_URL),
        )

    # ── DRM mod (mcpelauncher-updates) ─────────────────────────────────────

    def _check_drm_mod_update(self):
        """Ask GitHub for the latest DRM mod release and notify if outdated."""
        if not getattr(self, "active_path", None):
            return
        installed_tag = self.logic.get_installed_drm_version(self)
        if not installed_tag:
            return

        worker = getattr(self, "_drm_update_worker", None)
        if worker is not None and isinstance(worker, QThread) and worker.isRunning():
            return

        arch = detect_architecture()
        own_arch = self.logic.OWN_DRM_ARCH_MAP.get(arch) if arch else None
        if not own_arch:
            return

        self._drm_update_worker = DRMUpdateCheckWorker(own_arch, parent=self)
        self._drm_update_worker.result.connect(self._on_drm_update_checked)
        self._drm_update_worker.error.connect(self._on_drm_update_check_error)
        self._drm_update_worker.start()

    def _on_drm_update_check_error(self, error):
        logger.warning(f"No se pudo comprobar actualización del Mod DRM: {error}")

    def _on_drm_update_checked(self, tag, download_url):
        logger.info(f"Última versión del Mod DRM: {tag}")
        self._drm_latest_tag = tag
        self._refresh_mods_tab_drm()

        installed_tag = self.logic.get_installed_drm_version(self)
        if not installed_tag or not self.logic.is_newer_drm_version(tag, installed_tag):
            return

        if tag == self.config.get(c.CONFIG_KEY_DRM_UPDATE_IGNORE, ""):
            return

        options = [c.t("UI_DRM_UPDATE_NOW"), c.t("UI_DRM_UPDATE_LATER")]
        dialog = messagebox.CustomDialog(
            self,
            c.t("UI_DRM_UPDATE_TITLE"),
            c.t("UI_DRM_UPDATE_AVAILABLE", installed=installed_tag, latest=tag),
            icon_type="info",
            options=options,
        )
        dialog.exec()
        if dialog.result_value == options[0]:
            self.logic.install_drm_mod(
                self, on_done=self._on_drm_update_install_done, is_update=True
            )
        elif dialog.result_value == options[1]:
            self.config_manager.set(c.CONFIG_KEY_DRM_UPDATE_IGNORE, tag)

    def _on_drm_update_install_done(self):
        self._drm_latest_tag = None
        self._refresh_mods_tab_drm()
        play_tab = getattr(self, "play_tab", None)
        mods_tab = getattr(play_tab, "view_mods", None) if play_tab else None
        if mods_tab is not None and hasattr(mods_tab, "load_mods"):
            mods_tab.load_mods()

    def _refresh_mods_tab_drm(self):
        play_tab = getattr(self, "play_tab", None)
        mods_tab = getattr(play_tab, "view_mods", None) if play_tab else None
        if mods_tab is not None and hasattr(mods_tab, "update_drm_card"):
            mods_tab.update_drm_card()

    # ── News feed ──────────────────────────────────────────────────────────

    def refresh_news(self, fetch_if_needed: bool = False):
        """Re-filter the cached news and refresh the PlayTab carousel."""
        card = getattr(getattr(self, "play_tab", None), "card_right_top", None)
        if card is not None:
            card.refresh_from_service()
        if fetch_if_needed and not self.news_service.has_cached_index():
            self._check_news(force=True)

    def _check_news(self, force: bool = False):
        """Fetch the news index at most once per NEWS_CHECK_INTERVAL."""
        filter_value = self.config.get(c.CONFIG_KEY_NEWS_FILTER, "both")
        if filter_value == FILTER_NONE:
            return

        now = int(time.time())
        last_check = self.config.get(c.CONFIG_KEY_NEWS_LAST_CHECK, 0)
        if not force and now - last_check < c.NEWS_CHECK_INTERVAL:
            return

        worker = getattr(self, "_news_worker", None)
        if worker is not None and worker.isRunning():
            return

        lang = self.config.get(c.CONFIG_KEY_LANGUAGE, "en")
        self._news_worker = NewsIndexWorker(
            self.news_service,
            filter_value=filter_value,
            lang=lang,
            limit=c.NEWS_FEED_ITEMS,
            parent=self,
        )
        self._news_worker.loaded.connect(self._on_news_loaded)
        self._news_worker.failed.connect(self._on_news_failed)
        self._news_worker.start()
        self.config_manager.set(c.CONFIG_KEY_NEWS_LAST_CHECK, now)

    def _on_news_loaded(self, items):
        logger.info(f"Noticias actualizadas: {len(items)} elementos")
        self.refresh_news()

    def _on_news_failed(self, error):
        logger.warning(f"No se pudo actualizar el feed de noticias: {error}")
        self.refresh_news()

    def _handle_hotfix(self, hotfix, target_version=""):
        """Show the hotfix dialog unless its id was already acknowledged/ignored."""
        ignored_hf = self.config.get(c.CONFIG_KEY_UPDATE_IGNORE_HOTFIX, "")
        if not should_notify_hotfix(hotfix, ignored_hf):
            return

        hf_id = hotfix["id"]
        title = hotfix.get("title") or c.t("UI_HOTFIX_TITLE")
        body = hotfix.get("body") or ""
        force = bool(hotfix.get("force", False))
        logger.info("Hotfix recibido: id=%s force=%s title=%s", hf_id, force, title)
        msg = c.t("UI_HOTFIX_MSG", body=body) if body else c.t("UI_HOTFIX_MSG")

        # A forced hotfix only offers "Actualizar": it cannot be dismissed as
        # ignored, but the user still chooses when to update.
        options = [c.t("UI_HOTFIX_UPDATE")]
        if not force:
            options.append(c.t("UI_HOTFIX_IGNORE"))

        dialog = messagebox.CustomDialog(self, title, msg, icon_type="warning", options=options)
        dialog.exec()

        if dialog.result_value == c.t("UI_HOTFIX_UPDATE"):
            self._start_self_update(target_version or c.VERSION_LAUNCHER)
        elif dialog.result_value == c.t("UI_HOTFIX_IGNORE"):
            self.config_manager.set(c.CONFIG_KEY_UPDATE_IGNORE_HOTFIX, hf_id)

    def show_update_changelog(self, version):
        """Display the changelog dialog for the given version."""
        from src.gui.changelog_dialog import ChangelogDialog
        dialog = ChangelogDialog(self, version)
        dialog.exec()

    def check_drm_alert(self):
        """Warn the user if the latest installed version needs the DRM mod and it's missing."""
        if not self.active_path:
            return
        latest = self.logic.get_latest_version_needs_drm(self)
        if latest and not self.logic.check_drm_mod_installed(self):
            messagebox.showwarning(self, c.t("UI_DRM_ALERT_TITLE"),
                                  c.t("UI_DRM_ALERT_MSG", version=latest))
