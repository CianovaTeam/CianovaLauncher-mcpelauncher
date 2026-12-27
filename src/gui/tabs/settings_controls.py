"""Reusable settings controls (menus, toggles, combos, cards)."""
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
from src import constants as c
from src.utils.colors import blend_colors, hex_to_rgba
from PySide6.QtSvg import QSvgRenderer


_SVG_GENERAL = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
  <circle cx="12" cy="12" r="3"/>
  <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z"/>
</svg>"""

_SVG_LAUNCH = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
  <path d="M4.5 16.5c-1.5 1.26-2 5-2 5s3.74-.5 5-2c.71-.84.7-2.13-.09-2.91a2.18 2.18 0 0 0-2.91-.09z"/>
  <path d="m12 15-3-3a22 22 0 0 1 2-3.95A12.88 12.88 0 0 1 22 2c0 2.72-.78 7.5-6 11a22.35 22.35 0 0 1-4 2z"/>
  <path d="M9 12H4s.55-3.03 2-4c1.62-1.08 5 0 5 0"/>
  <path d="M12 15v5s3.03-.55 4-2c1.08-1.62 0-5 0-5"/>
</svg>"""

_SVG_APPEARANCE = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
  <circle cx="13.5" cy="6.5" r=".7" fill="{color}"/>
  <circle cx="17.5" cy="10.5" r=".7" fill="{color}"/>
  <circle cx="8.5" cy="7.5" r=".7" fill="{color}"/>
  <circle cx="6.5" cy="12.5" r=".7" fill="{color}"/>
  <path d="M12 2C6.5 2 2 6.5 2 12s4.5 10 10 10c.926 0 1.648-.746 1.648-1.688 0-.437-.18-.835-.437-1.125-.29-.289-.438-.652-.438-1.125a1.64 1.64 0 0 1 1.668-1.668h1.996c3.051 0 5.555-2.503 5.555-5.554C21.965 6.012 17.461 2 12 2z"/>
