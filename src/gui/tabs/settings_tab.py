from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                             QComboBox, QScrollArea, QFrame, QLineEdit, QPushButton,
                             QCheckBox, QSlider, QGridLayout, QFormLayout, QGroupBox,
                             QStackedWidget, QStyledItemDelegate, QButtonGroup, QSizePolicy,
                             QMenu, QGraphicsOpacityEffect, QGraphicsDropShadowEffect, QBoxLayout)
from PySide6.QtCore import (Qt, QSize, QRect, QRectF, QPoint, QPointF, Property,
                            QPropertyAnimation, QEasingCurve, Signal, QByteArray,
                            QParallelAnimationGroup, QEvent)
from PySide6.QtGui import (QDragEnterEvent, QDropEvent, QPainter, QColor, QPen,
                           QBrush, QPixmap, QImage, QPainterPath, QLinearGradient, QFont,
                           QFontMetrics, QAction, QMouseEvent, QIcon)
from src.utils.voxel_icons import category_icon, profile_icon, block_icon
import os
from src import constants as c
from src.core import language_manager
from src.utils.dialogs import ask_open_filename_native, ask_directory_native
from src.utils.resource_path import resource_path
from src.utils.logger import logger
from src.utils.colors import blend_colors, hex_to_rgba
from src.utils.process_utils import open_folder, open_path
from PySide6.QtSvg import QSvgRenderer


from src.gui.tabs.settings_controls import (
    LiquidGlassBottomMenu,
    LiquidGlassMenuItem,
    ModernToggle,
    NotchedModeSelector,
    SettingsHelpButton,
    SettingsSidebarCard,
    SleekComboBox,
    SleekComboBoxPopup,
    SleekComboTrigger,
    SlidingStackedWidget,
    UI_SCALE_OPTIONS,
    UnsavedChangesFloatingCard,
    _SVG_APPEARANCE,
    _SVG_GENERAL,
    _SVG_LAUNCH,
)
from src.gui.tabs.settings_cards import (
    ComicColorPanel,
    ComicColorSwatch,
    GlassCapsuleSlider,
    ImagePreviewCard,
    SettingsOptionCard,
    SettingsSectionCard,
    TopBarModeButton,
)





