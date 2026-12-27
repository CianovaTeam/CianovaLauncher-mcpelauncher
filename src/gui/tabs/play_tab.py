import os
import shutil
import math
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                             QComboBox, QScrollArea, QCheckBox, QPushButton, QFrame,
                             QStackedWidget, QGraphicsOpacityEffect, QSizePolicy)
from PySide6.QtCore import (Qt, QRectF, QPointF, Property, QPropertyAnimation, QEasingCurve,
                            QTimer, QSize, QRect, QPoint, QParallelAnimationGroup, QUrl, Signal,
                            QEvent)
from PySide6.QtGui import (QPainter, QColor, QFont, QPen, QConicalGradient, QIcon, QPixmap,
                           QMovie, QImage, QLinearGradient, QDesktopServices, QPainterPath)
from src import constants as c
from src.core.ui_utils import FlowLayout
from src.utils.resource_path import resource_path
from src.utils.image_manager import ImageManager
from src.utils.colors import adjust_color, blend_colors, hex_to_rgba
from src.utils.logger import logger
from src.gui import custom_dialogs as messagebox
from src.gui.install_dialog import InstallViewWidget
from src.gui.tabs.screenshots_tab import ScreenshotsTab
from src.gui.tabs.worlds_tab import WorldsTab
from src.gui.tabs.packs_tab import PacksTab
from src.gui.tabs.mods_tab import ModsTab
from src.gui.tabs.settings_tab import ModernToggle


from src.gui.tabs.play_cards import (
    NewsCarouselCard,
    QuickSubCard,
    QuickToggleSwitch,
    _ClickableFrame,
    _ClickableLabel,
    _NEWS_BANNER_MAX_HEIGHT,
    _NEWS_BANNER_MIN_HEIGHT,
    _NEWS_DESC_LINES,
    _NEWS_DESC_MAX_CHARS,
    _NEWS_TITLE_LINES,
    _NEWS_TITLE_MAX_CHARS,
    _truncate_text,
)
from src.gui.tabs.play_sidebar_widgets import (
    PlaySidebarCard,
    SidebarNavButton,
    SidebarNavGroup,
    SidebarSocialButton,
    SidebarToggleBar,
    SidebarToggleButton,
    SleekLaunchActionCard,
    Tactile3DPlayButton,
    VersionContainerCard,
    VerticalAnimatedStackedWidget,
    _SIDEBAR_COLLAPSED_WIDTH,
    _SIDEBAR_EXPANDED_WIDTH,
    _SIDEBAR_ICON_ONLY_WIDTH,
    _RIGHT_PANEL_COLLAPSED_WIDTH,
    _RIGHT_PANEL_EXPANDED_MIN_WIDTH,
    _RIGHT_PANEL_EXPANDED_MAX_WIDTH,
)