</svg>"""


# UI scale presets, applied as QT_SCALE_FACTOR before QApplication starts.
# Values below 1.0 let users compensate for a high-DPI desktop that already
# scales the whole session (e.g. 125% OS scaling with a 1.0 launcher factor).
UI_SCALE_OPTIONS = [
    ("0.75 (75%)", "0.75"),
    ("0.8 (80%)", "0.8"),
    ("0.9 (90%)", "0.9"),
    ("1.0 (100%)", "1.0"),
    ("1.25 (125%)", "1.25"),
    ("1.5 (150%)", "1.5"),
    ("1.75 (175%)", "1.75"),
    ("2.0 (200%)", "2.0"),
]


class LiquidGlassMenuItem(QPushButton):
    """
    Pill navigation item adhering to the liquid glass menu specification:
    - Displays unicolor SVG icon on top and category name underneath
    - Inactive: unicolor white (dark mode) or slate (light mode)
    - Hover: soft white illumination and specular inset highlight
    - Active: liquid pill highlight with accent tinted text & icon
    - Press: tactile scale compression animation
    """
    def __init__(self, key, label_key, svg_template, parent=None, app=None):
        super().__init__(parent)
        self.key = key
        self.label_key = label_key
        self.label_text = ""
        self.svg_template = svg_template
        self.app = app
        self._is_active = False
        self._hover_factor = 0.0
        self._sink_factor = 0.0
        self._renderer_cache = {}

        self.setCursor(Qt.PointingHandCursor)
        self.setMouseTracking(True)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        self._hover_anim = QPropertyAnimation(self, b"hoverFactor", self)
        self._hover_anim.setDuration(160)
        self._hover_anim.setEasingCurve(QEasingCurve.OutQuad)

        self._sink_anim = QPropertyAnimation(self, b"sinkFactor", self)
        self._sink_anim.setDuration(120)
        self._sink_anim.setEasingCurve(QEasingCurve.InOutQuad)

    def _get_hover_factor(self):
        return self._hover_factor

    def _set_hover_factor(self, val):
        self._hover_factor = float(val)
        self.update()

    hoverFactor = Property(float, _get_hover_factor, _set_hover_factor)

    def _get_sink_factor(self):
        return self._sink_factor

    def _set_sink_factor(self, val):
        self._sink_factor = float(val)
        self.update()

    sinkFactor = Property(float, _get_sink_factor, _set_sink_factor)

    def set_active(self, active):
        self._is_active = bool(active)
        self.update()

    def setChecked(self, val):
        self.set_active(val)

    def isChecked(self):
        return self._is_active

    def setText(self, text):
        self.label_text = text
        self.update()

    def text(self):
        return self._get_label_text()

    def _get_label_text(self):
        if self.label_text:
            return self.label_text
        val = c.t(self.label_key)
        if not val or val == self.label_key or val.startswith("!"):
            return {"general": "General", "launch": "Lanzamiento", "appearance": "Apariencia"}.get(self.key, self.key.capitalize())
        return val

    def sizeHint(self):
        fm = QFontMetrics(QFont("Segoe UI", 9, QFont.Bold))
        text_w = fm.horizontalAdvance(self._get_label_text())
        w = max(124, text_w + 40)
        return QSize(w, 50)

    def minimumSizeHint(self):
        return self.sizeHint()

    def setProperty(self, prop, val):
        if prop == "active":
            self.set_active(val)
        super().setProperty(prop, val)

    def style(self):
        return self

    def unpolish(self, w):
        pass

    def polish(self, w):
        pass

    def enterEvent(self, event):
        self._hover_anim.stop()
        self._hover_anim.setStartValue(self._hover_factor)
        self._hover_anim.setEndValue(1.0)
        self._hover_anim.start()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hover_anim.stop()
        self._hover_anim.setStartValue(self._hover_factor)
        self._hover_anim.setEndValue(0.0)
        self._hover_anim.start()
        super().leaveEvent(event)

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton:
            self._sink_anim.stop()
            self._sink_anim.setStartValue(self._sink_factor)
            self._sink_anim.setEndValue(1.0)
            self._sink_anim.start()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent):
        self._sink_anim.stop()
        self._sink_anim.setStartValue(self._sink_factor)
        self._sink_anim.setEndValue(0.0)
        self._sink_anim.start()
        super().mouseReleaseEvent(event)

    def _render_svg_icon(self, painter, rect, color_hex):
        if color_hex not in self._renderer_cache:
            raw = self.svg_template.replace("{color}", color_hex)
            self._renderer_cache[color_hex] = QSvgRenderer(QByteArray(raw.encode("utf-8")))
        self._renderer_cache[color_hex].render(painter, rect)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)

        w = float(self.width())
        h = float(self.height())
        radius = h / 2.0

        if self._sink_factor > 0.001:
            p.save()
            scale = 1.0 - 0.03 * self._sink_factor
            p.translate(w / 2.0, h / 2.0)
            p.scale(scale, scale)
            p.translate(-w / 2.0, -h / 2.0)

        rect = QRectF(0.5, 0.5, w - 1.0, h - 1.0)
        is_dark = getattr(self.app, "is_dark_mode", True) if self.app else True
        accent_hex = getattr(self.app, "current_accent_color", "#007aff") if self.app else "#007aff"

        if self._is_active:
            text_col = QColor(accent_hex)
            icon_col_hex = accent_hex
        elif self._hover_factor > 0.01:
            alpha = int(75 * self._hover_factor)
            bg_col = QColor(255, 255, 255, alpha) if is_dark else QColor(255, 255, 255, int(150 * self._hover_factor))
            p.setBrush(bg_col)
            p.setPen(QPen(QColor(255, 255, 255, int(110 * self._hover_factor)), 1.0))
            p.drawRoundedRect(rect, radius, radius)
            text_col = QColor("#ffffff" if is_dark else "#0f172a")
            icon_col_hex = "#ffffff" if is_dark else "#0f172a"
        else:
            text_col = QColor(255, 255, 255, 230) if is_dark else QColor(51, 65, 85, 230)
            icon_col_hex = "#ffffff" if is_dark else "#334155"

        icon_size = 19.0
        ix = (w - icon_size) / 2.0
        iy = 5.0
        self._render_svg_icon(p, QRectF(ix, iy, icon_size, icon_size), icon_col_hex)

        font = QFont("Segoe UI", 9)
        font.setBold(True)
        p.setFont(font)
        p.setPen(text_col)
        text_rect = QRectF(2.0, iy + icon_size + 2.0, w - 4.0, 17.0)
        p.drawText(text_rect, Qt.AlignCenter, self._get_label_text())

        if self._sink_factor > 0.001:
            p.restore()

        p.end()


class LiquidGlassBottomMenu(QFrame):
    """
    Bottom menu widget replicating the liquid glass design:
    - Width max ~520px, height 58px, pill shape (border-radius: 99rem)
    - Liquid glass styling with theme accent tint, border, and specular top shine
    - 3 unicolor navigation items (General, Lanzamiento, Apariencia)
    - Smooth sliding indicator pill gliding across items without disappearing
    """
    categoryChanged = Signal(str)

    ITEMS = [
        ("general", "UI_CATEGORY_GENERAL", _SVG_GENERAL),
        ("launch", "UI_CATEGORY_LAUNCH", _SVG_LAUNCH),
        ("appearance", "UI_CATEGORY_APPEARANCE", _SVG_APPEARANCE),
    ]

    def __init__(self, parent=None, app=None):
        super().__init__(parent)
        self.app = app
        self.setObjectName("LiquidGlassBottomMenu")
        self.setFixedHeight(60)
        self.setMinimumWidth(410)
        self.setMaximumWidth(470)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)

        self._active_cat = "general"
        self._items = {}
        self.buttons = {}
        self._indicator_rect = QRectF()

        self._slide_anim = QPropertyAnimation(self, b"indicatorRect", self)
        self._slide_anim.setDuration(220)
        self._slide_anim.setEasingCurve(QEasingCurve.OutCubic)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(7, 5, 7, 5)
        layout.setSpacing(7)

        for key, label_key, svg in self.ITEMS:
            item = LiquidGlassMenuItem(key, label_key, svg, parent=self, app=self.app)
            item.clicked.connect(lambda checked=False, k=key: self.set_active_category(k, notify=True))
            layout.addWidget(item)
            self._items[key] = item
            self.buttons[key] = item

        self._items["general"].set_active(True)

    def _get_indicator_rect(self):
        return self._indicator_rect

    def _set_indicator_rect(self, rect):
        self._indicator_rect = rect
        self.update()

    indicatorRect = Property(QRectF, _get_indicator_rect, _set_indicator_rect)

    def showEvent(self, event):
        super().showEvent(event)
        self._sync_indicator()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._sync_indicator()

    def _sync_indicator(self):
        if self._active_cat in self._items:
            it = self._items[self._active_cat]
            geom = it.geometry()
            if geom.width() > 0:
                self._indicator_rect = QRectF(geom)
                self.update()

    def set_active_category(self, key, notify=False):
        if key not in self._items:
            return
        self._active_cat = key
        for k, it in self._items.items():
            it.set_active(k == key)

        target_item = self._items[key]
        target_rect = QRectF(target_item.geometry())

        if self._indicator_rect.isEmpty() or not self.isVisible() or target_rect.width() <= 0:
            self._indicator_rect = target_rect
            self.update()
        else:
            self._slide_anim.stop()
            self._slide_anim.setStartValue(self._indicator_rect)
            self._slide_anim.setEndValue(target_rect)
            self._slide_anim.start()

        if notify:
            self.categoryChanged.emit(key)

    def sizeHint(self):
        w = 14
        for it in self._items.values():
            w += it.sizeHint().width()
        w += max(0, len(self._items) - 1) * 7
        return QSize(max(410, min(w, 470)), 60)

    def minimumSizeHint(self):
        return QSize(410, 60)

    def retranslate_ui(self):
        for it in self._items.values():
            it.updateGeometry()
            it.update()
        self.updateGeometry()
        self._sync_indicator()
        self.update()

    def update_styles(self):
        for it in self._items.values():
            it.update()
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        try:
            p.setRenderHint(QPainter.Antialiasing, True)

            w = float(self.width())
            h = float(self.height())
            rect = QRectF(1.0, 1.0, w - 2.0, h - 2.0)
            radius = rect.height() / 2.0

            is_dark = getattr(self.app, "is_dark_mode", True) if self.app else True
            accent_hex = getattr(self.app, "current_accent_color", "#007aff") if self.app else "#007aff"
            ac = QColor(accent_hex)
            ar, ag, ab = ac.red(), ac.green(), ac.blue()

            if is_dark:
                bg_col = QColor(ar, ag, ab, 96)
                border_col = QColor(255, 255, 255, 60)
                inner_highlight = QColor(255, 255, 255, 95)
            else:
                bg_col = QColor(ar, ag, ab, 45)
                border_col = QColor(ar, ag, ab, 75)
                inner_highlight = QColor(255, 255, 255, 190)

            p.setBrush(bg_col)
            p.setPen(QPen(border_col, 1.2))
            p.drawRoundedRect(rect, radius, radius)

            # Inset specular top shine (matching CSS ::after)
            top_arc = QRectF(rect.x() + 2.0, rect.y() + 1.5, rect.width() - 4.0, rect.height() - 3.0)
            arc_path = QPainterPath()
            arc_path.addRoundedRect(top_arc, radius - 1.0, radius - 1.0)

            grad_shine = QLinearGradient(0, 0, 0, h / 2.0)
            grad_shine.setColorAt(0.0, inner_highlight)
            grad_shine.setColorAt(0.6, QColor(255, 255, 255, 25 if is_dark else 60))
            grad_shine.setColorAt(1.0, QColor(255, 255, 255, 0))

            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(grad_shine, 1.2))
            p.drawPath(arc_path)

            # Sliding active indicator pill
            if not self._indicator_rect.isEmpty() and self._indicator_rect.width() > 0:
                pill_rect = QRectF(self._indicator_rect.x() + 0.5, self._indicator_rect.y() + 0.5,
                                   self._indicator_rect.width() - 1.0, self._indicator_rect.height() - 1.0)
                pill_r = pill_rect.height() / 2.0
                pill_bg = QColor(237, 237, 237, 185) if is_dark else QColor(255, 255, 255, 240)
                pill_pen = QPen(QColor(255, 255, 255, 160) if is_dark else QColor(0, 0, 0, 25), 1.0)
                p.setBrush(pill_bg)
                p.setPen(pill_pen)
                p.drawRoundedRect(pill_rect, pill_r, pill_r)
        finally:
            p.end()


class SlidingStackedWidget(QStackedWidget):
    """
    QStackedWidget with smooth horizontal slide and cross-fade transition
    between category pages.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self._prev_index = -1
        self._anim_group = None
        self._anim_effect = None
        self._anim_target = None
        self.currentChanged.connect(self._on_current_changed)

    def _on_current_changed(self, index):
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
        anim_fade.setDuration(220)
        anim_fade.setStartValue(0.0)
        anim_fade.setEndValue(1.0)
        anim_fade.setEasingCurve(QEasingCurve.OutCubic)

        offset = 28 * direction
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
                try:
                    current_widget.setGraphicsEffect(None)
                except RuntimeError:
                    pass
                self._anim_effect = None
                self._anim_target = None

        self._anim_group.finished.connect(_cleanup)
        self._anim_group.start()


