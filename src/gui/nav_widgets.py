"""Navigation widgets moved out of main_window (re-exported there)."""
from PySide6.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
                             QLabel, QTabWidget, QTabBar, QPushButton, QFrame, QScrollArea,
                             QComboBox, QApplication, QSystemTrayIcon, QMenu,
                             QGraphicsDropShadowEffect, QGraphicsOpacityEffect)
from PySide6.QtCore import (Qt, QTimer, QPropertyAnimation, QParallelAnimationGroup,
                            QEasingCurve, Property, QRectF, QRect, QSize, QPoint, QThread, QUrl)
from PySide6.QtGui import (QIcon, QPixmap, QPainter, QColor, QPainterPath, QAction, QPen,
                           QFontMetrics, QFont, QPalette, QDesktopServices)
from src import constants as c
from src.utils.image_manager import ImageManager
from src.utils.colors import hex_to_rgba, adjust_color, blend_colors


class HamburgerNavMenu(QWidget):
    """Floating popup drawer menu showing navigation tabs when header is in compact/narrow mode."""
    def __init__(self, tab_widget, main_window, parent=None):
        super().__init__(parent, Qt.Popup | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.tab_widget = tab_widget
        self.main_window = main_window

        self._anim = QPropertyAnimation(self, b"pos", self)
        self._anim.setDuration(160)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)

        self._main_layout = QVBoxLayout(self)
        self._main_layout.setContentsMargins(10, 10, 10, 10)
        self._main_layout.setSpacing(6)
        self.setFixedWidth(210)

    def _rebuild_items(self):
        while self._main_layout.count():
            item = self._main_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        accent = getattr(self.main_window, "current_accent_color", "#1f6aa5")
        is_dark = getattr(self.main_window, "is_dark_mode", True)
        curr_idx = self.tab_widget.currentIndex()

        # 1. Profile item at top of drawer
        current_profile = str(getattr(self.main_window, "config", {}).get(c.CONFIG_KEY_CURRENT_PROFILE, c.t("UI_PROFILE_DEFAULT")) if hasattr(self.main_window, "config") else "default").upper()
        prof_btn = QPushButton(f"  {current_profile}")
        user_icon = ImageManager.get_icon("steve.png")
        if user_icon and not user_icon.isNull():
            prof_btn.setIcon(user_icon)
            prof_btn.setIconSize(QSize(22, 22))
        prof_btn.setFixedHeight(38)
        prof_btn.setCursor(Qt.PointingHandCursor)
        prof_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {hex_to_rgba(accent, 0.15) if is_dark else hex_to_rgba(accent, 0.10)};
                color: {accent};
                border: 1px solid {hex_to_rgba(accent, 0.45)};
                border-radius: 19px;
                font-weight: bold;
                font-size: 13px;
                text-align: left;
                padding-left: 14px;
            }}
            QPushButton:hover {{
                background-color: {hex_to_rgba(accent, 0.30) if is_dark else hex_to_rgba(accent, 0.22)};
                border: 1px solid {accent};
            }}
        """)
        prof_btn.clicked.connect(self._open_profile_from_menu)
        self._main_layout.addWidget(prof_btn)

        # Separator line
        divider = QFrame()
        divider.setFrameShape(QFrame.HLine)
        divider.setFixedHeight(1)
        divider.setStyleSheet(f"background-color: {'rgba(255,255,255,0.12)' if is_dark else 'rgba(0,0,0,0.10)'}; border: none;")
        self._main_layout.addWidget(divider)

        for i in range(self.tab_widget.count()):
            text = self.tab_widget.tabText(i)
            icon = self.tab_widget.tabIcon(i)
            btn = QPushButton(text)
            if not icon.isNull():
                btn.setIcon(icon)
                btn.setIconSize(QSize(18, 18))
            btn.setFixedHeight(36)
            btn.setCursor(Qt.PointingHandCursor)

            is_selected = (i == curr_idx)
            if is_selected:
                btn.setStyleSheet(f"""
                    QPushButton {{
                        background-color: {accent};
                        color: #ffffff;
                        border-radius: 18px;
                        font-weight: bold;
                        font-size: 13px;
                        text-align: left;
                        padding-left: 16px;
                        border: none;
                    }}
                """)
            else:
                hover_bg = "rgba(255, 255, 255, 0.09)" if is_dark else "rgba(0, 0, 0, 0.07)"
                txt_col = "#e6e8ee" if is_dark else "#1c1e22"
                btn.setStyleSheet(f"""
                    QPushButton {{
                        background-color: transparent;
                        color: {txt_col};
                        border-radius: 18px;
                        font-weight: bold;
                        font-size: 13px;
                        text-align: left;
                        padding-left: 16px;
                        border: none;
                    }}
                    QPushButton:hover {{
                        background-color: {hover_bg};
                    }}
                """)

            btn.clicked.connect(lambda checked=False, idx=i: self._select_tab(idx))
            self._main_layout.addWidget(btn)

        self.adjustSize()

    def _open_profile_from_menu(self):
        self.close()
        if hasattr(self.main_window, "open_profile_manager"):
            self.main_window.open_profile_manager()

    def _select_tab(self, index):
        win = self.main_window
        if hasattr(win, "settings_tab") and win.tab_widget.currentIndex() == 2 and index != 2:
            if getattr(win.settings_tab, "has_unsaved_changes", False):
                win.settings_tab.trigger_unsaved_shake()
                self.close()
                return
        self.tab_widget.setCurrentIndex(index)
        self.close()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        is_dark = getattr(self.main_window, "is_dark_mode", True)
        accent = getattr(self.main_window, "current_accent_color", "#1f6aa5")
        bg_col = QColor(blend_colors("#171717", accent, 0.09) if is_dark else blend_colors("#ffffff", accent, 0.05))
        border_col = QColor(255, 255, 255, 24) if is_dark else QColor(0, 0, 0, 24)

        card_rect = QRectF(self.rect()).adjusted(4, 4, -4, -4)
        shadow_rect = card_rect.adjusted(0, 3, 2, 5)
        painter.setBrush(QColor(0, 0, 0, 45 if is_dark else 30))
        painter.setPen(Qt.NoPen)
        painter.drawRoundedRect(shadow_rect, 16, 16)

        painter.setBrush(bg_col)
        painter.setPen(QPen(border_col, 1))
        painter.drawRoundedRect(card_rect, 16, 16)
        painter.end()

    def show_animated(self, target_pos):
        self._rebuild_items()
        start_pos = QPoint(target_pos.x(), target_pos.y() - 10)
        self.move(start_pos)
        self.show()
        self._anim.stop()
        self._anim.setStartValue(start_pos)
        self._anim.setEndValue(target_pos)
        self._anim.start()

class AnimatedTabBar(QTabBar):
    """QTabBar with smooth sliding indicator, fluid hover, and responsive collapsible hamburger menu."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self._indicator_rect = QRectF()
        self._sink_factor = 0.0
        self._hover_index = -1
        self._hover_opacity = 0.0

        self._is_compact = False
        self._compact_opacity = 0.0
        self._hover_hamburger = False
        self._hover_profile = False
        self._nav_menu = None

        self.setMouseTracking(True)
        self.setDrawBase(False)
        self.setUsesScrollButtons(False)
        self.setElideMode(Qt.ElideNone)

        # Sliding position animation
        self._slide_anim = QPropertyAnimation(self, b"indicatorRect", self)
        self._slide_anim.setDuration(240)
        self._slide_anim.setEasingCurve(QEasingCurve.OutCubic)

        # Button press / sink tactile animation
        self._sink_anim = QPropertyAnimation(self, b"sinkFactor", self)
        self._sink_anim.setDuration(180)
        self._sink_anim.setEasingCurve(QEasingCurve.InOutQuad)

        # Fluid hover fade animation
        self._hover_anim = QPropertyAnimation(self, b"hoverOpacity", self)
        self._hover_anim.setDuration(140)
        self._hover_anim.setEasingCurve(QEasingCurve.OutQuad)

        # Compact / Hamburger mode transition animation
        self._compact_anim = QPropertyAnimation(self, b"compactOpacity", self)
        self._compact_anim.setDuration(200)
        self._compact_anim.setEasingCurve(QEasingCurve.OutCubic)

        # Profile button press animation
        self._profile_sink_factor = 0.0
        self._profile_sink_anim = QPropertyAnimation(self, b"profileSinkFactor", self)
        self._profile_sink_anim.setDuration(180)
        self._profile_sink_anim.setEasingCurve(QEasingCurve.InOutQuad)

        # Profile hover animation
        self._profile_hover_opacity = 0.0
        self._profile_hover_anim = QPropertyAnimation(self, b"profileHoverOpacity", self)
        self._profile_hover_anim.setDuration(140)
        self._profile_hover_anim.setEasingCurve(QEasingCurve.OutQuad)

        self.currentChanged.connect(self._on_current_changed)

    def _get_profile_rect(self):
        win = self.window()
        current_profile = str(getattr(win, "config", {}).get(c.CONFIG_KEY_CURRENT_PROFILE, c.t("UI_PROFILE_DEFAULT")) if hasattr(win, "config") else "default").upper()
        font = self.font()
        font.setBold(True)
        font.setPointSize(10)
        fm = QFontMetrics(font)
        text_w = fm.horizontalAdvance(current_profile)
        icon_size = 24
        spacing = 10
        btn_w = max(text_w + icon_size + spacing + 22, 96)
        btn_h = 38.0
        y = (self.height() - btn_h) / 2.0
        right_offset = 12.0
        x = self.width() - btn_w - right_offset
        return QRectF(x, y, btn_w, btn_h)

    def tabSizeHint(self, index):
        size = super().tabSizeHint(index)
        return QSize(max(size.width() + 14, 100), 52)

    def _get_button_rect(self, index):
        if index < 0 or index >= self.count():
            return QRectF()
        rect = self.tabRect(index)
        btn_height = 38.0
        v_offset = (rect.height() - btn_height) / 2.0
        return QRectF(rect.x() + 4, rect.y() + v_offset, rect.width() - 8, btn_height)

    # ── Properties ──
    def _get_indicator_rect(self):
        return self._indicator_rect

    def _set_indicator_rect(self, rect):
        self._indicator_rect = rect
        self.update()

    indicatorRect = Property(QRectF, _get_indicator_rect, _set_indicator_rect)

    def _get_sink_factor(self):
        return self._sink_factor

    def _set_sink_factor(self, val):
        self._sink_factor = val
        self.update()

    sinkFactor = Property(float, _get_sink_factor, _set_sink_factor)

    def _get_profile_sink_factor(self):
        return self._profile_sink_factor

    def _set_profile_sink_factor(self, val):
        self._profile_sink_factor = val
        self.update()

    profileSinkFactor = Property(float, _get_profile_sink_factor, _set_profile_sink_factor)

    def _get_hover_opacity(self):
        return self._hover_opacity

    def _set_hover_opacity(self, val):
        self._hover_opacity = val
        self.update()

    hoverOpacity = Property(float, _get_hover_opacity, _set_hover_opacity)

    def _get_profile_hover_opacity(self):
        return self._profile_hover_opacity

    def _set_profile_hover_opacity(self, val):
        self._profile_hover_opacity = val
        self.update()

    profileHoverOpacity = Property(float, _get_profile_hover_opacity, _set_profile_hover_opacity)

    def _get_compact_opacity(self):
        return self._compact_opacity

    def _set_compact_opacity(self, val):
        self._compact_opacity = val
        self.update()

    compactOpacity = Property(float, _get_compact_opacity, _set_compact_opacity)

    def _check_compact_mode(self):
        first_tab_left = self.tabRect(0).left() if self.count() > 0 else 999
        should_compact = (self.width() < 590 or first_tab_left < 54)
        if should_compact != self._is_compact:
            self._is_compact = should_compact
            self._compact_anim.stop()
            self._compact_anim.setStartValue(self._compact_opacity)
            self._compact_anim.setEndValue(1.0 if should_compact else 0.0)
            self._compact_anim.start()

    def _trigger_sink_animation(self):
        self._sink_anim.stop()
        self._sink_anim.setKeyValueAt(0.0, 0.0)
        self._sink_anim.setKeyValueAt(0.5, 1.0)
        self._sink_anim.setKeyValueAt(1.0, 0.0)
        self._sink_anim.start()

    def _trigger_profile_sink_animation(self):
        self._profile_sink_anim.stop()
        self._profile_sink_anim.setKeyValueAt(0.0, 0.0)
        self._profile_sink_anim.setKeyValueAt(0.5, 1.0)
        self._profile_sink_anim.setKeyValueAt(1.0, 0.0)
        self._profile_sink_anim.start()

    def _on_current_changed(self, index):
        if index < 0 or index >= self.count():
            return
        target_rect = self._get_button_rect(index)
        self._trigger_sink_animation()
        if self._indicator_rect.isNull() or not self.isVisible():
            self._indicator_rect = target_rect
            self.update()
        else:
            self._slide_anim.stop()
            self._slide_anim.setStartValue(self._indicator_rect)
            self._slide_anim.setEndValue(target_rect)
            self._slide_anim.start()

    def mousePressEvent(self, event):
        # 1. Profile button click with tactile feedback
        prof_rect = self._get_profile_rect()
        if (not self._is_compact or self._compact_opacity < 0.5) and prof_rect.contains(event.position()):
            self._trigger_profile_sink_animation()
            win = self.window()
            if hasattr(win, "open_profile_manager"):
                win.open_profile_manager()
            return

        self._check_compact_mode()
        if self._is_compact and self._compact_opacity > 0.4:
            h_size = 34.0
            h_x = self.width() - h_size - 10.0
            h_y = (self.height() - h_size) / 2.0
            h_rect = QRectF(h_x, h_y, h_size, h_size)
            if h_rect.contains(event.position()):
                parent_tab_widget = self.parentWidget()
                if not self._nav_menu:
                    self._nav_menu = HamburgerNavMenu(parent_tab_widget, self.window(), self.window())
                menu_pos = self.mapToGlobal(QPoint(int(self.width() - 215), int(self.height() + 4)))
                self._nav_menu.show_animated(menu_pos)
                return

        idx = self.tabAt(event.pos())
        if idx >= 0:
            win = self.window()
            if hasattr(win, "settings_tab") and self.currentIndex() == 2 and idx != 2:
                if getattr(win.settings_tab, "has_unsaved_changes", False):
                    win.settings_tab.trigger_unsaved_shake()
                    return
            self._trigger_sink_animation()
        super().mousePressEvent(event)

    def keyPressEvent(self, event):
        win = self.window()
        if hasattr(win, "settings_tab") and self.currentIndex() == 2:
            if getattr(win.settings_tab, "has_unsaved_changes", False):
                win.settings_tab.trigger_unsaved_shake()
                return
        super().keyPressEvent(event)

    def mouseMoveEvent(self, event):
        prof_rect = self._get_profile_rect()
        is_prof_hover = (not self._is_compact or self._compact_opacity < 0.5) and prof_rect.contains(event.position())
        if is_prof_hover != self._hover_profile:
            self._hover_profile = is_prof_hover
            self._profile_hover_anim.stop()
            self._profile_hover_anim.setStartValue(self._profile_hover_opacity)
            self._profile_hover_anim.setEndValue(1.0 if is_prof_hover else 0.0)
            self._profile_hover_anim.start()

        if self._is_compact:
            h_size = 34.0
            h_x = self.width() - h_size - 10.0
            h_y = (self.height() - h_size) / 2.0
            h_rect = QRectF(h_x, h_y, h_size, h_size)
            is_hover = h_rect.contains(event.position())
            if is_hover != self._hover_hamburger:
                self._hover_hamburger = is_hover
                self.update()
        else:
            idx = self.tabAt(event.pos())
            if idx != self._hover_index:
                self._hover_index = idx
                if idx >= 0 and idx != self.currentIndex():
                    self._hover_anim.stop()
                    self._hover_anim.setStartValue(self._hover_opacity)
                    self._hover_anim.setEndValue(1.0)
                    self._hover_anim.start()
                else:
                    self._hover_anim.stop()
                    self._hover_anim.setStartValue(self._hover_opacity)
                    self._hover_anim.setEndValue(0.0)
                    self._hover_anim.start()

        if is_prof_hover or self._hover_hamburger:
            self.setCursor(Qt.PointingHandCursor)
        elif self.cursor().shape() == Qt.PointingHandCursor:
            self.setCursor(Qt.ArrowCursor)

        super().mouseMoveEvent(event)

    def leaveEvent(self, event):
        self._hover_index = -1
        self._hover_hamburger = False
        if self._hover_profile:
            self._hover_profile = False
            self._profile_hover_anim.stop()
            self._profile_hover_anim.setStartValue(self._profile_hover_opacity)
            self._profile_hover_anim.setEndValue(0.0)
            self._profile_hover_anim.start()
        self.setCursor(Qt.ArrowCursor)
        self._hover_anim.stop()
        self._hover_anim.setStartValue(self._hover_opacity)
        self._hover_anim.setEndValue(0.0)
        self._hover_anim.start()
        self.update()
        super().leaveEvent(event)

    def showEvent(self, event):
        super().showEvent(event)
        self._check_compact_mode()
        idx = self.currentIndex()
        if idx >= 0 and idx < self.count():
            self._indicator_rect = self._get_button_rect(idx)
            self.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._check_compact_mode()
        idx = self.currentIndex()
        if idx >= 0 and idx < self.count():
            self._indicator_rect = self._get_button_rect(idx)
            self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        win = self.window()
        accent = getattr(win, "current_accent_color", "#1f6aa5")
        is_dark = getattr(win, "is_dark_mode", True)
        accent_qcolor = QColor(accent)

        # 0. Draw launcher brand logo and responsive title in top-left corner
        logo_size = 34
        logo_x = 10.0
        logo_y = (self.height() - logo_size) / 2.0
        logo_rect = QRectF(logo_x, logo_y, logo_size, logo_size)

        if is_dark:
            logo_steps = 10
            logo_max_expand = 6.5
            logo_max_alpha = 34
            for i in range(logo_steps, 0, -1):
                t = i / logo_steps
                alpha = int(logo_max_alpha * ((1.0 - t) ** 1.7))
                if alpha <= 0:
                    continue
                exp = logo_max_expand * t
                g_rect = logo_rect.adjusted(-exp, -exp, exp, exp)
                g_radius = g_rect.height() / 2.0
                g_color = QColor(accent_qcolor)
                g_color.setAlpha(alpha)
                painter.setBrush(g_color)
                painter.setPen(Qt.NoPen)
                painter.drawRoundedRect(g_rect, g_radius, g_radius)
        else:
            shadow_steps = 8
            shadow_max_expand = 6.0
            shadow_max_alpha = 18
            for i in range(shadow_steps, 0, -1):
                t = i / shadow_steps
                alpha = int(shadow_max_alpha * ((1.0 - t) ** 1.6))
                if alpha <= 0:
                    continue
                s_rect = logo_rect.adjusted(0.6 * t, 1.0 * t, shadow_max_expand * t, shadow_max_expand * t)
                s_radius = s_rect.height() / 2.0
                painter.setBrush(QColor(0, 0, 0, alpha))
                painter.setPen(Qt.NoPen)
                painter.drawRoundedRect(s_rect, s_radius, s_radius)

        # Draw logo icon
        logo_pixmap = ImageManager.get_image("icon.png", size=(logo_size, logo_size))
        if logo_pixmap and not logo_pixmap.isNull():
            painter.drawPixmap(int(logo_x), int(logo_y), logo_pixmap)

        # Draw brand text "Cianova Launcher" only if not in compact mode and space is ample
        first_tab_left = self.tabRect(0).left() if self.count() > 0 else 999
        text_x = int(logo_x + logo_size + 9)
        required_space = text_x + 135
        if not self._is_compact and first_tab_left > required_space:
            brand_font = self.font()
            brand_font.setBold(True)
            brand_font.setPointSize(11)
            painter.setFont(brand_font)
            brand_text_color = QColor("#ffffff" if is_dark else "#1c1e22")
            painter.setPen(brand_text_color)
            text_rect = QRect(text_x, 0, 150, self.height())
            painter.drawText(text_rect, Qt.AlignVCenter | Qt.AlignLeft, "Cianova Launcher")

        # ── 1. Draw Horizontal Tabs when expanded ──
        if self._compact_opacity < 1.0:
            painter.setOpacity(1.0 - self._compact_opacity)

            # Unselected hover pills
            if self._hover_index >= 0 and self._hover_index != self.currentIndex() and self._hover_opacity > 0:
                h_rect = self._get_button_rect(self._hover_index)
                h_radius = h_rect.height() / 2.0
                h_color = QColor(255, 255, 255, int(26 * self._hover_opacity)) if is_dark else QColor(0, 0, 0, int(18 * self._hover_opacity))
                painter.setBrush(h_color)
                painter.setPen(Qt.NoPen)
                painter.drawRoundedRect(h_rect, h_radius, h_radius)

            # Sliding indicator with sink compression & glow / shadow
            if not self._indicator_rect.isNull():
                sink_inset = self._sink_factor * 1.8
                draw_rect = self._indicator_rect.adjusted(sink_inset, sink_inset, -sink_inset, -sink_inset)
                radius = draw_rect.height() / 2.0

                if is_dark:
                    steps = 12
                    max_expand = 8.0
                    max_alpha = 36
                    for i in range(steps, 0, -1):
                        t = i / steps
                        alpha = int(max_alpha * ((1.0 - t) ** 1.7))
                        if alpha <= 0:
                            continue
                        exp = max_expand * t
                        glow_rect = draw_rect.adjusted(-exp, -exp, exp, exp)
                        glow_radius = glow_rect.height() / 2.0
                        glow_color = QColor(accent_qcolor)
                        glow_color.setAlpha(alpha)
                        painter.setBrush(glow_color)
                        painter.setPen(Qt.NoPen)
                        painter.drawRoundedRect(glow_rect, glow_radius, glow_radius)

                    painter.setBrush(accent_qcolor)
                    painter.setPen(Qt.NoPen)
                    painter.drawRoundedRect(draw_rect, radius, radius)
                else:
                    shadow_steps = 10
                    shadow_max_expand_x = 7.0
                    shadow_max_expand_y = 7.5
                    shadow_max_alpha = 24
                    for i in range(shadow_steps, 0, -1):
                        t = i / shadow_steps
                        alpha = int(shadow_max_alpha * ((1.0 - t) ** 1.6))
                        if alpha <= 0:
                            continue
                        s_rect = draw_rect.adjusted(0.8 * t, 1.2 * t, shadow_max_expand_x * t, shadow_max_expand_y * t)
                        s_radius = s_rect.height() / 2.0
                        painter.setBrush(QColor(0, 0, 0, alpha))
                        painter.setPen(Qt.NoPen)
                        painter.drawRoundedRect(s_rect, s_radius, s_radius)

                    painter.setBrush(accent_qcolor)
                    painter.setPen(Qt.NoPen)
                    painter.drawRoundedRect(draw_rect, radius, radius)

            # Tab text and icons
            for i in range(self.count()):
                rect = self.tabRect(i)
                text = self.tabText(i)
                icon = self.tabIcon(i)
                is_selected = (i == self.currentIndex())

                if is_selected:
                    text_color = QColor("#ffffff")
                else:
                    text_color = QColor("#e6e8ee" if is_dark else "#22252a")

                painter.setPen(text_color)
                font = self.font()
                font.setBold(True)
                font.setPointSize(10)
                painter.setFont(font)

                if not icon.isNull():
                    icon_size = 18
                    icon_rect = QRect(rect.left() + 12, rect.center().y() - icon_size // 2, icon_size, icon_size)
                    icon.paint(painter, icon_rect)
                    text_rect = QRect(rect.left() + 12 + icon_size + 6, rect.top(), rect.width() - (12 + icon_size + 6), rect.height())
                    painter.drawText(text_rect, Qt.AlignVCenter | Qt.AlignLeft, text)
                else:
                    painter.drawText(rect, Qt.AlignCenter, text)

            painter.setOpacity(1.0)

        # ── 2. Draw Hamburger Button on Right when compact ──
        if self._compact_opacity > 0.0:
            painter.setOpacity(self._compact_opacity)
            h_size = 34.0
            h_x = self.width() - h_size - 10.0
            h_y = (self.height() - h_size) / 2.0
            h_rect = QRectF(h_x, h_y, h_size, h_size)
            h_radius = h_size / 2.0

            # Hover pill
            if self._hover_hamburger:
                h_bg = QColor(255, 255, 255, 30) if is_dark else QColor(0, 0, 0, 20)
                painter.setBrush(h_bg)
                painter.setPen(Qt.NoPen)
                painter.drawRoundedRect(h_rect, h_radius, h_radius)

            # Draw 3 rounded hamburger bars
            bar_w = 16.0
            bar_h = 2.4
            bar_r = 1.2
            bar_x = h_x + (h_size - bar_w) / 2.0
            bar_color = QColor(accent if self._hover_hamburger else ("#ffffff" if is_dark else "#1c1e22"))
            painter.setBrush(bar_color)
            painter.setPen(Qt.NoPen)

            for offset_y in [-5.5, 0.0, 5.5]:
                bar_y = h_y + (h_size - bar_h) / 2.0 + offset_y
                painter.drawRoundedRect(QRectF(bar_x, bar_y, bar_w, bar_h), bar_r, bar_r)

            painter.setOpacity(1.0)

        # ── 3. Draw Profile Button inside Top Bar (when not in compact mode) ──
        if not self._is_compact or self._compact_opacity < 0.6:
            prof_opacity = max(0.0, 1.0 - self._compact_opacity)
            painter.setOpacity(prof_opacity)

            prof_rect = self._get_profile_rect()
            current_profile = str(getattr(win, "config", {}).get(c.CONFIG_KEY_CURRENT_PROFILE, c.t("UI_PROFILE_DEFAULT")) if hasattr(win, "config") else "default").upper()

            # Tactile press scale transformation
            if self._profile_sink_factor > 0.001:
                scale = 1.0 - (0.04 * self._profile_sink_factor)
                c_point = prof_rect.center()
                prof_rect = QRectF(
                    c_point.x() - (prof_rect.width() * scale) / 2.0,
                    c_point.y() - (prof_rect.height() * scale) / 2.0,
                    prof_rect.width() * scale,
                    prof_rect.height() * scale
                )

            prof_radius = prof_rect.height() / 2.0

            # Smooth hover pill effect with animation opacity
            if self._profile_hover_opacity > 0.01:
                hover_alpha = int(45 * self._profile_hover_opacity) if is_dark else int(30 * self._profile_hover_opacity)
                hover_bg = QColor(accent_qcolor)
                hover_bg.setAlpha(hover_alpha)
                painter.setBrush(hover_bg)
                border_alpha = int(180 * self._profile_hover_opacity)
                border_col = QColor(accent_qcolor)
                border_col.setAlpha(border_alpha)
                painter.setPen(QPen(border_col, 1.0))
                painter.drawRoundedRect(prof_rect, prof_radius, prof_radius)

            icon_size = 24
            spacing = 10
            icon_x = int(prof_rect.right() - icon_size - 8)
            icon_y = int(prof_rect.top() + (prof_rect.height() - icon_size) / 2.0)
            avatar_rect = QRectF(icon_x, icon_y, icon_size, icon_size)

            # Draw Profile text in UPPERCASE on left (separated from icon)
            font = self.font()
            font.setBold(True)
            font.setPointSize(10)
            painter.setFont(font)
            painter.setPen(QColor(accent))
            text_w = prof_rect.width() - (icon_size + spacing + 14.0)
            text_rect = QRectF(prof_rect.left() + 6, prof_rect.top(), text_w, prof_rect.height())
            painter.drawText(text_rect, Qt.AlignVCenter | Qt.AlignRight, current_profile)

            # Glowing border effect in dark mode / soft shadow in light mode for Steve avatar (matching logo in top-left)
            if is_dark:
                avatar_steps = 8
                avatar_max_expand = 4.5
                avatar_max_alpha = 32
                for i in range(avatar_steps, 0, -1):
                    t = i / avatar_steps
                    alpha = int(avatar_max_alpha * ((1.0 - t) ** 1.7))
                    if alpha <= 0:
                        continue
                    exp = avatar_max_expand * t
                    g_rect = avatar_rect.adjusted(-exp, -exp, exp, exp)
                    g_radius = 4.0 + exp
                    g_color = QColor(accent_qcolor)
                    g_color.setAlpha(alpha)
                    painter.setBrush(g_color)
                    painter.setPen(Qt.NoPen)
                    painter.drawRoundedRect(g_rect, g_radius, g_radius)
            else:
                shadow_steps = 6
                shadow_max_expand = 4.0
                shadow_max_alpha = 18
                for i in range(shadow_steps, 0, -1):
                    t = i / shadow_steps
                    alpha = int(shadow_max_alpha * ((1.0 - t) ** 1.6))
                    if alpha <= 0:
                        continue
                    s_rect = avatar_rect.adjusted(0.4 * t, 0.8 * t, shadow_max_expand * t, shadow_max_expand * t)
                    s_radius = 4.0
                    painter.setBrush(QColor(0, 0, 0, alpha))
                    painter.setPen(Qt.NoPen)
                    painter.drawRoundedRect(s_rect, s_radius, s_radius)

            # Draw Steve face avatar (steve.png)
            pix = ImageManager.get_image("steve.png", size=(icon_size, icon_size))
            if pix and not pix.isNull():
                painter.drawPixmap(icon_x, icon_y, pix)

            # Subtle accent border around Steve avatar in dark mode
            if is_dark:
                painter.setBrush(Qt.NoBrush)
                painter.setPen(QPen(QColor(accent_qcolor), 1.0))
                painter.drawRoundedRect(avatar_rect, 4.0, 4.0)

            painter.setOpacity(1.0)

        painter.end()

class AnimatedTabWidget(QTabWidget):
    """QTabWidget with smooth slide and cross-fade transition between tab pages."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setUsesScrollButtons(False)
        self.setTabBar(AnimatedTabBar(self))
        self._prev_index = -1
        self._anim_group = None
        self._anim_effect = None
        self._anim_target = None
        self.currentChanged.connect(self._on_tab_changed)

    def _on_tab_changed(self, index):
        if index < 0:
            return
        if self._prev_index == -1:
            self._prev_index = index
            return
        if index == self._prev_index:
            return

        direction = 1 if index > self._prev_index else -1
        self._prev_index = index

        current_widget = self.widget(index)
        if not current_widget or not self.isVisible():
            return

        # Clean up any existing running animation
        if self._anim_group and self._anim_group.state() == QParallelAnimationGroup.Running:
            self._anim_group.stop()
        if self._anim_target and self._anim_effect:
            try:
                self._anim_target.setGraphicsEffect(None)
            except RuntimeError:
                pass

        # Setup opacity effect
        effect = QGraphicsOpacityEffect(current_widget)
        current_widget.setGraphicsEffect(effect)
        self._anim_effect = effect
        self._anim_target = current_widget

        # Fade in: 0.0 -> 1.0
        anim_fade = QPropertyAnimation(effect, b"opacity", self)
        anim_fade.setDuration(220)
        anim_fade.setStartValue(0.0)
        anim_fade.setEndValue(1.0)
        anim_fade.setEasingCurve(QEasingCurve.OutCubic)

        # Slide offset: 24px in the direction of movement -> 0
        offset = 24 * direction
        orig_pos = current_widget.pos()
        start_pos = QPoint(orig_pos.x() + offset, orig_pos.y())
        current_widget.move(start_pos)

        anim_pos = QPropertyAnimation(current_widget, b"pos", self)
        anim_pos.setDuration(220)
        anim_pos.setStartValue(start_pos)
        anim_pos.setEndValue(orig_pos)
        anim_pos.setEasingCurve(QEasingCurve.OutCubic)

        self._anim_group = QParallelAnimationGroup(self)
        self._anim_group.addAnimation(anim_fade)
        self._anim_group.addAnimation(anim_pos)

        def _cleanup():
            if current_widget == self._anim_target:
                current_widget.move(orig_pos)
                current_widget.setGraphicsEffect(None)
                self._anim_effect = None
                self._anim_target = None

        self._anim_group.finished.connect(_cleanup)
        self._anim_group.start()

class VisualLabel(QLabel):
    """A transparent overlay label used for background and sticker display."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setStyleSheet("background: transparent; border: none;")
