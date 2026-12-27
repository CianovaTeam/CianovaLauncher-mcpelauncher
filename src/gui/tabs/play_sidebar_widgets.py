"""Play sidebar, launch action and version container widgets."""
import os
import math
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                             QComboBox, QScrollArea, QCheckBox, QPushButton, QFrame,
                             QStackedWidget, QGraphicsOpacityEffect, QSizePolicy)
from PySide6.QtCore import (Qt, QRectF, QPointF, Property, QPropertyAnimation, QEasingCurve,
                            QTimer, QSize, QRect, QPoint, QParallelAnimationGroup, QUrl, Signal,
                            QEvent)
from PySide6.QtGui import (QPainter, QColor, QFont, QFontMetrics, QPen, QConicalGradient, QIcon,
                           QPixmap, QMovie, QImage, QLinearGradient, QDesktopServices, QPainterPath)
from src import constants as c
from src.utils.resource_path import resource_path
from src.utils.image_manager import ImageManager
from src.utils.colors import adjust_color, blend_colors, hex_to_rgba


class VerticalAnimatedStackedWidget(QStackedWidget):
    """
    QStackedWidget with smooth vertical slide and cross-fade transition
    between views (Inicio <-> Instalación) matching the topbar aesthetic.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self._prev_index = -1
        self._anim_group = None
        self._anim_effect = None
        self._anim_target = None
        self.currentChanged.connect(self._on_index_changed)

    def minimumSizeHint(self):
        cur = self.currentWidget()
        if cur:
            return cur.minimumSizeHint()
        return QSize(200, 200)

    def sizeHint(self):
        cur = self.currentWidget()
        if cur:
            return cur.sizeHint()
        return super().sizeHint()

    def _on_index_changed(self, index):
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

        if self._anim_group and self._anim_group.state() == QParallelAnimationGroup.Running:
            self._anim_group.stop()
        if self._anim_target and self._anim_effect:
            try:
                self._anim_target.setGraphicsEffect(None)
            except RuntimeError:
                pass

        effect = QGraphicsOpacityEffect(current_widget)
        current_widget.setGraphicsEffect(effect)
        self._anim_effect = effect
        self._anim_target = current_widget

        anim_fade = QPropertyAnimation(effect, b"opacity", self)
        anim_fade.setDuration(190)
        anim_fade.setStartValue(0.0)
        anim_fade.setEndValue(1.0)
        anim_fade.setEasingCurve(QEasingCurve.OutCubic)

        def _cleanup():
            if current_widget == self._anim_target:
                current_widget.setGraphicsEffect(None)
                self._anim_effect = None
                self._anim_target = None

        anim_fade.finished.connect(_cleanup)
        anim_fade.start()


_SIDEBAR_EXPANDED_WIDTH = 280
_SIDEBAR_COLLAPSED_WIDTH = 72
_SIDEBAR_ICON_ONLY_WIDTH = 200  # below this the buttons render icons only

_RIGHT_PANEL_EXPANDED_MIN_WIDTH = 310
_RIGHT_PANEL_EXPANDED_MAX_WIDTH = 380
_RIGHT_PANEL_COLLAPSED_WIDTH = 44


class SidebarToggleButton(QPushButton):
    """Small chevron button that collapses/expands a Play sidebar."""

    def __init__(self, app=None, parent=None, side="left"):
        super().__init__(parent)
        self.app = app
        self._collapsed = False
        self._is_hovered = False
        self._side = side if side in ("left", "right") else "left"
        self.setFixedSize(28, 28)
        self.setCursor(Qt.PointingHandCursor)
        self.setStyleSheet("background: transparent; border: none;")

    def set_collapsed(self, collapsed):
        self._collapsed = bool(collapsed)
        self.update()

    def enterEvent(self, event):
        self._is_hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._is_hovered = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        accent = getattr(self.app, "current_accent_color", "#1f6aa5") if self.app else "#1f6aa5"
        is_dark = getattr(self.app, "is_dark_mode", True) if self.app else True

        w = float(self.width())
        h = float(self.height())
        if self._is_hovered:
            painter.setBrush(QColor(255, 255, 255, 30) if is_dark else QColor(0, 0, 0, 20))
            painter.setPen(Qt.NoPen)
            painter.drawRoundedRect(QRectF(0, 0, w, h), h / 2.0, h / 2.0)

        # Left sidebar: chevron points left to collapse, right to expand.
        # Right sidebar mirrors that direction.
        arm = 5.0
        cx, cy = w / 2.0, h / 2.0
        direction = -1.0 if self._collapsed else 1.0
        if self._side == "right":
            direction = -direction
        color = QColor(accent if self._is_hovered else ("#ffffff" if is_dark else "#1c1e22"))
        pen = QPen(color, 2.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawLine(
            QPointF(cx + direction * arm / 2.0, cy - arm),
            QPointF(cx - direction * arm / 2.0, cy),
        )
        painter.drawLine(
            QPointF(cx - direction * arm / 2.0, cy),
            QPointF(cx + direction * arm / 2.0, cy + arm),
        )
        painter.end()


class SidebarToggleBar(QWidget):
    """Fixed-height header row for the sidebar collapse toggle.

    In the collapsed rail the toggle is only shown on hover; keeping the header
    height constant prevents the navigation buttons below from jumping when the
    toggle is hidden and shown.
    """

    HEIGHT = 28

    def __init__(self, app=None, parent=None):
        super().__init__(parent)
        self.setFixedHeight(self.HEIGHT)
        self.row = QHBoxLayout(self)
        self.row.setContentsMargins(0, 0, 0, 0)
        self.row.setSpacing(0)
        self.button = SidebarToggleButton(app=app, parent=self)
        self.row.addStretch(1)
        self.row.addWidget(self.button)


class SidebarNavButton(QPushButton):
    """
    Sidebar navigation item with clean muted styling, 8px rounded corners,
    and responsive hover/press states.
    """
    def __init__(self, text, icon_name=None, app=None, parent=None):
        super().__init__(parent)
        self.app = app
        self._text = text
        self._is_active = False
        self._is_hovered = False
        self._hover_opacity = 0.0
        self.setObjectName("SidebarNavButton")
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(40)
        self.setMinimumWidth(44)
        self.setStyleSheet("background: transparent; border: none;")

        if icon_name:
            self._icon = ImageManager.get_icon(icon_name)
        else:
            self._icon = QIcon()

        self._anim_hover = QPropertyAnimation(self, b"hoverOpacity", self)
        self._anim_hover.setDuration(120)
        self.setToolTip(text)

    def setText(self, text: str):
        self._text = text
        super().setText(text)
        self.setToolTip(text)
        self.update()

    @Property(float)
    def hoverOpacity(self):
        return self._hover_opacity

    @hoverOpacity.setter
    def hoverOpacity(self, val):
        self._hover_opacity = float(val)
        self.update()

    def enterEvent(self, event):
        self._is_hovered = True
        self._anim_hover.stop()
        self._anim_hover.setStartValue(self._hover_opacity)
        self._anim_hover.setEndValue(1.0)
        self._anim_hover.start()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._is_hovered = False
        self._anim_hover.stop()
        self._anim_hover.setStartValue(self._hover_opacity)
        self._anim_hover.setEndValue(0.0)
        self._anim_hover.start()
        super().leaveEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        is_dark = getattr(self.app, "is_dark_mode", True) if self.app else True
        w = float(self.width())
        h = float(self.height())
        rect = QRectF(0, 0, w, h)
        radius = 10.0

        # Inactive subtle hover pill
        if not self._is_active and self._hover_opacity > 0:
            h_color = QColor(255, 255, 255, int(18 * self._hover_opacity)) if is_dark else QColor(0, 0, 0, int(14 * self._hover_opacity))
            painter.setBrush(h_color)
            painter.setPen(Qt.NoPen)
            painter.drawRoundedRect(rect, radius, radius)

        # Draw icon and text: In Light mode, always crisp solid black (#111214)
        if is_dark:
            text_color = QColor("#ffffff" if self._is_active else "#c2c6cf")
        else:
            text_color = QColor("#111214")

        painter.setPen(text_color)
        font = painter.font()
        font.setBold(True)
        font.setPointSize(10)
        painter.setFont(font)

        icon_size = 18
        icon_only = w < _SIDEBAR_ICON_ONLY_WIDTH
        icon_x = int((w - icon_size) / 2.0) if icon_only else 16
        icon_y = int((h - icon_size) / 2.0)
        if not self._icon.isNull():
            icon_rect = QRect(icon_x, icon_y, icon_size, icon_size)
            if not is_dark:
                pix = self._icon.pixmap(icon_size, icon_size)
                tinted = QPixmap(pix.size())
                tinted.fill(Qt.transparent)
                p_tint = QPainter(tinted)
                p_tint.drawPixmap(0, 0, pix)
                p_tint.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
                p_tint.fillRect(tinted.rect(), QColor("#111214"))
                p_tint.end()
                painter.drawPixmap(icon_rect, tinted)
            else:
                self._icon.paint(painter, icon_rect)
            if not icon_only:
                text_rect = QRect(icon_x + icon_size + 12, 0, int(w - (icon_x + icon_size + 12)), int(h))
                painter.drawText(text_rect, Qt.AlignVCenter | Qt.AlignLeft, self._text)
        elif not icon_only:
            painter.drawText(QRect(16, 0, int(w - 16), int(h)), Qt.AlignVCenter | Qt.AlignLeft, self._text)

        painter.end()


class SidebarNavGroup(QWidget):
    """
    Container managing vertical sidebar navigation with a smooth, rapid 'elevator'
    sliding indicator animation and clean muted styling.
    """
    def __init__(self, app=None, parent=None):
        super().__init__(parent)
        self.app = app
        self.setFixedWidth(_SIDEBAR_EXPANDED_WIDTH - 20)
        self.group_layout = QVBoxLayout(self)
        self.group_layout.setContentsMargins(0, 0, 0, 0)
        self.group_layout.setSpacing(6)

        self._buttons = []
        self._current_index = 0
        self._indicator_y = 0.0
        self._indicator_height = 42.0

        self._anim = QPropertyAnimation(self, b"indicatorY", self)
        self._anim.setDuration(190)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)

    @Property(float)
    def indicatorY(self):
        return self._indicator_y

    @indicatorY.setter
    def indicatorY(self, val):
        self._indicator_y = float(val)
        self.update()

    def addButton(self, btn, callback=None):
        idx = len(self._buttons)
        self._buttons.append(btn)
        btn.setFixedWidth(max(44, self.width()))
        self.group_layout.addWidget(btn)
        self.setFixedHeight(len(self._buttons) * 40 + max(0, len(self._buttons) - 1) * 6)
        if idx == 0:
            btn._is_active = True

        def on_click():
            self.setCurrentIndex(idx)
            if callback:
                callback()

        btn.clicked.connect(on_click)

    def setSidebarWidth(self, width):
        """Resize the group and its buttons when the sidebar collapses/expands."""
        width = max(44, int(width))
        self.setFixedWidth(width)
        for btn in self._buttons:
            btn.setFixedWidth(width)

    def setCurrentIndex(self, idx):
        if idx < 0 or idx >= len(self._buttons):
            return
        self._current_index = idx
        for i, b in enumerate(self._buttons):
            b._is_active = (i == idx)
            b.update()

        target_btn = self._buttons[idx]
        target_y = float(target_btn.y())
        if target_y == 0.0 and idx > 0:
            target_y = float(idx * (40 + 6))
        self._indicator_height = float(target_btn.height()) if target_btn.height() > 0 else 40.0

        self._anim.stop()
        self._anim.setStartValue(self._indicator_y)
        self._anim.setEndValue(target_y)
        self._anim.start()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        accent = getattr(self.app, "current_accent_color", "#1f6aa5") if self.app else "#1f6aa5"
        is_dark = getattr(self.app, "is_dark_mode", True) if self.app else True

        accent_color = QColor(accent)
        bg_alpha = 70 if is_dark else 100  # Subido el color de selección en modo claro
        pill_bg = QColor(accent_color.red(), accent_color.green(), accent_color.blue(), bg_alpha)

        rect = QRectF(0, self._indicator_y, float(self.width()), self._indicator_height)
        radius = 10.0  # Esquinas redondeadas suaves (10px)

        painter.setBrush(pill_bg)
        painter.setPen(Qt.NoPen)  # Sin borde
        painter.drawRoundedRect(rect, radius, radius)
        painter.end()


class PlaySidebarCard(QFrame):
    """
    Encapsulated vertical card sidebar for Play tab matching the full-height
    wallpaper presentation of the previous settings sidebar.
    Displays wallpaper background (settings-win.png) scaled to full height and
    anchored at the bottom, smooth dark gradient overlay, and rounded border.
    """
    def __init__(self, parent=None, app=None, image_path=None):
        super().__init__(parent)
        self.app = app
        self.setObjectName("PlaySidebarCard")
        self.setFixedWidth(280)
        self._movie = None
        self._bg_pixmap = None

        if not image_path:
            image_path = resource_path("settings-win.png")
            if not os.path.exists(image_path):
                image_path = resource_path("assets/media/settings-win.png")
            if not os.path.exists(image_path):
                image_path = resource_path("main-win.png")

        self.setImagePath(image_path)

    def _on_frame_changed(self, frame_num):
        self.update()

    def setImagePath(self, path):
        if self._movie:
            self._movie.stop()
            self._movie.deleteLater()
            self._movie = None
        self._bg_pixmap = None
        self._image_path = path

        if path and os.path.exists(path):
            if path.lower().endswith(".gif"):
                self._movie = QMovie(path)
                self._movie.frameChanged.connect(self._on_frame_changed)
                self._movie.start()
            else:
                self._bg_pixmap = QPixmap(path)
        self.update()

    def paintEvent(self, event):
        w = self.width()
        h = self.height()
        if w <= 0 or h <= 0:
            return

        pm = None
        if self._movie and self._movie.isValid():
            pm = self._movie.currentPixmap()
        elif self._bg_pixmap and not self._bg_pixmap.isNull():
            pm = self._bg_pixmap

        if not pm or pm.isNull():
            return

        target_img = QImage(w, h, QImage.Format_ARGB32_Premultiplied)
        target_img.fill(Qt.transparent)

        p_img = QPainter(target_img)
        p_img.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p_img.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        pw = pm.width()
        ph = pm.height()
        scale = max(w / float(pw), h / float(ph))
        target_w = int(pw * scale)
        target_h = int(ph * scale)
        target_y = int(h - target_h)
        # Flush to the left edge while covering full width to the right edge
        target_x = 0

        p_img.drawPixmap(target_x, target_y, target_w, target_h, pm)

        # Gradient mask:
        # 1. Top transparent (removes blue sky, leaving only smooth diffusion)
        # 2. Middle smooth diffusion into landscape and glowing sunset
        # 3. Full opacity through tree and riverbank
        # 4. Small bottom diffusion fading softly behind social buttons
        grad = QLinearGradient(0, 0, 0, h)
        grad.setColorAt(0.00, QColor(0, 0, 0, 0))
        grad.setColorAt(0.36, QColor(0, 0, 0, 0))
        grad.setColorAt(0.50, QColor(0, 0, 0, 45))
        grad.setColorAt(0.66, QColor(0, 0, 0, 180))
        grad.setColorAt(0.76, QColor(0, 0, 0, 255))
        grad.setColorAt(0.88, QColor(0, 0, 0, 255))
        grad.setColorAt(0.96, QColor(0, 0, 0, 80))
        grad.setColorAt(1.00, QColor(0, 0, 0, 0))

        p_img.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
        p_img.fillRect(target_img.rect(), grad)
        p_img.end()

        # Borderless render: seamlessly blends into window
        p = QPainter(self)
        p.drawImage(0, 0, target_img)
        p.end()


class SidebarSocialButton(QPushButton):
    """
    Sleek translucent icon button with hover animations and theme-aware borders
    for community links (Discord, Web, GitHub).
    """
    def __init__(self, icon_filename, url, tooltip="", app=None, parent=None):
        super().__init__(parent)
        self.app = app
        self.url = url
        self.setFixedSize(38, 38)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(tooltip)
        self.setStyleSheet("background: transparent; border: none;")

        icon_path = resource_path(icon_filename)
        self._raw_icon = QIcon(icon_path) if os.path.exists(icon_path) else QIcon()

        self._hover_scale = 1.0
        self._anim_hover = QPropertyAnimation(self, b"hoverScale", self)
        self._anim_hover.setDuration(120)
        self._anim_hover.setEasingCurve(QEasingCurve.OutCubic)

        self.clicked.connect(self._open_link)

    def getHoverScale(self):
        return self._hover_scale

    def setHoverScale(self, val):
        self._hover_scale = float(val)
        self.update()

    hoverScale = Property(float, getHoverScale, setHoverScale)

    def enterEvent(self, event):
        self._anim_hover.stop()
        self._anim_hover.setStartValue(self._hover_scale)
        self._anim_hover.setEndValue(1.08)
        self._anim_hover.start()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._anim_hover.stop()
        self._anim_hover.setStartValue(self._hover_scale)
        self._anim_hover.setEndValue(1.0)
        self._anim_hover.start()
        super().leaveEvent(event)

    def _open_link(self):
        if self.url:
            QDesktopServices.openUrl(QUrl(self.url))

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        w, h = float(self.width()), float(self.height())
        cx, cy = w / 2.0, h / 2.0

        painter.save()
        painter.translate(cx, cy)
        painter.scale(self._hover_scale, self._hover_scale)
        painter.translate(-cx, -cy)

        accent = getattr(self.app, "current_accent_color", "#1f6aa5") if self.app else "#1f6aa5"
        is_dark = getattr(self.app, "is_dark_mode", True) if self.app else True
        is_hovered = self.underMouse()

        rect = QRectF(2, 2, w - 4, h - 4)

        if is_hovered:
            bg_col = QColor(hex_to_rgba(accent, 0.22 if is_dark else 0.16))
            border_col = QColor(accent)
        else:
            bg_col = QColor(255, 255, 255, 14) if is_dark else QColor(0, 0, 0, 10)
            border_col = QColor(255, 255, 255, 28) if is_dark else QColor(0, 0, 0, 20)

        painter.setBrush(bg_col)
        painter.setPen(QPen(border_col, 1.2 if is_hovered else 1.0))
        painter.drawRoundedRect(rect, 8.0, 8.0)

        if not self._raw_icon.isNull():
            pix = self._raw_icon.pixmap(20, 20)
            tinted = QPixmap(pix.size())
            tinted.fill(Qt.transparent)
            p_tint = QPainter(tinted)
            p_tint.drawPixmap(0, 0, pix)
            p_tint.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
            icon_color = QColor(accent) if is_hovered else (QColor("#dedede") if is_dark else QColor("#222224"))
            p_tint.fillRect(tinted.rect(), icon_color)
            p_tint.end()

            ix = int(cx - 10)
            iy = int(cy - 10)
            painter.drawPixmap(ix, iy, tinted)

        painter.restore()
        painter.end()


class SleekLaunchActionCard(QFrame):
    """
    Sleek theme-aware launch action card with bold current action,
    accent arrow, subtle subtitle 'Al lanzar el juego', and animated sleek popup.
    """
    actionChanged = Signal(str)

    def __init__(self, app=None, parent=None):
        super().__init__(parent)
        self.app = app
        self.setObjectName("LaunchComboCard")
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumWidth(150)
        self.setMaximumWidth(220)
        self.setFixedHeight(50)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)

        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(14, 7, 14, 7)
        self._layout.setSpacing(2)

        self._top_row = QHBoxLayout()
        self._top_row.setContentsMargins(0, 0, 0, 0)
        self._top_row.setSpacing(6)

        self.lbl_title = QLabel()
        self.lbl_title.setStyleSheet("font-size: 13px; font-weight: bold; background: transparent; border: none;")
        self._top_row.addWidget(self.lbl_title, 1)

        self.lbl_chevron = QLabel("▼")
        self.lbl_chevron.setStyleSheet("font-size: 9px; background: transparent; border: none;")
        self._top_row.addWidget(self.lbl_chevron, 0, Qt.AlignVCenter)
        self._layout.addLayout(self._top_row)

        sub_text = (c.t("UI_LAUNCH_ACTION_LABEL") if hasattr(c, "t") else "When launching the game:").rstrip(":")
        self.lbl_sub = QLabel(sub_text)
        self.lbl_sub.setStyleSheet("font-size: 10px; color: #888888; background: transparent; border: none;")
        self._layout.addWidget(self.lbl_sub)

        self._actions = [
            (c.t("UI_LAUNCH_ACTION_NONE"), c.LAUNCH_ACTION_NONE),
            (c.t("UI_LAUNCH_ACTION_CLOSE"), c.LAUNCH_ACTION_CLOSE),
            (c.t("UI_LAUNCH_ACTION_HIDE"), c.LAUNCH_ACTION_HIDE),
        ]

        current_action = self.app.config.get(c.CONFIG_KEY_LAUNCH_ACTION, c.LAUNCH_ACTION_NONE) if self.app else c.LAUNCH_ACTION_NONE
        self._current_action = current_action
        self._update_display_text()

    def _update_display_text(self):
        accent = getattr(self.app, "current_accent_color", "#1f6aa5") if self.app else "#1f6aa5"
        is_dark = getattr(self.app, "is_dark_mode", True) if self.app else True
        text_color = "#ffffff" if is_dark else "#111214"
        sub_color = "#888888" if is_dark else "#4a4d55"
        self.lbl_title.setStyleSheet(f"font-size: 13px; font-weight: bold; color: {text_color}; background: transparent; border: none;")
        self.lbl_chevron.setStyleSheet(f"font-size: 9px; font-weight: bold; color: {accent}; background: transparent; border: none;")
        self.lbl_sub.setStyleSheet(f"font-size: 10px; font-weight: {'normal' if is_dark else 'bold'}; color: {sub_color}; background: transparent; border: none;")

        for label, val in self._actions:
            if val == self._current_action:
                self.lbl_title.setText(label)
                break
        else:
            self.lbl_title.setText(c.t("UI_LAUNCH_ACTION_NONE"))

    def setCurrentAction(self, action_key):
        self._current_action = action_key
        self._update_display_text()

    def currentAction(self):
        return self._current_action

    def currentData(self):
        return self._current_action

    def setCurrentIndex(self, idx):
        if 0 <= idx < len(self._actions):
            self.setCurrentAction(self._actions[idx][1])

    def findData(self, action_key):
        for idx, (_, val) in enumerate(self._actions):
            if val == action_key:
                return idx
        return -1

    def retranslate_ui(self):
        self._actions = [
            (c.t("UI_LAUNCH_ACTION_NONE"), c.LAUNCH_ACTION_NONE),
            (c.t("UI_LAUNCH_ACTION_CLOSE"), c.LAUNCH_ACTION_CLOSE),
            (c.t("UI_LAUNCH_ACTION_HIDE"), c.LAUNCH_ACTION_HIDE),
        ]
        sub_text = (c.t("UI_LAUNCH_ACTION_LABEL") if hasattr(c, "t") else "When launching the game:").rstrip(":")
        self.lbl_sub.setText(sub_text)
        self._update_display_text()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._open_popup()
        super().mousePressEvent(event)

    def _open_popup(self):
        options = [label for label, _ in self._actions]
        curr_label = self.lbl_title.text()
        from src.gui.install_dialog import SleekDropdownPopup
        popup = SleekDropdownPopup(options, current_text=curr_label, app=self.app, parent=self)
        popup.setMinimumWidth(self.width())

        def _on_select(selected_label):
            for label, val in self._actions:
                if label == selected_label:
                    self._current_action = val
                    self._update_display_text()
                    self.actionChanged.emit(val)
                    if self.app:
                        self.app.sync_launch_action_ui(val)
                    break

        popup.optionSelected.connect(_on_select)
        p = self.mapToGlobal(QPoint(0, 0))
        popup.adjustSize()
        target_y = p.y() - popup.sizeHint().height() - 6
        if target_y < 40:
            target_y = p.y() + self.height() + 4
        popup.move(p.x(), target_y + 10)
        popup._anim.stop()
        popup._anim.setStartValue(QPoint(p.x(), target_y + 10))
        popup._anim.setEndValue(QPoint(p.x(), target_y))
        popup.show()
        popup._anim.start()


class Tactile3DPlayButton(QPushButton):
    """
    Tactile 3D push-down arcade button with rotating theme-adaptive conical glowing aura,
    subtle hover expansion, smooth hover slowdown, and mechanical 3D click response.
    """
    def __init__(self, text="", app=None, parent=None):
        super().__init__(parent)
        self.app = app
        self._text = text or (c.t("UI_PLAY_BUTTON").upper() if hasattr(c, "t") else "PLAY")
        self._is_running = False
        self._press_offset = 0.0
        self._button_scale = 1.0
        self._is_hovered = False
        self._is_pressed = False
        self._glow_angle = 0.0
        self.setObjectName("PlayButton")
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(68)
        self.setMinimumWidth(180)
        self.setMaximumWidth(750)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        self.setStyleSheet("background: transparent; border: none;")

        self._anim_offset = QPropertyAnimation(self, b"pressOffset", self)
        self._anim_offset.setEasingCurve(QEasingCurve.OutQuad)

        self._anim_scale = QPropertyAnimation(self, b"buttonScale", self)
        self._anim_scale.setEasingCurve(QEasingCurve.OutCubic)

        # Rotating glowing aura timer
        self._glow_timer = QTimer(self)
        self._glow_timer.timeout.connect(self._on_glow_tick)
        self._glow_timer.start(50)

    def sizeHint(self):
        return QSize(680, 68)

    def minimumSizeHint(self):
        return QSize(180, 68)

    def set_running_state(self, is_running: bool):
        if self._is_running != is_running:
            self._is_running = is_running
            self.update()

    def getPressOffset(self):
        return self._press_offset

    def setPressOffset(self, val):
        self._press_offset = val
        self.update()

    pressOffset = Property(float, getPressOffset, setPressOffset)

    def getButtonScale(self):
        return self._button_scale

    def setButtonScale(self, val):
        self._button_scale = val
        self.update()

    buttonScale = Property(float, getButtonScale, setButtonScale)

    def _on_glow_tick(self):
        # Circulates continuously around the perimeter; slows down on hover
        speed = 0.7 if self._is_hovered else 2.6
        self._glow_angle = (self._glow_angle + speed) % 360.0
        self.update()

    def showEvent(self, event):
        super().showEvent(event)
        if hasattr(self, "_glow_timer") and not self._glow_timer.isActive():
            self._glow_timer.start(50)

    def hideEvent(self, event):
        super().hideEvent(event)
        if hasattr(self, "_glow_timer") and self._glow_timer.isActive():
            self._glow_timer.stop()

    def enterEvent(self, event):
        self._is_hovered = True
        self._animate_scale(1.018, 140)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._is_hovered = False
        self._is_pressed = False
        self._animate_scale(1.0, 140)
        if self._press_offset > 0:
            self._animate_offset(0.0, 80)
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._is_pressed = True
            # Keeps normal 1.0 scale on press and triggers mechanical 3D push-down
            self._animate_scale(1.0, 45)
            self._animate_offset(6.0, 40)
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        self._is_pressed = False
        target_scale = 1.018 if self._is_hovered else 1.0
        self._animate_scale(target_scale, 90)
        self._animate_offset(0.0, 90)
        super().mouseReleaseEvent(event)

    def _animate_scale(self, target, duration):
        self._anim_scale.stop()
        self._anim_scale.setDuration(duration)
        self._anim_scale.setStartValue(self._button_scale)
        self._anim_scale.setEndValue(target)
        self._anim_scale.start()

    def _animate_offset(self, target, duration):
        self._anim_offset.stop()
        self._anim_offset.setDuration(duration)
        self._anim_offset.setStartValue(self._press_offset)
        self._anim_offset.setEndValue(target)
        self._anim_offset.start()

    def setText(self, text: str):
        self._text = text
        super().setText(text)
        self.update()

    def set_accent_color(self, color_hex):
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)

        w = float(self.width())
        h = float(self.height())
        cx, cy = w / 2.0, h / 2.0

        # Scale transform centered on the button
        painter.save()
        painter.translate(cx, cy)
        painter.scale(self._button_scale, self._button_scale)
        painter.translate(-cx, -cy)

        # Active theme accent color or running crimson red
        if self._is_running:
            accent = "#e53935"
        else:
            accent = "#1f6aa5"
            if self.app and hasattr(self.app, "current_accent_color"):
                accent = self.app.current_accent_color
            elif hasattr(self.window(), "current_accent_color"):
                accent = self.window().current_accent_color

        c_accent = QColor(accent)
        base_h, base_s, base_v, _ = c_accent.getHsv()

        # 0. Rotating Conical Gradient orbiting around the button perimeter
        grad = QConicalGradient(cx, cy, self._glow_angle)
        if self._is_running:
            theme_glow_stops = [
                (0.00, QColor("#ff1744")),
                (0.20, QColor("#d50000")),
                (0.40, QColor("#ff5252")),
                (0.60, QColor("#ff1744")),
                (0.80, QColor("#b71c1c")),
                (1.00, QColor("#ff1744")),
            ]
        else:
            theme_glow_stops = [
                (0.00, QColor.fromHsv((base_h + 18) % 360, min(255, base_s + 40), 255)),
                (0.15, QColor.fromHsv(base_h, max(120, base_s - 30), 240)),
                (0.30, QColor.fromHsv((base_h - 15) % 360, min(255, base_s + 50), 255)),
                (0.45, QColor.fromHsv((base_h + 10) % 360, 255, 230)),
                (0.60, QColor.fromHsv((base_h - 20) % 360, min(255, base_s + 40), 255)),
                (0.75, QColor.fromHsv(base_h, max(140, base_s - 10), 255)),
                (0.90, QColor.fromHsv((base_h + 22) % 360, min(255, base_s + 30), 245)),
                (1.00, QColor.fromHsv((base_h + 18) % 360, min(255, base_s + 40), 255)),
            ]
        for pos, col in theme_glow_stops:
            grad.setColorAt(pos, col)

        # Silky-smooth 14-step subpixel quadratic diffusion blur (Zero banding)
        base_body_rect = QRectF(14.0, 8.0, w - 28.0, h - 18.0)
        n_steps = 14
        max_expand = 7.0
        for i in range(n_steps):
            t = float(i) / (n_steps - 1)
            expand = 0.5 + t * (max_expand - 0.5)
            alpha = int(170.0 * math.pow(1.0 - t, 1.8))
            if alpha <= 0: continue
            glow_pen = QPen(grad, 1.8)
            painter.setPen(glow_pen)
            painter.setBrush(Qt.NoBrush)
            painter.setOpacity(alpha / 255.0)
            glow_rect = base_body_rect.adjusted(-expand, -expand, expand, expand)
            rad = 8.0 + expand * 0.8
            painter.drawRoundedRect(glow_rect, rad, rad)

        painter.setOpacity(1.0)

        is_disabled = not self.isEnabled()
        if is_disabled:
            top_color_hex = "#4a4a50"
            top_highlight_hex = "#606068"
            bevel_color_hex = "#2e2e34"
            socket_color_hex = "#1a1a1e"
        elif self._is_running:
            top_color_hex = "#f44336" if self._is_hovered and not self._is_pressed else "#e53935"
            top_highlight_hex = "#ff8a80"
            bevel_color_hex = "#b71c1c"
            socket_color_hex = "#2b0606"
        else:
            top_color_hex = adjust_color(accent, 24 if self._is_hovered and not self._is_pressed else 12)
            top_highlight_hex = adjust_color(accent, 60)
            bevel_color_hex = adjust_color(accent, -45)
            socket_color_hex = blend_colors("#0a0a0a", accent, 0.22)

        offset = float(self._press_offset) if not is_disabled else 0.0

        # 1. Base socket / chassis underneath (.button:after)
        socket_radius = 8.0
        socket_rect = QRectF(14.0, 10.0, w - 28.0, h - 20.0)
        painter.setBrush(QColor(socket_color_hex))
        painter.setPen(Qt.NoPen)
        painter.drawRoundedRect(socket_rect, socket_radius, socket_radius)

        # 2. 3D Bevel Body (box-shadow: 0 10px 0 #915100)
        btn_radius = 6.0
        bevel_rect = QRectF(16.0, 7.0 + offset, w - 32.0, h - 21.0 - offset)
        painter.setBrush(QColor(bevel_color_hex))
        painter.drawRoundedRect(bevel_rect, btn_radius, btn_radius)

        # 3. Top Face (.button a)
        top_h = h - 27.0
        top_rect = QRectF(16.0, 7.0 + offset, w - 32.0, top_h)
        painter.setBrush(QColor(top_color_hex))
        painter.drawRoundedRect(top_rect, btn_radius, btn_radius)

        # Inset highlight line at top edge (box-shadow: inset 0 1px 0 #FFE5C4)
        highlight_pen = QPen(QColor(top_highlight_hex), 1.2)
        painter.setPen(highlight_pen)
        painter.drawLine(
            int(top_rect.left() + 6),
            int(top_rect.top() + 1),
            int(top_rect.right() - 6),
            int(top_rect.top() + 1)
        )

        # 4. Text (PLAY or Close Game with text-shadow: 0px 1px 0px #000)
        if w >= 500:
            font_size = 17 if self._is_running else 19
            spacing = 2.4 if self._is_running else 3.0
        elif w < 260:
            font_size = 12 if self._is_running else 13
            spacing = 1.0
        else:
            font_size = 14 if self._is_running else 16
            spacing = 1.8 if self._is_running else 2.2
        font = QFont("Helvetica", font_size, QFont.Weight.Bold)
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, spacing)
        painter.setFont(font)

        close_text = (c.t("UI_BUTTON_CLOSE_GAME") if c.t("UI_BUTTON_CLOSE_GAME") else "Cerrar Juego").upper()
        display_text = close_text if self._is_running else self._text

        # Text Shadow (1.2px down)
        shadow_rect = QRectF(top_rect.x(), top_rect.y() + 1.2, top_rect.width(), top_rect.height())
        painter.setPen(QColor(0, 0, 0, 190))
        painter.drawText(shadow_rect, Qt.AlignCenter, display_text)

        # Text Main (Crisp White or disabled muted)
        painter.setPen(QColor("#ffffff") if not is_disabled else QColor("#9e9e9e"))
        painter.drawText(top_rect, Qt.AlignCenter, display_text)

        painter.restore()
        painter.end()


class VersionContainerCard(QFrame):
    """
    Center card container for installed versions, featuring a subtle faded
    adventure characters watermark (or the user's configured sticker) in a
    corner of the card.
    """
    _DEFAULT_WATERMARK_WIDTH = 210
    _DEFAULT_WATERMARK_OPACITY = 0.38

    def __init__(self, parent=None, show_watermark=True, app=None):
        super().__init__(parent)
        self.setObjectName("VersionContainerCard")
        self.show_watermark = show_watermark
        self.app = app
        self.watermark = None
        self._watermark_key = None
        self._watermark_corner = "bottom-right"
        self._watermark_x = 22
        self._watermark_y = 16

        if self.show_watermark:
            self.watermark = QLabel(self)
            self.watermark.setAttribute(Qt.WA_TransparentForMouseEvents, True)
            self.watermark.setStyleSheet("background: transparent; border: none;")
            self._init_watermark()

    def _config_value(self, key, default):
        config = getattr(self.app, "config", None)
        if config is None:
            return default
        try:
            return config.get(key, default)
        except (AttributeError, TypeError):
            return default

    @staticmethod
    def _fade_pixmap(pixmap, opacity):
        if pixmap is None or pixmap.isNull():
            return pixmap
        opacity = max(0.0, min(1.0, float(opacity)))
        if opacity >= 1.0:
            return pixmap
        faded = QPixmap(pixmap.size())
        faded.fill(Qt.transparent)
        painter = QPainter(faded)
        painter.setOpacity(opacity)
        painter.drawPixmap(0, 0, pixmap)
        painter.end()
        return faded

    def _build_default_watermark(self):
        char_path = resource_path("adventure_characters.png")
        if not os.path.exists(char_path):
            char_path = resource_path("assets/media/adventure_characters.png")
        if not os.path.exists(char_path):
            return None

        orig = QPixmap(char_path)
        if orig.isNull():
            return None

        scaled = orig.scaledToWidth(
            self._DEFAULT_WATERMARK_WIDTH, Qt.SmoothTransformation
        )
        return self._fade_pixmap(scaled, self._DEFAULT_WATERMARK_OPACITY)

    def _build_text_watermark(self, content, zoom, opacity):
        font = QFont()
        font.setBold(True)
        font.setPixelSize(max(8, int(16 * zoom)))
        metrics = QFontMetrics(font)
        lines = content.splitlines() or [content]
        text_width = max((metrics.horizontalAdvance(line) for line in lines), default=0)
        line_spacing = metrics.lineSpacing()
        width = max(1, text_width + 4)
        height = max(1, line_spacing * len(lines) + 4)

        pixmap = QPixmap(width, height)
        pixmap.fill(Qt.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        painter.setFont(font)
        painter.setPen(QColor("#ffffff"))
        y = metrics.ascent() + 2
        for line in lines:
            painter.drawText(2, y, line)
            y += line_spacing
        painter.end()
        return self._fade_pixmap(pixmap, opacity)

    def _init_watermark(self):
        mode = self._config_value(c.CONFIG_KEY_STICKER_MODE, "none")
        content = str(self._config_value(c.CONFIG_KEY_STICKER_CONTENT, "") or "").strip()
        corner = self._config_value(c.CONFIG_KEY_STICKER_CORNER, "bottom-right")
        x_dist = self._config_value(c.CONFIG_KEY_STICKER_X, 10)
        y_dist = self._config_value(c.CONFIG_KEY_STICKER_Y, 10)
        zoom = max(0.1, float(self._config_value(c.CONFIG_KEY_STICKER_ZOOM, 100)) / 100.0)
        opacity = max(0.0, min(1.0, float(self._config_value(c.CONFIG_KEY_STICKER_OPACITY, 100)) / 100.0))

        try:
            x_dist = max(0, int(x_dist))
            y_dist = max(0, int(y_dist))
        except (TypeError, ValueError):
            x_dist, y_dist = 10, 10

        key = (mode, content, corner, x_dist, y_dist, zoom, opacity)
        if key == self._watermark_key:
            self.update_watermark_position()
            return
        self._watermark_key = key

        pixmap = None
        if mode == "image" and content and os.path.exists(content):
            orig = QPixmap(content)
            if not orig.isNull():
                target_w = max(1, int(self._DEFAULT_WATERMARK_WIDTH * zoom))
                pixmap = self._fade_pixmap(
                    orig.scaledToWidth(target_w, Qt.SmoothTransformation),
                    opacity,
                )
                self._watermark_corner = corner
                self._watermark_x = x_dist
                self._watermark_y = y_dist
        elif mode == "text" and content:
            pixmap = self._build_text_watermark(content, zoom, opacity)
            self._watermark_corner = corner
            self._watermark_x = x_dist
            self._watermark_y = y_dist

        if pixmap is None or pixmap.isNull():
            pixmap = self._build_default_watermark()
            self._watermark_corner = "bottom-right"
            self._watermark_x = 22
            self._watermark_y = 16

        if pixmap is None or pixmap.isNull():
            self.watermark.clear()
            self.watermark.hide()
            return

        self.watermark.clear()
        self.watermark.setPixmap(pixmap)
        self.watermark.setFixedSize(pixmap.size())
        self.update_watermark_position()

    def refresh_watermark(self):
        """Reload the watermark from the current sticker configuration."""
        if not self.show_watermark or self.watermark is None:
            return
        self._init_watermark()

    def update_watermark_position(self):
        if self.watermark and self.watermark.pixmap() and not self.watermark.pixmap().isNull():
            if self.height() < 220 or self.width() < 240:
                self.watermark.hide()
                return
            self.watermark.show()
            sw, sh = self.watermark.width(), self.watermark.height()
            corner = self._watermark_corner
            x_dist, y_dist = self._watermark_x, self._watermark_y
            if corner == "top-left":
                x, y = x_dist, y_dist
            elif corner == "top-right":
                x, y = self.width() - sw - x_dist, y_dist
            elif corner == "bottom-left":
                x, y = x_dist, self.height() - sh - y_dist
            else:
                x, y = self.width() - sw - x_dist, self.height() - sh - y_dist
            x = max(0, min(int(x), max(0, self.width() - sw)))
            y = max(0, min(int(y), max(0, self.height() - sh)))
            self.watermark.move(x, y)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.update_watermark_position()

    def showEvent(self, event):
        super().showEvent(event)
        self.update_watermark_position()