class UnsavedChangesFloatingCard(QFrame):
    """
    Floating pill/card alerting the user about unsaved settings changes.
    Features:
    - Pure black background with theme accent border and styling
    - Accent indicator dot and 'Cambios sin guardar' text
    - 'Cancelar' and 'Guardar configuración' action buttons
    - Lightweight, zero-lag hardware-accelerated movement
    - Tactile shake animation when user attempts blocked navigation
    - Smooth, snappy slide transitions
    """
    cancelRequested = Signal()
    saveRequested = Signal()

    def __init__(self, parent=None, app=None):
        super().__init__(parent)
        self.app = app
        self.setObjectName("UnsavedChangesFloatingCard")
        self.setFixedSize(470, 48)
        self.setAttribute(Qt.WA_Hover, True)

        self._shake_offset = 0.0
        self._slide_y_offset = 20.0
        self._is_visible_state = False
        self._is_shaking = False

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 6, 16, 6)
        layout.setSpacing(10)

        self.lbl_icon = QLabel("●")
        self.lbl_icon.setObjectName("UnsavedIcon")
        layout.addWidget(self.lbl_icon, 0, Qt.AlignVCenter)

        self.lbl_text = QLabel(c.t("UI_UNSAVED_CHANGES"))
        self.lbl_text.setObjectName("UnsavedText")
        layout.addWidget(self.lbl_text, 0, Qt.AlignVCenter)

        layout.addSpacing(4)

        self.btn_cancel = QPushButton(c.t("UI_CANCEL"))
        self.btn_cancel.setObjectName("UnsavedCancelBtn")
        self.btn_cancel.setFixedHeight(34)
        self.btn_cancel.setCursor(Qt.PointingHandCursor)
        self.btn_cancel.clicked.connect(self.cancelRequested.emit)
        layout.addWidget(self.btn_cancel, 0, Qt.AlignVCenter)

        self.btn_save = QPushButton(c.t("UI_BUTTON_SAVE_SETTINGS"))
        self.btn_save.setObjectName("UnsavedSaveBtn")
        self.btn_save.setFixedHeight(34)
        self.btn_save.setCursor(Qt.PointingHandCursor)
        self.btn_save.clicked.connect(self.saveRequested.emit)
        layout.addWidget(self.btn_save, 0, Qt.AlignVCenter)

        # Snappy animations without CPU drop shadow re-filtering
        self._fade_anim = QPropertyAnimation(self, b"slideYOffset", self)
        self._fade_anim.setDuration(160)
        self._fade_anim.setEasingCurve(QEasingCurve.OutCubic)
        self._fade_anim.finished.connect(self._on_fade_finished)

        self._shake_anim = QPropertyAnimation(self, b"shakeOffset", self)
        self._shake_anim.setDuration(220)
        self._shake_anim.setEasingCurve(QEasingCurve.OutQuad)
        self._shake_anim.finished.connect(self._on_shake_finished)

        self.update_styles()
        self.hide()

    def retranslate_ui(self):
        self.lbl_text.setText(c.t("UI_UNSAVED_CHANGES"))
        self.btn_cancel.setText(c.t("UI_CANCEL"))
        self.btn_save.setText(c.t("UI_BUTTON_SAVE_SETTINGS"))

    def _get_accent(self):
        if self.app and hasattr(self.app, "current_accent_color") and self.app.current_accent_color:
            return self.app.current_accent_color
        if self.app and hasattr(self.app, "config"):
            theme_name = self.app.config.get(c.CONFIG_KEY_COLOR_THEME, "blue")
            return c.THEME_COLOR_MAP.get(theme_name, "#1f6aa5")
        return "#1f6aa5"

    def _get_shake_offset(self):
        return self._shake_offset

    def _set_shake_offset(self, val):
        self._shake_offset = float(val)
        if self.parent() and hasattr(self.parent(), "_reposition_unsaved_card"):
            self.parent()._reposition_unsaved_card()

    shakeOffset = Property(float, _get_shake_offset, _set_shake_offset)

    def _get_slide_y_offset(self):
        return self._slide_y_offset

    def _set_slide_y_offset(self, val):
        self._slide_y_offset = float(val)
        if self.parent() and hasattr(self.parent(), "_reposition_unsaved_card"):
            self.parent()._reposition_unsaved_card()

    slideYOffset = Property(float, _get_slide_y_offset, _set_slide_y_offset)

    def _on_shake_finished(self):
        self._is_shaking = False
        self.update_styles()

    def _on_fade_finished(self):
        if not self._is_visible_state:
            self.hide()

    def trigger_shake(self):
        self._shake_anim.stop()
        self._shake_anim.setKeyValues([
            (0.0, 0.0),
            (0.12, -10.0),
            (0.28, 10.0),
            (0.44, -7.0),
            (0.60, 7.0),
            (0.76, -3.0),
            (0.88, 3.0),
            (1.0, 0.0)
        ])
        self._is_shaking = True
        self.update_styles()
        self._shake_anim.start()

    def set_visible_animated(self, visible):
        if self._is_visible_state == visible:
            return
        self._is_visible_state = visible
        self._fade_anim.stop()
        if visible:
            self.update_styles()
            self.show()
            self.raise_()
            if self.parent() and hasattr(self.parent(), "_reposition_unsaved_card"):
                self.parent()._reposition_unsaved_card()
            self._fade_anim.setStartValue(self._slide_y_offset)
            self._fade_anim.setEndValue(0.0)
            self._fade_anim.start()
        else:
            self._fade_anim.setStartValue(self._slide_y_offset)
            self._fade_anim.setEndValue(25.0)
            self._fade_anim.start()

    def update_styles(self):
        accent_hex = self._get_accent()
        is_dark = getattr(self.app, "is_dark_mode", True) if self.app else True

        # Deep black background ("asla negra")
        card_bg = "rgba(10, 11, 14, 0.98)" if is_dark else "rgba(20, 22, 28, 0.97)"

        # Border with accent color ("del color del acento")
        if self._is_shaking:
            card_border = "2px solid rgba(239, 68, 68, 0.95)"
        else:
            card_border = f"1.5px solid {hex_to_rgba(accent_hex, 0.65)}"

        self.lbl_icon.setStyleSheet(f"color: {accent_hex}; font-size: 14px; font-weight: bold; background: transparent; border: none;")

        self.setStyleSheet(f"""
            QFrame#UnsavedChangesFloatingCard {{
                background-color: {card_bg};
                border: {card_border};
                border-radius: 24px;
            }}
            QLabel#UnsavedText {{
                color: #ffffff;
                font-size: 12px;
                font-weight: 600;
                background: transparent;
                border: none;
            }}
            QPushButton#UnsavedCancelBtn {{
                background-color: rgba(255, 255, 255, 0.08);
                border: 1px solid rgba(255, 255, 255, 0.16);
                border-radius: 16px;
                color: #e2e8f0;
                padding: 0 14px;
                font-size: 12px;
                font-weight: 600;
            }}
            QPushButton#UnsavedCancelBtn:hover {{
                background-color: rgba(239, 68, 68, 0.25);
                border-color: rgba(239, 68, 68, 0.60);
                color: #ffffff;
            }}
            QPushButton#UnsavedCancelBtn:pressed {{
                background-color: rgba(239, 68, 68, 0.40);
            }}
            QPushButton#UnsavedSaveBtn {{
                background-color: {accent_hex};
                border: 1px solid {accent_hex};
                border-radius: 16px;
                color: #ffffff;
                padding: 0 16px;
                font-size: 12px;
                font-weight: bold;
            }}
            QPushButton#UnsavedSaveBtn:hover {{
                background-color: {blend_colors(accent_hex, "#ffffff", 0.22)};
                border-color: {blend_colors(accent_hex, "#ffffff", 0.35)};
            }}
            QPushButton#UnsavedSaveBtn:pressed {{
                background-color: {blend_colors(accent_hex, "#000000", 0.20)};
            }}
        """)