class PlayTab(QWidget):
    """Main play tab with version list, launch options, and the play button."""

    def _get_sidebar_width(self):
        return self._sidebar_width

    def _set_sidebar_width(self, value):
        self._sidebar_width = int(value)
        if not hasattr(self, "panel_left"):
            return
        self.panel_left.setFixedWidth(self._sidebar_width)
        if hasattr(self, "sidebar_nav_group"):
            self.sidebar_nav_group.setSidebarWidth(self._sidebar_width - 20)
        self.panel_left.update()

    sidebarWidth = Property(int, _get_sidebar_width, _set_sidebar_width)

    def _get_right_panel_width(self):
        return self._right_panel_width

    def _set_right_panel_width(self, value):
        self._right_panel_width = int(value)
        if not hasattr(self, "panel_right"):
            return
        self.panel_right.setFixedWidth(self._right_panel_width)
        self.panel_right.updateGeometry()
        self.panel_right.update()

    rightPanelWidth = Property(int, _get_right_panel_width, _set_right_panel_width)

    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app

        self._sidebar_width = _SIDEBAR_EXPANDED_WIDTH
        self._sidebar_collapsed = False
        self._sidebar_anim = QPropertyAnimation(self, b"sidebarWidth", self)
        self._sidebar_anim.setDuration(200)
        self._sidebar_anim.setEasingCurve(QEasingCurve.OutCubic)
        self._sidebar_anim.finished.connect(self._on_sidebar_anim_finished)

        self._right_panel_width = _RIGHT_PANEL_EXPANDED_MIN_WIDTH
        self._right_panel_expanded_width = _RIGHT_PANEL_EXPANDED_MIN_WIDTH
        self._right_panel_collapsed = False
        self._right_panel_anim = QPropertyAnimation(self, b"rightPanelWidth", self)
        self._right_panel_anim.setDuration(200)
        self._right_panel_anim.setEasingCurve(QEasingCurve.OutCubic)
        self._right_panel_anim.finished.connect(self._on_right_panel_anim_finished)

        # Layout principal horizontal (Panel Izquierdo fijo + Stack de Contenido flexible)
        self.main_layout = QHBoxLayout(self)
        self.main_layout.setContentsMargins(0, 12, c.SECTION_PADDING, 16)
        self.main_layout.setSpacing(12)

        self.lbl_status = QLabel("") # Kept for backend compatibility
        self.lbl_profile_indicator = QLabel("") # Kept for backend compatibility

        # Main 3-Column Content Area (Left Wireframe, Center Versions, Right Wireframe)
        self.columns_layout = QHBoxLayout()
        self.columns_layout.setContentsMargins(0, 0, 0, 0)
        self.columns_layout.setSpacing(12)

        # 2a. Left Panel (Perfil / Sidebar Nav / Dual Status Card)
        self.panel_left = PlaySidebarCard(self, app=self.app)
        self.panel_left_layout = QVBoxLayout(self.panel_left)
        self.panel_left_layout.setContentsMargins(10, 14, 10, 16)
        self.panel_left_layout.setSpacing(8)
        self.panel_left_layout.setAlignment(Qt.AlignTop)

        # Sidebar header: hamburger toggle (collapses to an icon-only rail)
        self.sidebar_toggle_bar = SidebarToggleBar(app=self.app, parent=self.panel_left)
        self.sidebar_toggle_row = self.sidebar_toggle_bar.row
        self.btn_sidebar_toggle = self.sidebar_toggle_bar.button
        self.btn_sidebar_toggle.setToolTip(c.t("UI_TOOLTIP_COLLAPSE_SIDEBAR"))
        self.btn_sidebar_toggle.clicked.connect(self.toggle_sidebar)
        self.panel_left.installEventFilter(self)
        self.btn_sidebar_toggle.installEventFilter(self)
        self.panel_left_layout.addWidget(self.sidebar_toggle_bar)

        # Dual Compact Capsule Card: Game Mode (top) | Divider | Status (bottom)
        self.card_dual_status = QFrame()
        self.card_dual_status.setObjectName("DualStatusCard")
        self.card_dual_status.setFixedWidth(260)
        self.card_dual_layout = QVBoxLayout(self.card_dual_status)
        self.card_dual_layout.setContentsMargins(14, 10, 14, 10)
        self.card_dual_layout.setSpacing(6)

        # 1. Top Row: Game Mode
        row_mode = QHBoxLayout()
        row_mode.setContentsMargins(0, 0, 0, 0)
        row_mode.setSpacing(10)

        self.dot_mode = QLabel()
        self.dot_mode.setFixedSize(10, 10)
        self.dot_mode.setStyleSheet("background-color: #2ed573; border-radius: 5px; border: none;")
        row_mode.addWidget(self.dot_mode, 0, Qt.AlignVCenter)

        col_mode_text = QVBoxLayout()
        col_mode_text.setContentsMargins(0, 0, 0, 0)
        col_mode_text.setSpacing(1)

        self.lbl_install = QLabel(c.t("UI_LABEL_GAME_MODE"))
        self.lbl_install.setStyleSheet("font-size: 10px; color: #8c8c8c; background: transparent; border: none;")
        col_mode_text.addWidget(self.lbl_install)

        mode_key = self.app.config.get(c.CONFIG_KEY_INSTALL_MODE, c.MODE_INSTALL_LOCAL)
        mode_name = c.t("UI_INSTALL_MODES").get(mode_key, mode_key)
        self.lbl_mode_value = QLabel(mode_name)
        self.lbl_mode_value.setObjectName("ModeValueLabel")
        col_mode_text.addWidget(self.lbl_mode_value)

        # Dummy hidden combo for backend compatibility
        self.combo_mode = QComboBox()
        self.combo_mode.hide()

        row_mode.addLayout(col_mode_text, 1)
        self.card_dual_layout.addLayout(row_mode)

        # Central divider
        divider = QFrame()
        divider.setFrameShape(QFrame.HLine)
        divider.setFrameShadow(QFrame.Plain)
        divider.setObjectName("DualCardDivider")
        divider.setFixedHeight(1)
        self.card_dual_layout.addWidget(divider)

        # 2. Bottom Row: Game Status
        row_status = QHBoxLayout()
        row_status.setContentsMargins(0, 0, 0, 0)
        row_status.setSpacing(10)

        self.dot_game_status = QLabel()
        self.dot_game_status.setFixedSize(10, 10)
        self.dot_game_status.setStyleSheet("background-color: #777777; border-radius: 5px; border: none;")
        row_status.addWidget(self.dot_game_status, 0, Qt.AlignVCenter)

        col_status_text = QVBoxLayout()
        col_status_text.setContentsMargins(0, 0, 0, 0)
        col_status_text.setSpacing(1)

        self.lbl_status_caption = QLabel(c.t("UI_LABEL_STATUS"))
        self.lbl_status_caption.setStyleSheet("font-size: 10px; color: #8c8c8c; background: transparent; border: none;")
        col_status_text.addWidget(self.lbl_status_caption)

        self.lbl_game_status = QLabel(c.t("UI_GAME_STATUS_IDLE"))
        self.lbl_game_status.setStyleSheet("font-size: 12px; font-weight: bold; color: #dedede; background: transparent; border: none;")
        col_status_text.addWidget(self.lbl_game_status)

        row_status.addLayout(col_status_text, 1)
        self.card_dual_layout.addLayout(row_status)

        self.panel_left_layout.addWidget(self.card_dual_status, 0, Qt.AlignHCenter)

        # 2. Vertical navigation group with sliding indicator ("elevator")
        self.sidebar_nav_group = SidebarNavGroup(app=self.app)
        self.btn_nav_home = SidebarNavButton(c.t("UI_SIDEBAR_HOME"), "home_pixel.svg", app=self.app)
        self.btn_nav_install = SidebarNavButton(c.t("UI_SIDEBAR_INSTALL"), "install_pixel.svg", app=self.app)
        self.btn_nav_worlds = SidebarNavButton(c.t("UI_SIDEBAR_WORLDS"), "world_pixel.svg", app=self.app)
        self.btn_nav_packs = SidebarNavButton(c.t("UI_SIDEBAR_PACKS"), "pack_pixel.svg", app=self.app)
        self.btn_nav_mods = SidebarNavButton(c.t("UI_SIDEBAR_MODS"), "mod_pixel.svg", app=self.app)
        self.btn_nav_screenshots = SidebarNavButton(c.t("UI_SIDEBAR_SCREENSHOTS"), "camera_pixel.svg", app=self.app)
        self.sidebar_nav_group.addButton(self.btn_nav_home, self.show_home_view)
        self.sidebar_nav_group.addButton(self.btn_nav_install, self.show_install_view)
        self.sidebar_nav_group.addButton(self.btn_nav_worlds, self.show_worlds_view)
        self.sidebar_nav_group.addButton(self.btn_nav_packs, self.show_packs_view)
        self.sidebar_nav_group.addButton(self.btn_nav_mods, self.show_mods_view)
        self.sidebar_nav_group.addButton(self.btn_nav_screenshots, self.show_screenshots_view)
        self.panel_left_layout.addWidget(self.sidebar_nav_group, 0, Qt.AlignHCenter)

        # Spacer to push the navigation/status up and reveal the wallpaper scenery
        self.panel_left_layout.addStretch(1)

        # 4. Social & Community Quick Links (Discord, Web, GitHub)
        row_social = QHBoxLayout()
        row_social.setContentsMargins(0, 0, 0, 0)
        row_social.setSpacing(10)
        row_social.setAlignment(Qt.AlignCenter)

        self.btn_discord = SidebarSocialButton(
            "discord_icon.svg",
            "https://discord.gg/las-tortuguitas-de-ezku-1214414622111567892",
            tooltip=c.t("UI_TOOLTIP_DISCORD"),
            app=self.app,
            parent=self.panel_left
        )
        self.btn_web = SidebarSocialButton(
            "globe_icon.svg",
            "https://cianovalauncher.org/",
            tooltip=c.t("UI_TOOLTIP_WEB"),
            app=self.app,
            parent=self.panel_left
        )
        self.btn_github = SidebarSocialButton(
            "github_icon.svg",
            "https://github.com/CianovaTeam/CianovaLauncher-mcpelauncher",
            tooltip=c.t("UI_TOOLTIP_GITHUB"),
            app=self.app,
            parent=self.panel_left
        )

        row_social.addWidget(self.btn_discord)
        row_social.addWidget(self.btn_web)
        row_social.addWidget(self.btn_github)

        self.panel_left_layout.addLayout(row_social)

        # Restore the persisted collapsed state (no animation on first paint).
        self.set_sidebar_collapsed(
            bool(self.app.config.get(c.CONFIG_KEY_PLAY_SIDEBAR_COLLAPSED, False)),
            animate=False,
            persist=False,
        )

        # ── Stacked Views for Main Content Area (Home vs Installation) ──
        self.content_stack = VerticalAnimatedStackedWidget(self)

        # ─────────────────────────────────────────────────────────────
        # VIEW 0: HOME (Versions + Right Panel + Play Controls)
        # ─────────────────────────────────────────────────────────────
        self.view_home = QWidget()
        self.view_home_layout = QVBoxLayout(self.view_home)
        self.view_home_layout.setContentsMargins(0, 0, 0, 0)
        self.view_home_layout.setSpacing(12)

        # 2b. Center Column (Versions Card occupying center stage harmoniously)
        self.panel_center = VersionContainerCard(show_watermark=True, app=self.app)
        self.panel_center_layout = QVBoxLayout(self.panel_center)
        self.panel_center_layout.setContentsMargins(14, 14, 14, 14)
        # Clean centered title within card with edit mode button
        self._is_edit_mode = False
        version_title_container = QHBoxLayout()
        version_title_container.setContentsMargins(4, 0, 4, 0)
        version_title_container.addStretch()
        self.lbl_version_title = QLabel(c.t("UI_LABEL_INSTALLED_VERSIONS"))
        self.lbl_version_title.setAlignment(Qt.AlignCenter)
        self.lbl_version_title.setStyleSheet("font-size: 15px; font-weight: bold; background: transparent; border: none;")
        version_title_container.addWidget(self.lbl_version_title)
        version_title_container.addStretch()

        # Button to toggle News and Quick Access on compact screens
        self.btn_toggle_right_panel = QPushButton()
        self.btn_toggle_right_panel.setCheckable(True)
        self.btn_toggle_right_panel.setCursor(Qt.PointingHandCursor)
        self.btn_toggle_right_panel.setFixedHeight(30)
        self.btn_toggle_right_panel.setToolTip(c.t("UI_TOOLTIP_TOGGLE_RIGHT"))
        self.btn_toggle_right_panel.clicked.connect(self._on_toggle_right_panel_clicked)
        self.btn_toggle_right_panel.hide()
        version_title_container.addWidget(self.btn_toggle_right_panel)

        self.btn_edit_mode = QPushButton()
        self.btn_edit_mode.setFixedSize(30, 30)
        self.btn_edit_mode.setCursor(Qt.PointingHandCursor)
        self.btn_edit_mode.setToolTip(c.t("UI_TOOLTIP_EDIT_MODE"))
        pencil_icon = ImageManager.get_icon("edit_pencil_icon.svg")
        if not pencil_icon.isNull():
            self.btn_edit_mode.setIcon(pencil_icon)
            self.btn_edit_mode.setIconSize(QSize(16, 16))
        self.btn_edit_mode.clicked.connect(self.toggle_edit_mode)
        version_title_container.addWidget(self.btn_edit_mode)

        self.panel_center_layout.addLayout(version_title_container)

        # Action bar in Edit Mode (hidden by default)
        self.edit_mode_bar = QFrame()
        self.edit_mode_bar.setObjectName("EditModeBar")
        self.edit_mode_bar.setFixedHeight(42)
        bar_layout = QHBoxLayout(self.edit_mode_bar)
        bar_layout.setContentsMargins(10, 4, 10, 4)
        bar_layout.setSpacing(8)

        self.btn_select_all = QPushButton(c.t("UI_EDIT_MODE_SELECT_ALL"))
        self.btn_select_all.setFixedHeight(28)
        self.btn_select_all.setCursor(Qt.PointingHandCursor)
        self.btn_select_all.clicked.connect(self.toggle_select_all_versions)
        bar_layout.addWidget(self.btn_select_all)

        bar_layout.addStretch(1)

        self.btn_delete_selected = QPushButton(c.t("UI_EDIT_MODE_DELETE_SELECTED"))
        self.btn_delete_selected.setFixedHeight(28)
        self.btn_delete_selected.setCursor(Qt.PointingHandCursor)
        trash_icon = ImageManager.get_icon("trash_delete_icon.svg")
        if not trash_icon.isNull():
            self.btn_delete_selected.setIcon(trash_icon)
            self.btn_delete_selected.setIconSize(QSize(14, 14))
        self.btn_delete_selected.clicked.connect(self.delete_selected_versions)
        bar_layout.addWidget(self.btn_delete_selected)

        self.btn_done_edit = QPushButton(c.t("UI_EDIT_MODE_DONE"))
        self.btn_done_edit.setFixedHeight(28)
        self.btn_done_edit.setCursor(Qt.PointingHandCursor)
        check_icon = ImageManager.get_icon("check_mark_icon.svg")
        if not check_icon.isNull():
            self.btn_done_edit.setIcon(check_icon)
            self.btn_done_edit.setIconSize(QSize(14, 14))
        self.btn_done_edit.clicked.connect(self.toggle_edit_mode)
        bar_layout.addWidget(self.btn_done_edit)

        self.edit_mode_bar.hide()
        self.panel_center_layout.addWidget(self.edit_mode_bar)

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.NoFrame)
        self.scroll_area.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        self.scroll_area.viewport().setStyleSheet("background: transparent;")
        self.scroll_area.viewport().setAutoFillBackground(False)

        self.version_list_widget = QWidget()
        self.version_list_widget.setObjectName("VersionList")
        self.version_list_widget.setStyleSheet("background: transparent;")
        self.version_list_layout = QVBoxLayout(self.version_list_widget)
        self.version_list_layout.setContentsMargins(0, 4, 0, 4)
        self.version_list_layout.setSpacing(10)
        self.version_list_layout.setAlignment(Qt.AlignTop)

        self.scroll_area.setWidget(self.version_list_widget)
        self.panel_center_layout.addWidget(self.scroll_area, 1)

        if self.panel_center.watermark:
            self.panel_center.watermark.stackUnder(self.scroll_area)

        # 2c. Adaptive right panel with smooth vertical scroll (avoids crushing on smaller heights)
        self.panel_right = QWidget()
        self.panel_right.setObjectName("RightPanelContainer")
        self.panel_right.setMinimumWidth(_RIGHT_PANEL_EXPANDED_MIN_WIDTH)
        self.panel_right.setMaximumWidth(_RIGHT_PANEL_EXPANDED_MAX_WIDTH)
        self.panel_right.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)

        pr_outer_layout = QVBoxLayout(self.panel_right)
        pr_outer_layout.setContentsMargins(0, 0, 0, 0)
        pr_outer_layout.setSpacing(0)

        # Always-visible header row (even when the news carousel is empty).
        self.right_panel_header = QWidget(self.panel_right)
        self.right_panel_header.setFixedHeight(SidebarToggleBar.HEIGHT)
        self.right_panel_header.setStyleSheet("background: transparent;")
        header_layout = QHBoxLayout(self.right_panel_header)
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(0)
        self.btn_right_panel_toggle = SidebarToggleButton(
            app=self.app, parent=self.right_panel_header, side="right"
        )
        self.btn_right_panel_toggle.setToolTip(c.t("UI_TOOLTIP_COLLAPSE_SIDEBAR"))
        self.btn_right_panel_toggle.clicked.connect(self.toggle_right_panel)
        header_layout.addWidget(self.btn_right_panel_toggle, 0, Qt.AlignVCenter)
        header_layout.addStretch(1)
        pr_outer_layout.addWidget(self.right_panel_header)

        # Narrow rail shown only while the right sidebar is collapsed.
        self.right_panel_rail = QWidget(self.panel_right)
        self.right_panel_rail.setObjectName("RightPanelRail")
        self.right_panel_rail.setStyleSheet("background: transparent;")
        self.right_panel_rail.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)
        rail_layout = QVBoxLayout(self.right_panel_rail)
        rail_layout.setContentsMargins(0, 0, 0, 0)
        rail_layout.setSpacing(0)
        self.btn_right_panel_expand = SidebarToggleButton(
            app=self.app, parent=self.right_panel_rail, side="right"
        )
        self.btn_right_panel_expand.setToolTip(c.t("UI_TOOLTIP_EXPAND_SIDEBAR"))
        self.btn_right_panel_expand.clicked.connect(self.toggle_right_panel)
        rail_layout.addWidget(self.btn_right_panel_expand, 0, Qt.AlignHCenter)
        rail_layout.addStretch(1)
        self.right_panel_rail.hide()
        pr_outer_layout.addWidget(self.right_panel_rail, 1)

        self.scroll_right = QScrollArea(self.panel_right)
        self.scroll_right.setWidgetResizable(True)
        self.scroll_right.setFrameShape(QFrame.NoFrame)
        self.scroll_right.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll_right.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.scroll_right.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        self.scroll_right.viewport().setStyleSheet("background: transparent;")

        self.panel_right_content = QWidget()
        self.panel_right_content.setStyleSheet("background: transparent;")
        self.panel_right_layout = QVBoxLayout(self.panel_right_content)
        self.panel_right_layout.setContentsMargins(0, 0, 6, 0)
        self.panel_right_layout.setSpacing(10)
        self.scroll_right.setWidget(self.panel_right_content)
        pr_outer_layout.addWidget(self.scroll_right, 1)

        # Top right card: News Carousel (vertically adaptive content)
        self.card_right_top = NewsCarouselCard(self, app=self.app)
        self.card_right_top_layout = self.card_right_top._layout
        self.panel_right_layout.addWidget(self.card_right_top, 4)
        self.card_right_top.refresh_from_service()

        # Bottom right card: Preferences and Quick Shortcuts
        self.card_right_bottom = QFrame()
        self.card_right_bottom.setObjectName("RightBottomCard")
        self.card_right_bottom.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)
        self.card_right_bottom_layout = QVBoxLayout(self.card_right_bottom)
        self.card_right_bottom_layout.setContentsMargins(14, 14, 14, 14)
        self.card_right_bottom_layout.setSpacing(10)

        # Header
        quick_header_text = c.t("UI_QUICK_PREFS_HEADER") if hasattr(c, "t") else "PREFERENCES & SHORTCUTS"
        self.lbl_quick_header = QLabel(quick_header_text)
        self.lbl_quick_header.setObjectName("QuickPanelHeader")
        self.card_right_bottom_layout.addWidget(self.lbl_quick_header, 0)

        # Helper to create monochromatic SVG icon badge
        def _make_icon_badge():
            b = QFrame()
            b.setObjectName("QuickSubCardIcon")
            b.setFixedSize(36, 36)
            bl = QVBoxLayout(b)
            bl.setContentsMargins(0, 0, 0, 0)
            lbl = QLabel()
            lbl.setAlignment(Qt.AlignCenter)
            lbl.setStyleSheet("background: transparent; border: none;")
            bl.addWidget(lbl)
            return b, lbl

        def _make_text_block(title_text, subtitle_text):
            box = QWidget()
            box.setStyleSheet("background: transparent; border: none;")
            bl = QVBoxLayout(box)
            bl.setContentsMargins(0, 0, 0, 0)
            bl.setSpacing(2)
            t = QLabel(title_text)
            t.setObjectName("QuickRowTitle")
            t.setStyleSheet("font-size: 13.5px; font-weight: 700; background: transparent; border: none;")
            t.setWordWrap(True)
            s = QLabel(subtitle_text)
            s.setObjectName("QuickRowSubtitle")
            s.setStyleSheet("font-size: 11px; font-weight: 400; background: transparent; border: none;")
            s.setWordWrap(True)
            bl.addWidget(t)
            bl.addWidget(s)
            return box, t, s

        # 1. GameMode Sub-card
        self.card_sub_gamemode = QuickSubCard(on_click=lambda: self.check_gamemode.nextCheckState())
        self.card_sub_gamemode.setMinimumHeight(48)
        self.card_sub_gamemode.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        l_gm = QHBoxLayout(self.card_sub_gamemode)
        l_gm.setContentsMargins(14, 8, 14, 8)
        l_gm.setSpacing(12)
        badge_gm, self.lbl_icon_gamemode = _make_icon_badge()
        l_gm.addWidget(badge_gm, 0, Qt.AlignVCenter)
        box_gm, self.lbl_gamemode_title, self.lbl_gamemode_sub = _make_text_block(
            c.t("UI_CHECKBOX_GAMEMODE") if c.t("UI_CHECKBOX_GAMEMODE") else "Activar GameMode",
            c.t("UI_QUICK_GAMEMODE_SUB")
        )
        l_gm.addWidget(box_gm, 1, Qt.AlignVCenter)
        self.check_gamemode = QuickToggleSwitch(app=self.app)
        self.check_gamemode.setChecked(self.app.config.get(c.CONFIG_KEY_GAMEMODE_ENABLED, False))
        self.check_gamemode.stateChanged.connect(
            lambda state: QTimer.singleShot(0, lambda: self.app.sync_gamemode_ui(state == Qt.Checked.value))
        )
        l_gm.addWidget(self.check_gamemode, 0, Qt.AlignVCenter)
        self.card_right_bottom_layout.addWidget(self.card_sub_gamemode, 1)

        # 2. Discord Rich Presence Sub-card
        self.card_sub_discord = QuickSubCard(on_click=lambda: self.check_discord.nextCheckState())
        self.card_sub_discord.setMinimumHeight(48)
        self.card_sub_discord.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        l_dc = QHBoxLayout(self.card_sub_discord)
        l_dc.setContentsMargins(14, 8, 14, 8)
        l_dc.setSpacing(12)
        badge_dc, self.lbl_icon_discord = _make_icon_badge()
        l_dc.addWidget(badge_dc, 0, Qt.AlignVCenter)
        box_dc, self.lbl_discord_title, self.lbl_discord_sub = _make_text_block(
            c.t("UI_CHECKBOX_DISCORD_RPC") if c.t("UI_CHECKBOX_DISCORD_RPC") else "Mostrar en Discord",
            c.t("UI_QUICK_DISCORD_SUB")
        )
        l_dc.addWidget(box_dc, 1, Qt.AlignVCenter)
        self.check_discord = QuickToggleSwitch(app=self.app)
        self.check_discord.setChecked(self.app.config.get(c.CONFIG_KEY_DISCORD_RPC_ENABLED, False))
        self.check_discord.stateChanged.connect(
            lambda state: QTimer.singleShot(0, lambda: (self.app.sync_discord_rpc_ui(state == Qt.Checked.value), self.save_quick_opts()))
        )
        l_dc.addWidget(self.check_discord, 0, Qt.AlignVCenter)
        self.card_right_bottom_layout.addWidget(self.card_sub_discord, 1)

        # 3. Game Folder Sub-card
        self.card_sub_folder = QuickSubCard(on_click=self._open_game_folder)
        self.card_sub_folder.setMinimumHeight(48)
        self.card_sub_folder.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        l_fo = QHBoxLayout(self.card_sub_folder)
        l_fo.setContentsMargins(14, 8, 14, 8)
        l_fo.setSpacing(12)
        badge_fo, self.lbl_icon_folder = _make_icon_badge()
        l_fo.addWidget(badge_fo, 0, Qt.AlignVCenter)
        box_fo, self.lbl_folder_title, self.lbl_folder_sub = _make_text_block(
            c.t("UI_QUICK_FOLDER_TITLE"),
            c.t("UI_QUICK_FOLDER_SUB")
        )
        l_fo.addWidget(box_fo, 1, Qt.AlignVCenter)
        self.btn_open_game_folder = QPushButton(c.t("UI_QUICK_BTN_OPEN"))
        self.btn_open_game_folder.setObjectName("QuickActionBtn")
        self.btn_open_game_folder.setCursor(Qt.PointingHandCursor)
        self.btn_open_game_folder.setFixedHeight(30)
        self.btn_open_game_folder.clicked.connect(self._open_game_folder)
        l_fo.addWidget(self.btn_open_game_folder, 0, Qt.AlignVCenter)
        self.card_right_bottom_layout.addWidget(self.card_sub_folder, 1)

        # 4. Clear Cache Sub-card
        self.card_sub_cache = QuickSubCard(on_click=self._clean_game_cache)
        self.card_sub_cache.setMinimumHeight(48)
        self.card_sub_cache.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        l_ca = QHBoxLayout(self.card_sub_cache)
        l_ca.setContentsMargins(14, 8, 14, 8)
        l_ca.setSpacing(12)
        badge_ca, self.lbl_icon_cache = _make_icon_badge()
        l_ca.addWidget(badge_ca, 0, Qt.AlignVCenter)
        box_ca, self.lbl_cache_title, self.lbl_cache_sub = _make_text_block(
            c.t("UI_QUICK_CACHE_TITLE"),
            c.t("UI_QUICK_CACHE_SUB")
        )
        l_ca.addWidget(box_ca, 1, Qt.AlignVCenter)
        self.btn_clean_cache = QPushButton(c.t("UI_QUICK_BTN_CLEAN"))
        self.btn_clean_cache.setObjectName("QuickActionBtn")
        self.btn_clean_cache.setCursor(Qt.PointingHandCursor)
        self.btn_clean_cache.setFixedHeight(30)
        self.btn_clean_cache.clicked.connect(self._clean_game_cache)
        l_ca.addWidget(self.btn_clean_cache, 0, Qt.AlignVCenter)
        self.card_right_bottom_layout.addWidget(self.card_sub_cache, 1)

        self.panel_right_layout.addWidget(self.card_right_bottom, 5)

        # Add to columns layout: Center (flexible stretch), Right (flexible width)
        self.columns_layout.addWidget(self.panel_center, 1)
        self.columns_layout.addWidget(self.panel_right, 0)

        # Restore the persisted right sidebar state (no animation on first paint).
        if bool(self.app.config.get(c.CONFIG_KEY_PLAY_RIGHT_PANEL_COLLAPSED, False)):
            self.set_right_panel_collapsed(True, animate=False, persist=False)

        self.view_home_layout.addLayout(self.columns_layout, 1)

        # Launch Controls Bottom Card (Clean and responsive horizontal layout)
        self.card_launch = QFrame()
        self.card_launch.setObjectName("LaunchControlCard")
        self.card_launch_layout = QHBoxLayout(self.card_launch)
        self.card_launch_layout.setContentsMargins(16, 10, 16, 10)
        self.card_launch_layout.setSpacing(14)
        self.card_launch_layout.setAlignment(Qt.AlignVCenter)

        # 3a. Launch action dropdown card
        self.box_launch_action = SleekLaunchActionCard(app=self.app)
        self.combo_launch_action = self.box_launch_action
        self.card_launch_layout.addWidget(self.box_launch_action, 0, Qt.AlignVCenter | Qt.AlignLeft)

        # Flexible spacing stretching to keep launch action left and play button anchored right
        self.card_launch_layout.addStretch(1)

        # 3b. Tactile 3D Play Button (prominent expanding width anchored right)
        play_label = (c.t("UI_PLAY_BUTTON") if c.t("UI_PLAY_BUTTON") else "JUGAR").upper()
        self.btn_launch = Tactile3DPlayButton(text=play_label, app=self.app)
        self.btn_launch.clicked.connect(self._on_launch_btn_clicked)
        self.card_launch_layout.addWidget(self.btn_launch, 0, Qt.AlignVCenter | Qt.AlignRight)

        self.view_home_layout.addWidget(self.card_launch, 0)
        self.content_stack.addWidget(self.view_home)

        # ─────────────────────────────────────────────────────────────
        # VIEW 1: INSTALLATION (Integral APK / Google Play Version Installer)
        # ─────────────────────────────────────────────────────────────
        self.view_install = QWidget()
        self.view_install_layout = QVBoxLayout(self.view_install)
        self.view_install_layout.setContentsMargins(0, 0, 0, 0)
        self.view_install_layout.setSpacing(12)

        self.card_install_container = QFrame()
        self.card_install_container.setObjectName("VersionContainerCard")
        self.card_install_container_layout = QVBoxLayout(self.card_install_container)
        self.card_install_container_layout.setContentsMargins(16, 12, 16, 12)
        self.card_install_container_layout.setSpacing(8)

        # 1. Header con branding (Logo Minecraft SVG + Título + Subtítulo)
        install_header = QHBoxLayout()
        install_header.setContentsMargins(6, 4, 6, 6)
        install_header.setSpacing(14)

        # Logo Minecraft Grass Block SVG
        self.lbl_install_logo = QLabel()
        logo_pix = ImageManager.get_image("minecraft_logo.svg", (46, 46)) or ImageManager.get_image("minecraft_logo.png", (46, 46))
        if logo_pix and not logo_pix.isNull():
            self.lbl_install_logo.setPixmap(logo_pix)
        self.lbl_install_logo.setFixedSize(46, 46)
        self.lbl_install_logo.setStyleSheet("background: transparent; border: none;")
        install_header.addWidget(self.lbl_install_logo, 0, Qt.AlignVCenter)

        # Text Column (Title + Subtitle)
        header_text_col = QVBoxLayout()
        header_text_col.setContentsMargins(0, 0, 0, 0)
        header_text_col.setSpacing(4)

        is_dark = getattr(self.app, "is_dark_mode", True) if self.app else True

        self.lbl_install_view_title = QLabel(c.t("UI_INSTALL_VIEW_TITLE"))
        self.lbl_install_view_title.setWordWrap(True)
        self.lbl_install_view_title.setStyleSheet(
            f"font-size: 16px; font-weight: 900; letter-spacing: 0.6px; color: {'#ffffff' if is_dark else '#1a1a1a'}; background: transparent; border: none;"
        )
        header_text_col.addWidget(self.lbl_install_view_title)

        self.lbl_install_view_sub = QLabel(c.t("UI_INSTALL_VIEW_SUBTITLE"))
        self.lbl_install_view_sub.setWordWrap(True)
        self.lbl_install_view_sub.setStyleSheet(
            f"font-size: 13px; color: {'#9aa0a6' if is_dark else '#666666'}; background: transparent; border: none;"
        )
        header_text_col.addWidget(self.lbl_install_view_sub)

        install_header.addLayout(header_text_col, 1)
        install_header.addStretch()
        self.card_install_container_layout.addLayout(install_header)

        # Reusable Installation Widget with smooth scroll area
        self.scroll_install = QScrollArea()
        self.scroll_install.setWidgetResizable(True)
        self.scroll_install.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll_install.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.scroll_install.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        self.scroll_install.viewport().setStyleSheet("background: transparent;")
        self.installer_widget = InstallViewWidget(self.app, parent=self.scroll_install, is_embedded=True)
        self.scroll_install.setWidget(self.installer_widget)
        self.card_install_container_layout.addWidget(self.scroll_install, 1)

        self.view_install_layout.addWidget(self.card_install_container, 1)
        self.content_stack.addWidget(self.view_install)

        # View 2: Worlds Management View
        self.view_worlds = WorldsTab(app=self.app)
        self.content_stack.addWidget(self.view_worlds)

        # View 3: Resource & Behavior Packs View
        self.view_packs = PacksTab(app=self.app)
        self.content_stack.addWidget(self.view_packs)

        # View 4: MCPELauncher Native Mods View
        self.view_mods = ModsTab(app=self.app)
        self.content_stack.addWidget(self.view_mods)

        # View 5: Screenshots Gallery & Manager View
        self.view_screenshots = ScreenshotsTab(app=self.app)
        self.content_stack.addWidget(self.view_screenshots)

        # Add to main layout: Left Panel (fixed) + Content Stack (flexible)
        self.main_layout.addWidget(self.panel_left, 0)
        self.main_layout.addWidget(self.content_stack, 1)

        # Mock version_var for compatibility
        self._selected_version = ""
        self.update_theme_styles()

    def update_theme_styles(self):
        """Update captions, headers and custom widgets when theme changes between Light and Dark."""
        is_dark = getattr(self.app, "is_dark_mode", True) if self.app else True
        accent = getattr(self.app, "current_accent_color", "#1f6aa5") if self.app else "#1f6aa5"

        # 1. Mini Status Card captions & values (black/dark in light mode, lighter in dark mode)
        if hasattr(self, "lbl_install"):
            self.lbl_install.setStyleSheet(
                f"font-size: 10px; font-weight: {'normal' if is_dark else 'bold'}; color: {'#8c8c8c' if is_dark else '#18191c'}; background: transparent; border: none;"
            )
        if hasattr(self, "lbl_status_caption"):
            self.lbl_status_caption.setStyleSheet(
                f"font-size: 10px; font-weight: {'normal' if is_dark else 'bold'}; color: {'#8c8c8c' if is_dark else '#18191c'}; background: transparent; border: none;"
            )
        if hasattr(self, "lbl_game_status"):
            running = getattr(self.app, "_game_process", None) is not None
            self.set_game_status(running)
        if hasattr(self, "lbl_mode_value"):
            self.lbl_mode_value.setStyleSheet(
                f"font-size: 12px; font-weight: bold; color: {accent}; background: transparent; border: none;"
            )
        if hasattr(self, "box_launch_action") and hasattr(self.box_launch_action, "_update_display_text"):
            self.box_launch_action._update_display_text()

        # 2. Installation View branding header
        if hasattr(self, "lbl_install_view_title"):
            self.lbl_install_view_title.setStyleSheet(
                f"font-size: 16px; font-weight: 900; letter-spacing: 0.6px; color: {'#ffffff' if is_dark else '#111214'}; background: transparent; border: none;"
            )
        if hasattr(self, "lbl_install_view_sub"):
            self.lbl_install_view_sub.setStyleSheet(
                f"font-size: 13px; font-weight: {'normal' if is_dark else '500'}; color: {'#9aa0a6' if is_dark else '#2c2f36'}; background: transparent; border: none;"
            )

        # 3. Mass edit mode controls
        if hasattr(self, "btn_edit_mode"):
            pencil_icon = ImageManager.get_tinted_icon("edit_pencil_icon.svg", "#18191c" if not is_dark else "#ffffff", (16, 16))
            if not pencil_icon.isNull():
                self.btn_edit_mode.setIcon(pencil_icon)
            self.btn_edit_mode.setStyleSheet(f"""
                QPushButton {{
                    background: {hex_to_rgba(accent, 0.20) if getattr(self, "_is_edit_mode", False) else ("rgba(255, 255, 255, 0.08)" if is_dark else "rgba(0, 0, 0, 0.06)")};
                    border: 1px solid {accent if getattr(self, "_is_edit_mode", False) else ("rgba(255, 255, 255, 0.15)" if is_dark else "rgba(0, 0, 0, 0.12)")};
                    border-radius: 6px;
                }}
                QPushButton:hover {{
                    background: {hex_to_rgba(accent, 0.30)};
                    border: 1px solid {accent};
                }}
            """)
        if hasattr(self, "edit_mode_bar"):
            self.edit_mode_bar.setStyleSheet(f"""
                QFrame#EditModeBar {{
                    background-color: {"rgba(255, 255, 255, 0.055)" if is_dark else "rgba(0, 0, 0, 0.04)"};
                    border: 1px solid {hex_to_rgba(accent, 0.40)};
                    border-radius: 8px;
                }}
            """)
        if hasattr(self, "btn_select_all"):
            self.btn_select_all.setStyleSheet(f"""
                QPushButton {{
                    background: {"rgba(255, 255, 255, 0.08)" if is_dark else "rgba(0, 0, 0, 0.06)"};
                    color: {'#ffffff' if is_dark else '#111214'};
                    border: 1px solid {'rgba(255, 255, 255, 0.15)' if is_dark else 'rgba(0, 0, 0, 0.12)'};
                    border-radius: 6px;
                    font-size: 11px;
                    font-weight: 500;
                    padding: 0 10px;
                }}
                QPushButton:hover {{
                    background: {"rgba(255, 255, 255, 0.15)" if is_dark else "rgba(0, 0, 0, 0.12)"};
                }}
            """)
        if hasattr(self, "btn_delete_selected"):
            self.btn_delete_selected.setStyleSheet(f"""
                QPushButton {{
                    background: rgba(239, 68, 68, 0.15);
                    color: #ef4444;
                    border: 1px solid rgba(239, 68, 68, 0.40);
                    border-radius: 6px;
                    font-size: 11px;
                    font-weight: bold;
                    padding: 0 10px;
                }}
                QPushButton:hover {{
                    background: #ef4444;
                    color: white;
                }}
            """)
        if hasattr(self, "btn_done_edit"):
            self.btn_done_edit.setStyleSheet(f"""
                QPushButton {{
                    background: {accent};
                    color: white;
                    border: none;
                    border-radius: 6px;
                    font-size: 11px;
                    font-weight: bold;
                    padding: 0 12px;
                }}
                QPushButton:hover {{
                    background: {adjust_color(accent, 20)};
                }}
            """)

        # 4. Trigger repainting of custom sidebar & tabs
        if hasattr(self, "panel_left"):
            self.panel_left.update()
        if hasattr(self, "sidebar_nav_group"):
            self.sidebar_nav_group.update()
        if hasattr(self, "btn_nav_home"):
            self.btn_nav_home.update()
        if hasattr(self, "btn_nav_install"):
            self.btn_nav_install.update()
        if hasattr(self, "btn_nav_screenshots"):
            self.btn_nav_screenshots.update()
        if hasattr(self, "btn_nav_worlds"):
            self.btn_nav_worlds.update()
        if hasattr(self, "btn_nav_packs"):
            self.btn_nav_packs.update()
        if hasattr(self, "btn_nav_mods"):
            self.btn_nav_mods.update()
        if hasattr(self, "installer_widget"):
            if hasattr(self.installer_widget, "update_theme_styles"):
                self.installer_widget.update_theme_styles()
            elif hasattr(self.installer_widget, "tab_bar"):
                self.installer_widget.tab_bar.update()
        if hasattr(self, "view_screenshots") and hasattr(self.view_screenshots, "update_theme_styles"):
            self.view_screenshots.update_theme_styles()
        if hasattr(self, "view_worlds") and hasattr(self.view_worlds, "update_theme_styles"):
            self.view_worlds.update_theme_styles()
        if hasattr(self, "view_packs") and hasattr(self.view_packs, "update_theme_styles"):
            self.view_packs.update_theme_styles()
        if hasattr(self, "view_mods") and hasattr(self.view_mods, "update_theme_styles"):
            self.view_mods.update_theme_styles()

        # 4. Quick Preferences & Access Sub-Cards styling
        if hasattr(self, "lbl_quick_header"):
            self.lbl_quick_header.setStyleSheet(
                f"font-size: 11px; font-weight: 800; letter-spacing: 0.8px; color: {accent}; background: transparent; border: none; padding-left: 4px;"
            )
        row_title_color = "#ffffff" if is_dark else "#111214"
        row_sub_color = "#9aa0a6" if is_dark else "#5f6368"
        for attr in ("lbl_gamemode_title", "lbl_discord_title", "lbl_folder_title", "lbl_cache_title"):
            if hasattr(self, attr):
                getattr(self, attr).setStyleSheet(
                    f"font-size: 13.5px; font-weight: 700; color: {row_title_color}; background: transparent; border: none;"
                )
        for attr in ("lbl_gamemode_sub", "lbl_discord_sub", "lbl_folder_sub", "lbl_cache_sub"):
            if hasattr(self, attr):
                getattr(self, attr).setStyleSheet(
                    f"font-size: 11px; font-weight: 400; color: {row_sub_color}; background: transparent; border: none;"
                )

        # Update monochrome SVG icons
        icon_color = "#ffffff" if is_dark else "#1e2025"
        if hasattr(self, "lbl_icon_gamemode"):
            self.lbl_icon_gamemode.setPixmap(ImageManager.get_tinted_icon("quick_icon_gamemode.svg", icon_color, (20, 20)).pixmap(20, 20))
        if hasattr(self, "lbl_icon_discord"):
            self.lbl_icon_discord.setPixmap(ImageManager.get_tinted_icon("quick_icon_discord.svg", icon_color, (20, 20)).pixmap(20, 20))
        if hasattr(self, "lbl_icon_folder"):
            self.lbl_icon_folder.setPixmap(ImageManager.get_tinted_icon("quick_icon_folder.svg", icon_color, (20, 20)).pixmap(20, 20))
        if hasattr(self, "lbl_icon_cache"):
            self.lbl_icon_cache.setPixmap(ImageManager.get_tinted_icon("quick_icon_clean.svg", icon_color, (20, 20)).pixmap(20, 20))

        subcard_qss = f"""
            QFrame#QuickSubCard {{
                background-color: {"rgba(255, 255, 255, 0.055)" if is_dark else "rgba(0, 0, 0, 0.035)"};
                border: 1px solid {"rgba(255, 255, 255, 0.09)" if is_dark else "rgba(0, 0, 0, 0.08)"};
                border-radius: 12px;
            }}
            QFrame#QuickSubCard:hover {{
                background-color: {"rgba(255, 255, 255, 0.085)" if is_dark else "rgba(0, 0, 0, 0.06)"};
                border: 1px solid {"rgba(255, 255, 255, 0.16)" if is_dark else "rgba(0, 0, 0, 0.14)"};
            }}
            QFrame#QuickSubCardIcon {{
                background-color: {"rgba(255, 255, 255, 0.065)" if is_dark else "rgba(0, 0, 0, 0.04)"};
                border: 1px solid {"rgba(255, 255, 255, 0.09)" if is_dark else "rgba(0, 0, 0, 0.08)"};
                border-radius: 9px;
            }}
        """
        for sc in self.findChildren(QFrame, "QuickSubCard"):
            sc.setStyleSheet(subcard_qss)

        action_btn_qss = f"""
            QPushButton#QuickActionBtn {{
                background-color: {"rgba(255, 255, 255, 0.08)" if is_dark else "rgba(0, 0, 0, 0.05)"};
                color: {"#ffffff" if is_dark else "#1a1c22"};
                border: 1px solid {"rgba(255, 255, 255, 0.14)" if is_dark else "rgba(0, 0, 0, 0.12)"};
                border-radius: 7px;
                padding: 5px 14px;
                font-size: 12px;
                font-weight: 600;
            }}
            QPushButton#QuickActionBtn:hover {{
                background-color: {hex_to_rgba(accent, 0.25) if is_dark else hex_to_rgba(accent, 0.15)};
                color: {"#ffffff" if is_dark else accent};
                border: 1px solid {accent};
            }}
            QPushButton#QuickActionBtn:pressed {{
                background-color: {accent};
                color: #ffffff;
            }}
        """
        if hasattr(self, "btn_open_game_folder"):
            self.btn_open_game_folder.setStyleSheet(action_btn_qss)
        if hasattr(self, "btn_clean_cache"):
            self.btn_clean_cache.setStyleSheet(action_btn_qss)
        if hasattr(self, "check_gamemode"):
            self.check_gamemode.update()
        if hasattr(self, "check_discord"):
            self.check_discord.update()
        if hasattr(self, "card_right_top") and hasattr(self.card_right_top, "update_theme_styles"):
            self.card_right_top.update_theme_styles()
        for attr in ("btn_right_panel_toggle", "btn_right_panel_expand"):
            button = getattr(self, attr, None)
            if button is not None:
                button.update()
        if hasattr(self, "btn_toggle_right_panel"):
            is_active = self.btn_toggle_right_panel.isChecked()
            panel_ic = ImageManager.get_tinted_icon("settings_more_dots.svg", accent if is_active else ("#ffffff" if is_dark else "#18191c"), (14, 14))
            if not panel_ic.isNull():
                self.btn_toggle_right_panel.setIcon(panel_ic)
            self.btn_toggle_right_panel.setText(c.t("UI_BTN_NEWS"))
            self.btn_toggle_right_panel.setStyleSheet(f"""
                QPushButton {{
                    background: {hex_to_rgba(accent, 0.22) if is_active else ("rgba(255, 255, 255, 0.08)" if is_dark else "rgba(0, 0, 0, 0.06)")};
                    color: {accent if is_active else ("#ffffff" if is_dark else "#18191c")};
                    font-size: 11.5px;
                    font-weight: bold;
                    border: 1px solid {accent if is_active else ("rgba(255, 255, 255, 0.15)" if is_dark else "rgba(0, 0, 0, 0.12)")};
                    border-radius: 6px;
                    padding: 0 10px;
                }}
                QPushButton:hover {{
                    background: {hex_to_rgba(accent, 0.32)};
                    border: 1px solid {accent};
                }}
            """)

    def refresh_sticker_watermark(self):
        """Sync the Play center-card watermark with the sticker settings."""
        panel = getattr(self, "panel_center", None)
        if panel is not None and hasattr(panel, "refresh_watermark"):
            panel.refresh_watermark()
            if panel.watermark is not None and hasattr(self, "scroll_area"):
                panel.watermark.stackUnder(self.scroll_area)

    def showEvent(self, event):
        super().showEvent(event)
        self._update_responsive_layout()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._update_responsive_layout()

    def _update_responsive_layout(self):
        w = self.width()
        compact_mode = w < 1035
        if not getattr(self, "_manual_right_panel_toggle", False):
            self.panel_right.setVisible(not compact_mode)
            if hasattr(self, "btn_toggle_right_panel"):
                self.btn_toggle_right_panel.setVisible(compact_mode)
                if compact_mode:
                    self.btn_toggle_right_panel.setChecked(self.panel_right.isVisible())
        else:
            if not compact_mode:
                self._manual_right_panel_toggle = False
                self.panel_right.setVisible(True)
                if hasattr(self, "btn_toggle_right_panel"):
                    self.btn_toggle_right_panel.setVisible(False)
            elif hasattr(self, "btn_toggle_right_panel"):
                self.btn_toggle_right_panel.setVisible(True)
                self.btn_toggle_right_panel.setChecked(self.panel_right.isVisible())

    def _on_toggle_right_panel_clicked(self):
        self._manual_right_panel_toggle = True
        new_vis = not self.panel_right.isVisible()
        if new_vis and getattr(self, "_right_panel_collapsed", False):
            self.set_right_panel_collapsed(False, animate=False, persist=False)
        self.panel_right.setVisible(new_vis)
        self.btn_toggle_right_panel.setChecked(new_vis)
        self.update_theme_styles()

    def toggle_edit_mode(self):
        """Toggle mass edit mode on installed version cards."""
        self._is_edit_mode = not getattr(self, "_is_edit_mode", False)
        if hasattr(self, "edit_mode_bar"):
            self.edit_mode_bar.setVisible(self._is_edit_mode)
        if hasattr(self.app, "version_cards"):
            for card in self.app.version_cards.values():
                if hasattr(card, "cb_select") and card.cb_select:
                    card.cb_select.setVisible(self._is_edit_mode)
                    if not self._is_edit_mode:
                        card.cb_select.setChecked(False)
                if hasattr(card, "drag_grip") and card.drag_grip:
                    card.drag_grip.setVisible(self._is_edit_mode)
                if self._is_edit_mode:
                    card.setCursor(Qt.PointingHandCursor)
                else:
                    card.unsetCursor()
        self.update_theme_styles()

    def toggle_select_all_versions(self):
        """Select or deselect all version checkboxes in edit mode."""
        cards = getattr(self.app, "version_cards", {}).values()
        checkboxes = [
            card.cb_select for card in cards
            if getattr(card, "cb_select", None) is not None
        ]
        if not checkboxes:
            return
        all_checked = all(cb.isChecked() for cb in checkboxes)
        for cb in checkboxes:
            cb.setChecked(not all_checked)

    def delete_selected_versions(self):
        """Delete all versions currently checked in edit mode."""
        selected_vers = []
        for v, card in getattr(self.app, "version_cards", {}).items():
            if hasattr(card, "cb_select") and card.cb_select.isChecked():
                selected_vers.append(v)
        if not selected_vers:
            messagebox.showwarning(self, c.t("UI_ERROR_TITLE"), "No has seleccionado ninguna versión.")
            return
        count = len(selected_vers)
        confirm = messagebox.askyesno(
            self,
            c.t("UI_CONFIRM_DELETE_TITLE"),
            f"¿Estás seguro de que deseas eliminar permanentemente {count} versión(es) seleccionada(s)?"
        )
        if confirm:
            for v in selected_vers:
                try:
                    vdir = os.path.join(self.app.active_path, c.VERSIONS_DIR, v)
                    if os.path.islink(vdir):
                        os.unlink(vdir)
                    elif os.path.exists(vdir):
                        shutil.rmtree(vdir)
                except Exception as e:
                    logger.error(f"Error deleting version {v}: {e}")
            if hasattr(self.app.logic, "refresh_version_list"):
                self.app.logic.refresh_version_list(self.app)
            messagebox.showinfo(self, c.t("UI_SUCCESS_TITLE"), f"Se eliminaron {count} versión(es) correctamente.")

    def show_home_view(self):
        """Switch sidebar to Inicio and display the version list and launch card."""
        if hasattr(self, "sidebar_nav_group") and self.sidebar_nav_group._current_index != 0:
            self.sidebar_nav_group.setCurrentIndex(0)
        self.content_stack.setCurrentIndex(0)

    def show_install_view(self):
        """Switch sidebar to Instalación and display the embedded version installer card."""
        if hasattr(self, "sidebar_nav_group") and self.sidebar_nav_group._current_index != 1:
            self.sidebar_nav_group.setCurrentIndex(1)
        self.content_stack.setCurrentIndex(1)

    def show_worlds_view(self):
        """Switch sidebar to Mundos and display the worlds manager."""
        if hasattr(self, "sidebar_nav_group") and self.sidebar_nav_group._current_index != 2:
            self.sidebar_nav_group.setCurrentIndex(2)
        # QStackedWidget fires showEvent on the subview, which already runs
        # load_worlds() — no explicit call (it used to schedule 2 scans).
        self.content_stack.setCurrentIndex(2)

    def show_packs_view(self):
        """Switch sidebar to Packs and display the RP/BP manager."""
        if hasattr(self, "sidebar_nav_group") and self.sidebar_nav_group._current_index != 3:
            self.sidebar_nav_group.setCurrentIndex(3)
        # showEvent in PacksTab already runs load_packs() (see show_worlds_view).
        self.content_stack.setCurrentIndex(3)

    def show_mods_view(self):
        """Switch sidebar to Mods and display the MCPELauncher mods manager."""
        if hasattr(self, "sidebar_nav_group") and self.sidebar_nav_group._current_index != 4:
            self.sidebar_nav_group.setCurrentIndex(4)
        # showEvent in ModsTab already runs load_mods() (see show_worlds_view).
        self.content_stack.setCurrentIndex(4)

    def show_screenshots_view(self):
        """Switch sidebar to Capturas and display the screenshots gallery."""
        if hasattr(self, "sidebar_nav_group") and self.sidebar_nav_group._current_index != 5:
            self.sidebar_nav_group.setCurrentIndex(5)
        # showEvent in ScreenshotsTab already runs load_screenshots().
        self.content_stack.setCurrentIndex(5)

    @property
    def version_var(self):
        return self

    def get(self):
        """Return the currently selected version string."""
        return self._selected_version

    def set(self, value):
        """Set the currently selected version string."""
        previous = getattr(self, "_selected_version", None)
        if value != previous:
            logger.info("Selected version: %s", value)
        self._selected_version = value

    def update_profile_indicator(self):
        """Refresh the profile name shown in the top bar badge."""
        if hasattr(self.app, "update_top_profile_badge"):
            self.app.update_top_profile_badge()

    def _on_launch_btn_clicked(self):
        if getattr(self.app, "_game_process", None) is not None and self.app._game_process.poll() is None:
            from src.gui import custom_dialogs as messagebox
            title = c.t("UI_CONFIRM_TITLE")
            msg = "¿Estás seguro de que deseas forzar el cierre de Minecraft?\nCualquier progreso no guardado se perderá."
            if messagebox.askyesno(self.app, title, msg):
                self.app.logic.kill_game(self.app)
        else:
            self.app.logic.launch_game(self.app)

    def set_game_status(self, running):
        raw_running = c.t("UI_GAME_STATUS_RUNNING").replace("▶", "").replace("⏹", "").replace("●", "").strip()
        raw_idle = c.t("UI_GAME_STATUS_IDLE").replace("▶", "").replace("⏹", "").replace("●", "").strip()
        is_dark = getattr(self.app, "is_dark_mode", True) if self.app else True
        if hasattr(self, "btn_launch"):
            self.btn_launch.set_running_state(running)
        if running:
            self.dot_game_status.setStyleSheet("background-color: #2ed573; border-radius: 5px; border: none;")
            self.lbl_game_status.setText(raw_running)
            self.lbl_game_status.setStyleSheet("font-size: 12px; font-weight: bold; color: #2ed573; background: transparent; border: none;")
            self.lbl_game_status.setToolTip(raw_running)
        else:
            idle_color = "#dedede" if is_dark else "#24272e"
            self.dot_game_status.setStyleSheet("background-color: #777777; border-radius: 5px; border: none;")
            self.lbl_game_status.setText(raw_idle)
            self.lbl_game_status.setStyleSheet(f"font-size: 12px; font-weight: bold; color: {idle_color}; background: transparent; border: none;")
            self.lbl_game_status.setToolTip(raw_idle)

    # Sidebar collapse ------------------------------------------------------

    def toggle_sidebar(self):
        """Collapse or expand the left navigation rail."""
        self.set_sidebar_collapsed(not self._sidebar_collapsed)

    def set_sidebar_collapsed(self, collapsed, animate=True, persist=True):
        """Switch the sidebar between the full card and the icon-only rail."""
        collapsed = bool(collapsed)
        self._sidebar_collapsed = collapsed
        target = _SIDEBAR_COLLAPSED_WIDTH if collapsed else _SIDEBAR_EXPANDED_WIDTH

        if hasattr(self, "btn_sidebar_toggle"):
            key = "UI_TOOLTIP_EXPAND_SIDEBAR" if collapsed else "UI_TOOLTIP_COLLAPSE_SIDEBAR"
            self.btn_sidebar_toggle.setToolTip(c.t(key))
            self.btn_sidebar_toggle.set_collapsed(collapsed)

        # The status capsule and social links do not fit in the icon rail.
        if collapsed:
            self._set_sidebar_secondary_visible(False)
        elif not animate or not self.isVisible():
            self._set_sidebar_secondary_visible(True)

        if not animate or not self.isVisible():
            self._sidebar_anim.stop()
            self.sidebarWidth = target
        else:
            self._sidebar_anim.stop()
            self._sidebar_anim.setStartValue(self.sidebarWidth)
            self._sidebar_anim.setEndValue(target)
            self._sidebar_anim.start()

        self._update_sidebar_toggle_visibility()

        if persist:
            try:
                self.app.config_manager.set(c.CONFIG_KEY_PLAY_SIDEBAR_COLLAPSED, collapsed)
            except (AttributeError, TypeError):
                try:
                    self.app.config[c.CONFIG_KEY_PLAY_SIDEBAR_COLLAPSED] = collapsed
                except (AttributeError, TypeError):
                    pass

    def _on_sidebar_anim_finished(self):
        if not self._sidebar_collapsed:
            self._set_sidebar_secondary_visible(True)
        self._update_sidebar_toggle_visibility()

    def eventFilter(self, obj, event):
        if obj in (getattr(self, "panel_left", None), getattr(self, "btn_sidebar_toggle", None)):
            if event.type() in (QEvent.Enter, QEvent.Leave):
                self._update_sidebar_toggle_visibility()
        return super().eventFilter(obj, event)

    def _update_sidebar_toggle_visibility(self):
        """Expanded: always visible. Collapsed: only while hovering the rail."""
        button = getattr(self, "btn_sidebar_toggle", None)
        if button is None:
            return
        if not self._sidebar_collapsed:
            button.show()
            return
        hovered = self.panel_left.underMouse() or button.underMouse()
        button.setVisible(hovered)

    def _set_sidebar_secondary_visible(self, visible):
        for widget in (
            getattr(self, "card_dual_status", None),
            getattr(self, "btn_discord", None),
            getattr(self, "btn_web", None),
            getattr(self, "btn_github", None),
        ):
            if widget is not None:
                widget.setVisible(bool(visible))

    # Right sidebar collapse -------------------------------------------------

    def _apply_right_panel_constraints(self, collapsed):
        if not hasattr(self, "panel_right"):
            return
        if collapsed:
            self.panel_right.setFixedWidth(_RIGHT_PANEL_COLLAPSED_WIDTH)
        else:
            self.panel_right.setMinimumWidth(_RIGHT_PANEL_EXPANDED_MIN_WIDTH)
            self.panel_right.setMaximumWidth(_RIGHT_PANEL_EXPANDED_MAX_WIDTH)

    def toggle_right_panel(self):
        """Collapse or expand the right news/quick-access sidebar."""
        self.set_right_panel_collapsed(not self._right_panel_collapsed)

    def set_right_panel_collapsed(self, collapsed, animate=True, persist=True):
        """Switch the right panel between its full cards and a narrow rail."""
        collapsed = bool(collapsed)
        self._right_panel_collapsed = collapsed

        if collapsed:
            current_width = self.panel_right.width() if hasattr(self, "panel_right") else 0
            if current_width >= _RIGHT_PANEL_EXPANDED_MIN_WIDTH:
                self._right_panel_expanded_width = min(current_width, _RIGHT_PANEL_EXPANDED_MAX_WIDTH)
        target = (
            _RIGHT_PANEL_COLLAPSED_WIDTH
            if collapsed
            else getattr(self, "_right_panel_expanded_width", _RIGHT_PANEL_EXPANDED_MIN_WIDTH)
        )

        key = "UI_TOOLTIP_EXPAND_SIDEBAR" if collapsed else "UI_TOOLTIP_COLLAPSE_SIDEBAR"
        for attr in ("btn_right_panel_toggle", "btn_right_panel_expand"):
            button = getattr(self, attr, None)
            if button is not None:
                button.setToolTip(c.t(key))
                button.set_collapsed(collapsed)

        header = getattr(self, "right_panel_header", None)
        scroll_right = getattr(self, "scroll_right", None)
        rail = getattr(self, "right_panel_rail", None)
        animate = bool(animate) and self.isVisible()
        if collapsed:
            if header is not None:
                header.hide()
            if scroll_right is not None:
                scroll_right.hide()
            if rail is not None:
                rail.show()
        elif not animate:
            if header is not None:
                header.show()
            if scroll_right is not None:
                scroll_right.show()
            if rail is not None:
                rail.hide()

        if not animate:
            self._right_panel_anim.stop()
            self.rightPanelWidth = target
            self._apply_right_panel_constraints(collapsed)
        else:
            self._right_panel_anim.stop()
            self._right_panel_anim.setStartValue(self.panel_right.width())
            self._right_panel_anim.setEndValue(target)
            self._right_panel_anim.start()

        if persist:
            try:
                self.app.config_manager.set(c.CONFIG_KEY_PLAY_RIGHT_PANEL_COLLAPSED, collapsed)
            except (AttributeError, TypeError):
                try:
                    self.app.config[c.CONFIG_KEY_PLAY_RIGHT_PANEL_COLLAPSED] = collapsed
                except (AttributeError, TypeError):
                    pass

    def _on_right_panel_anim_finished(self):
        if self._right_panel_collapsed:
            return
        header = getattr(self, "right_panel_header", None)
        scroll_right = getattr(self, "scroll_right", None)
        rail = getattr(self, "right_panel_rail", None)
        if header is not None:
            header.show()
        if rail is not None:
            rail.hide()
        if scroll_right is not None:
            scroll_right.show()
        self._apply_right_panel_constraints(False)

    def retranslate_ui(self):
        running = self.app._game_process is not None
        self.set_game_status(running)
        self.lbl_install.setText(c.t("UI_LABEL_GAME_MODE"))
        mode_key = self.app.config.get(c.CONFIG_KEY_INSTALL_MODE, c.MODE_INSTALL_LOCAL)
        mode_name = c.t("UI_INSTALL_MODES").get(mode_key, mode_key)
        self.lbl_mode_value.setText(mode_name)
        self.lbl_status_caption.setText(c.t("UI_LABEL_STATUS"))
        self.lbl_version_title.setText(c.t("UI_LABEL_INSTALLED_VERSIONS"))
        self.update_profile_indicator()
        if hasattr(self, "box_launch_action") and hasattr(self.box_launch_action, "retranslate_ui"):
            self.box_launch_action.retranslate_ui()
        if hasattr(self, "card_right_top") and hasattr(self.card_right_top, "retranslate_ui"):
            self.card_right_top.retranslate_ui()
        if hasattr(self, "lbl_gamemode_title"):
            self.lbl_gamemode_title.setText(c.t("UI_CHECKBOX_GAMEMODE") if c.t("UI_CHECKBOX_GAMEMODE") else "Activar GameMode")
        if hasattr(self, "lbl_discord_title"):
            self.lbl_discord_title.setText(c.t("UI_CHECKBOX_DISCORD_RPC") if c.t("UI_CHECKBOX_DISCORD_RPC") else "Mostrar en Discord")
        if hasattr(self, "btn_launch") and not getattr(self.btn_launch, "_is_running", False):
            self.btn_launch.setText((c.t("UI_PLAY_BUTTON") if c.t("UI_PLAY_BUTTON") else "JUGAR").upper())
        if hasattr(self, "lbl_install_view_title"):
            self.lbl_install_view_title.setText(c.t("UI_INSTALL_VIEW_TITLE"))
        if hasattr(self, "lbl_install_view_sub"):
            self.lbl_install_view_sub.setText(c.t("UI_INSTALL_VIEW_SUBTITLE"))
        if hasattr(self, "btn_nav_home"):
            self.btn_nav_home.setText(c.t("UI_SIDEBAR_HOME"))
            self.btn_nav_install.setText(c.t("UI_SIDEBAR_INSTALL"))
            self.btn_nav_worlds.setText(c.t("UI_SIDEBAR_WORLDS"))
            self.btn_nav_packs.setText(c.t("UI_SIDEBAR_PACKS"))
            self.btn_nav_mods.setText(c.t("UI_SIDEBAR_MODS"))
            self.btn_nav_screenshots.setText(c.t("UI_SIDEBAR_SCREENSHOTS"))
        if hasattr(self, "btn_sidebar_toggle"):
            key = "UI_TOOLTIP_EXPAND_SIDEBAR" if self._sidebar_collapsed else "UI_TOOLTIP_COLLAPSE_SIDEBAR"
            self.btn_sidebar_toggle.setToolTip(c.t(key))
        if hasattr(self, "btn_discord"):
            self.btn_discord.setToolTip(c.t("UI_TOOLTIP_DISCORD"))
            self.btn_web.setToolTip(c.t("UI_TOOLTIP_WEB"))
            self.btn_github.setToolTip(c.t("UI_TOOLTIP_GITHUB"))
        if hasattr(self, "btn_edit_mode"):
            self.btn_edit_mode.setToolTip(c.t("UI_TOOLTIP_EDIT_MODE"))
        if hasattr(self, "btn_toggle_right_panel"):
            self.btn_toggle_right_panel.setToolTip(c.t("UI_TOOLTIP_TOGGLE_RIGHT"))
        right_panel_key = (
            "UI_TOOLTIP_EXPAND_SIDEBAR"
            if getattr(self, "_right_panel_collapsed", False)
            else "UI_TOOLTIP_COLLAPSE_SIDEBAR"
        )
        for attr in ("btn_right_panel_toggle", "btn_right_panel_expand"):
            button = getattr(self, attr, None)
            if button is not None:
                button.setToolTip(c.t(right_panel_key))
        if hasattr(self, "lbl_quick_header"):
            self.lbl_quick_header.setText(c.t("UI_QUICK_PREFS_HEADER"))
        if hasattr(self, "lbl_gamemode_sub"):
            self.lbl_gamemode_sub.setText(c.t("UI_QUICK_GAMEMODE_SUB"))
        if hasattr(self, "lbl_discord_sub"):
            self.lbl_discord_sub.setText(c.t("UI_QUICK_DISCORD_SUB"))
        if hasattr(self, "lbl_folder_title"):
            self.lbl_folder_title.setText(c.t("UI_QUICK_FOLDER_TITLE"))
            self.lbl_folder_sub.setText(c.t("UI_QUICK_FOLDER_SUB"))
            self.btn_open_game_folder.setText(c.t("UI_QUICK_BTN_OPEN"))
        if hasattr(self, "lbl_cache_title"):
            self.lbl_cache_title.setText(c.t("UI_QUICK_CACHE_TITLE"))
            self.lbl_cache_sub.setText(c.t("UI_QUICK_CACHE_SUB"))
            self.btn_clean_cache.setText(c.t("UI_QUICK_BTN_CLEAN"))
        if hasattr(self, "btn_select_all"):
            self.btn_select_all.setText(c.t("UI_EDIT_MODE_SELECT_ALL"))
        if hasattr(self, "btn_delete_selected"):
            self.btn_delete_selected.setText(c.t("UI_EDIT_MODE_DELETE_SELECTED"))
        if hasattr(self, "btn_done_edit"):
            self.btn_done_edit.setText(c.t("UI_EDIT_MODE_DONE"))
        if hasattr(self, "btn_toggle_right_panel"):
            self.btn_toggle_right_panel.setText(c.t("UI_BTN_NEWS"))
        if hasattr(self, "installer_widget") and self.installer_widget and hasattr(self.installer_widget, "retranslate_ui"):
            self.installer_widget.retranslate_ui()
        if hasattr(self, "view_worlds") and self.view_worlds and hasattr(self.view_worlds, "retranslate_ui"):
            self.view_worlds.retranslate_ui()
        if hasattr(self, "view_packs") and self.view_packs and hasattr(self.view_packs, "retranslate_ui"):
            self.view_packs.retranslate_ui()
        if hasattr(self, "view_mods") and self.view_mods and hasattr(self.view_mods, "retranslate_ui"):
            self.view_mods.retranslate_ui()
        if hasattr(self, "view_screenshots") and self.view_screenshots and hasattr(self.view_screenshots, "retranslate_ui"):
            self.view_screenshots.retranslate_ui()
        if hasattr(self, "version_rows"):
            for row in self.version_rows:
                if hasattr(row, "retranslate_ui"):
                    row.retranslate_ui()

    def save_quick_opts(self):
        """Persist the launch option checkboxes to config."""
        self.app.config_manager.set(c.CONFIG_KEY_DISCORD_RPC_ENABLED, self.check_discord.isChecked())

    def _open_game_folder(self):
        """Open the active Minecraft games/com.mojang folder in desktop file manager."""
        from src.utils.process_utils import open_path
        target = None
        if self.app and hasattr(self.app, "active_path") and self.app.active_path:
            p = os.path.join(self.app.active_path, "games", "com.mojang")
            if os.path.exists(p):
                target = p
            elif os.path.exists(self.app.active_path):
                target = self.app.active_path
        if not target:
            default_mojang = os.path.expanduser("~/.local/share/mcpelauncher/games/com.mojang")
            if os.path.exists(default_mojang):
                target = default_mojang
        if target and os.path.exists(target):
            open_path(target)
        else:
            messagebox.showerror(self, c.t("UI_ERROR_TITLE"), "No se encontró la carpeta del juego (com.mojang).")

    def _clean_game_cache(self):
        """Clean game shader caches and temporary files."""
        if not messagebox.askyesno(
            self,
            "Limpiar Caché",
            "¿Deseas limpiar la memoria caché de shaders y archivos temporales de Minecraft?\n\nEsto puede solucionar problemas gráficos o de arranque tras actualizar versiones."
        ):
            return

        freed_bytes = 0
        deleted_count = 0
        home = os.path.expanduser("~")
        candidate_dirs = [
            os.path.join(home, ".cache", "mcpelauncher"),
            os.path.join(home, ".var", "app", "io.mrarm.mcpelauncher", "cache"),
        ]
        if self.app and hasattr(self.app, "active_path") and self.app.active_path:
            candidate_dirs.append(os.path.join(self.app.active_path, "cache"))
            candidate_dirs.append(os.path.join(self.app.active_path, "games", "com.mojang", "minecraftpe", "cache"))

        for d in candidate_dirs:
            if os.path.exists(d) and os.path.isdir(d):
                try:
                    for root, dirs, files in os.walk(d, topdown=False):
                        for f in files:
                            fp = os.path.join(root, f)
                            try:
                                freed_bytes += os.path.getsize(fp)
                                os.remove(fp)
                                deleted_count += 1
                            except Exception:
                                pass
                        for sub_d in dirs:
                            sp = os.path.join(root, sub_d)
                            try:
                                os.rmdir(sp)
                            except Exception:
                                pass
                except Exception:
                    pass

        try:
            ImageManager.clear_cache()
        except Exception:
            pass

        if deleted_count > 0:
            freed_mb = freed_bytes / (1024 * 1024)
            if freed_mb >= 1.0:
                size_str = f"{freed_mb:.1f} MB"
            else:
                size_str = f"{freed_bytes / 1024:.1f} KB"
            messagebox.showinfo(self, "Caché Limpia", f"Se limpiaron {deleted_count} archivos temporales ({size_str} liberados).")
        else:
            messagebox.showinfo(self, "Caché Limpia", "La memoria caché ya se encuentra limpia.")

    # Helpers to clean children (replacement for winfo_children)
    @property
    def version_listbox(self):
        return self.version_list_widget