class SettingsTab(QWidget):
    """Settings tab with categorized sections, stacked pages, and a sticky footer bar."""

    CATEGORIES = [
        ("general", "UI_CATEGORY_GENERAL"),
        ("launch", "UI_CATEGORY_LAUNCH"),
        ("appearance", "UI_CATEGORY_APPEARANCE"),
    ]

    CATEGORY_METHODS = {
        "general": [
            "setup_language_section",
            "setup_launch_action_section",
            "setup_profiles_section",
            "setup_news_section",
            "setup_discord_section",
            "setup_restore_defaults_section",
        ],
        "launch": [
            "setup_binaries_section",
            "setup_extras_section",
        ],
        "appearance": [
            "setup_appearance_section",
            "setup_section_opacity_section",
            "setup_background_section",
            "setup_sticker_section",
        ],
    }

    _DROP_IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp")

    ICONS = {}
    SIDEBAR_EXPANDED = 236
    SIDEBAR_COLLAPSED = 236

    def __init__(self, parent, app):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.app = app
        self._pages = {}
        self._scrolls = {}
        self._cat_buttons = {}
        self._active_cat = None
        self._groups = {}
        self.checks = {}
        self._retranslate_labels = []
        self._appearance_labels = []
        self._bg_labels = []
        self._bg_val_labels = []
        self._sticker_labels = []
        self._sticker_val_labels = []
        self._clear_buttons = []
        self.lbl_binary_version = None

        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(12, 8, 12, 6)
        self.main_layout.setSpacing(6)

        # Sliding stacked widget for smooth category page transitions
        self.stack = SlidingStackedWidget(self)
        self.main_layout.addWidget(self.stack, 1)

        for key, _ in self.CATEGORIES:
            self._init_page(key)

        for cat_key, methods in self.CATEGORY_METHODS.items():
            self._set_active_page(cat_key)
            for method_name in methods:
                getattr(self, method_name)()

        # Centered Liquid Glass bottom navigation menu with project text at right
        self._menu_bar_layout = QHBoxLayout()
        self._menu_bar_layout.setContentsMargins(18, 6, 18, 8)
        self._menu_bar_layout.setSpacing(10)

        self._footer_left_spacer = QWidget(self)
        self._footer_left_spacer.setAttribute(Qt.WA_TransparentForMouseEvents)

        self.bottom_menu = LiquidGlassBottomMenu(self, app=self.app)
        self.bottom_menu.categoryChanged.connect(self._switch_category)
        self._cat_buttons = self.bottom_menu.buttons
        self._sidebar_card = self.bottom_menu

        self.lbl_footer_version = QPushButton(
            f"{c.t('UI_FOOTER_PROJECT_NAME')} - v{c.VERSION_LAUNCHER}"
        )
        self.lbl_footer_version.setObjectName("FooterVersion")
        self.lbl_footer_version.setFlat(True)
        self.lbl_footer_version.setCursor(Qt.PointingHandCursor)
        _mode = self.app.config.get(c.CONFIG_KEY_APPEARANCE, "Dark") if self.app else "Dark"
        muted = "#aaaaaa" if _mode == "Dark" else "#555555"
        self.lbl_footer_version.setStyleSheet(
            f"QPushButton#FooterVersion {{ color: {muted}; font-size: 11px; "
            f"background: transparent; border: none; text-decoration: underline; }}"
        )
        self.lbl_footer_version.setToolTip(c.t("UI_FOOTER_CHANGELOG_TOOLTIP"))
        self.lbl_footer_version.clicked.connect(self._open_changelog)

        self._menu_bar_layout.addWidget(self._footer_left_spacer, 1, Qt.AlignLeft)
        self._menu_bar_layout.addWidget(self.bottom_menu, 0, Qt.AlignCenter)
        self._menu_bar_layout.addWidget(self.lbl_footer_version, 1, Qt.AlignRight | Qt.AlignVCenter)
        self.main_layout.addLayout(self._menu_bar_layout)

        # Floating Unsaved Changes Card
        self.unsaved_card = UnsavedChangesFloatingCard(parent=self, app=self.app)
        self.unsaved_card.cancelRequested.connect(self.cancel_changes)
        self.unsaved_card.saveRequested.connect(self.confirm_save_settings)
        self.has_unsaved_changes = False

        self._set_active_page("launch")
        self.on_settings_mode_change(self.combo_settings_mode.currentText())
        self.toggle_custom_env()
        self._refresh_per_widget_styles()
        self._switch_category("general")

        # Snapshot and change signal connections
        self._connect_change_signals()
        self._saved_snapshot = self._get_current_state()
        self._is_restoring = False

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._reposition_unsaved_card()
        self._update_launch_layout_responsiveness()

    def _update_launch_layout_responsiveness(self):
        if not hasattr(self, "launch_grid") or not hasattr(self, "launch_left_widget"):
            return
        is_compact = self.width() < 870
        if getattr(self, "_launch_is_compact", None) == is_compact:
            return
        self._launch_is_compact = is_compact
        if is_compact:
            self.launch_grid.setDirection(QBoxLayout.TopToBottom)
        else:
            self.launch_grid.setDirection(QBoxLayout.LeftToRight)

    def _reposition_unsaved_card(self):
        if hasattr(self, "unsaved_card") and self.unsaved_card:
            card_w = self.unsaved_card.width()
            card_h = self.unsaved_card.height()
            x = self.width() - card_w - 24 + getattr(self.unsaved_card, "_shake_offset", 0.0)
            y = self.height() - card_h - 76 + getattr(self.unsaved_card, "_slide_y_offset", 0.0)
            self.unsaved_card.move(int(x), int(y))

    def eventFilter(self, watched, event):
        if event.type() == QEvent.Wheel:
            if isinstance(watched, (QSlider, GlassCapsuleSlider)):
                event.ignore()
                return True
        return super().eventFilter(watched, event)

    def trigger_unsaved_shake(self):
        if hasattr(self, "unsaved_card") and self.unsaved_card:
            self.unsaved_card.trigger_shake()

    def _get_current_state(self):
        state = {}
        combos = [
            "combo_lang", "combo_scale", "combo_launch_action", "combo_profile",
            "combo_settings_mode", "combo_appearance", "combo_theme",
            "combo_version_style", "combo_tools_layout", "combo_sticker_mode", "combo_sticker_corner"
        ]
        for attr in combos:
            if hasattr(self, attr):
                cb = getattr(self, attr)
                state[attr] = cb.currentData() if hasattr(cb, "currentData") and cb.currentData() is not None else cb.currentText()

        lineedits = [
            "entry_flatpak_id", "entry_custom_vars", "entry_discord_client_id",
            "entry_mc_libs", "entry_bin_folder", "entry_bg_path", "entry_sticker_content"
        ]
        for attr in lineedits:
            if hasattr(self, attr):
                le = getattr(self, attr)
                state[attr] = le.text()

        if hasattr(self, "inputs"):
            for k, (e, b, p) in self.inputs.items():
                if e:
                    state[f"input_{k}"] = e.text()

        if hasattr(self, "checks"):
            for k, cb in self.checks.items():
                if cb:
                    state[f"check_{k}"] = cb.isChecked()

        sliders = [
            "slider_icon", "slider_title", "slider_card_width", "slider_card_height",
            "slider_section_opacity", "slider_bg_x", "slider_bg_y", "slider_bg_opacity",
            "slider_bg_zoom", "slider_sticker_x", "slider_sticker_y", "slider_sticker_zoom",
            "slider_sticker_opacity"
        ]
        for attr in sliders:
            if hasattr(self, attr):
                sl = getattr(self, attr)
                state[attr] = sl.value()

        return state

    def _restore_snapshot(self, snapshot):
        if not snapshot:
            return
        combos = [
            "combo_lang", "combo_scale", "combo_launch_action", "combo_profile",
            "combo_settings_mode", "combo_appearance", "combo_theme",
            "combo_version_style", "combo_tools_layout", "combo_sticker_mode", "combo_sticker_corner"
        ]
        for attr in combos:
            if hasattr(self, attr) and attr in snapshot:
                cb = getattr(self, attr)
                val = snapshot[attr]
                idx = cb.findData(val)
                if idx >= 0:
                    cb.setCurrentIndex(idx)
                else:
                    idx = cb.findText(str(val))
                    if idx >= 0:
                        cb.setCurrentIndex(idx)

        lineedits = [
            "entry_flatpak_id", "entry_custom_vars", "entry_discord_client_id",
            "entry_mc_libs", "entry_bin_folder", "entry_bg_path", "entry_sticker_content"
        ]
        for attr in lineedits:
            if hasattr(self, attr) and attr in snapshot:
                le = getattr(self, attr)
                le.setText(str(snapshot[attr]))

        if hasattr(self, "inputs"):
            for k, (e, b, p) in self.inputs.items():
                s_key = f"input_{k}"
                if s_key in snapshot and e:
                    e.setText(str(snapshot[s_key]))

        if hasattr(self, "checks"):
            for k, cb in self.checks.items():
                s_key = f"check_{k}"
                if s_key in snapshot and cb:
                    cb.setChecked(bool(snapshot[s_key]))

        sliders = [
            "slider_icon", "slider_title", "slider_card_width", "slider_card_height",
            "slider_section_opacity", "slider_bg_x", "slider_bg_y", "slider_bg_opacity",
            "slider_bg_zoom", "slider_sticker_x", "slider_sticker_y", "slider_sticker_zoom",
            "slider_sticker_opacity"
        ]
        for attr in sliders:
            if hasattr(self, attr) and attr in snapshot:
                sl = getattr(self, attr)
                sl.setValue(int(snapshot[attr]))

        self.save_settings(silent=True)

    def _connect_change_signals(self):
        combos = [
            getattr(self, attr, None) for attr in [
                "combo_lang", "combo_scale", "combo_launch_action", "combo_profile",
                "combo_settings_mode", "combo_appearance", "combo_theme",
                "combo_version_style", "combo_tools_layout", "combo_sticker_mode", "combo_sticker_corner"
            ]
        ]
        for cb in combos:
            if cb and hasattr(cb, "currentIndexChanged"):
                cb.currentIndexChanged.connect(self._on_control_value_changed)

        lineedits = [
            getattr(self, attr, None) for attr in [
                "entry_flatpak_id", "entry_custom_vars", "entry_discord_client_id",
                "entry_mc_libs", "entry_bin_folder", "entry_bg_path", "entry_sticker_content"
            ]
        ]
        for le in lineedits:
            if le and hasattr(le, "textChanged"):
                le.textChanged.connect(self._on_control_value_changed)

        if hasattr(self, "inputs"):
            for k, (e, b, p) in self.inputs.items():
                if e and hasattr(e, "textChanged"):
                    e.textChanged.connect(self._on_control_value_changed)

        if hasattr(self, "checks"):
            for k, cb in self.checks.items():
                if cb and hasattr(cb, "stateChanged"):
                    cb.stateChanged.connect(self._on_control_value_changed)

        sliders = [
            getattr(self, attr, None) for attr in [
                "slider_icon", "slider_title", "slider_card_width", "slider_card_height",
                "slider_section_opacity", "slider_bg_x", "slider_bg_y", "slider_bg_opacity",
                "slider_bg_zoom", "slider_sticker_x", "slider_sticker_y", "slider_sticker_zoom",
                "slider_sticker_opacity"
            ]
        ]
        for sl in sliders:
            if sl:
                if hasattr(sl, "valueChanged"):
                    sl.valueChanged.connect(self._on_control_value_changed)
                sl.installEventFilter(self)

    def _on_control_value_changed(self, *args):
        if getattr(self, "_is_restoring", False):
            return
        if not hasattr(self, "_saved_snapshot"):
            return
        curr = self._get_current_state()
        dirty = (curr != self._saved_snapshot)
        self.has_unsaved_changes = dirty
        if hasattr(self, "unsaved_card") and self.unsaved_card:
            self.unsaved_card.set_visible_animated(dirty)

    def cancel_changes(self):
        self._is_restoring = True
        try:
            self._restore_snapshot(self._saved_snapshot)
        finally:
            self._is_restoring = False
        self.has_unsaved_changes = False
        if hasattr(self, "unsaved_card") and self.unsaved_card:
            self.unsaved_card.set_visible_animated(False)

    def confirm_save_settings(self):
        self.save_settings(silent=False)

    # ── Drag & drop ──────────────────────────────────────────────

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                if any(url.toLocalFile().lower().endswith(e) for e in self._DROP_IMAGE_EXTS):
                    event.acceptProposedAction()
                    return

    def dropEvent(self, event: QDropEvent):
        for url in event.mimeData().urls():
            path = url.toLocalFile()
            if any(path.lower().endswith(e) for e in self._DROP_IMAGE_EXTS):
                self.entry_bg_path.setText(path)
                return

    # ── Category infrastructure ──────────────────────────────────

    def _init_page(self, key):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setObjectName(f"SettingsCategoryPage_{key}")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        content = QWidget()
        content.setObjectName("SettingsPageContent")
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll_layout = QVBoxLayout(content)
        scroll_layout.setContentsMargins(4, 2, 8, 8)
        scroll_layout.setSpacing(12)
        scroll_layout.setAlignment(Qt.AlignTop)
        scroll.setWidget(content)
        layout.addWidget(scroll)
        self.stack.addWidget(page)
        self._pages[key] = (page, scroll_layout)
        self._scrolls[key] = scroll

    def _set_active_page(self, key):
        _, self.scroll_layout = self._pages[key]

    def _switch_category(self, key):
        page, _ = self._pages[key]
        self.stack.setCurrentWidget(page)
        scroll = self._scrolls.get(key)
        if scroll is not None:
            scroll.verticalScrollBar().setValue(0)
        self._active_cat = key
        if hasattr(self, "bottom_menu") and self.bottom_menu:
            if self.bottom_menu._active_cat != key:
                self.bottom_menu.set_active_category(key, notify=False)
        for k, btn in self._cat_buttons.items():
            active = (k == key)
            if hasattr(btn, "setChecked"):
                btn.setChecked(active)
            if hasattr(btn, "setProperty"):
                btn.setProperty("active", active)
            if hasattr(btn, "style") and callable(btn.style):
                s = btn.style()
                if hasattr(s, "unpolish"):
                    s.unpolish(btn)
                    s.polish(btn)

    def setup_sidebar(self):
        pass

    def _toggle_sidebar(self):
        pass

    def _add_tooltip_button(self, layout, title, tooltip):
        btn_info = QPushButton("?")
        btn_info.setObjectName("ToolButton")
        btn_info.setFixedSize(22, 18)
        btn_info.clicked.connect(lambda checked=False, t=title, m=tooltip: self.app.show_info(t, m))
        layout.addWidget(btn_info)

    def _open_changelog(self):
        self.app.show_update_changelog(c.VERSION_LAUNCHER)

    # ── General ──────────────────────────────────────────────────

    def setup_language_section(self):
        # ── Card 1: Idioma ──
        globe_icon_path = resource_path("assets/media/settings_icon_globe.svg")
        self.card_lang = SettingsOptionCard(
            icon_path=globe_icon_path,
            title=c.t("UI_LABEL_LANGUAGE"),
            subtitle=c.t("UI_SETTINGS_DESC_LANG"),
            app=self.app,
            parent=self
        )
        self._groups["UI_LABEL_LANGUAGE"] = self.card_lang

        self.langs_dict = language_manager.get_available_languages()
        self.combo_lang = SleekComboBox(parent=self, app=self.app)
        globe_ic = QIcon(globe_icon_path) if os.path.exists(globe_icon_path) else QIcon()
        for k, v in self.langs_dict.items():
            self.combo_lang.addItem(globe_ic, v, k)
        current_lang = self.app.config.get(c.CONFIG_KEY_LANGUAGE, "en")
        idx = self.combo_lang.findData(current_lang)
        if idx >= 0:
            self.combo_lang.setCurrentIndex(idx)
        self.combo_lang.currentTextChanged.connect(self.on_language_change)
        self.card_lang.ctrl_layout.addWidget(self.combo_lang)
        self.scroll_layout.addWidget(self.card_lang)

        # ── Card 2: Escalado de Interfaz (DPI) ──
        display_icon_path = resource_path("assets/media/settings_icon_display.svg")
        self.card_scale = SettingsOptionCard(
            icon_path=display_icon_path,
            title=c.t("UI_LABEL_UI_SCALE"),
            subtitle=c.t("UI_SETTINGS_DESC_SCALE"),
            warning_note=f"⚠️ {c.t('UI_RESTART_SCALE_MSG')}",
            app=self.app,
            parent=self
        )
        self._groups["UI_LABEL_UI_SCALE"] = self.card_scale

        self.combo_scale = SleekComboBox(parent=self, app=self.app)
        for label, val in UI_SCALE_OPTIONS:
            self.combo_scale.addItem(label, val)
        curr_scale = str(self.app.config.get(c.CONFIG_KEY_UI_SCALE, "1.0"))
        idx_s = self.combo_scale.findData(curr_scale)
        if idx_s < 0:
            # Keep an unknown/custom factor visible instead of silently showing 1.0.
            self.combo_scale.addItem(f"{curr_scale} (custom)", curr_scale)
            idx_s = self.combo_scale.count() - 1
        self.combo_scale.setCurrentIndex(idx_s)
        self.combo_scale.currentTextChanged.connect(self.on_scale_change)
        self.card_scale.ctrl_layout.addWidget(self.combo_scale)
        self.scroll_layout.addWidget(self.card_scale)

    def setup_launch_action_section(self):
        # ── Card 3: Acción al Iniciar el Juego ──
        launch_icon_path = resource_path("assets/media/settings_icon_launch.svg")
        self.card_launch_action = SettingsOptionCard(
            icon_path=launch_icon_path,
            title=c.t("UI_LAUNCH_ACTION_LABEL"),
            subtitle=c.t("UI_SETTINGS_DESC_LAUNCH_ACTION"),
            app=self.app,
            parent=self
        )
        self._groups["UI_LAUNCH_ACTION_LABEL"] = self.card_launch_action

        self.combo_launch_action = SleekComboBox(parent=self, app=self.app)
        self.combo_launch_action.addItem(c.t("UI_LAUNCH_ACTION_NONE"), c.LAUNCH_ACTION_NONE)
        self.combo_launch_action.addItem(c.t("UI_LAUNCH_ACTION_HIDE"), c.LAUNCH_ACTION_HIDE)
        self.combo_launch_action.addItem(c.t("UI_LAUNCH_ACTION_CLOSE"), c.LAUNCH_ACTION_CLOSE)
        current_action = self.app.config.get(c.CONFIG_KEY_LAUNCH_ACTION, c.LAUNCH_ACTION_NONE)
        idx = self.combo_launch_action.findData(current_action)
        if idx >= 0:
            self.combo_launch_action.setCurrentIndex(idx)
        self.combo_launch_action.currentIndexChanged.connect(
            lambda: (self.app.sync_launch_action_ui(self.combo_launch_action.currentData()),
                     self.app.config_manager.set(c.CONFIG_KEY_LAUNCH_ACTION, self.combo_launch_action.currentData()))
        )
        self.card_launch_action.ctrl_layout.addWidget(self.combo_launch_action)
        self.scroll_layout.addWidget(self.card_launch_action)

    def setup_profiles_section(self):
        # ── Card 4: Gestor de Perfiles ──
        profile_icon_path = resource_path("assets/media/settings_icon_profile.svg")
        self.card_profiles = SettingsOptionCard(
            icon_path=profile_icon_path,
            title=c.t("UI_PROFILES_MANAGER_TITLE"),
            subtitle=c.t("UI_SETTINGS_DESC_PROFILES"),
            app=self.app,
            parent=self
        )
        self._groups["UI_PROFILES_MANAGER_TITLE"] = self.card_profiles

        self.combo_profile = SleekComboBox(parent=self, app=self.app)
        self.combo_profile.setMinimumWidth(220)
        self._populate_profile_combo()
        self.combo_profile.currentTextChanged.connect(self.on_profile_change)
        self.card_profiles.ctrl_layout.addWidget(self.combo_profile)

        self.btn_manage_prof = QPushButton("⚙")
        self.btn_manage_prof.setObjectName("ToolButton")
        self.btn_manage_prof.setFixedSize(34, 34)
        self.btn_manage_prof.setCursor(Qt.PointingHandCursor)
        self.btn_manage_prof.setToolTip(c.t("UI_PROFILES_MANAGER_TITLE"))
        self.btn_manage_prof.clicked.connect(self.open_profile_manager)
        self.card_profiles.ctrl_layout.addWidget(self.btn_manage_prof)

        if not getattr(self.app, "profiles_supported", True):
            self.combo_profile.setEnabled(False)
            self.btn_manage_prof.setEnabled(False)
            self.combo_profile.setToolTip(c.t("UI_SYMLINK_NOT_SUPPORTED_MSG"))
            if self.card_profiles.lbl_subtitle:
                self.card_profiles.lbl_subtitle.setText(c.t("UI_SYMLINK_NOT_SUPPORTED_TITLE"))

        self.scroll_layout.addWidget(self.card_profiles)

    # ── Launch ────────────────────────────────────────────────────

    def setup_binaries_section(self):
        # ── Launch Page Container ──
        # Remove layout-level top-alignment constraint so the 2-column grid expands vertically
        self.scroll_layout.setAlignment(Qt.Alignment())

        # 1. Top Section Header (clean, no slogan, subtitle)
        launch_header = QFrame()
        launch_header.setObjectName("LaunchHeaderFrame")
        launch_header_layout = QHBoxLayout(launch_header)
        launch_header_layout.setContentsMargins(4, 0, 4, 8)
        launch_header_layout.setSpacing(10)

        header_text_col = QVBoxLayout()
        header_text_col.setContentsMargins(0, 0, 0, 0)
        header_text_col.setSpacing(1)

        self.lbl_launch_header_title = QLabel(c.t("UI_CATEGORY_LAUNCH"))
        self.lbl_launch_header_title.setObjectName("LaunchHeaderTitle")
        self.lbl_launch_header_title.setStyleSheet("font-size: 17px; font-weight: bold;")
        header_text_col.addWidget(self.lbl_launch_header_title)

        self.lbl_launch_header_sub = QLabel("Configura las rutas, librerías y opciones avanzadas del launcher.")
        self.lbl_launch_header_sub.setObjectName("LaunchHeaderSub")
        self.lbl_launch_header_sub.setStyleSheet("font-size: 11px;")
        header_text_col.addWidget(self.lbl_launch_header_sub)
        launch_header_layout.addLayout(header_text_col, 1)

        self.lbl_launch_slogan = None

        self.scroll_layout.addWidget(launch_header, 0)

        # 2. Responsive Layout (switches to single vertical column when window is compact)
        self.launch_grid = QBoxLayout(QBoxLayout.LeftToRight)
        self.launch_grid.setContentsMargins(0, 0, 0, 0)
        self.launch_grid.setSpacing(12)
        self.scroll_layout.addLayout(self.launch_grid, 1)

        # ── Left Column (52% width): Rutas de Binarios ──
        self.launch_left_widget = QWidget()
        self.launch_left_widget.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self.launch_left_col = QVBoxLayout(self.launch_left_widget)
        self.launch_left_col.setContentsMargins(0, 0, 0, 0)
        self.launch_left_col.setSpacing(10)
        self.launch_grid.addWidget(self.launch_left_widget, 52)

        # Card: Rutas de Binarios (stretches to fill vertical area)
        bin_paths_icon = resource_path("assets/media/settings_icon_binary_paths.svg")
        self.card_bin_paths = SettingsOptionCard(
            icon_path=bin_paths_icon,
            title=c.t("UI_LABEL_BINARY_PATHS"),
            subtitle=c.t("UI_SETTINGS_DESC_BINARY_PATHS"),
            app=self.app,
            parent=self
        )
        self.card_bin_paths.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self._groups["UI_LABEL_BINARY_PATHS"] = self.card_bin_paths

        # Mode selector integrated in card_bin_paths header (ctrl_layout)
        if not self.app.running_in_flatpak:
            mode_keys = [c.MODE_BIN_SYSTEM, c.MODE_BIN_LOCAL, c.MODE_BIN_CUSTOM, c.MODE_BIN_FLATPAK]
        else:
            mode_keys = [c.MODE_BIN_SYSTEM, c.MODE_BIN_CUSTOM, c.MODE_BIN_FLATPAK]

        self.combo_settings_mode = NotchedModeSelector(
            tab_title=c.t("UI_LABEL_BIN_MODE").rstrip(":"),
            parent=self,
            app=self.app
        )
        self.combo_settings_mode.setFixedWidth(152)
        for k in mode_keys:
            self.combo_settings_mode.addItem(c.t("UI_BIN_MODES")[k], k)
        current_mode = self.app.config.get(c.CONFIG_KEY_MODE, c.MODE_BIN_SYSTEM)
        idx = self.combo_settings_mode.findData(current_mode)
        if idx >= 0:
            self.combo_settings_mode.setCurrentIndex(idx)
        self.card_bin_paths.ctrl_layout.addWidget(self.combo_settings_mode)
        self.lbl_bin_mode_title = None

        # Flatpak ID row
        self.frame_flatpak_id = QFrame()
        fid_layout = QHBoxLayout(self.frame_flatpak_id)
        fid_layout.setContentsMargins(0, 2, 0, 2)
        fid_layout.setSpacing(8)
        self.lbl_flatpak_id = QLabel(c.t("UI_LABEL_FLATPAK_ID"))
        self.lbl_flatpak_id.setStyleSheet("font-size: 11px; font-weight: 500;")
        fid_layout.addWidget(self.lbl_flatpak_id)
        self.entry_flatpak_id = QLineEdit()
        self.entry_flatpak_id.setText(
            self.app.config.get(c.CONFIG_KEY_FLATPAK_ID, c.MCPELAUNCHER_FLATPAK_ID)
        )
        self.entry_flatpak_id.setFixedHeight(34)
        fid_layout.addWidget(self.entry_flatpak_id, 1)
        self.card_bin_paths._main_layout.addWidget(self.frame_flatpak_id)

        # Binary rows container (expands to distribute rows across available height)
        self.binary_rows_container = QWidget()
        self.binary_rows_container.setStyleSheet("background: transparent;")
        self.binary_rows_container.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        bin_rows_layout = QVBoxLayout(self.binary_rows_container)
        bin_rows_layout.setContentsMargins(0, 4, 0, 4)
        bin_rows_layout.setSpacing(6)

        self.inputs = {}
        self._binary_labels_map = {}
        self._browse_buttons = []
        self._more_buttons = []
        binary_slots_data = [
            (c.CONFIG_KEY_CLIENT, c.t("UI_LABEL_CLIENT_GAME"), c.t("UI_BIN_DESC_CLIENT")),
            (c.CONFIG_KEY_EXTRACT, c.t("UI_LABEL_EXTRACTOR_APK"), c.t("UI_BIN_DESC_EXTRACT")),
            (c.CONFIG_KEY_SIGNIN_UI, c.t("UI_LABEL_SIGNIN_UI"), c.t("UI_BIN_DESC_SIGNIN_UI")),
            (c.CONFIG_KEY_GPLAYDL, c.t("UI_LABEL_GPLAYDL"), c.t("UI_BIN_DESC_GPLAYDL")),
            (c.CONFIG_KEY_GPLAYVER, c.t("UI_LABEL_GPLAYVER"), c.t("UI_BIN_DESC_GPLAYVER")),
            (c.CONFIG_KEY_WEBVIEW, c.t("UI_LABEL_WEBVIEW_OPTIONAL"), c.t("UI_BIN_DESC_WEBVIEW")),
            (c.CONFIG_KEY_ERROR, c.t("UI_LABEL_ERROR_HANDLER_OPTIONAL"), c.t("UI_BIN_DESC_ERROR")),
            (c.CONFIG_KEY_MSA_DAEMON, c.t("UI_LABEL_MSA_DAEMON"), c.t("UI_BIN_DESC_MSA_DAEMON")),
        ]

        folder_svg = resource_path("assets/media/folder_browse_icon.svg")
        folder_ic = self._get_tinted_icon(folder_svg, 15)
        more_svg = resource_path("assets/media/settings_more_dots.svg")
        more_ic = self._get_tinted_icon(more_svg, 13)
        for key, label_text, desc_text in binary_slots_data:
            clean_title = label_text.rstrip(":")
            row_widget = QWidget()
            row_widget.setStyleSheet("background: transparent;")
            row_widget.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
            row_widget.setMinimumHeight(38)
            row_layout = QHBoxLayout(row_widget)
            row_layout.setContentsMargins(0, 3, 0, 3)
            row_layout.setSpacing(8)
            row_layout.setAlignment(Qt.AlignVCenter)

            # Left text column: title and description
            t_col = QVBoxLayout()
            t_col.setContentsMargins(0, 0, 0, 0)
            t_col.setSpacing(0)
            t_col.setAlignment(Qt.AlignVCenter)
            lbl_title = QLabel(clean_title)
            lbl_title.setObjectName("BinaryRowTitle")
            lbl_title.setStyleSheet("font-weight: 600; font-size: 11.5px;")
            lbl_desc = QLabel(desc_text)
            lbl_desc.setObjectName("BinaryRowSubtitle")
            lbl_desc.setStyleSheet("font-size: 9.5px;")
            lbl_desc.setWordWrap(True)
            t_col.addWidget(lbl_title)
            t_col.addWidget(lbl_desc)
            t_col_widget = QWidget()
            t_col_widget.setLayout(t_col)
            t_col_widget.setFixedWidth(142)
            row_layout.addWidget(t_col_widget, 0)

            # Path entry
            e = QLineEdit()
            e.setObjectName("BinaryPathEntry")
            e.setText(self.app.config[c.CONFIG_KEY_BINARY_PATHS].get(key, ""))
            e.setFixedHeight(34)
            row_layout.addWidget(e, 1)

            # Browse folder button
            b = QPushButton()
            b.setObjectName("BinaryBrowseBtn")
            b.setIcon(folder_ic)
            b.setIconSize(QSize(15, 15))
            b.setFixedSize(34, 34)
            b.setCursor(Qt.PointingHandCursor)
            b.setToolTip(f"Examinar {clean_title}")
            b.clicked.connect(lambda checked=False, k=key, ent=e: self.browse_path(k, ent))
            row_layout.addWidget(b, 0)
            self._browse_buttons.append(b)

            # More options button (...)
            b_more = QPushButton()
            b_more.setObjectName("BinaryMoreBtn")
            b_more.setIcon(more_ic)
            b_more.setIconSize(QSize(13, 13))
            b_more.setFixedSize(34, 34)
            b_more.setCursor(Qt.PointingHandCursor)
            b_more.setToolTip(f"Opciones de {clean_title}")
            b_more.clicked.connect(lambda checked=False, k=key, ent=e: self._on_binary_more_clicked(k, ent))
            row_layout.addWidget(b_more, 0)
            self._more_buttons.append(b_more)

            bin_rows_layout.addWidget(row_widget, 1)
            self.inputs[key] = (e, b, self.binary_rows_container)
            self._binary_labels_map[key] = (lbl_title, lbl_desc, b_more)

        self.card_bin_paths._main_layout.addWidget(self.binary_rows_container, 1)

        self.lbl_non_custom_mode_info = QLabel("Los binarios se detectan y gestionan automáticamente según el modo seleccionado.")
        self.lbl_non_custom_mode_info.setObjectName("BinaryNonCustomInfo")
        self.lbl_non_custom_mode_info.setStyleSheet("font-size: 11px; padding: 6px 2px;")
        self.lbl_non_custom_mode_info.setWordWrap(True)
        self.card_bin_paths._main_layout.addWidget(self.lbl_non_custom_mode_info)

        # Version info label at bottom of left card
        self.lbl_binary_version = QLabel("")
        self.lbl_binary_version.setObjectName("BinaryVersionInfo")
        self.lbl_binary_version.setStyleSheet("font-size: 10px; padding-top: 1px;")
        self.lbl_binary_version.setWordWrap(True)
        self.card_bin_paths._main_layout.addWidget(self.lbl_binary_version)

        self.launch_left_col.addWidget(self.card_bin_paths, 1)

        # ── Right Column (48% width): Folders + Graphics ──
        self.launch_right_widget = QWidget()
        self.launch_right_widget.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self.launch_right_col = QVBoxLayout(self.launch_right_widget)
        self.launch_right_col.setContentsMargins(0, 0, 0, 0)
        self.launch_right_col.setSpacing(10)
        self.launch_grid.addWidget(self.launch_right_widget, 48)

        # Card 2 (Top Right): Carpeta de Binarios (auto-resolución)
        folder_icon_path = resource_path("assets/media/settings_icon_folder.svg")
        self.card_bin_folder = SettingsOptionCard(
            icon_path=folder_icon_path,
            title=c.t("UI_LABEL_BIN_FOLDER").rstrip(":"),
            subtitle=c.t("UI_SETTINGS_DESC_BIN_FOLDER"),
            app=self.app,
            parent=self
        )
        self.card_bin_folder.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self._groups["UI_LABEL_BIN_FOLDER"] = self.card_bin_folder
        self.binfolder_group = self.card_bin_folder

        row_bf = QHBoxLayout()
        row_bf.setContentsMargins(0, 0, 0, 0)
        row_bf.setSpacing(8)

        self.entry_bin_folder = QLineEdit()
        self.entry_bin_folder.setObjectName("BinFolderEntry")
        self.entry_bin_folder.setPlaceholderText(c.t("UI_LABEL_BIN_FOLDER").rstrip(":"))
        self.entry_bin_folder.setFixedHeight(34)
        row_bf.addWidget(self.entry_bin_folder, 1)

        btn_bf = QPushButton()
        btn_bf.setObjectName("FolderBrowseBtn")
        btn_bf.setIcon(folder_ic)
        btn_bf.setIconSize(QSize(14, 14))
        btn_bf.setFixedSize(34, 34)
        btn_bf.setCursor(Qt.PointingHandCursor)
        btn_bf.clicked.connect(self.browse_bin_folder)
        row_bf.addWidget(btn_bf)
        self._browse_buttons.append(btn_bf)

        self.btn_resolve = QPushButton(f"🔍 {c.t('UI_BUTTON_AUTO_RESOLVE')}")
        self.btn_resolve.setObjectName("ResolveButton")
        self.btn_resolve.setFixedHeight(34)
        self.btn_resolve.setCursor(Qt.PointingHandCursor)
        self.btn_resolve.clicked.connect(self.auto_resolve_binaries)
        row_bf.addWidget(self.btn_resolve)

        self.card_bin_folder._main_layout.addLayout(row_bf)
        self.launch_right_col.addWidget(self.card_bin_folder, 0)

        # Card 3 (Middle Right): Carpeta en PATH (mcpelauncher libs)
        self.card_libs = SettingsOptionCard(
            icon_path=folder_icon_path,
            title=c.t("UI_LABEL_MC_LIBS_PATH").rstrip(":"),
            subtitle=c.t("UI_SETTINGS_DESC_MC_LIBS"),
            app=self.app,
            parent=self
        )
        self.card_libs.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self._groups["UI_LABEL_MC_LIBS_PATH"] = self.card_libs
        self.libs_group = self.card_libs

        row_libs = QHBoxLayout()
        row_libs.setContentsMargins(0, 0, 0, 0)
        row_libs.setSpacing(8)

        self.entry_mc_libs = QLineEdit()
        self.entry_mc_libs.setObjectName("LibsEntry")
        self.entry_mc_libs.setText(self.app.config.get(c.CONFIG_KEY_MC_LIBS_PATH, ""))
        self.entry_mc_libs.setPlaceholderText(c.t("UI_LABEL_MC_LIBS_PATH").rstrip(":"))
        self.entry_mc_libs.setFixedHeight(34)
        row_libs.addWidget(self.entry_mc_libs, 1)

        btn_libs = QPushButton()
        btn_libs.setObjectName("FolderBrowseBtn")
        btn_libs.setIcon(folder_ic)
        btn_libs.setIconSize(QSize(14, 14))
        btn_libs.setFixedSize(34, 34)
        btn_libs.setCursor(Qt.PointingHandCursor)
        btn_libs.clicked.connect(self.browse_libs)
        row_libs.addWidget(btn_libs)
        self._browse_buttons.append(btn_libs)

        self.btn_resolve_libs = QPushButton(f"🔍 {c.t('UI_BUTTON_AUTO_RESOLVE')}")
        self.btn_resolve_libs.setObjectName("ResolveButton")
        self.btn_resolve_libs.setFixedHeight(34)
        self.btn_resolve_libs.setCursor(Qt.PointingHandCursor)
        self.btn_resolve_libs.clicked.connect(self.auto_resolve_libs)
        row_libs.addWidget(self.btn_resolve_libs)

        self.card_libs._main_layout.addLayout(row_libs)

        # Info Note below card_libs
        info_note = QFrame()
        info_note.setObjectName("LibsInfoNote")
        info_note_layout = QHBoxLayout(info_note)
        info_note_layout.setContentsMargins(6, 2, 6, 2)
        info_note_layout.setSpacing(6)
        self.lbl_info_icon = QLabel("ℹ")
        self.lbl_info_icon.setObjectName("LibsInfoIcon")
        theme_color = self.app.config.get(c.CONFIG_KEY_COLOR_THEME, "blue")
        accent = c.THEME_COLOR_MAP.get(theme_color, "#1f6aa5")
        self.lbl_info_icon.setStyleSheet(f"font-size: 11px; font-weight: bold; color: {accent};")
        info_note_layout.addWidget(self.lbl_info_icon, 0, Qt.AlignVCenter)
        self.lbl_auto_detect_note = QLabel(c.t("UI_SETTINGS_NOTE_AUTO_DETECT"))
        self.lbl_auto_detect_note.setObjectName("AutoDetectNoteText")
        self.lbl_auto_detect_note.setStyleSheet("font-size: 10px;")
        self.lbl_auto_detect_note.setWordWrap(True)
        info_note_layout.addWidget(self.lbl_auto_detect_note, 1)
        self.card_libs._main_layout.addWidget(info_note)

        self.launch_right_col.addWidget(self.card_libs, 0)

        # Connect mode change
        self.combo_settings_mode.currentIndexChanged.connect(
            lambda *args: self.on_settings_mode_change(self.combo_settings_mode.currentText())
        )
        self.on_settings_mode_change(self.combo_settings_mode.currentText())

    def setup_extras_section(self):
        graphics_icon = resource_path("assets/media/settings_icon_graphics.svg")
        self.card_graphics = SettingsOptionCard(
            icon_path=graphics_icon,
            title=c.t("UI_GC_GRAPHICS"),
            subtitle=c.t("UI_SETTINGS_DESC_GRAPHICS"),
            app=self.app,
            parent=self
        )
        self.card_graphics.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self._groups["UI_GC_GRAPHICS"] = self.card_graphics

        # Custom args row
        row_custom_env = QHBoxLayout()
        row_custom_env.setContentsMargins(0, 0, 0, 0)
        row_custom_env.setSpacing(8)

        self.cb_custom_env = QCheckBox(c.t("UI_CUSTOM_ARGS_CHECKBOX"))
        self.cb_custom_env.setObjectName("SettingsCheckbox")
        self.cb_custom_env.setChecked(self.app.config.get(c.CONFIG_KEY_CUSTOM_ENV_ENABLED, False))
        self.cb_custom_env.stateChanged.connect(
            lambda state: (self.toggle_custom_env(),
                           self.app.config_manager.set(c.CONFIG_KEY_CUSTOM_ENV_ENABLED, state == Qt.Checked.value))
        )
        row_custom_env.addWidget(self.cb_custom_env)

        self.btn_help_env = SettingsHelpButton(
            c.t("UI_CUSTOM_ARGS_CHECKBOX"),
            c.t("UI_CUSTOM_ARGS_TOOLTIP"),
            parent=self, app=self.app
        )
        row_custom_env.addWidget(self.btn_help_env)
        row_custom_env.addStretch()
        self.card_graphics._main_layout.addLayout(row_custom_env)

        # Custom args input field (fixed height so it does not balloon vertically)
        self.f_custom_vars = QFrame()
        self.f_custom_vars.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.f_custom_vars.setFixedHeight(34)
        cv_layout = QHBoxLayout(self.f_custom_vars)
        cv_layout.setContentsMargins(16, 0, 0, 0)
        cv_layout.setSpacing(8)
        self.lbl_custom_vars_title = QLabel(c.t("UI_CUSTOM_ARGS_LABEL"))
        self.lbl_custom_vars_title.setStyleSheet("font-size: 11px; font-weight: 500;")
        cv_layout.addWidget(self.lbl_custom_vars_title)
        self.entry_custom_vars = QLineEdit()
        self.entry_custom_vars.setObjectName("CustomVarsEntry")
        self.entry_custom_vars.setText(self.app.config.get(c.CONFIG_KEY_CUSTOM_ENV_VARS, ""))
        self.entry_custom_vars.setFixedHeight(34)
        self.entry_custom_vars.editingFinished.connect(
            lambda: self.app.config_manager.set(c.CONFIG_KEY_CUSTOM_ENV_VARS, self.entry_custom_vars.text())
        )
        cv_layout.addWidget(self.entry_custom_vars, 1)
        self.card_graphics._main_layout.addWidget(self.f_custom_vars)

        # Divider line
        sep = QFrame()
        sep.setObjectName("GraphicsDivider")
        sep.setFrameShape(QFrame.HLine)
        sep.setFixedHeight(1)
        self.card_graphics._main_layout.addWidget(sep)

        # 7 performance checkboxes container (expands proportionally across card height)
        self.perf_checkboxes_container = QWidget()
        self.perf_checkboxes_container.setStyleSheet("background: transparent;")
        self.perf_checkboxes_container.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        perf_layout = QVBoxLayout(self.perf_checkboxes_container)
        perf_layout.setContentsMargins(0, 4, 0, 4)
        perf_layout.setSpacing(6)

        self._perf_checkboxes_map = []
        checkboxes_data = [
            ("UI_GAMEMODE_CHECKBOX", c.CONFIG_KEY_GAMEMODE_ENABLED, "UI_GAMEMODE_TOOLTIP"),
            ("UI_NVIDIA_PRIME_CHECKBOX", c.CONFIG_KEY_NVIDIA_PRIME, "UI_NVIDIA_PRIME_TOOLTIP"),
            ("UI_ZINK_CHECKBOX", c.CONFIG_KEY_ZINK_MODE, "UI_ZINK_TOOLTIP"),
            ("UI_FORCE_OPENGL_CHECKBOX", c.CONFIG_KEY_FORCE_OPENGL, "UI_FORCE_OPENGL_TOOLTIP"),
            ("UI_FORCE_GLES32_CHECKBOX", c.CONFIG_KEY_FORCE_GLES32, "UI_FORCE_GLES32_TOOLTIP"),
            ("UI_DISABLE_VSYNC_CHECKBOX", c.CONFIG_KEY_DISABLE_VSYNC, "UI_DISABLE_VSYNC_TOOLTIP"),
            ("UI_FORCE_DISCRETE_GPU_CHECKBOX", c.CONFIG_KEY_FORCE_DISCRETE_GPU, "UI_FORCE_DISCRETE_GPU_TOOLTIP"),
        ]

        for label_key, key, tooltip_key in checkboxes_data:
            label = c.t(label_key)
            tooltip = c.t(tooltip_key)
            row_w = QWidget()
            row_w.setStyleSheet("background: transparent;")
            row_w.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
            row_w.setMinimumHeight(32)
            row = QHBoxLayout(row_w)
            row.setContentsMargins(0, 3, 0, 3)
            row.setSpacing(6)
            row.setAlignment(Qt.AlignVCenter)
            cb = QCheckBox(label)
            cb.setObjectName("SettingsCheckbox")
            cb.setChecked(self.app.config.get(key, False))
            cb.stateChanged.connect(lambda state, k=key: self.app.config_manager.set(k, state == Qt.Checked.value))
            row.addWidget(cb)
            btn_info = SettingsHelpButton(label, tooltip, parent=self, app=self.app)
            row.addWidget(btn_info)
            row.addStretch()
            perf_layout.addWidget(row_w, 1)
            self.checks[key] = cb
            self._perf_checkboxes_map.append((cb, btn_info, label_key, tooltip_key))

        if c.CONFIG_KEY_GAMEMODE_ENABLED in self.checks:
            self.checks[c.CONFIG_KEY_GAMEMODE_ENABLED].stateChanged.connect(
                lambda state: self.app.sync_gamemode_ui(state == Qt.Checked.value)
            )

        self.card_graphics._main_layout.addWidget(self.perf_checkboxes_container, 1)

        if hasattr(self, "launch_right_col"):
            self.launch_right_col.addWidget(self.card_graphics, 1)
        else:
            self.scroll_layout.addWidget(self.card_graphics)
        self.toggle_custom_env()

    def setup_compatibility_section(self):
        """Backward-compatible alias kept for imports/reference."""
        return self.setup_extras_section()

    # ── Appearance ────────────────────────────────────────────────

    def setup_appearance_section(self):
        mode = self.app.config.get(c.CONFIG_KEY_APPEARANCE, "Dark")
        theme_color = self.app.config.get(c.CONFIG_KEY_COLOR_THEME, "blue")
        accent = c.THEME_COLOR_MAP.get(theme_color, "#1f6aa5")
        text_color = "#DCE4EE" if mode == "Dark" else "#242424"

        # ── Card 1: Modo de Apariencia & Tema de Color ──
        self.card_theme_mode = SettingsSectionCard(
            title=c.t("UI_SECTION_APPEARANCE"),
            parent=self,
            is_dark=(mode == "Dark"),
            app=self.app
        )
        self._groups["UI_SECTION_APPEARANCE"] = self.card_theme_mode

        # Mode row: Label + Capsule Top-Bar Style Buttons
        mode_header = QHBoxLayout()
        mode_header.setSpacing(12)
        mode_label = QLabel(c.t("UI_LABEL_APPEARANCE_MODE"))
        mode_label.setStyleSheet(f"font-weight: bold; font-size: 13px; color: {text_color}; background: transparent;")
        self._appearance_labels.append(mode_label)
        mode_header.addWidget(mode_label)

        self.mode_group = QButtonGroup(self)
        self.modes = {}
        for k, v in c.t("UI_APPEARANCE_MODES").items():
            btn = TopBarModeButton(v, parent=self, app=self.app)
            btn.set_accent_color(accent)
            btn.set_is_dark(mode == "Dark")
            btn.setFixedWidth(112)
            self.mode_group.addButton(btn)
            self.modes[k] = btn
            if k == mode:
                btn.setChecked(True)
            btn.clicked.connect(lambda checked=False, k=k: self._on_mode_btn_clicked(k))
            mode_header.addWidget(btn)
        mode_header.addStretch()
        self.card_theme_mode.main_layout.addLayout(mode_header)

        # Comic color panel (without 🎨 emoji)
        self.comic_color_panel = ComicColorPanel(
            selected_key=theme_color,
            is_dark=(mode == "Dark"),
            parent=self,
            app=self.app
        )
        self.comic_color_panel.themeSelected.connect(self._on_theme_btn_clicked)
        self.card_theme_mode.main_layout.addWidget(self.comic_color_panel)

        self.scroll_layout.addWidget(self.card_theme_mode)

        # ── Card 2: Estilo de Lista de Versiones ──
        self.card_version_style = SettingsSectionCard(
            title=c.t("UI_LABEL_VERSION_LIST_STYLE").rstrip(":"),
            parent=self,
            is_dark=(mode == "Dark"),
            app=self.app
        )
        self._groups["UI_LABEL_VERSION_LIST_STYLE"] = self.card_version_style

        style_row = QHBoxLayout()
        lbl_style = QLabel(c.t("UI_LABEL_STYLE"))
        lbl_style.setFixedWidth(150)
        lbl_style.setStyleSheet(f"font-weight: bold; font-size: 12.5px; color: {text_color}; background: transparent;")
        style_row.addWidget(lbl_style)

        self.combo_list_style = QComboBox()
        for k, v in c.t("UI_LIST_STYLES").items():
            self.combo_list_style.addItem(v, k)
        current_style = self.app.config.get(c.CONFIG_KEY_VERSION_LIST_STYLE, c.STYLE_LIST)
        idx = self.combo_list_style.findData(current_style)
        if idx >= 0:
            self.combo_list_style.setCurrentIndex(idx)
        self.combo_list_style.setFixedWidth(170)
        self.combo_list_style.currentTextChanged.connect(self.on_style_combo_changed)
        style_row.addWidget(self.combo_list_style)
        style_row.addStretch()
        self.card_version_style.main_layout.addLayout(style_row)

        self._version_style_labels = [lbl_style]

        # 4 Version Sliders with GlassCapsuleSlider
        # 1. Icon Size
        row_icon = QHBoxLayout()
        lbl_icon = QLabel(c.t("UI_LABEL_ICON_SIZE"))
        lbl_icon.setFixedWidth(150)
        lbl_icon.setStyleSheet(f"font-weight: 600; font-size: 12px; color: {text_color}; background: transparent;")
        row_icon.addWidget(lbl_icon)
        self.slider_icon = GlassCapsuleSlider(Qt.Horizontal, parent=self, app=self.app)
        self.slider_icon.set_accent_color(accent)
        self.slider_icon.set_is_dark(mode == "Dark")
        self.slider_icon.setRange(16, 128)
        self.slider_icon.setValue(self.app.config.get(c.CONFIG_KEY_VERSION_ICON_SIZE, 96))
        self.slider_icon.valueChanged.connect(self.on_appearance_setting_change)
        self.slider_icon.sliderReleased.connect(self.on_appearance_released)
        row_icon.addWidget(self.slider_icon, 1)
        self.lbl_icon_val = QLabel(str(self.slider_icon.value()))
        self.lbl_icon_val.setFixedWidth(40)
        self.lbl_icon_val.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.lbl_icon_val.setStyleSheet(f"font-weight: bold; font-size: 12px; color: {text_color}; background: transparent;")
        self.slider_icon.valueChanged.connect(lambda v: self.lbl_icon_val.setText(str(v)))
        row_icon.addWidget(self.lbl_icon_val)
        self.card_version_style.main_layout.addLayout(row_icon)

        # 2. Title Size
        row_title = QHBoxLayout()
        lbl_title = QLabel(c.t("UI_LABEL_TITLE_SIZE"))
        lbl_title.setFixedWidth(150)
        lbl_title.setStyleSheet(f"font-weight: 600; font-size: 12px; color: {text_color}; background: transparent;")
        row_title.addWidget(lbl_title)
        self.slider_title = GlassCapsuleSlider(Qt.Horizontal, parent=self, app=self.app)
        self.slider_title.set_accent_color(accent)
        self.slider_title.set_is_dark(mode == "Dark")
        self.slider_title.setRange(8, 32)
        self.slider_title.setValue(self.app.config.get(c.CONFIG_KEY_VERSION_TITLE_SIZE, 16))
        self.slider_title.valueChanged.connect(self.on_appearance_setting_change)
        self.slider_title.sliderReleased.connect(self.on_appearance_released)
        row_title.addWidget(self.slider_title, 1)
        self.lbl_title_val = QLabel(str(self.slider_title.value()))
        self.lbl_title_val.setFixedWidth(40)
        self.lbl_title_val.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.lbl_title_val.setStyleSheet(f"font-weight: bold; font-size: 12px; color: {text_color}; background: transparent;")
        self.slider_title.valueChanged.connect(lambda v: self.lbl_title_val.setText(str(v)))
        row_title.addWidget(self.lbl_title_val)
        self.card_version_style.main_layout.addLayout(row_title)

        # 3. Card Width
        row_cw = QHBoxLayout()
        lbl_cw = QLabel(c.t("UI_LABEL_CARD_WIDTH"))
        lbl_cw.setFixedWidth(150)
        lbl_cw.setStyleSheet(f"font-weight: 600; font-size: 12px; color: {text_color}; background: transparent;")
        row_cw.addWidget(lbl_cw)
        self.slider_card_width = GlassCapsuleSlider(Qt.Horizontal, parent=self, app=self.app)
        self.slider_card_width.set_accent_color(accent)
        self.slider_card_width.set_is_dark(mode == "Dark")
        self.slider_card_width.setRange(80, 400)
        self.slider_card_width.setValue(self.app.config.get(c.CONFIG_KEY_VERSION_CARD_WIDTH, 200))
        self.slider_card_width.valueChanged.connect(self.on_appearance_setting_change)
        self.slider_card_width.sliderReleased.connect(self.on_appearance_released)
        row_cw.addWidget(self.slider_card_width, 1)
        self.lbl_card_width_val = QLabel(str(self.slider_card_width.value()))
        self.lbl_card_width_val.setFixedWidth(40)
        self.lbl_card_width_val.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.lbl_card_width_val.setStyleSheet(f"font-weight: bold; font-size: 12px; color: {text_color}; background: transparent;")
        self.slider_card_width.valueChanged.connect(lambda v: self.lbl_card_width_val.setText(str(v)))
        row_cw.addWidget(self.lbl_card_width_val)
        self.card_version_style.main_layout.addLayout(row_cw)

        # 4. Card Height
        row_ch = QHBoxLayout()
        lbl_ch = QLabel(c.t("UI_LABEL_CARD_HEIGHT"))
        lbl_ch.setFixedWidth(150)
        lbl_ch.setStyleSheet(f"font-weight: 600; font-size: 12px; color: {text_color}; background: transparent;")
        row_ch.addWidget(lbl_ch)
        self.slider_card_height = GlassCapsuleSlider(Qt.Horizontal, parent=self, app=self.app)
        self.slider_card_height.set_accent_color(accent)
        self.slider_card_height.set_is_dark(mode == "Dark")
        self.slider_card_height.setRange(60, 300)
        self.slider_card_height.setValue(self.app.config.get(c.CONFIG_KEY_VERSION_CARD_HEIGHT, 200))
        self.slider_card_height.valueChanged.connect(self.on_appearance_setting_change)
        self.slider_card_height.sliderReleased.connect(self.on_appearance_released)
        row_ch.addWidget(self.slider_card_height, 1)
        self.lbl_card_height_val = QLabel(str(self.slider_card_height.value()))
        self.lbl_card_height_val.setFixedWidth(40)
        self.lbl_card_height_val.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.lbl_card_height_val.setStyleSheet(f"font-weight: bold; font-size: 12px; color: {text_color}; background: transparent;")
        self.slider_card_height.valueChanged.connect(lambda v: self.lbl_card_height_val.setText(str(v)))
        row_ch.addWidget(self.lbl_card_height_val)
        self.card_version_style.main_layout.addLayout(row_ch)

        self._version_style_labels = [lbl_style, lbl_icon, lbl_title, lbl_cw, lbl_ch]
        self._version_val_labels = [self.lbl_icon_val, self.lbl_title_val, self.lbl_card_width_val, self.lbl_card_height_val]
        self.lbl_appearance_mode = mode_label
        self.lbl_title_list_style = lbl_style
        self.lbl_title_icon_size = lbl_icon
        self.lbl_title_title_size = lbl_title
        self.lbl_title_card_width = lbl_cw
        self.lbl_title_card_height = lbl_ch

        self.scroll_layout.addWidget(self.card_version_style)

    def setup_section_opacity_section(self):
        mode = self.app.config.get(c.CONFIG_KEY_APPEARANCE, "Dark")
        theme_color = self.app.config.get(c.CONFIG_KEY_COLOR_THEME, "blue")
        accent = c.THEME_COLOR_MAP.get(theme_color, "#1f6aa5")
        text_color = "#DCE4EE" if mode == "Dark" else "#242424"

        # ── Card 3: Opacidad de Sección ──
        self.card_section_opacity = SettingsSectionCard(
            title=c.t("UI_LABEL_SECTION_OPACITY").rstrip(":"),
            parent=self,
            is_dark=(mode == "Dark"),
            app=self.app
        )
        self._groups["UI_LABEL_SECTION_OPACITY"] = self.card_section_opacity

        row = QHBoxLayout()
        self.slider_section_opacity = GlassCapsuleSlider(Qt.Horizontal, parent=self, app=self.app)
        self.slider_section_opacity.set_accent_color(accent)
        self.slider_section_opacity.set_is_dark(mode == "Dark")
        self.slider_section_opacity.setRange(0, 100)
        self.slider_section_opacity.setValue(self.app.config.get(c.CONFIG_KEY_SECTION_OPACITY, 100))
        self.slider_section_opacity.valueChanged.connect(self.on_section_opacity_change)
        self.slider_section_opacity.sliderReleased.connect(self.on_section_opacity_released)
        row.addWidget(self.slider_section_opacity, 1)

        self.lbl_section_opacity = QLabel(str(self.slider_section_opacity.value()))
        self.lbl_section_opacity.setFixedWidth(40)
        self.lbl_section_opacity.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.lbl_section_opacity.setStyleSheet(f"font-weight: bold; font-size: 12px; color: {text_color}; background: transparent;")
        self.slider_section_opacity.valueChanged.connect(lambda v: self.lbl_section_opacity.setText(str(v)))
        row.addWidget(self.lbl_section_opacity)

        self.card_section_opacity.main_layout.addLayout(row)
        self.scroll_layout.addWidget(self.card_section_opacity)

    def setup_background_section(self):
        mode = self.app.config.get(c.CONFIG_KEY_APPEARANCE, "Dark")
        theme_color = self.app.config.get(c.CONFIG_KEY_COLOR_THEME, "blue")
        accent = c.THEME_COLOR_MAP.get(theme_color, "#1f6aa5")
        is_dark = (mode == "Dark")
        text_color = "#DCE4EE" if is_dark else "#242424"

        folder_svg = resource_path("assets/media/settings_icon_folder.svg")
        folder_ic = self._get_tinted_icon(folder_svg, 15)
        trash_svg = resource_path("assets/media/trash_delete_icon.svg")
        trash_ic = self._get_tinted_icon(trash_svg, 14, color="#ef4444")

        # ── Card 4: Fondo Personalizado ──
        self.card_background = SettingsSectionCard(
            title=c.t("UI_SECTION_BACKGROUND"),
            parent=self,
            is_dark=is_dark,
            app=self.app
        )
        self._groups["UI_SECTION_BACKGROUND"] = self.card_background

        # 1. Preview Widget for Background Image
        self.bg_preview = ImagePreviewCard(
            placeholder_title=c.t("UI_BG_PREVIEW_TITLE"),
            placeholder_hint=c.t("UI_BG_PREVIEW_HINT"),
            parent=self,
            is_dark=is_dark,
            app=self.app
        )
        bg_curr = self.app.config.get(c.CONFIG_KEY_BG_PATH, "")
        self.bg_preview.set_image(bg_curr)
        self.card_background.main_layout.addWidget(self.bg_preview)

        # 2. Path input row (Label + QLineEdit + Browse Button + Delete Button)
        path_row = QHBoxLayout()
        path_row.setSpacing(8)

        lbl_bg_path = QLabel(c.t("UI_LABEL_BG_PATH"))
        lbl_bg_path.setFixedWidth(150)
        lbl_bg_path.setStyleSheet(f"font-weight: 600; font-size: 12px; color: {text_color}; background: transparent;")
        path_row.addWidget(lbl_bg_path)
        self.lbl_title_bg_path = lbl_bg_path

        self.entry_bg_path = QLineEdit()
        self.entry_bg_path.setObjectName("BackgroundPathEntry")
        self.entry_bg_path.setText(bg_curr)
        self.entry_bg_path.setPlaceholderText(c.t("UI_BG_PLACEHOLDER_PATH"))
        self.entry_bg_path.setFixedHeight(34)
        self.entry_bg_path.textChanged.connect(self.on_bg_change)
        path_row.addWidget(self.entry_bg_path, 1)

        # Allow dragging image onto preview to set text
        self.bg_preview.imageDropped.connect(self.entry_bg_path.setText)

        self.btn_browse_bg = QPushButton()
        self.btn_browse_bg.setObjectName("FolderBrowseBtn")
        self.btn_browse_bg.setIcon(folder_ic)
        self.btn_browse_bg.setIconSize(QSize(15, 15))
        self.btn_browse_bg.setFixedSize(34, 34)
        self.btn_browse_bg.setCursor(Qt.PointingHandCursor)
        self.btn_browse_bg.setToolTip(c.t("UI_TOOLTIP_BROWSE_BG"))
        self.btn_browse_bg.clicked.connect(self.browse_bg)
        path_row.addWidget(self.btn_browse_bg)
        self._browse_buttons.append(self.btn_browse_bg)

        self.btn_clear_bg = QPushButton()
        self.btn_clear_bg.setObjectName("FolderClearBtn")
        self.btn_clear_bg.setIcon(trash_ic)
        self.btn_clear_bg.setIconSize(QSize(14, 14))
        self.btn_clear_bg.setFixedSize(34, 34)
        self.btn_clear_bg.setCursor(Qt.PointingHandCursor)
        self.btn_clear_bg.setToolTip(c.t("UI_SETTINGS_RESET_BG_TOOLTIP"))
        self.btn_clear_bg.clicked.connect(self.clear_bg)
        path_row.addWidget(self.btn_clear_bg)
        self._clear_buttons.append(self.btn_clear_bg)

        self.card_background.main_layout.addLayout(path_row)

        self._bg_labels = [lbl_bg_path]
        self._bg_val_labels = []

        # 3. Sliders: Posición X, Posición Y, Opacidad, Zoom
        # Posición X
        row_x = QHBoxLayout()
        lbl_x = QLabel(c.t("UI_LABEL_BG_X"))
        lbl_x.setFixedWidth(150)
        lbl_x.setStyleSheet(f"font-weight: 600; font-size: 12px; color: {text_color}; background: transparent;")
        row_x.addWidget(lbl_x)
        self._bg_labels.append(lbl_x)
        self.lbl_title_bg_x = lbl_x

        self.slider_bg_x = GlassCapsuleSlider(Qt.Horizontal, parent=self, app=self.app)
        self.slider_bg_x.set_accent_color(accent)
        self.slider_bg_x.set_is_dark(is_dark)
        self.slider_bg_x.setRange(-1000, 1000)
        self.slider_bg_x.setValue(self.app.config.get(c.CONFIG_KEY_BG_X, 0))
        self.slider_bg_x.valueChanged.connect(self.on_bg_change)
        self.slider_bg_x.sliderReleased.connect(self.on_bg_released)
        row_x.addWidget(self.slider_bg_x, 1)

        self.lbl_bg_x = QLabel(str(self.slider_bg_x.value()))
        self.lbl_bg_x.setFixedWidth(40)
        self.lbl_bg_x.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.lbl_bg_x.setStyleSheet(f"font-weight: bold; font-size: 12px; color: {text_color}; background: transparent;")
        self.slider_bg_x.valueChanged.connect(lambda v: self.lbl_bg_x.setText(str(v)))
        row_x.addWidget(self.lbl_bg_x)
        self._bg_val_labels.append(self.lbl_bg_x)
        self.card_background.main_layout.addLayout(row_x)

        # Posición Y
        row_y = QHBoxLayout()
        lbl_y = QLabel(c.t("UI_LABEL_BG_Y"))
        lbl_y.setFixedWidth(150)
        lbl_y.setStyleSheet(f"font-weight: 600; font-size: 12px; color: {text_color}; background: transparent;")
        row_y.addWidget(lbl_y)
        self._bg_labels.append(lbl_y)
        self.lbl_title_bg_y = lbl_y

        self.slider_bg_y = GlassCapsuleSlider(Qt.Horizontal, parent=self, app=self.app)
        self.slider_bg_y.set_accent_color(accent)
        self.slider_bg_y.set_is_dark(is_dark)
        self.slider_bg_y.setRange(-1000, 1000)
        self.slider_bg_y.setValue(self.app.config.get(c.CONFIG_KEY_BG_Y, 0))
        self.slider_bg_y.valueChanged.connect(self.on_bg_change)
        self.slider_bg_y.sliderReleased.connect(self.on_bg_released)
        row_y.addWidget(self.slider_bg_y, 1)

        self.lbl_bg_y = QLabel(str(self.slider_bg_y.value()))
        self.lbl_bg_y.setFixedWidth(40)
        self.lbl_bg_y.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.lbl_bg_y.setStyleSheet(f"font-weight: bold; font-size: 12px; color: {text_color}; background: transparent;")
        self.slider_bg_y.valueChanged.connect(lambda v: self.lbl_bg_y.setText(str(v)))
        row_y.addWidget(self.lbl_bg_y)
        self._bg_val_labels.append(self.lbl_bg_y)
        self.card_background.main_layout.addLayout(row_y)

        # Opacidad
        row_op = QHBoxLayout()
        lbl_op = QLabel(c.t("UI_LABEL_BG_OPACITY"))
        lbl_op.setFixedWidth(150)
        lbl_op.setStyleSheet(f"font-weight: 600; font-size: 12px; color: {text_color}; background: transparent;")
        row_op.addWidget(lbl_op)
        self._bg_labels.append(lbl_op)
        self.lbl_title_bg_opacity = lbl_op

        self.slider_bg_opacity = GlassCapsuleSlider(Qt.Horizontal, parent=self, app=self.app)
        self.slider_bg_opacity.set_accent_color(accent)
        self.slider_bg_opacity.set_is_dark(is_dark)
        self.slider_bg_opacity.setRange(0, 100)
        self.slider_bg_opacity.setValue(self.app.config.get(c.CONFIG_KEY_BG_OPACITY, 100))
        self.slider_bg_opacity.valueChanged.connect(self.on_bg_change)
        self.slider_bg_opacity.sliderReleased.connect(self.on_bg_released)
        row_op.addWidget(self.slider_bg_opacity, 1)

        self.lbl_bg_opacity = QLabel(str(self.slider_bg_opacity.value()))
        self.lbl_bg_opacity.setFixedWidth(40)
        self.lbl_bg_opacity.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.lbl_bg_opacity.setStyleSheet(f"font-weight: bold; font-size: 12px; color: {text_color}; background: transparent;")
        self.slider_bg_opacity.valueChanged.connect(lambda v: self.lbl_bg_opacity.setText(str(v)))
        row_op.addWidget(self.lbl_bg_opacity)
        self._bg_val_labels.append(self.lbl_bg_opacity)
        self.card_background.main_layout.addLayout(row_op)

        # Zoom
        row_zm = QHBoxLayout()
        lbl_zm = QLabel(c.t("UI_LABEL_BG_ZOOM"))
        lbl_zm.setFixedWidth(150)
        lbl_zm.setStyleSheet(f"font-weight: 600; font-size: 12px; color: {text_color}; background: transparent;")
        row_zm.addWidget(lbl_zm)
        self._bg_labels.append(lbl_zm)
        self.lbl_title_bg_zoom = lbl_zm

        self.slider_bg_zoom = GlassCapsuleSlider(Qt.Horizontal, parent=self, app=self.app)
        self.slider_bg_zoom.set_accent_color(accent)
        self.slider_bg_zoom.set_is_dark(is_dark)
        self.slider_bg_zoom.setRange(10, 500)
        self.slider_bg_zoom.setValue(self.app.config.get(c.CONFIG_KEY_BG_ZOOM, 100))
        self.slider_bg_zoom.valueChanged.connect(self.on_bg_change)
        self.slider_bg_zoom.sliderReleased.connect(self.on_bg_released)
        row_zm.addWidget(self.slider_bg_zoom, 1)

        self.lbl_bg_zoom = QLabel(str(self.slider_bg_zoom.value()))
        self.lbl_bg_zoom.setFixedWidth(40)
        self.lbl_bg_zoom.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.lbl_bg_zoom.setStyleSheet(f"font-weight: bold; font-size: 12px; color: {text_color}; background: transparent;")
        self.slider_bg_zoom.valueChanged.connect(lambda v: self.lbl_bg_zoom.setText(str(v)))
        row_zm.addWidget(self.lbl_bg_zoom)
        self._bg_val_labels.append(self.lbl_bg_zoom)
        self.card_background.main_layout.addLayout(row_zm)

        self.scroll_layout.addWidget(self.card_background)

    def setup_sticker_section(self):
        mode = self.app.config.get(c.CONFIG_KEY_APPEARANCE, "Dark")
        theme_color = self.app.config.get(c.CONFIG_KEY_COLOR_THEME, "blue")
        accent = c.THEME_COLOR_MAP.get(theme_color, "#1f6aa5")
        is_dark = (mode == "Dark")
        text_color = "#DCE4EE" if is_dark else "#242424"

        folder_svg = resource_path("assets/media/settings_icon_folder.svg")
        folder_ic = self._get_tinted_icon(folder_svg, 15)
        trash_svg = resource_path("assets/media/trash_delete_icon.svg")
        trash_ic = self._get_tinted_icon(trash_svg, 14, color="#ef4444")

        # ── Card 5: Sticker / Watermark ──
        self.card_sticker = SettingsSectionCard(
            title=c.t("UI_SECTION_STICKER"),
            parent=self,
            is_dark=is_dark,
            app=self.app
        )
        self._groups["UI_SECTION_STICKER"] = self.card_sticker

        self._sticker_labels = []
        self._sticker_val_labels = []

        # 1. Preview Widget for Sticker
        self.sticker_preview = ImagePreviewCard(
            placeholder_title=c.t("UI_STICKER_PREVIEW_TITLE"),
            placeholder_hint=c.t("UI_STICKER_PREVIEW_HINT"),
            parent=self,
            is_dark=is_dark,
            app=self.app
        )
        self.card_sticker.main_layout.addWidget(self.sticker_preview)

        # 2. Dropdown rows: Modo & Esquina
        # Modo
        row_mode = QHBoxLayout()
        row_mode.setSpacing(8)
        lbl_sm = QLabel(c.t("UI_LABEL_STICKER_MODE"))
        lbl_sm.setFixedWidth(150)
        lbl_sm.setStyleSheet(f"font-weight: 600; font-size: 12px; color: {text_color}; background: transparent;")
        row_mode.addWidget(lbl_sm)
        self._sticker_labels.append(lbl_sm)
        self.lbl_title_sticker_mode = lbl_sm

        self.combo_sticker_mode = QComboBox()
        mode_map = c.t("UI_STICKER_MODES")
        for k, v in mode_map.items():
            self.combo_sticker_mode.addItem(v, k)
        curr_mode = self.app.config.get(c.CONFIG_KEY_STICKER_MODE, "none")
        idx = self.combo_sticker_mode.findData(curr_mode)
        if idx >= 0:
            self.combo_sticker_mode.setCurrentIndex(idx)
        self.combo_sticker_mode.setFixedWidth(170)
        self.combo_sticker_mode.currentTextChanged.connect(self.on_sticker_change)
        row_mode.addWidget(self.combo_sticker_mode)
        row_mode.addStretch()
        self.card_sticker.main_layout.addLayout(row_mode)

        # Esquina
        row_corner = QHBoxLayout()
        row_corner.setSpacing(8)
        lbl_sc = QLabel(c.t("UI_LABEL_STICKER_CORNER"))
        lbl_sc.setFixedWidth(150)
        lbl_sc.setStyleSheet(f"font-weight: 600; font-size: 12px; color: {text_color}; background: transparent;")
        row_corner.addWidget(lbl_sc)
        self._sticker_labels.append(lbl_sc)
        self.lbl_title_sticker_corner = lbl_sc

        self.combo_sticker_corner = QComboBox()
        corner_map = c.t("UI_STICKER_CORNERS")
        for k, v in corner_map.items():
            self.combo_sticker_corner.addItem(v, k)
        curr_corner = self.app.config.get(c.CONFIG_KEY_STICKER_CORNER, "bottom-right")
        idx = self.combo_sticker_corner.findData(curr_corner)
        if idx >= 0:
            self.combo_sticker_corner.setCurrentIndex(idx)
        self.combo_sticker_corner.setFixedWidth(170)
        self.combo_sticker_corner.currentTextChanged.connect(self.on_sticker_change)
        row_corner.addWidget(self.combo_sticker_corner)
        row_corner.addStretch()
        self.card_sticker.main_layout.addLayout(row_corner)

        # 3. Content input row (Label + QLineEdit + Browse Button + Delete Button)
        content_row = QHBoxLayout()
        content_row.setSpacing(8)

        lbl_content = QLabel(c.t("UI_LABEL_STICKER_CONTENT"))
        lbl_content.setFixedWidth(150)
        lbl_content.setStyleSheet(f"font-weight: 600; font-size: 12px; color: {text_color}; background: transparent;")
        content_row.addWidget(lbl_content)
        self._sticker_labels.append(lbl_content)
        self.lbl_title_sticker_content = lbl_content

        st_content = self.app.config.get(c.CONFIG_KEY_STICKER_CONTENT, "")
        self.entry_sticker_content = QLineEdit()
        self.entry_sticker_content.setObjectName("StickerContentEntry")
        self.entry_sticker_content.setText(st_content)
        self.entry_sticker_content.setPlaceholderText(c.t("UI_STICKER_PLACEHOLDER_CONTENT"))
        self.entry_sticker_content.setFixedHeight(34)
        self.entry_sticker_content.textChanged.connect(self.on_sticker_change)
        content_row.addWidget(self.entry_sticker_content, 1)

        self.sticker_preview.imageDropped.connect(self.entry_sticker_content.setText)

        self.btn_browse_sticker = QPushButton()
        self.btn_browse_sticker.setObjectName("FolderBrowseBtn")
        self.btn_browse_sticker.setIcon(folder_ic)
        self.btn_browse_sticker.setIconSize(QSize(15, 15))
        self.btn_browse_sticker.setFixedSize(34, 34)
        self.btn_browse_sticker.setCursor(Qt.PointingHandCursor)
        self.btn_browse_sticker.setToolTip(c.t("UI_TOOLTIP_BROWSE_STICKER"))
        self.btn_browse_sticker.clicked.connect(self.browse_sticker)
        content_row.addWidget(self.btn_browse_sticker)
        self._browse_buttons.append(self.btn_browse_sticker)

        self.btn_clear_sticker = QPushButton()
        self.btn_clear_sticker.setObjectName("FolderClearBtn")
        self.btn_clear_sticker.setIcon(trash_ic)
        self.btn_clear_sticker.setIconSize(QSize(14, 14))
        self.btn_clear_sticker.setFixedSize(34, 34)
        self.btn_clear_sticker.setCursor(Qt.PointingHandCursor)
        self.btn_clear_sticker.setToolTip(c.t("UI_TOOLTIP_CLEAR_STICKER"))
        self.btn_clear_sticker.clicked.connect(self.clear_sticker)
        content_row.addWidget(self.btn_clear_sticker)
        self._clear_buttons.append(self.btn_clear_sticker)

        self.card_sticker.main_layout.addLayout(content_row)

        # 4. Sliders: Distancia X, Distancia Y, Zoom Sticker, Opacidad
        # Distancia X
        row_sx = QHBoxLayout()
        lbl_sx = QLabel(c.t("UI_LABEL_STICKER_X"))
        lbl_sx.setFixedWidth(150)
        lbl_sx.setStyleSheet(f"font-weight: 600; font-size: 12px; color: {text_color}; background: transparent;")
        row_sx.addWidget(lbl_sx)
        self._sticker_labels.append(lbl_sx)
        self.lbl_title_sticker_x = lbl_sx

        self.slider_sticker_x = GlassCapsuleSlider(Qt.Horizontal, parent=self, app=self.app)
        self.slider_sticker_x.set_accent_color(accent)
        self.slider_sticker_x.set_is_dark(is_dark)
        self.slider_sticker_x.setRange(0, 500)
        self.slider_sticker_x.setValue(self.app.config.get(c.CONFIG_KEY_STICKER_X, 10))
        self.slider_sticker_x.valueChanged.connect(self.on_sticker_change)
        self.slider_sticker_x.sliderReleased.connect(self.on_sticker_released)
        row_sx.addWidget(self.slider_sticker_x, 1)

        self.lbl_sticker_x = QLabel(str(self.slider_sticker_x.value()))
        self.lbl_sticker_x.setFixedWidth(40)
        self.lbl_sticker_x.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.lbl_sticker_x.setStyleSheet(f"font-weight: bold; font-size: 12px; color: {text_color}; background: transparent;")
        self.slider_sticker_x.valueChanged.connect(lambda v: self.lbl_sticker_x.setText(str(v)))
        row_sx.addWidget(self.lbl_sticker_x)
        self._sticker_val_labels.append(self.lbl_sticker_x)
        self.card_sticker.main_layout.addLayout(row_sx)

        # Distancia Y
        row_sy = QHBoxLayout()
        lbl_sy = QLabel(c.t("UI_LABEL_STICKER_Y"))
        lbl_sy.setFixedWidth(150)
        lbl_sy.setStyleSheet(f"font-weight: 600; font-size: 12px; color: {text_color}; background: transparent;")
        row_sy.addWidget(lbl_sy)
        self._sticker_labels.append(lbl_sy)
        self.lbl_title_sticker_y = lbl_sy

        self.slider_sticker_y = GlassCapsuleSlider(Qt.Horizontal, parent=self, app=self.app)
        self.slider_sticker_y.set_accent_color(accent)
        self.slider_sticker_y.set_is_dark(is_dark)
        self.slider_sticker_y.setRange(0, 500)
        self.slider_sticker_y.setValue(self.app.config.get(c.CONFIG_KEY_STICKER_Y, 10))
        self.slider_sticker_y.valueChanged.connect(self.on_sticker_change)
        self.slider_sticker_y.sliderReleased.connect(self.on_sticker_released)
        row_sy.addWidget(self.slider_sticker_y, 1)

        self.lbl_sticker_y = QLabel(str(self.slider_sticker_y.value()))
        self.lbl_sticker_y.setFixedWidth(40)
        self.lbl_sticker_y.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.lbl_sticker_y.setStyleSheet(f"font-weight: bold; font-size: 12px; color: {text_color}; background: transparent;")
        self.slider_sticker_y.valueChanged.connect(lambda v: self.lbl_sticker_y.setText(str(v)))
        row_sy.addWidget(self.lbl_sticker_y)
        self._sticker_val_labels.append(self.lbl_sticker_y)
        self.card_sticker.main_layout.addLayout(row_sy)

        # Zoom Sticker
        row_sz = QHBoxLayout()
        lbl_sz = QLabel(c.t("UI_LABEL_STICKER_ZOOM"))
        lbl_sz.setFixedWidth(150)
        lbl_sz.setStyleSheet(f"font-weight: 600; font-size: 12px; color: {text_color}; background: transparent;")
        row_sz.addWidget(lbl_sz)
        self._sticker_labels.append(lbl_sz)
        self.lbl_title_sticker_zoom = lbl_sz

        self.slider_sticker_zoom = GlassCapsuleSlider(Qt.Horizontal, parent=self, app=self.app)
        self.slider_sticker_zoom.set_accent_color(accent)
        self.slider_sticker_zoom.set_is_dark(is_dark)
        self.slider_sticker_zoom.setRange(10, 500)
        self.slider_sticker_zoom.setValue(self.app.config.get(c.CONFIG_KEY_STICKER_ZOOM, 100))
        self.slider_sticker_zoom.valueChanged.connect(self.on_sticker_change)
        self.slider_sticker_zoom.sliderReleased.connect(self.on_sticker_released)
        row_sz.addWidget(self.slider_sticker_zoom, 1)

        self.lbl_sticker_zoom = QLabel(str(self.slider_sticker_zoom.value()))
        self.lbl_sticker_zoom.setFixedWidth(40)
        self.lbl_sticker_zoom.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.lbl_sticker_zoom.setStyleSheet(f"font-weight: bold; font-size: 12px; color: {text_color}; background: transparent;")
        self.slider_sticker_zoom.valueChanged.connect(lambda v: self.lbl_sticker_zoom.setText(str(v)))
        row_sz.addWidget(self.lbl_sticker_zoom)
        self._sticker_val_labels.append(self.lbl_sticker_zoom)
        self.card_sticker.main_layout.addLayout(row_sz)

        # Opacidad
        row_so = QHBoxLayout()
        lbl_so = QLabel(c.t("UI_LABEL_STICKER_OPACITY"))
        lbl_so.setFixedWidth(150)
        lbl_so.setStyleSheet(f"font-weight: 600; font-size: 12px; color: {text_color}; background: transparent;")
        row_so.addWidget(lbl_so)
        self._sticker_labels.append(lbl_so)
        self.lbl_title_sticker_opacity = lbl_so

        self.slider_sticker_opacity = GlassCapsuleSlider(Qt.Horizontal, parent=self, app=self.app)
        self.slider_sticker_opacity.set_accent_color(accent)
        self.slider_sticker_opacity.set_is_dark(is_dark)
        self.slider_sticker_opacity.setRange(0, 100)
        self.slider_sticker_opacity.setValue(self.app.config.get(c.CONFIG_KEY_STICKER_OPACITY, 100))
        self.slider_sticker_opacity.valueChanged.connect(self.on_sticker_change)
        self.slider_sticker_opacity.sliderReleased.connect(self.on_sticker_released)
        row_so.addWidget(self.slider_sticker_opacity, 1)

        self.lbl_sticker_opacity = QLabel(str(self.slider_sticker_opacity.value()))
        self.lbl_sticker_opacity.setFixedWidth(40)
        self.lbl_sticker_opacity.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.lbl_sticker_opacity.setStyleSheet(f"font-weight: bold; font-size: 12px; color: {text_color}; background: transparent;")
        self.slider_sticker_opacity.valueChanged.connect(lambda v: self.lbl_sticker_opacity.setText(str(v)))
        row_so.addWidget(self.lbl_sticker_opacity)
        self._sticker_val_labels.append(self.lbl_sticker_opacity)
        self.card_sticker.main_layout.addLayout(row_so)

        # Update initial sticker preview
        self._update_sticker_preview_display()

        self.scroll_layout.addWidget(self.card_sticker)

    # ── Integrations ─────────────────────────────────────────────

    def setup_discord_section(self):
        # ── Card 5: Discord Rich Presence ──
        discord_icon_path = resource_path("assets/media/settings_icon_discord.svg")
        self.card_discord = SettingsOptionCard(
            icon_path=discord_icon_path,
            title=c.t("UI_DISCORD_RPC_SECTION_TITLE"),
            subtitle=c.t("UI_SETTINGS_DESC_DISCORD"),
            app=self.app,
            parent=self
        )
        self.card_discord.setMinimumHeight(175)
        self._groups["UI_DISCORD_RPC_SECTION_TITLE"] = self.card_discord

        # Body row 1: [Toggle] Activar Discord Rich Presence  [?]
        row_toggle = QHBoxLayout()
        row_toggle.setContentsMargins(60, 10, 0, 0)
        row_toggle.setSpacing(12)

        self.check_discord_rpc = ModernToggle(self, app=self.app)
        self.check_discord_rpc.setChecked(self.app.config.get(c.CONFIG_KEY_DISCORD_RPC_ENABLED, False))
        row_toggle.addWidget(self.check_discord_rpc)

        self.lbl_discord_toggle = QLabel(c.t("UI_DISCORD_RPC_CHECKBOX"))
        self.lbl_discord_toggle.setStyleSheet("font-size: 13px; font-weight: 500; color: #e2e8f0; background: transparent;")
        row_toggle.addWidget(self.lbl_discord_toggle)

        self.btn_discord_info = SettingsHelpButton(
            c.t("UI_DISCORD_RPC_CHECKBOX"), c.t("UI_DISCORD_RPC_TOOLTIP"),
            parent=self, app=self.app
        )
        row_toggle.addWidget(self.btn_discord_info)
        row_toggle.addStretch()
        self.card_discord._main_layout.addLayout(row_toggle)

        self.checks[c.CONFIG_KEY_DISCORD_RPC_ENABLED] = self.check_discord_rpc
        self.check_discord_rpc.stateChanged.connect(
            lambda state: self.app.sync_discord_rpc_ui(state == Qt.Checked.value)
        )

        # Body row 2: Discord Client ID  [ input field ]
        row_cid = QHBoxLayout()
        row_cid.setContentsMargins(60, 8, 0, 0)
        row_cid.setSpacing(14)

        self.lbl_discord_cid = QLabel(c.t("UI_DISCORD_RPC_CLIENT_ID_LABEL"))
        self.lbl_discord_cid.setStyleSheet("font-size: 13px; color: #94a3b8; font-weight: 500; background: transparent;")
        row_cid.addWidget(self.lbl_discord_cid)

        self.entry_discord_client_id = QLineEdit()
        self.entry_discord_client_id.setText(self.app.config.get(c.CONFIG_KEY_DISCORD_RPC_CLIENT_ID, ""))
        self.entry_discord_client_id.setPlaceholderText(c.DISCORD_DEFAULT_CLIENT_ID)
        self.entry_discord_client_id.setFixedHeight(34)
        row_cid.addWidget(self.entry_discord_client_id, 1)
        self.card_discord._main_layout.addLayout(row_cid)

        self.scroll_layout.addWidget(self.card_discord)

    def setup_news_section(self):
        """Card to choose which news types appear in the PlayTab carousel."""
        mode = self.app.config.get(c.CONFIG_KEY_APPEARANCE, "Dark")
        is_dark = mode == "Dark"
        text_color = "#ffffff" if is_dark else "#0f172a"

        self.card_news = SettingsSectionCard(
            title=c.t("UI_NEWS_SETTINGS_TITLE"),
            subtitle=c.t("UI_NEWS_SETTINGS_SUBTITLE"),
            parent=self,
            is_dark=is_dark,
            app=self.app,
        )
        self._groups["UI_NEWS_SETTINGS_TITLE"] = self.card_news

        row = QHBoxLayout()
        self.lbl_news_filter = QLabel(c.t("UI_NEWS_FILTER_LABEL"))
        self.lbl_news_filter.setFixedWidth(150)
        self.lbl_news_filter.setStyleSheet(
            f"font-weight: bold; font-size: 12.5px; color: {text_color}; background: transparent;"
        )
        row.addWidget(self.lbl_news_filter)

        self.combo_news_filter = QComboBox()
        for key, label in c.t("UI_NEWS_FILTERS").items():
            self.combo_news_filter.addItem(label, key)
        current = self.app.config.get(c.CONFIG_KEY_NEWS_FILTER, "both")
        index = self.combo_news_filter.findData(current)
        if index >= 0:
            self.combo_news_filter.setCurrentIndex(index)
        self.combo_news_filter.setFixedWidth(190)
        self.combo_news_filter.currentTextChanged.connect(self.on_news_filter_changed)
        row.addWidget(self.combo_news_filter)
        row.addStretch()
        self.card_news.main_layout.addLayout(row)

        self.scroll_layout.addWidget(self.card_news)

    def on_news_filter_changed(self):
        value = self.combo_news_filter.currentData() or "both"
        self.app.config_manager.set(c.CONFIG_KEY_NEWS_FILTER, value)
        if hasattr(self.app, "refresh_news"):
            self.app.refresh_news(fetch_if_needed=True)

    def setup_restore_defaults_section(self):
        # ── Card 6: Restaurar Valores por Defecto ──
        reset_icon_path = resource_path("assets/media/backup_box_icon.svg")
        if not os.path.exists(reset_icon_path):
            reset_icon_path = resource_path("assets/media/settings_icon_folder.svg")
        self.card_restore = SettingsOptionCard(
            icon_path=reset_icon_path,
            title=c.t("UI_BUTTON_RESTORE_DEFAULTS"),
            subtitle="Restablece todos los parámetros y configuraciones del launcher a sus valores predeterminados de fábrica.",
            app=self.app,
            parent=self
        )
        self._groups["UI_BUTTON_RESTORE_DEFAULTS"] = self.card_restore

        self.btn_restore = QPushButton(c.t("UI_BUTTON_RESTORE_DEFAULTS"))
        self.btn_restore.setObjectName("SaveButton")
        self.btn_restore.setFixedHeight(34)
        self.btn_restore.setCursor(Qt.PointingHandCursor)
        self.btn_restore.clicked.connect(self.app.restore_default_settings)
        self.card_restore.ctrl_layout.addWidget(self.btn_restore)
        self.scroll_layout.addWidget(self.card_restore)

    def retranslate_ui(self):
        for key, label_key in self.CATEGORIES:
            if key in self._cat_buttons:
                self._cat_buttons[key].setText(c.t(label_key))
        if hasattr(self, "_sidebar_card") and self._sidebar_card:
            self._sidebar_card.update()
        if hasattr(self, "bottom_menu") and self.bottom_menu:
            self.bottom_menu.retranslate_ui()
        for key, group in self._groups.items():
            text = c.t(key)
            if key in ("UI_LABEL_SECTION_OPACITY", "UI_LABEL_VERSION_LIST_STYLE"):
                text = text.rstrip(":")
            if hasattr(group, "setTitle"):
                group.setTitle(text)
        # General Cards dynamic retranslation
        if hasattr(self, "card_lang") and self.card_lang:
            self.card_lang.setTitle(c.t("UI_LABEL_LANGUAGE"))
            if self.card_lang.lbl_subtitle:
                self.card_lang.lbl_subtitle.setText(c.t("UI_SETTINGS_DESC_LANG"))
        if hasattr(self, "card_scale") and self.card_scale:
            self.card_scale.setTitle(c.t("UI_LABEL_UI_SCALE"))
            if self.card_scale.lbl_subtitle:
                self.card_scale.lbl_subtitle.setText(c.t("UI_SETTINGS_DESC_SCALE"))
            if hasattr(self.card_scale, "lbl_warning") and self.card_scale.lbl_warning:
                self.card_scale.lbl_warning.setText(f"⚠️ {c.t('UI_RESTART_SCALE_MSG')}")
        if hasattr(self, "card_launch_action") and self.card_launch_action:
            self.card_launch_action.setTitle(c.t("UI_LAUNCH_ACTION_LABEL"))
            if self.card_launch_action.lbl_subtitle:
                self.card_launch_action.lbl_subtitle.setText(c.t("UI_SETTINGS_DESC_LAUNCH_ACTION"))
            if hasattr(self, "combo_launch_action"):
                curr_act = self.combo_launch_action.currentData()
                self.combo_launch_action.blockSignals(True)
                self.combo_launch_action.clear()
                self.combo_launch_action.addItem(c.t("UI_LAUNCH_ACTION_NONE"), c.LAUNCH_ACTION_NONE)
                self.combo_launch_action.addItem(c.t("UI_LAUNCH_ACTION_HIDE"), c.LAUNCH_ACTION_HIDE)
                self.combo_launch_action.addItem(c.t("UI_LAUNCH_ACTION_CLOSE"), c.LAUNCH_ACTION_CLOSE)
                idx_act = self.combo_launch_action.findData(curr_act)
                if idx_act >= 0:
                    self.combo_launch_action.setCurrentIndex(idx_act)
                self.combo_launch_action.blockSignals(False)
        if hasattr(self, "card_profiles") and self.card_profiles:
            self.card_profiles.setTitle(c.t("UI_PROFILES_MANAGER_TITLE"))
            if self.card_profiles.lbl_subtitle:
                self.card_profiles.lbl_subtitle.setText(c.t("UI_SETTINGS_DESC_PROFILES"))
        if hasattr(self, "card_discord") and self.card_discord:
            self.card_discord.setTitle(c.t("UI_DISCORD_RPC_SECTION_TITLE"))
            if self.card_discord.lbl_subtitle:
                self.card_discord.lbl_subtitle.setText(c.t("UI_SETTINGS_DESC_DISCORD"))
        if hasattr(self, "lbl_discord_toggle"):
            self.lbl_discord_toggle.setText(c.t("UI_DISCORD_RPC_CHECKBOX"))
        if hasattr(self, "lbl_discord_cid"):
            self.lbl_discord_cid.setText(c.t("UI_DISCORD_RPC_CLIENT_ID_LABEL"))
        if hasattr(self, "card_news") and self.card_news:
            self.card_news.setTitle(c.t("UI_NEWS_SETTINGS_TITLE"))
            if self.card_news.lbl_subtitle:
                self.card_news.lbl_subtitle.setText(c.t("UI_NEWS_SETTINGS_SUBTITLE"))
        if hasattr(self, "lbl_news_filter"):
            self.lbl_news_filter.setText(c.t("UI_NEWS_FILTER_LABEL"))
        if hasattr(self, "combo_news_filter"):
            current_news_filter = self.combo_news_filter.currentData() or "both"
            self.combo_news_filter.blockSignals(True)
            self.combo_news_filter.clear()
            for key, label in c.t("UI_NEWS_FILTERS").items():
                self.combo_news_filter.addItem(label, key)
            news_index = self.combo_news_filter.findData(current_news_filter)
            if news_index >= 0:
                self.combo_news_filter.setCurrentIndex(news_index)
            self.combo_news_filter.blockSignals(False)
        if hasattr(self, "card_restore") and self.card_restore:
            self.card_restore.setTitle(c.t("UI_BUTTON_RESTORE_DEFAULTS"))

        # Launch Cards dynamic retranslation
        if hasattr(self, "lbl_launch_header_title"):
            self.lbl_launch_header_title.setText(c.t("UI_CATEGORY_LAUNCH"))
        if hasattr(self, "lbl_launch_slogan") and self.lbl_launch_slogan:
            self.lbl_launch_slogan.setText(c.t("UI_SETTINGS_SLOGAN_LAUNCH"))
        if hasattr(self, "lbl_bin_mode_title") and self.lbl_bin_mode_title:
            self.lbl_bin_mode_title.setText(c.t("UI_LABEL_BIN_MODE").rstrip(":"))
        if hasattr(self, "combo_settings_mode") and hasattr(self.combo_settings_mode, "setTabTitle"):
            self.combo_settings_mode.setTabTitle(c.t("UI_LABEL_BIN_MODE").rstrip(":"))

        if hasattr(self, "card_bin_paths") and self.card_bin_paths:
            self.card_bin_paths.setTitle(c.t("UI_LABEL_BINARY_PATHS"))
            if self.card_bin_paths.lbl_subtitle:
                self.card_bin_paths.lbl_subtitle.setText(c.t("UI_SETTINGS_DESC_BINARY_PATHS"))
        if hasattr(self, "card_bin_folder") and self.card_bin_folder:
            self.card_bin_folder.setTitle(c.t("UI_LABEL_BIN_FOLDER").rstrip(":"))
            if self.card_bin_folder.lbl_subtitle:
                self.card_bin_folder.lbl_subtitle.setText(c.t("UI_SETTINGS_DESC_BIN_FOLDER"))
        if hasattr(self, "card_libs") and self.card_libs:
            self.card_libs.setTitle(c.t("UI_LABEL_MC_LIBS_PATH").rstrip(":"))
            if self.card_libs.lbl_subtitle:
                self.card_libs.lbl_subtitle.setText(c.t("UI_SETTINGS_DESC_MC_LIBS"))
        if hasattr(self, "card_graphics") and self.card_graphics:
            self.card_graphics.setTitle(c.t("UI_GC_GRAPHICS"))
            if self.card_graphics.lbl_subtitle:
                self.card_graphics.lbl_subtitle.setText(c.t("UI_SETTINGS_DESC_GRAPHICS"))

        if hasattr(self, "lbl_auto_detect_note"):
            self.lbl_auto_detect_note.setText(c.t("UI_SETTINGS_NOTE_AUTO_DETECT"))
        if hasattr(self, "btn_resolve"):
            self.btn_resolve.setText(f"🔍 {c.t('UI_BUTTON_AUTO_RESOLVE')}")
        if hasattr(self, "btn_resolve_libs"):
            self.btn_resolve_libs.setText(f"🔍 {c.t('UI_BUTTON_AUTO_RESOLVE')}")
        if hasattr(self, "cb_custom_env"):
            self.cb_custom_env.setText(c.t("UI_CUSTOM_ARGS_CHECKBOX"))
        if hasattr(self, "lbl_custom_vars_title"):
            self.lbl_custom_vars_title.setText(c.t("UI_CUSTOM_ARGS_LABEL"))
        if hasattr(self, "btn_help_env") and self.btn_help_env:
            self.btn_help_env.update_info(c.t("UI_CUSTOM_ARGS_CHECKBOX"), c.t("UI_CUSTOM_ARGS_TOOLTIP"))

        if hasattr(self, "_perf_checkboxes_map"):
            for cb, btn_info, label_key, tooltip_key in self._perf_checkboxes_map:
                cb.setText(c.t(label_key))
                btn_info.update_info(c.t(label_key), c.t(tooltip_key))

        if hasattr(self, "_binary_labels_map"):
            binary_titles_map = {
                c.CONFIG_KEY_CLIENT: (c.t("UI_LABEL_CLIENT_GAME"), c.t("UI_BIN_DESC_CLIENT")),
                c.CONFIG_KEY_EXTRACT: (c.t("UI_LABEL_EXTRACTOR_APK"), c.t("UI_BIN_DESC_EXTRACT")),
                c.CONFIG_KEY_SIGNIN_UI: (c.t("UI_LABEL_SIGNIN_UI"), c.t("UI_BIN_DESC_SIGNIN_UI")),
                c.CONFIG_KEY_GPLAYDL: (c.t("UI_LABEL_GPLAYDL"), c.t("UI_BIN_DESC_GPLAYDL")),
                c.CONFIG_KEY_GPLAYVER: (c.t("UI_LABEL_GPLAYVER"), c.t("UI_BIN_DESC_GPLAYVER")),
                c.CONFIG_KEY_WEBVIEW: (c.t("UI_LABEL_WEBVIEW_OPTIONAL"), c.t("UI_BIN_DESC_WEBVIEW")),
                c.CONFIG_KEY_ERROR: (c.t("UI_LABEL_ERROR_HANDLER_OPTIONAL"), c.t("UI_BIN_DESC_ERROR")),
                c.CONFIG_KEY_MSA_DAEMON: (c.t("UI_LABEL_MSA_DAEMON"), c.t("UI_BIN_DESC_MSA_DAEMON")),
            }
            for k, (lbl_t, lbl_d, b_more) in self._binary_labels_map.items():
                if k in binary_titles_map:
                    clean_t = binary_titles_map[k][0].rstrip(":")
                    lbl_t.setText(clean_t)
                    lbl_d.setText(binary_titles_map[k][1])

        if hasattr(self, "btn_save"):
            self.btn_save.setText(c.t("UI_BUTTON_SAVE_SETTINGS"))
        if hasattr(self, "btn_restore"):
            self.btn_restore.setText(c.t("UI_BUTTON_RESTORE_DEFAULTS"))
        for widget, label_key in self._retranslate_labels:
            widget.setText(c.t(label_key))
        if hasattr(self, "modes"):
            for k, btn in self.modes.items():
                btn.setText(c.t("UI_APPEARANCE_MODES").get(k, k))
        if hasattr(self, "lbl_footer_version"):
            self.lbl_footer_version.setText(
                f"{c.t('UI_FOOTER_PROJECT_NAME')} - v{c.VERSION_LAUNCHER}"
            )
            self.lbl_footer_version.setToolTip(c.t("UI_FOOTER_CHANGELOG_TOOLTIP"))
        if hasattr(self, "entry_bin_folder"):
            self.entry_bin_folder.setPlaceholderText(c.t("UI_LABEL_BIN_FOLDER").rstrip(":"))
        if hasattr(self, "entry_mc_libs"):
            self.entry_mc_libs.setPlaceholderText(c.t("UI_LABEL_MC_LIBS_PATH").rstrip(":"))
        if hasattr(self, "comic_color_panel") and self.comic_color_panel:
            self.comic_color_panel.retranslate()

        if hasattr(self, "unsaved_card") and self.unsaved_card:
            self.unsaved_card.retranslate_ui()

        # Appearance - Version Style & Sliders
        if hasattr(self, "lbl_appearance_mode"):
            self.lbl_appearance_mode.setText(c.t("UI_LABEL_APPEARANCE_MODE"))
        if hasattr(self, "lbl_title_list_style"):
            self.lbl_title_list_style.setText(c.t("UI_LABEL_STYLE"))
        if hasattr(self, "lbl_title_icon_size"):
            self.lbl_title_icon_size.setText(c.t("UI_LABEL_ICON_SIZE"))
        if hasattr(self, "lbl_title_title_size"):
            self.lbl_title_title_size.setText(c.t("UI_LABEL_TITLE_SIZE"))
        if hasattr(self, "lbl_title_card_width"):
            self.lbl_title_card_width.setText(c.t("UI_LABEL_CARD_WIDTH"))
        if hasattr(self, "lbl_title_card_height"):
            self.lbl_title_card_height.setText(c.t("UI_LABEL_CARD_HEIGHT"))
        if hasattr(self, "combo_list_style"):
            curr_style = self.combo_list_style.currentData()
            self.combo_list_style.blockSignals(True)
            self.combo_list_style.clear()
            for k, v in c.t("UI_LIST_STYLES").items():
                self.combo_list_style.addItem(v, k)
            idx = self.combo_list_style.findData(curr_style)
            if idx >= 0:
                self.combo_list_style.setCurrentIndex(idx)
            self.combo_list_style.blockSignals(False)

        # Appearance - Background Section
        if hasattr(self, "bg_preview") and self.bg_preview:
            self.bg_preview.set_placeholders(c.t("UI_BG_PREVIEW_TITLE"), c.t("UI_BG_PREVIEW_HINT"))
        if hasattr(self, "lbl_title_bg_path"):
            self.lbl_title_bg_path.setText(c.t("UI_LABEL_BG_PATH"))
        if hasattr(self, "lbl_title_bg_x"):
            self.lbl_title_bg_x.setText(c.t("UI_LABEL_BG_X"))
        if hasattr(self, "lbl_title_bg_y"):
            self.lbl_title_bg_y.setText(c.t("UI_LABEL_BG_Y"))
        if hasattr(self, "lbl_title_bg_opacity"):
            self.lbl_title_bg_opacity.setText(c.t("UI_LABEL_BG_OPACITY"))
        if hasattr(self, "lbl_title_bg_zoom"):
            self.lbl_title_bg_zoom.setText(c.t("UI_LABEL_BG_ZOOM"))
        if hasattr(self, "entry_bg_path"):
            self.entry_bg_path.setPlaceholderText(c.t("UI_BG_PLACEHOLDER_PATH"))
        if hasattr(self, "btn_browse_bg"):
            self.btn_browse_bg.setToolTip(c.t("UI_TOOLTIP_BROWSE_BG"))
        if hasattr(self, "btn_clear_bg"):
            self.btn_clear_bg.setToolTip(c.t("UI_SETTINGS_RESET_BG_TOOLTIP"))

        # Appearance - Sticker Section
        if hasattr(self, "sticker_preview") and self.sticker_preview:
            self.sticker_preview.set_placeholders(c.t("UI_STICKER_PREVIEW_TITLE"), c.t("UI_STICKER_PREVIEW_HINT"))
        if hasattr(self, "lbl_title_sticker_mode"):
            self.lbl_title_sticker_mode.setText(c.t("UI_LABEL_STICKER_MODE"))
        if hasattr(self, "lbl_title_sticker_corner"):
            self.lbl_title_sticker_corner.setText(c.t("UI_LABEL_STICKER_CORNER"))
        if hasattr(self, "lbl_title_sticker_content"):
            self.lbl_title_sticker_content.setText(c.t("UI_LABEL_STICKER_CONTENT"))
        if hasattr(self, "lbl_title_sticker_x"):
            self.lbl_title_sticker_x.setText(c.t("UI_LABEL_STICKER_X"))
        if hasattr(self, "lbl_title_sticker_y"):
            self.lbl_title_sticker_y.setText(c.t("UI_LABEL_STICKER_Y"))
        if hasattr(self, "lbl_title_sticker_zoom"):
            self.lbl_title_sticker_zoom.setText(c.t("UI_LABEL_STICKER_ZOOM"))
        if hasattr(self, "lbl_title_sticker_opacity"):
            self.lbl_title_sticker_opacity.setText(c.t("UI_LABEL_STICKER_OPACITY"))
        if hasattr(self, "combo_sticker_mode"):
            curr_m = self.combo_sticker_mode.currentData()
            self.combo_sticker_mode.blockSignals(True)
            self.combo_sticker_mode.clear()
            for k, v in c.t("UI_STICKER_MODES").items():
                self.combo_sticker_mode.addItem(v, k)
            idx_m = self.combo_sticker_mode.findData(curr_m)
            if idx_m >= 0:
                self.combo_sticker_mode.setCurrentIndex(idx_m)
            self.combo_sticker_mode.blockSignals(False)
        if hasattr(self, "combo_sticker_corner"):
            curr_c = self.combo_sticker_corner.currentData()
            self.combo_sticker_corner.blockSignals(True)
            self.combo_sticker_corner.clear()
            for k, v in c.t("UI_STICKER_CORNERS").items():
                self.combo_sticker_corner.addItem(v, k)
            idx_c = self.combo_sticker_corner.findData(curr_c)
            if idx_c >= 0:
                self.combo_sticker_corner.setCurrentIndex(idx_c)
            self.combo_sticker_corner.blockSignals(False)
        if hasattr(self, "entry_sticker_content"):
            self.entry_sticker_content.setPlaceholderText(c.t("UI_STICKER_PLACEHOLDER_CONTENT"))
        if hasattr(self, "btn_browse_sticker"):
            self.btn_browse_sticker.setToolTip(c.t("UI_TOOLTIP_BROWSE_STICKER"))
        if hasattr(self, "btn_clear_sticker"):
            self.btn_clear_sticker.setToolTip(c.t("UI_TOOLTIP_CLEAR_STICKER"))

    # ── Helpers ──────────────────────────────────────────────────

    def _get_tinted_icon(self, path, size=16, color=None):
        if not path or not os.path.exists(path):
            return QIcon()
        is_dark = self.app.config.get(c.CONFIG_KEY_APPEARANCE, "Dark") == "Dark"
        orig_pix = QPixmap(path)
        if orig_pix.isNull():
            return QIcon(path)
        tinted = QPixmap(orig_pix.size())
        tinted.fill(Qt.transparent)
        tp = QPainter(tinted)
        tp.drawPixmap(0, 0, orig_pix)
        tp.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
        fill_color = QColor(color) if color else QColor("#e2e8f0" if is_dark else "#1e293b")
        tp.fillRect(tinted.rect(), fill_color)
        tp.end()
        return QIcon(tinted.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def browse_path(self, key, entry):
        path = ask_open_filename_native(self.app, title=f"{c.t('UI_OPEN_FILE_TITLE')}")
        if path:
            entry.setText(path)

    def browse_libs(self):
        path = ask_directory_native(self.app, title=f"{c.t('UI_OPEN_FILE_TITLE')}")
        if path:
            self.entry_mc_libs.setText(path)

    def browse_bin_folder(self):
        path = ask_directory_native(self.app, title=f"{c.t('UI_LABEL_BIN_FOLDER')}")
        if path:
            self.entry_bin_folder.setText(path)
            self.auto_resolve_binaries()

    BINARY_SLOT_NAMES = {
        c.CONFIG_KEY_CLIENT: ["mcpelauncher-client"],
        c.CONFIG_KEY_EXTRACT: ["mcpelauncher-extract"],
        c.CONFIG_KEY_SIGNIN_UI: ["playdl-signin-ui-qt", "signin-ui-qt"],
        c.CONFIG_KEY_GPLAYDL: ["gplaydl"],
        c.CONFIG_KEY_GPLAYVER: ["gplayver"],
        c.CONFIG_KEY_MSA_DAEMON: ["msa-daemon"],
        c.CONFIG_KEY_WEBVIEW: ["mcpelauncher-webview"],
        c.CONFIG_KEY_ERROR: ["mcpelauncher-error"],
    }

    def auto_resolve_binaries(self):
        """Scan the selected binary folder and fill each slot that has a match."""
        folder = self.entry_bin_folder.text().strip()
        if not folder or not os.path.isdir(folder):
            from src.gui import custom_dialogs as messagebox
            messagebox.showwarning(self, c.t("UI_ERROR_TITLE"), c.t("UI_BIN_FOLDER_INVALID"))
            return
        # Prefer a "bin" subfolder common in mcpelauncher installs.
        candidates = [folder]
        bin_sub = os.path.join(folder, "bin")
        if os.path.isdir(bin_sub):
            candidates.insert(0, bin_sub)

        found = {k: False for k in self.BINARY_SLOT_NAMES}
        for base in candidates:
            if not os.path.isdir(base):
                continue
            for entry in os.listdir(base):
                full = os.path.join(base, entry)
                if not os.path.isfile(full):
                    continue
                base_key = os.path.basename(entry)
                for slot, names in self.BINARY_SLOT_NAMES.items():
                    if base_key in names and not found[slot]:
                        e, b, _ = self.inputs[slot]
                        e.setText(full)
                        found[slot] = True

        if any(found.values()):
            from src.gui import custom_dialogs as messagebox
            resolved = [k for k, v in found.items() if v]
            messagebox.showinfo(
                self, c.t("UI_SUCCESS_TITLE"),
                c.t("UI_BIN_AUTO_RESOLVED", count=len(resolved))
            )
        else:
            from src.gui import custom_dialogs as messagebox
            messagebox.showwarning(self, c.t("UI_ERROR_TITLE"), c.t("UI_BIN_AUTO_NONE"))

    def auto_resolve_libs(self):
        """Auto-detect or validate mcpelauncher library directory."""
        from src.gui import custom_dialogs as messagebox
        current = self.entry_mc_libs.text().strip()
        if current and os.path.isdir(current):
            messagebox.showinfo(self, c.t("UI_SUCCESS_TITLE"), f"Carpeta de librerías válida:\n{current}")
            return

        bin_folder = self.entry_bin_folder.text().strip()
        candidates = []
        if bin_folder and os.path.isdir(bin_folder):
            candidates.append(bin_folder)
            candidates.append(os.path.join(bin_folder, "bin"))
            candidates.append(os.path.join(bin_folder, "lib"))

        candidates.extend([
            os.path.join(self.app.active_path, "bin"),
            "/usr/local/bin",
            "/usr/bin",
            "/usr/lib/mcpelauncher",
            "/usr/lib64/mcpelauncher",
            os.path.expanduser("~/.local/bin"),
        ])

        found_path = None
        for path in candidates:
            if os.path.isdir(path):
                if (os.path.exists(os.path.join(path, "mcpelauncher-client")) or
                    os.path.exists(os.path.join(path, "msa-daemon"))):
                    found_path = path
                    break

        if not found_path:
            for path in candidates:
                if os.path.isdir(path):
                    found_path = path
                    break

        if found_path:
            self.entry_mc_libs.setText(found_path)
            self.app.config_manager.set(c.CONFIG_KEY_MC_LIBS_PATH, found_path)
            messagebox.showinfo(self, c.t("UI_SUCCESS_TITLE"), f"Ruta resuelta automáticamente:\n{found_path}")
        else:
            messagebox.showwarning(self, c.t("UI_ERROR_TITLE"), "No se pudo detectar automáticamente la ruta de librerías.")

    def _on_binary_more_clicked(self, key, entry):
        from PySide6.QtWidgets import QMenu
        from PySide6.QtGui import QAction, QGuiApplication, QDesktopServices, QCursor
        from PySide6.QtCore import QPoint, QUrl
        menu = QMenu(self)
        is_dark = self.app.config.get(c.CONFIG_KEY_APPEARANCE, "Dark") == "Dark"
        menu_bg = "#1e2430" if is_dark else "#ffffff"
        menu_text = "#e2e8f0" if is_dark else "#1e293b"
        menu_border = "#334155" if is_dark else "#cbd5e1"
        menu_hover = "#2a3447" if is_dark else "#f1f5f9"
        menu.setStyleSheet(f"""
            QMenu {{
                background-color: {menu_bg};
                color: {menu_text};
                border: 1px solid {menu_border};
                border-radius: 8px;
                padding: 4px;
            }}
            QMenu::item {{
                padding: 6px 14px;
                border-radius: 6px;
                font-size: 12px;
            }}
            QMenu::item:selected {{
                background-color: {menu_hover};
            }}
        """)

        act_clear = QAction("Limpiar ruta", self)
        act_clear.triggered.connect(lambda: entry.setText(""))
        menu.addAction(act_clear)

        act_copy = QAction("Copiar ruta", self)
        act_copy.triggered.connect(lambda: QGuiApplication.clipboard().setText(entry.text()))
        menu.addAction(act_copy)

        current_path = entry.text().strip()
        if current_path and os.path.exists(current_path):
            act_open_dir = QAction("Abrir carpeta contenedora", self)
            folder = os.path.dirname(current_path) if os.path.isfile(current_path) else current_path
            act_open_dir.triggered.connect(lambda f=folder: open_folder(f))
            menu.addAction(act_open_dir)

        sender = self.sender()
        if sender:
            menu.exec(sender.mapToGlobal(QPoint(0, sender.height() + 2)))
        else:
            menu.exec(QCursor.pos())

    def update_binary_version_info(self):
        if self.lbl_binary_version is None:
            return
        mode = self.app.config.get(c.CONFIG_KEY_MODE, c.t("UI_DEFAULT_MODE"))
        if mode == c.MODE_BIN_FLATPAK or self.app.running_in_flatpak:
            self.lbl_binary_version.setText(c.BINARY_VERSION_INFO)
        else:
            info_path = os.path.join(self.app.compiled_path, "info.txt")
            if os.path.exists(info_path):
                try:
                    with open(info_path, "r", encoding="utf-8") as f:
                        lines = f.readlines()
                        if len(lines) >= 2:
                            self.lbl_binary_version.setText(lines[1].strip())
                        else:
                            self.lbl_binary_version.setText(c.BINARY_VERSION_FALLBACK)
                except (OSError, UnicodeDecodeError) as e:
                    logger.debug(f"Could not read binary info.txt: {e}")
                    self.lbl_binary_version.setText(c.BINARY_VERSION_FALLBACK)
            else:
                self.lbl_binary_version.setText(c.BINARY_VERSION_FALLBACK)

    def on_settings_mode_change(self, display_name):
        mode_key = self.combo_settings_mode.currentData() or c.MODE_BIN_SYSTEM
        is_flatpak = mode_key == c.MODE_BIN_FLATPAK
        is_custom = mode_key == c.MODE_BIN_CUSTOM
        if hasattr(self, "frame_flatpak_id"):
            self.frame_flatpak_id.setVisible(is_flatpak)
        if hasattr(self, "lbl_flatpak_id"):
            self.lbl_flatpak_id.setVisible(is_flatpak)
        if hasattr(self, "card_bin_folder"):
            self.card_bin_folder.setVisible(is_custom)
        elif hasattr(self, "binfolder_group"):
            self.binfolder_group.setVisible(is_custom)
        if hasattr(self, "card_libs"):
            self.card_libs.setVisible(is_custom)
        elif hasattr(self, "libs_group"):
            self.libs_group.setVisible(is_custom)
        if hasattr(self, "binary_rows_container"):
            self.binary_rows_container.setVisible(is_custom)
        if hasattr(self, "lbl_non_custom_mode_info"):
            self.lbl_non_custom_mode_info.setVisible(not is_custom)
        for key, (e, b, parent) in self.inputs.items():
            e.setEnabled(is_custom)
            b.setEnabled(is_custom)
        self.update_binary_version_info()

    def toggle_custom_env(self):
        enabled = self.cb_custom_env.isChecked()
        if c.CONFIG_KEY_NVIDIA_PRIME in self.checks:
            self.checks[c.CONFIG_KEY_NVIDIA_PRIME].setEnabled(not enabled)
        if c.CONFIG_KEY_ZINK_MODE in self.checks:
            self.checks[c.CONFIG_KEY_ZINK_MODE].setEnabled(not enabled)
        self.entry_custom_vars.setEnabled(enabled)
        mode = self.app.config.get(c.CONFIG_KEY_APPEARANCE, "Dark")
        if enabled:
            text_color = "white" if mode == "Dark" else "#242424"
            self.f_custom_vars.setStyleSheet("")
            self.entry_custom_vars.setStyleSheet(
                f"color: {text_color}; padding: 4px; border: 1px solid {'#444' if mode == 'Dark' else '#ccc'}; border-radius: 6px; background-color: {'#333' if mode == 'Dark' else '#fff'};"
            )
        else:
            disabled_text = "#666" if mode == "Dark" else "#999"
            disabled_bg = "#2a2a2a" if mode == "Dark" else "#f0f0f0"
            self.f_custom_vars.setStyleSheet("")
            self.entry_custom_vars.setStyleSheet(
                f"color: {disabled_text}; background-color: {disabled_bg}; border: 1px dashed {'#555' if mode == 'Dark' else '#bbb'}; border-radius: 6px;"
            )

    # ── Slots ────────────────────────────────────────────────────

    def _on_theme_btn_clicked(self, theme_key):
        if hasattr(self, 'combo_theme'):
            self.combo_theme.deleteLater()
            del self.combo_theme
        self._update_theme_btns(theme_key)
        self.app.change_appearance("color", theme_key)

    def _update_theme_btns(self, selected_key):
        if hasattr(self, "comic_color_panel") and self.comic_color_panel:
            self.comic_color_panel.setSelectedTheme(selected_key)

    def _refresh_per_widget_styles(self):
        mode = self.app.config.get(c.CONFIG_KEY_APPEARANCE, "Dark")
        theme_color = self.app.config.get(c.CONFIG_KEY_COLOR_THEME, "blue")
        accent = c.THEME_COLOR_MAP.get(theme_color, "#1f6aa5")
        text_color = "#DCE4EE" if mode == "Dark" else "#1a1a1a"
        frame_bg = "#3a3a3a" if mode == "Dark" else "#e8e8e8"
        input_bg = "#2a2a2a" if mode == "Dark" else "#ffffff"
        input_text = "#ffffff" if mode == "Dark" else "#1a1a1a"
        input_border = "#555555" if mode == "Dark" else "#c1c9d4"
        slider_groove = "#4a4a4a" if mode == "Dark" else "#c9c9c9"
        combo_qss = f"""
            QComboBox {{
                background-color: {input_bg};
                color: {input_text};
                border: 1px solid {input_border};
                border-radius: 8px;
                padding: 6px 14px;
                font-size: 13px;
                font-weight: 500;
                min-height: 24px;
                min-width: 220px;
                background-clip: padding-box;
            }}
            QComboBox:hover {{
                border: 1px solid {accent};
                background-color: {"rgba(255, 255, 255, 0.08)" if mode == "Dark" else "rgba(0, 0, 0, 0.06)"};
            }}
            QComboBox:focus {{ border: 1px solid {accent}; }}
            QComboBox::drop-down {{
                border: none; width: 28px; background: transparent;
                subcontrol-origin: padding;
                subcontrol-position: top right;
            }}
            QComboBox::down-arrow {{
                width: 10px;
                height: 10px;
                margin-right: 8px;
            }}
            QComboBox QAbstractItemView {{
                background-color: {input_bg};
                color: {input_text};
                border: 1px solid {input_border};
                border-radius: 8px;
                padding: 4px;
                selection-background-color: {accent};
                selection-color: white;
                outline: none;
            }}
            QComboBox QAbstractItemView::item {{
                padding: 6px 12px;
                min-height: 28px;
                border-radius: 6px;
            }}
            QComboBox QAbstractItemView::item:hover {{
                background-color: {"rgba(255, 255, 255, 0.10)" if mode == "Dark" else "rgba(0, 0, 0, 0.08)"};
            }}
        """

        line_qss = f"""
            QLineEdit {{
                background-color: {input_bg};
                color: {input_text};
                border: 1px solid {input_border};
                border-radius: 8px;
                padding: 6px 12px;
                font-size: 13px;
            }}
            QLineEdit:focus {{ border: 1px solid {accent}; }}
        """

        slider_qss = f"""
            QSlider {{
                min-height: 24px;
            }}
            QSlider::groove:horizontal {{
                background: {slider_groove};
                height: 6px;
                border-radius: 3px;
                border: 1px solid {input_border};
                margin: 2px 0;
            }}
            QSlider::handle:horizontal {{
                background: {accent};
                border: 1px solid {input_border};
                width: 16px;
                height: 16px;
                margin: -3px 0;
                border-radius: 8px;
            }}
            QSlider::sub-page:horizontal {{
                background: {accent};
                border-radius: 3px;
            }}
        """

        for label in self._appearance_labels:
            label.setStyleSheet(f"font-weight: bold; font-size: 12px; color: {text_color};")

        muted_color = "#aaaaaa" if mode == "Dark" else "#555555"
        if hasattr(self, "lbl_binary_version"):
            self.lbl_binary_version.setStyleSheet(f"color: {muted_color}; font-size: 11px;")

        for card_name in ["card_lang", "card_scale", "card_launch_action", "card_profiles", "card_discord",
                          "card_bin_paths", "card_bin_folder", "card_libs", "card_graphics",
                          "card_theme_mode", "card_version_style", "card_section_opacity",
                          "card_background", "card_sticker"]:
            c_widget = getattr(self, card_name, None)
            if c_widget is not None and hasattr(c_widget, "update_styles"):
                c_widget.update_styles()

        is_dark_val = (mode == "Dark")
        if hasattr(self, "lbl_launch_header_title"):
            self.lbl_launch_header_title.setStyleSheet(f"font-size: 17px; font-weight: bold; color: {'#f8fafc' if is_dark_val else '#0f172a'}; background: transparent;")
        if hasattr(self, "lbl_launch_header_sub"):
            self.lbl_launch_header_sub.setStyleSheet(f"font-size: 11px; color: {'#94a3b8' if is_dark_val else '#64748b'}; background: transparent;")
        if hasattr(self, "lbl_launch_slogan") and self.lbl_launch_slogan:
            self.lbl_launch_slogan.setStyleSheet(f"font-size: 10px; font-weight: 700; color: {'#38bdf8' if is_dark_val else '#0284c7'}; background: transparent; letter-spacing: 0.5px;")
        if hasattr(self, "lbl_bin_mode_title") and self.lbl_bin_mode_title:
            self.lbl_bin_mode_title.setStyleSheet(f"font-size: 11px; font-weight: bold; color: {'#cbd5e1' if is_dark_val else '#334155'}; background: transparent;")
        if hasattr(self, "combo_settings_mode") and hasattr(self.combo_settings_mode, "update_styles"):
            self.combo_settings_mode.update_styles()
        if hasattr(self, "lbl_non_custom_mode_info"):
            self.lbl_non_custom_mode_info.setStyleSheet(f"font-size: 11px; color: {'#94a3b8' if is_dark_val else '#64748b'}; padding: 6px 2px; background: transparent;")
        if hasattr(self, "lbl_auto_detect_note"):
            self.lbl_auto_detect_note.setStyleSheet(f"font-size: 10.5px; color: {'#cbd5e1' if is_dark_val else '#334155'}; background: transparent;")
        if hasattr(self, "lbl_custom_vars_title"):
            self.lbl_custom_vars_title.setStyleSheet(f"font-size: 11px; font-weight: 500; color: {'#cbd5e1' if is_dark_val else '#334155'}; background: transparent;")

        browse_btn_qss = f"""
            QPushButton#BinaryBrowseBtn, QPushButton#FolderBrowseBtn {{
                background-color: {'rgba(255, 255, 255, 0.05)' if is_dark_val else 'rgba(0, 0, 0, 0.04)'};
                border: 1px solid {'rgba(255, 255, 255, 0.08)' if is_dark_val else 'rgba(0, 0, 0, 0.10)'};
                border-radius: 6px;
                padding: 2px;
            }}
            QPushButton#BinaryBrowseBtn:hover, QPushButton#FolderBrowseBtn:hover {{
                background-color: {'rgba(255, 255, 255, 0.12)' if is_dark_val else 'rgba(0, 0, 0, 0.08)'};
                border-color: {'rgba(255, 255, 255, 0.20)' if is_dark_val else 'rgba(0, 0, 0, 0.18)'};
            }}
        """

        more_btn_qss = f"""
            QPushButton#BinaryMoreBtn {{
                background-color: {'rgba(255, 255, 255, 0.05)' if is_dark_val else 'rgba(0, 0, 0, 0.04)'};
                border: 1px solid {'rgba(255, 255, 255, 0.08)' if is_dark_val else 'rgba(0, 0, 0, 0.10)'};
                border-radius: 6px;
                padding: 2px;
                color: {'#cbd5e1' if is_dark_val else '#475569'};
                font-weight: bold;
                font-size: 13px;
            }}
            QPushButton#BinaryMoreBtn:hover {{
                background-color: {'rgba(255, 255, 255, 0.12)' if is_dark_val else 'rgba(0, 0, 0, 0.08)'};
                border-color: {'rgba(255, 255, 255, 0.20)' if is_dark_val else 'rgba(0, 0, 0, 0.18)'};
                color: {'#ffffff' if is_dark_val else '#0f172a'};
            }}
        """

        ac = QColor(accent)
        ac_r, ac_g, ac_b = ac.red(), ac.green(), ac.blue()

        resolve_btn_qss = f"""
            QPushButton#ResolveButton {{
                background-color: rgba({ac_r}, {ac_g}, {ac_b}, 0.14);
                border: 1px solid rgba({ac_r}, {ac_g}, {ac_b}, 0.38);
                border-radius: 6px;
                padding: 4px 12px;
                font-size: 11px;
                font-weight: 600;
                color: {accent};
            }}
            QPushButton#ResolveButton:hover {{
                background-color: rgba({ac_r}, {ac_g}, {ac_b}, 0.28);
                border-color: rgba({ac_r}, {ac_g}, {ac_b}, 0.65);
                color: {'#ffffff' if is_dark_val else '#000000'};
            }}
        """

        libs_note_qss = f"""
            QFrame#LibsInfoNote {{
                background-color: rgba({ac_r}, {ac_g}, {ac_b}, 0.08);
                border: 1px solid rgba({ac_r}, {ac_g}, {ac_b}, 0.26);
                border-radius: 8px;
            }}
        """

        divider_qss = f"""
            QFrame#GraphicsDivider {{
                background-color: {'rgba(255, 255, 255, 0.08)' if is_dark_val else 'rgba(0, 0, 0, 0.08)'};
                border: none;
            }}
        """

        checkbox_qss = f"""
            QCheckBox#SettingsCheckbox {{
                font-size: 12px;
                font-weight: 500;
                color: {'#e2e8f0' if is_dark_val else '#1e293b'};
                spacing: 8px;
                background: transparent;
            }}
            QCheckBox#SettingsCheckbox:hover {{
                color: {'#ffffff' if is_dark_val else '#0f172a'};
            }}
        """

        folder_svg = resource_path("assets/media/folder_browse_icon.svg")
        tinted_folder_icon = self._get_tinted_icon(folder_svg, 16)
        if hasattr(self, "_browse_buttons"):
            for btn in self._browse_buttons:
                btn.setIcon(tinted_folder_icon)

        more_svg = resource_path("assets/media/settings_more_dots.svg")
        tinted_more_icon = self._get_tinted_icon(more_svg, 14)
        if hasattr(self, "_more_buttons"):
            for btn in self._more_buttons:
                btn.setIcon(tinted_more_icon)

        if hasattr(self, "_binary_labels_map"):
            for key, (lbl_t, lbl_d, b_more) in self._binary_labels_map.items():
                lbl_t.setStyleSheet(f"font-weight: 600; font-size: 12px; color: {'#f1f5f9' if is_dark_val else '#1e293b'}; background: transparent;")
                lbl_d.setStyleSheet(f"font-size: 10px; color: {'#94a3b8' if is_dark_val else '#64748b'}; background: transparent;")
                b_more.setStyleSheet(more_btn_qss)

        if hasattr(self, "btn_resolve") and self.btn_resolve:
            self.btn_resolve.setStyleSheet(resolve_btn_qss)
        if hasattr(self, "btn_resolve_libs") and self.btn_resolve_libs:
            self.btn_resolve_libs.setStyleSheet(resolve_btn_qss)
        if hasattr(self, "lbl_info_icon") and self.lbl_info_icon:
            self.lbl_info_icon.setStyleSheet(f"font-size: 11px; font-weight: bold; color: {accent};")

        clear_btn_qss = f"""
            QPushButton#FolderClearBtn {{
                background-color: {'rgba(239, 68, 68, 0.10)' if is_dark_val else 'rgba(239, 68, 68, 0.08)'};
                border: 1px solid {'rgba(239, 68, 68, 0.28)' if is_dark_val else 'rgba(239, 68, 68, 0.22)'};
                border-radius: 6px;
                padding: 2px;
            }}
            QPushButton#FolderClearBtn:hover {{
                background-color: {'rgba(239, 68, 68, 0.25)' if is_dark_val else 'rgba(239, 68, 68, 0.18)'};
                border-color: {'rgba(239, 68, 68, 0.60)' if is_dark_val else 'rgba(239, 68, 68, 0.50)'};
            }}
        """

        trash_svg = resource_path("assets/media/trash_delete_icon.svg")
        tinted_trash_icon = self._get_tinted_icon(trash_svg, 14, color="#ef4444")
        if hasattr(self, "_clear_buttons"):
            for btn in self._clear_buttons:
                btn.setIcon(tinted_trash_icon)

        for btn in self.findChildren(QPushButton, "BinaryBrowseBtn"):
            btn.setStyleSheet(browse_btn_qss)
        for btn in self.findChildren(QPushButton, "FolderBrowseBtn"):
            btn.setStyleSheet(browse_btn_qss)
        for btn in self.findChildren(QPushButton, "FolderClearBtn"):
            btn.setStyleSheet(clear_btn_qss)
        for frame in self.findChildren(QFrame, "LibsInfoNote"):
            frame.setStyleSheet(libs_note_qss)
        for frame in self.findChildren(QFrame, "GraphicsDivider"):
            frame.setStyleSheet(divider_qss)
        for cb in self.findChildren(QCheckBox, "SettingsCheckbox"):
            cb.setStyleSheet(checkbox_qss)

        if hasattr(self, "lbl_discord_toggle"):
            self.lbl_discord_toggle.setStyleSheet(f"font-size: 13px; font-weight: 500; color: {'#e2e8f0' if is_dark_val else '#1e293b'}; background: transparent;")
        if hasattr(self, "lbl_discord_cid"):
            self.lbl_discord_cid.setStyleSheet(f"font-size: 13px; color: {'#94a3b8' if is_dark_val else '#64748b'}; font-weight: 500; background: transparent;")
        if hasattr(self, "btn_manage_prof") and self.btn_manage_prof:
            self.btn_manage_prof.setStyleSheet(f"""
                QPushButton#ToolButton {{
                    border-radius: 8px;
                    background-color: {'rgba(255, 255, 255, 0.06)' if is_dark_val else 'rgba(0, 0, 0, 0.05)'};
                    border: 1px solid {'rgba(255, 255, 255, 0.10)' if is_dark_val else 'rgba(0, 0, 0, 0.12)'};
                    color: {'#cbd5e1' if is_dark_val else '#334155'};
                    font-size: 15px;
                }}
                QPushButton#ToolButton:hover {{
                    background-color: {'rgba(255, 255, 255, 0.12)' if is_dark_val else 'rgba(0, 0, 0, 0.10)'};
                    border-color: {'rgba(255, 255, 255, 0.22)' if is_dark_val else 'rgba(0, 0, 0, 0.20)'};
                    color: {'#ffffff' if is_dark_val else '#0f172a'};
                }}
            """)
        if hasattr(self, "btn_discord_info") and self.btn_discord_info:
            if hasattr(self.btn_discord_info, "update_styles"):
                self.btn_discord_info.update_styles()

        if hasattr(self, "comic_color_panel") and self.comic_color_panel:
            self.comic_color_panel.update_styles(is_dark_val)

        for name in ["combo_lang", "combo_scale", "combo_launch_action", "combo_profile", "combo_settings_mode"]:
            widget = getattr(self, name, None)
            if widget is not None and hasattr(widget, "update_styles"):
                widget.update_styles()

        for name in ["combo_list_style", "combo_sticker_mode", "combo_sticker_corner"]:
            widget = getattr(self, name, None)
            if widget is not None and isinstance(widget, QComboBox):
                widget.setStyleSheet(combo_qss)

        for name in ["entry_flatpak_id", "entry_discord_client_id",
                     "entry_bg_path", "entry_sticker_content",
                     "entry_bin_folder", "entry_mc_libs", "entry_custom_vars"]:
            widget = getattr(self, name, None)
            if widget is not None:
                widget.setStyleSheet(line_qss)

        if hasattr(self, "inputs"):
            for key, (e, b, parent) in self.inputs.items():
                e.setStyleSheet(line_qss)

        for name in ["slider_icon", "slider_title", "slider_card_width", "slider_card_height",
                     "slider_section_opacity", "slider_bg_x", "slider_bg_y",
                     "slider_bg_opacity", "slider_bg_zoom", "slider_sticker_x",
                     "slider_sticker_y", "slider_sticker_zoom", "slider_sticker_opacity"]:
            widget = getattr(self, name, None)
            if widget is not None:
                if hasattr(widget, "set_accent_color"):
                    widget.set_accent_color(accent)
                if hasattr(widget, "set_is_dark"):
                    widget.set_is_dark(is_dark_val)
                else:
                    widget.setStyleSheet(slider_qss)

        for lbl in getattr(self, "_version_style_labels", []):
            lbl.setStyleSheet(f"font-weight: 600; font-size: 12px; color: {'#cbd5e1' if is_dark_val else '#334155'}; background: transparent;")
        for lbl in getattr(self, "_version_val_labels", []):
            lbl.setStyleSheet(f"font-weight: bold; font-size: 12px; color: {'#f1f5f9' if is_dark_val else '#0f172a'}; background: transparent;")
        if hasattr(self, "lbl_section_opacity") and self.lbl_section_opacity:
            self.lbl_section_opacity.setStyleSheet(f"font-weight: bold; font-size: 12px; color: {'#f1f5f9' if is_dark_val else '#0f172a'}; background: transparent;")

        for lbl in getattr(self, "_bg_labels", []):
            lbl.setStyleSheet(f"font-weight: 600; font-size: 12px; color: {'#cbd5e1' if is_dark_val else '#334155'}; background: transparent;")
        for lbl in getattr(self, "_bg_val_labels", []):
            lbl.setStyleSheet(f"font-weight: bold; font-size: 12px; color: {'#f1f5f9' if is_dark_val else '#0f172a'}; background: transparent;")
        for lbl in getattr(self, "_sticker_labels", []):
            lbl.setStyleSheet(f"font-weight: 600; font-size: 12px; color: {'#cbd5e1' if is_dark_val else '#334155'}; background: transparent;")
        for lbl in getattr(self, "_sticker_val_labels", []):
            lbl.setStyleSheet(f"font-weight: bold; font-size: 12px; color: {'#f1f5f9' if is_dark_val else '#0f172a'}; background: transparent;")

        if hasattr(self, "bg_preview") and self.bg_preview:
            self.bg_preview.set_is_dark(is_dark_val)
        if hasattr(self, "sticker_preview") and self.sticker_preview:
            self.sticker_preview.set_is_dark(is_dark_val)

        if hasattr(self, 'modes'):
            for k, btn in self.modes.items():
                if hasattr(btn, "set_accent_color"):
                    btn.set_accent_color(accent)
                if hasattr(btn, "set_is_dark"):
                    btn.set_is_dark(is_dark_val)
                else:
                    btn.setStyleSheet(f"""
                        QPushButton {{
                            background-color: {frame_bg};
                            color: {text_color};
                            border: 2px solid {input_border};
                            border-radius: 4px;
                            font-weight: bold;
                            font-size: 13px;
                            padding: 6px 20px;
                        }}
                        QPushButton:checked {{
                            background-color: {accent};
                            color: white;
                            border: 2px solid {accent};
                        }}
                        QPushButton:hover:!checked {{
                            border: 2px solid {accent};
                        }}
                    """)

        if hasattr(self, "bottom_menu") and self.bottom_menu:
            self.bottom_menu.update_styles()
        if hasattr(self, "unsaved_card") and self.unsaved_card:
            self.unsaved_card.update_styles()

        self.toggle_custom_env()

    def _on_mode_btn_clicked(self, mode_key):
        for k, btn in self.modes.items():
            btn.setChecked(k == mode_key)
        self.app.config_manager.set(c.CONFIG_KEY_APPEARANCE, mode_key)
        # apply_theme_settings() already refreshes per-widget styles — calling
        # it here doubled ~100+ setStyleSheet calls per theme click.
        self.app.apply_theme_settings()

    def on_theme_change(self, display_name):
        theme_key = self.combo_theme.currentData() or "blue"
        self.app.change_appearance("color", theme_key)

    def on_appearance_mode_change(self, display_name):
        mode_key = self.combo_app_mode.currentData() or "Dark"
        self.app.config_manager.set(c.CONFIG_KEY_APPEARANCE, mode_key)
        self.app.apply_theme_settings()
        self._refresh_per_widget_styles()
        if hasattr(self.app, "tools_tab"):
            self.app.tools_tab.refresh_tools_ui()

    def on_language_change(self, display_name):
        lang_code = self.combo_lang.currentData() or "en"
        self.app.config_manager.set(c.CONFIG_KEY_LANGUAGE, lang_code)
        language_manager.load_language(lang_code)
        self.app.retranslate_all()

    def on_scale_change(self, value=None):
        # SleekComboBox emits the display text ("1.5 (150%)"), which Qt can't
        # parse as QT_SCALE_FACTOR — persist the item data instead. (Also R3:
        # go through config_manager.set instead of a raw dict write.)
        scale = self.combo_scale.currentData() or "1.0"
        self.app.config_manager.set(c.CONFIG_KEY_UI_SCALE, str(scale))

    def on_section_opacity_change(self):
        val = self.slider_section_opacity.value()
        self.lbl_section_opacity.setText(str(val))
        self.app.config_manager.set(c.CONFIG_KEY_SECTION_OPACITY, val)
        if not hasattr(self, '_opacity_debounce'):
            from PySide6.QtCore import QTimer
            self._opacity_debounce = QTimer()
            self._opacity_debounce.setSingleShot(True)
            self._opacity_debounce.timeout.connect(self.app.apply_theme_settings)
        self._opacity_debounce.start(50)

    def on_section_opacity_released(self):
        self.app.config_manager.set(c.CONFIG_KEY_SECTION_OPACITY, self.slider_section_opacity.value())

    def clear_bg(self):
        self.entry_bg_path.setText("")
        self.on_bg_change()
        self.on_bg_released()
        if hasattr(self, "bg_preview") and self.bg_preview:
            self.bg_preview.clear_preview()

    def on_bg_change(self):
        self.lbl_bg_x.setText(str(self.slider_bg_x.value()))
        self.lbl_bg_y.setText(str(self.slider_bg_y.value()))
        self.lbl_bg_opacity.setText(str(self.slider_bg_opacity.value()))
        self.lbl_bg_zoom.setText(str(self.slider_bg_zoom.value()))
        p = self.entry_bg_path.text()
        self.app.config[c.CONFIG_KEY_BG_PATH] = p
        self.app.config[c.CONFIG_KEY_BG_X] = self.slider_bg_x.value()
        self.app.config[c.CONFIG_KEY_BG_Y] = self.slider_bg_y.value()
        self.app.config[c.CONFIG_KEY_BG_OPACITY] = self.slider_bg_opacity.value()
        self.app.config[c.CONFIG_KEY_BG_ZOOM] = self.slider_bg_zoom.value()
        if hasattr(self, "bg_preview") and self.bg_preview:
            self.bg_preview.set_image(p)
        self.app.personalization_timer.start()

    def on_bg_released(self):
        self.app.config_manager.set(c.CONFIG_KEY_BG_PATH, self.entry_bg_path.text())
        self.app.config_manager.set(c.CONFIG_KEY_BG_X, self.slider_bg_x.value())
        self.app.config_manager.set(c.CONFIG_KEY_BG_Y, self.slider_bg_y.value())
        self.app.config_manager.set(c.CONFIG_KEY_BG_OPACITY, self.slider_bg_opacity.value())
        self.app.config_manager.set(c.CONFIG_KEY_BG_ZOOM, self.slider_bg_zoom.value())

    def browse_bg(self):
        p = ask_open_filename_native(self.app, title=c.t("UI_LABEL_BG_PATH"))
        if p:
            self.entry_bg_path.setText(p)

    def clear_sticker(self):
        self.entry_sticker_content.setText("")
        self.on_sticker_change()
        self.on_sticker_released()
        if hasattr(self, "sticker_preview") and self.sticker_preview:
            self.sticker_preview.clear_preview()

    def _update_sticker_preview_display(self):
        if not hasattr(self, "sticker_preview") or not self.sticker_preview:
            return
        mode = self.combo_sticker_mode.currentData() if hasattr(self, "combo_sticker_mode") else "none"
        content = self.entry_sticker_content.text().strip() if hasattr(self, "entry_sticker_content") else ""
        if mode == "image" and content:
            self.sticker_preview.set_image(content)
        elif mode == "text" and content:
            self.sticker_preview.set_text_preview(content)
        else:
            self.sticker_preview.clear_preview()

    def on_sticker_change(self):
        self.lbl_sticker_x.setText(str(self.slider_sticker_x.value()))
        self.lbl_sticker_y.setText(str(self.slider_sticker_y.value()))
        self.lbl_sticker_zoom.setText(str(self.slider_sticker_zoom.value()))
        self.lbl_sticker_opacity.setText(str(self.slider_sticker_opacity.value()))
        mode_key = self.combo_sticker_mode.currentData() or "none"
        corner_key = self.combo_sticker_corner.currentData() or "bottom-right"
        self.app.config[c.CONFIG_KEY_STICKER_MODE] = mode_key
        self.app.config[c.CONFIG_KEY_STICKER_CONTENT] = self.entry_sticker_content.text()
        self.app.config[c.CONFIG_KEY_STICKER_CORNER] = corner_key
        self.app.config[c.CONFIG_KEY_STICKER_X] = self.slider_sticker_x.value()
        self.app.config[c.CONFIG_KEY_STICKER_Y] = self.slider_sticker_y.value()
        self.app.config[c.CONFIG_KEY_STICKER_ZOOM] = self.slider_sticker_zoom.value()
        self.app.config[c.CONFIG_KEY_STICKER_OPACITY] = self.slider_sticker_opacity.value()
        self._update_sticker_preview_display()
        self.app.personalization_timer.start()

    def on_sticker_released(self):
        self.app.config_manager.set(c.CONFIG_KEY_STICKER_MODE, self.app.config.get(c.CONFIG_KEY_STICKER_MODE, "none"))
        self.app.config_manager.set(c.CONFIG_KEY_STICKER_CONTENT, self.entry_sticker_content.text())
        self.app.config_manager.set(c.CONFIG_KEY_STICKER_CORNER, self.app.config.get(c.CONFIG_KEY_STICKER_CORNER, "bottom-right"))
        self.app.config_manager.set(c.CONFIG_KEY_STICKER_X, self.slider_sticker_x.value())
        self.app.config_manager.set(c.CONFIG_KEY_STICKER_Y, self.slider_sticker_y.value())
        self.app.config_manager.set(c.CONFIG_KEY_STICKER_ZOOM, self.slider_sticker_zoom.value())
        self.app.config_manager.set(c.CONFIG_KEY_STICKER_OPACITY, self.slider_sticker_opacity.value())

    def browse_sticker(self):
        p = ask_open_filename_native(self.app, title=c.t("UI_LABEL_STICKER_CONTENT"))
        if p:
            self.entry_sticker_content.setText(p)

    def on_appearance_setting_change(self):
        self.lbl_icon_val.setText(str(self.slider_icon.value()))
        self.lbl_title_val.setText(str(self.slider_title.value()))
        if hasattr(self, 'lbl_card_width_val'):
            self.lbl_card_width_val.setText(str(self.slider_card_width.value()))
        if hasattr(self, 'lbl_card_height_val'):
            self.lbl_card_height_val.setText(str(self.slider_card_height.value()))

    def on_style_combo_changed(self):
        style_key = self.combo_list_style.currentData() or c.STYLE_LIST
        self.app.config_manager.set(c.CONFIG_KEY_VERSION_LIST_STYLE, style_key)
        self.app.logic.refresh_version_list(self.app)

    def on_tools_layout_changed(self):
        style_key = self.combo_tools_layout.currentData() or c.STYLE_COLUMNS
        self.app.config_manager.set(c.CONFIG_KEY_TOOLS_LAYOUT, style_key)
        if hasattr(self.app, "tools_tab"):
            self.app.tools_tab.refresh_tools_ui()

    def on_appearance_released(self):
        self.app.config_manager.set(c.CONFIG_KEY_VERSION_ICON_SIZE, self.slider_icon.value())
        self.app.config_manager.set(c.CONFIG_KEY_VERSION_TITLE_SIZE, self.slider_title.value())
        self.app.config_manager.set(c.CONFIG_KEY_VERSION_CARD_WIDTH, self.slider_card_width.value())
        self.app.config_manager.set(c.CONFIG_KEY_VERSION_CARD_HEIGHT, self.slider_card_height.value())
        self.app.logic.refresh_version_list(self.app)
        if hasattr(self.app, "tools_tab"):
            self.app.tools_tab.refresh_tools_ui()

    def on_profile_change(self, display_text):
        profile_name = self.combo_profile.currentData()
        if profile_name:
            self.app.logic.switch_profile(self.app, profile_name)
            self.refresh_profile_list()

    def open_profile_manager(self):
        from src.gui.profile_manager_dialog import ProfileManagerDialog
        dialog = ProfileManagerDialog(self.app, self.app)
        dialog.exec()
        self.refresh_profile_list()

    def refresh_profile_list(self):
        self.combo_profile.blockSignals(True)
        self._populate_profile_combo()
        self.combo_profile.blockSignals(False)

    def _populate_profile_combo(self):
        self.combo_profile.clear()
        current = self.app.config.get(c.CONFIG_KEY_CURRENT_PROFILE, "")
        profiles = sorted(self.app.logic.get_profiles(self.app))
        for idx, p in enumerate(profiles):
            icon = profile_icon(idx)
            prefix = "★ " if p == current else ""
            self.combo_profile.addItem(icon, prefix + p, p)
        idx = self.combo_profile.findData(current)
        if idx >= 0:
            self.combo_profile.setCurrentIndex(idx)

    def save_settings(self, silent=False):
        mode_key = self.combo_settings_mode.currentData() or c.MODE_BIN_SYSTEM
        self.app.config_manager.set(c.CONFIG_KEY_MODE, mode_key)
        self.app.config_manager.set(c.CONFIG_KEY_FLATPAK_ID, self.entry_flatpak_id.text())
        for key, cb in self.checks.items():
            self.app.config_manager.set(key, cb.isChecked())
        self.app.config_manager.set(c.CONFIG_KEY_CUSTOM_ENV_VARS, self.entry_custom_vars.text())
        self.app.config_manager.set(c.CONFIG_KEY_DISCORD_RPC_CLIENT_ID, self.entry_discord_client_id.text().strip())
        if mode_key == c.MODE_BIN_CUSTOM:
            for key, (e, b, parent) in self.inputs.items():
                paths = dict(self.app.config.get(c.CONFIG_KEY_BINARY_PATHS, {}))
                paths[key] = e.text()
                self.app.config_manager.set(c.CONFIG_KEY_BINARY_PATHS, paths)
            if hasattr(self, "entry_mc_libs"):
                self.app.config_manager.set(c.CONFIG_KEY_MC_LIBS_PATH, self.entry_mc_libs.text().strip())
            if hasattr(self, "entry_bin_folder"):
                self.app.config_manager.set(c.CONFIG_KEY_BIN_FOLDER, self.entry_bin_folder.text().strip())
        self.app.config_manager.save_config()
        self._saved_snapshot = self._get_current_state()
        self.has_unsaved_changes = False
        if hasattr(self, "unsaved_card") and self.unsaved_card:
            self.unsaved_card.set_visible_animated(False)
        if not silent:
            from src.gui import custom_dialogs as messagebox
            messagebox.showinfo(self, c.t("UI_SUCCESS_TITLE"), c.t("UI_SAVE_SUCCESS_MSG"))