# Alias for backward compatibility
SettingsSidebarCard = LiquidGlassBottomMenu



class ModernToggle(QCheckBox):
    """
    Smooth animated switch toggle matching modern UI standards.
    Subclasses QCheckBox for 100% API compatibility.
    """
    def __init__(self, parent=None, app=None):
        super().__init__(parent)
        self.app = app
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(44, 24)
        self._thumb_pos = 3.0
        self._anim = QPropertyAnimation(self, b"thumbPos", self)
        self._anim.setDuration(160)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self.stateChanged.connect(self._on_state_changed)

    def _get_thumb_pos(self):
        return self._thumb_pos

    def _set_thumb_pos(self, val):
        self._thumb_pos = float(val)
        self.update()

    thumbPos = Property(float, _get_thumb_pos, _set_thumb_pos)

    def _on_state_changed(self, state):
        target = float(self.width() - 21) if self.isChecked() else 3.0
        self._anim.stop()
        self._anim.setStartValue(self._thumb_pos)
        self._anim.setEndValue(target)
        self._anim.start()

    def setChecked(self, checked):
        super().setChecked(checked)
        self._thumb_pos = float(self.width() - 21) if checked else 3.0
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)

        is_dark = getattr(self.app, "is_dark_mode", True) if self.app else True
        w, h = float(self.width()), float(self.height())
        radius = h / 2.0

        accent_hex = "#22c55e"
        if self.app and hasattr(self.app, "config"):
            theme_name = self.app.config.get(c.CONFIG_KEY_COLOR_THEME, "green")
            accent_hex = c.THEME_COLOR_MAP.get(theme_name, "#22c55e")
        accent_color = QColor(accent_hex)

        # Track background
        if self.isChecked():
            track_color = accent_color
        else:
            track_color = QColor(255, 255, 255, 38) if is_dark else QColor(0, 0, 0, 48)

        p.setBrush(track_color)
        p.setPen(Qt.NoPen)
        p.drawRoundedRect(QRectF(0, 0, w, h), radius, radius)

        # Thumb
        thumb_d = h - 6.0
        p.setBrush(QColor("#ffffff"))
        p.setPen(Qt.NoPen)
        p.drawEllipse(QRectF(self._thumb_pos, 3.0, thumb_d, thumb_d))
        p.end()


class SettingsHelpButton(QPushButton):
    """
    Compact circular info '?' button with explicit sizing and borders,
    immune to global QPushButton styles.
    """
    def __init__(self, tooltip_title="", tooltip_text="", parent=None, app=None):
        super().__init__("?", parent)
        self.app = app
        self._tooltip_title = tooltip_title
        self._tooltip_text = tooltip_text
        self.setObjectName("SettingsHelpCircle")
        self.setFixedSize(20, 20)
        self.setCursor(Qt.PointingHandCursor)
        self.clicked.connect(self._show_info)
        self.update_styles()

    def _show_info(self):
        if self.app:
            self.app.show_info(self._tooltip_title, self._tooltip_text)

    def update_info(self, tooltip_title, tooltip_text):
        self._tooltip_title = tooltip_title
        self._tooltip_text = tooltip_text

    def update_styles(self):
        is_dark = getattr(self.app, "is_dark_mode", True) if self.app else True
        self.setStyleSheet(f"""
            QPushButton#SettingsHelpCircle {{
                min-width: 20px;
                max-width: 20px;
                min-height: 20px;
                max-height: 20px;
                padding: 0px;
                margin: 0px;
                border-radius: 10px;
                background-color: {'rgba(255, 255, 255, 0.08)' if is_dark else 'rgba(0, 0, 0, 0.06)'};
                color: {'#94a3b8' if is_dark else '#475569'};
                font-weight: bold;
                font-size: 11px;
                border: 1px solid {'rgba(255, 255, 255, 0.16)' if is_dark else 'rgba(0, 0, 0, 0.14)'};
            }}
            QPushButton#SettingsHelpCircle:hover {{
                background-color: {'rgba(255, 255, 255, 0.20)' if is_dark else 'rgba(0, 0, 0, 0.12)'};
                color: {'#ffffff' if is_dark else '#0f172a'};
                border-color: {'rgba(255, 255, 255, 0.32)' if is_dark else 'rgba(0, 0, 0, 0.24)'};
            }}
        """)


class SleekComboBoxPopup(QWidget):
    """Floating animated dropdown menu matching launcher's sleek popup aesthetics."""
    itemSelected = Signal(int)

    def __init__(self, items, current_index=-1, app=None, parent=None):
        super().__init__(parent, Qt.Popup | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.app = app
        self._items = items
        self._current_index = current_index

        accent = getattr(self.app, "current_accent_color", "#1f6aa5") if self.app else "#1f6aa5"
        is_dark = getattr(self.app, "is_dark_mode", True) if self.app else True

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(6, 6, 6, 6)
        main_layout.setSpacing(0)

        self.container = QFrame(self)
        self.container.setObjectName("SleekPopupContainer")
        bg_col = "#16181c" if is_dark else "#ffffff"
        border_col = "rgba(255, 255, 255, 0.18)" if is_dark else "rgba(0, 0, 0, 0.15)"
        self.container.setStyleSheet(f"""
            QFrame#SleekPopupContainer {{
                background-color: {bg_col};
                border: 1px solid {border_col};
                border-radius: 10px;
            }}
        """)
        container_layout = QVBoxLayout(self.container)
        container_layout.setContentsMargins(6, 6, 6, 6)
        container_layout.setSpacing(3)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setStyleSheet("background: transparent; border: none;")
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.verticalScrollBar().setStyleSheet(f"""
            QScrollBar:vertical {{
                background: transparent;
                width: 6px;
                margin: 2px;
            }}
            QScrollBar::handle:vertical {{
                background: {'rgba(255, 255, 255, 0.25)' if is_dark else 'rgba(0, 0, 0, 0.25)'};
                border-radius: 3px;
                min-height: 20px;
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
                height: 0px;
            }}
        """)

        scroll_content = QWidget()
        scroll_content.setStyleSheet("background: transparent;")
        items_layout = QVBoxLayout(scroll_content)
        items_layout.setContentsMargins(2, 2, 2, 2)
        items_layout.setSpacing(3)

        for idx, itm in enumerate(items):
            text = itm.get("text", "")
            icon = itm.get("icon", None)
            btn = QPushButton(text)
            if icon and isinstance(icon, QIcon) and not icon.isNull():
                btn.setIcon(icon)
                btn.setIconSize(QSize(16, 16))
            btn.setFixedHeight(34)
            btn.setCursor(Qt.PointingHandCursor)
            is_active = (idx == current_index)

            active_bg = blend_colors("#1e293b", accent, 0.20) if is_dark else blend_colors("#e2e8f0", accent, 0.16)
            hover_bg = "rgba(255, 255, 255, 0.08)" if is_dark else "rgba(0, 0, 0, 0.05)"
            text_color = "#ffffff" if is_dark else "#0f172a"
            active_color = accent if is_active else text_color

            btn.setStyleSheet(f"""
                QPushButton {{
                    background-color: {active_bg if is_active else 'transparent'};
                    color: {active_color};
                    border: none;
                    border-radius: 6px;
                    text-align: left;
                    padding-left: 12px;
                    font-size: 13px;
                    font-weight: {'bold' if is_active else '500'};
                }}
                QPushButton:hover {{
                    background-color: {hover_bg};
                    color: {accent};
                }}
            """)
            def make_handler(i=idx):
                return lambda: self._on_select(i)
            btn.clicked.connect(make_handler(idx))
            items_layout.addWidget(btn)

        scroll.setWidget(scroll_content)

        max_visible = 6
        item_h = 37
        content_h = len(items) * item_h + 16
        if len(items) > max_visible:
            scroll.setFixedHeight(max_visible * item_h)
        else:
            scroll.setFixedHeight(content_h)

        container_layout.addWidget(scroll)
        main_layout.addWidget(self.container)

    def _on_select(self, idx):
        self.itemSelected.emit(idx)
        self.close()

    def show_below(self, target_widget):
        p = target_widget.mapToGlobal(QPoint(0, target_widget.height() + 4))
        self.setMinimumWidth(max(target_widget.width(), 220))
        self.adjustSize()
        self.move(p.x(), p.y())
        self.show()


class SleekComboTrigger(QPushButton):
    def __init__(self, parent=None, app=None):
        super().__init__(parent)
        self.app = app
        self._text = ""
        self._icon = None
        self.setFixedHeight(34)
        self.setMinimumWidth(220)
        self.setCursor(Qt.PointingHandCursor)

    def set_display(self, text, icon=None):
        self._text = text
        self._icon = icon
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)

        is_dark = getattr(self.app, "is_dark_mode", True) if self.app else True
        accent = getattr(self.app, "current_accent_color", "#1f6aa5") if self.app else "#1f6aa5"
        w, h = float(self.width()), float(self.height())
        rect = QRectF(0.5, 0.5, w - 1.0, h - 1.0)

        is_hover = self.underMouse() and self.isEnabled()
        if is_dark:
            bg_col = QColor(255, 255, 255, 22 if is_hover else 12)
            border_col = QColor(accent) if is_hover else QColor(255, 255, 255, 28)
            text_col = QColor("#ffffff")
        else:
            bg_col = QColor(0, 0, 0, 18 if is_hover else 10)
            border_col = QColor(accent) if is_hover else QColor(0, 0, 0, 24)
            text_col = QColor("#0f172a")

        if not self.isEnabled():
            bg_col = QColor(255, 255, 255, 6) if is_dark else QColor(0, 0, 0, 6)
            border_col = QColor(255, 255, 255, 14) if is_dark else QColor(0, 0, 0, 14)
            text_col = QColor("#64748b") if is_dark else QColor("#94a3b8")

        painter.setBrush(bg_col)
        painter.setPen(QPen(border_col, 1.0))
        painter.drawRoundedRect(rect, 8.0, 8.0)

        # Icon if present
        text_x = 14
        if self._icon and isinstance(self._icon, QIcon) and not self._icon.isNull():
            pix = self._icon.pixmap(18, 18)
            painter.drawPixmap(14, int((h - 18) / 2), pix)
            text_x = 38

        # Text
        font = painter.font()
        font.setPointSize(10)
        font.setWeight(QFont.Weight.Medium)
        painter.setFont(font)
        painter.setPen(text_col)
        text_rect = QRect(text_x, 0, int(w - text_x - 30), int(h))
        painter.drawText(text_rect, Qt.AlignVCenter | Qt.AlignLeft, self._text)

        # Right arrow
        painter.setPen(QColor(accent if self.isEnabled() else ("#64748b" if is_dark else "#94a3b8")))
        painter.drawText(QRect(int(w - 26), 0, 18, int(h)), Qt.AlignVCenter | Qt.AlignCenter, "▼")
        painter.end()


class SleekComboBox(QWidget):
    """
    Modern sleek dropdown replacing default QComboBox with custom floating popup,
    hover highlights, rounded borders, and 100% duck-typed QComboBox API.
    """
    currentIndexChanged = Signal(int)
    currentTextChanged = Signal(str)
    activated = Signal(int)

    def __init__(self, parent=None, app=None):
        super().__init__(parent)
        self.app = app
        self._items = []
        self._current_index = -1
        self._popup = None

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.trigger = SleekComboTrigger(self, app=self.app)
        self.trigger.clicked.connect(self._open_popup)
        layout.addWidget(self.trigger)

    def _open_popup(self):
        if not self._items or not self.isEnabled():
            return
        self._popup = SleekComboBoxPopup(self._items, self._current_index, app=self.app, parent=self)
        self._popup.itemSelected.connect(self.setCurrentIndex)
        self._popup.show_below(self.trigger)

    def _update_trigger(self):
        if 0 <= self._current_index < len(self._items):
            itm = self._items[self._current_index]
            self.trigger.set_display(itm["text"], itm["icon"])
        else:
            self.trigger.set_display("", None)

    def addItem(self, *args):
        if len(args) == 1:
            self._items.append({"text": str(args[0]), "data": args[0], "icon": None})
        elif len(args) == 2:
            if isinstance(args[0], (QIcon, QPixmap)):
                icon = args[0] if isinstance(args[0], QIcon) else QIcon(args[0])
                self._items.append({"text": str(args[1]), "data": args[1], "icon": icon})
            else:
                self._items.append({"text": str(args[0]), "data": args[1], "icon": None})
        elif len(args) >= 3:
            icon = args[0] if isinstance(args[0], QIcon) else QIcon(args[0])
            self._items.append({"text": str(args[1]), "data": args[2], "icon": icon})

        if len(self._items) == 1 and self._current_index == -1:
            self.setCurrentIndex(0)
        else:
            self._update_trigger()

    def addItems(self, texts):
        for t in texts:
            self.addItem(t)

    def clear(self):
        self._items.clear()
        self._current_index = -1
        self._update_trigger()

    def count(self):
        return len(self._items)

    def currentIndex(self):
        return self._current_index

    def setCurrentIndex(self, idx):
        if 0 <= idx < len(self._items):
            old = self._current_index
            self._current_index = idx
            self._update_trigger()
            if not self.signalsBlocked():
                self.currentIndexChanged.emit(idx)
                self.currentTextChanged.emit(self._items[idx]["text"])
                self.activated.emit(idx)
        elif idx == -1:
            self._current_index = -1
            self._update_trigger()

    def currentText(self):
        if 0 <= self._current_index < len(self._items):
            return self._items[self._current_index]["text"]
        return ""

    def currentData(self):
        if 0 <= self._current_index < len(self._items):
            return self._items[self._current_index]["data"]
        return None

    def setCurrentText(self, text):
        for idx, itm in enumerate(self._items):
            if itm["text"] == text:
                self.setCurrentIndex(idx)
                return

    def findData(self, data):
        for idx, itm in enumerate(self._items):
            if str(itm["data"]) == str(data):
                return idx
        return -1

    def findText(self, text):
        for idx, itm in enumerate(self._items):
            if itm["text"] == text:
                return idx
        return -1

    def setItemText(self, idx, text):
        if 0 <= idx < len(self._items):
            self._items[idx]["text"] = text
            if idx == self._current_index:
                self._update_trigger()

    def setEnabled(self, enabled):
        super().setEnabled(enabled)
        self.trigger.setEnabled(enabled)

    def setToolTip(self, tip):
        super().setToolTip(tip)
        self.trigger.setToolTip(tip)

    def setMinimumWidth(self, w):
        super().setMinimumWidth(w)
        self.trigger.setMinimumWidth(w)

    def setSizeAdjustPolicy(self, policy):
        pass

    def update_styles(self):
        self.trigger.update()


class NotchedModeSelector(QWidget):
    """
    Custom notched / tabbed dropdown selector matching the user's mockup:
    ┌─ Modo de Binarios ─┐
    │                    └─────────────────┐
    │ Personalizado                       ▼ │
    └──────────────────────────────────────┘
    """
    currentIndexChanged = Signal(int)
    currentTextChanged = Signal(str)

    def __init__(self, tab_title="Modo de Binarios", parent=None, app=None):
        super().__init__(parent)
        self.app = app
        self._tab_title = tab_title
        self._items = []  # list of (text, data)
        self._current_index = 0
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(44)
        self.setMinimumWidth(145)

        self._hover_opacity = 0.0
        self._hover_anim = QPropertyAnimation(self, b"hoverOpacity", self)
        self._hover_anim.setDuration(150)
        self._hover_anim.setEasingCurve(QEasingCurve.OutQuad)

    def _get_hover_opacity(self):
        return self._hover_opacity

    def _set_hover_opacity(self, val):
        self._hover_opacity = float(val)
        self.update()

    hoverOpacity = Property(float, _get_hover_opacity, _set_hover_opacity)

    def enterEvent(self, event):
        self._hover_anim.stop()
        self._hover_anim.setStartValue(self._hover_opacity)
        self._hover_anim.setEndValue(1.0)
        self._hover_anim.start()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hover_anim.stop()
        self._hover_anim.setStartValue(self._hover_opacity)
        self._hover_anim.setEndValue(0.0)
        self._hover_anim.start()
        super().leaveEvent(event)

    def addItem(self, text, data=None):
        self._items.append((text, data))
        self.update()

    def clear(self):
        self._items.clear()
        self._current_index = 0
        self.update()

    def count(self):
        return len(self._items)

    def currentText(self):
        if 0 <= self._current_index < len(self._items):
            return self._items[self._current_index][0]
        return ""

    def currentData(self):
        if 0 <= self._current_index < len(self._items):
            return self._items[self._current_index][1]
        return None

    def currentIndex(self):
        return self._current_index

    def setCurrentIndex(self, idx):
        if 0 <= idx < len(self._items) and idx != self._current_index:
            self._current_index = idx
            self.currentIndexChanged.emit(idx)
            self.currentTextChanged.emit(self.currentText())
            self.update()

    def findData(self, data):
        for i, (_, d) in enumerate(self._items):
            if d == data:
                return i
        return -1

    def setTabTitle(self, title):
        self._tab_title = title
        self.update()

    def update_styles(self):
        self.update()

    def setSizeAdjustPolicy(self, policy):
        pass

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.show_popup()
        super().mousePressEvent(event)

    def show_popup(self):
        if not self._items:
            return
        menu = QMenu(self)
        is_dark = getattr(self.app, "is_dark_mode", True) if self.app else True
        menu_bg = "#1e2430" if is_dark else "#ffffff"
        menu_text = "#f8fafc" if is_dark else "#0f172a"
        menu_border = "#334155" if is_dark else "#cbd5e1"
        menu_hover = "#2a3447" if is_dark else "#f1f5f9"
        accent = getattr(self.app, "current_accent_color", "#38bdf8") if self.app else "#38bdf8"

        menu.setStyleSheet(f"""
            QMenu {{
                background-color: {menu_bg};
                color: {menu_text};
                border: 1px solid {menu_border};
                border-radius: 8px;
                padding: 4px;
                min-width: {self.width()}px;
            }}
            QMenu::item {{
                padding: 7px 16px;
                border-radius: 6px;
                font-size: 12px;
                font-weight: 500;
            }}
            QMenu::item:selected {{
                background-color: {menu_hover};
                color: {accent};
            }}
        """)

        for i, (text, data) in enumerate(self._items):
            prefix = "✓  " if i == self._current_index else "    "
            act = QAction(f"{prefix}{text}", self)
            act.triggered.connect(lambda checked=False, idx=i: self.setCurrentIndex(idx))
            menu.addAction(act)

        menu.exec(self.mapToGlobal(QPoint(0, self.height() + 3)))

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.TextAntialiasing, True)

        w = float(self.width())
        h = float(self.height())
        r = 6.0         # corner radius
        tab_h = 15.0    # height of top notch tab

        fm_tab = QFontMetrics(QFont(self.font().family(), 8))
        text_w = fm_tab.horizontalAdvance(self._tab_title)
        tab_w = max(80.0, text_w + 14.0)
        tab_w = min(tab_w, w - 22.0)

        # Build Notched Outline Path matching image 2
        path = QPainterPath()
        path.moveTo(0.5, r)
        path.quadTo(0.5, 0.5, r, 0.5)
        path.lineTo(tab_w - r, 0.5)
        path.quadTo(tab_w, 0.5, tab_w, r)
        path.lineTo(tab_w, tab_h - r)
        path.quadTo(tab_w, tab_h, tab_w + r, tab_h)
        path.lineTo(w - r, tab_h)
        path.quadTo(w - 0.5, tab_h, w - 0.5, tab_h + r)
        path.lineTo(w - 0.5, h - r)
        path.quadTo(w - 0.5, h - 0.5, w - r, h - 0.5)
        path.lineTo(r, h - 0.5)
        path.quadTo(0.5, h - 0.5, 0.5, h - r)
        path.lineTo(0.5, r)
        path.closeSubpath()

        is_dark = getattr(self.app, "is_dark_mode", True) if self.app else True

        if is_dark:
            bg_alpha = int(14 + 14 * self._hover_opacity)
            border_alpha = int(32 + 30 * self._hover_opacity)
            bg_color = QColor(255, 255, 255, bg_alpha)
            border_color = QColor(255, 255, 255, border_alpha) if self._hover_opacity < 0.2 else QColor(56, 189, 248, int(100 + 100 * self._hover_opacity))
            tab_text_color = QColor("#94a3b8")
            main_text_color = QColor("#ffffff")
            arrow_color = QColor("#cbd5e1")
        else:
            bg_alpha = int(14 + 16 * self._hover_opacity)
            border_alpha = int(45 + 35 * self._hover_opacity)
            bg_color = QColor(0, 0, 0, bg_alpha)
            border_color = QColor(0, 0, 0, border_alpha) if self._hover_opacity < 0.2 else QColor(2, 132, 199, int(120 + 100 * self._hover_opacity))
            tab_text_color = QColor("#64748b")
            main_text_color = QColor("#0f172a")
            arrow_color = QColor("#475569")

        p.setBrush(bg_color)
        p.setPen(QPen(border_color, 1.2))
        p.drawPath(path)

        f_tab = QFont(self.font().family(), 8, QFont.Medium)
        p.setFont(f_tab)
        p.setPen(tab_text_color)
        tab_rect = QRectF(8.0, 1.0, tab_w - 10.0, tab_h - 1.0)
        p.drawText(tab_rect, Qt.AlignVCenter | Qt.AlignLeft, self._tab_title)

        f_main = QFont(self.font().family(), 10, QFont.Bold)
        p.setFont(f_main)
        p.setPen(main_text_color)
        body_rect = QRectF(10.0, tab_h, w - 28.0, h - tab_h)
        p.drawText(body_rect, Qt.AlignVCenter | Qt.AlignLeft, self.currentText())

        p.setPen(QPen(arrow_color, 1.4))
        arrow_cx = w - 14.0
        arrow_cy = tab_h + (h - tab_h) / 2.0
        arrow_path = QPainterPath()
        arrow_path.moveTo(arrow_cx - 3.5, arrow_cy - 1.8)
        arrow_path.lineTo(arrow_cx, arrow_cy + 2.0)
        arrow_path.lineTo(arrow_cx + 3.5, arrow_cy - 1.8)
        p.drawPath(arrow_path)
