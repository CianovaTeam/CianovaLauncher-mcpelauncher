"""Settings cards, color swatches and sliders."""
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
import os
from src import constants as c


class ComicColorSwatch(QPushButton):
    """Individual color button with thick comic border and hard drop shadow."""
    hovered = Signal(str, str)
    unhovered = Signal()

    def __init__(self, key, name, hex_color, parent=None):
        super().__init__(parent)
        self.key = key
        self.name = name
        self.hex_color = hex_color
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(62, 64)
        self.setToolTip(f"{name} ({hex_color})")

    def enterEvent(self, event):
        self.hovered.emit(self.name, self.hex_color)
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.unhovered.emit()
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)

        is_hover = self.underMouse()
        is_checked = self.isChecked()
        is_pressed = self.isDown()

        w, h = 50.0, 52.0
        r = 8.0

        if is_pressed or is_checked:
            ox, oy = 7.0, 7.0
            s_dist = 2.0
        elif is_hover:
            ox, oy = 2.0, 2.0
            s_dist = 7.0
        else:
            ox, oy = 5.0, 5.0
            s_dist = 5.0

        # Hard comic drop shadow (box-shadow: 4px 4px 0 0 #000)
        p.setBrush(QColor("#000000"))
        p.setPen(Qt.NoPen)
        p.drawRoundedRect(QRectF(ox + s_dist, oy + s_dist, w, h), r, r)

        # Swatch body (background-color: var(--color); border: 3px solid #000)
        p.setBrush(QColor(self.hex_color))
        p.setPen(QPen(QColor("#000000"), 3.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawRoundedRect(QRectF(ox, oy, w, h), r, r)

        # Checked state indicator (crisp comic white checkmark)
        if is_checked:
            p.setPen(QPen(QColor("#ffffff"), 3.5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            cx = ox + w / 2.0
            cy = oy + h / 2.0
            p.drawLine(QPointF(cx - 8, cy), QPointF(cx - 2, cy + 5.5))
            p.drawLine(QPointF(cx - 2, cy + 5.5), QPointF(cx + 8, cy - 5.5))

        p.end()


class ComicColorPanel(QFrame):
    """
    Comic panel card container replicating Uiverse.io chase2k25 design:
    .comic-panel {
      background: #ffffff;
      border: 4px solid #000;
      padding: 1.2rem;
      border-radius: 8px;
      box-shadow: 4px 4px 0px rgba(0, 0, 0, 1);
    }
    """
    themeSelected = Signal(str)

    def __init__(self, selected_key="blue", is_dark=True, parent=None, app=None):
        super().__init__(parent)
        self.app = app
        self.is_dark = is_dark
        self.setObjectName("ComicColorPanel")
        self.setContentsMargins(0, 0, 0, 0)

        main_v = QVBoxLayout(self)
        main_v.setContentsMargins(14, 10, 14, 10)
        main_v.setSpacing(10)

        # Header row: Title + Comic speech badge
        header = QHBoxLayout()
        header.setContentsMargins(4, 0, 4, 0)

        self.lbl_title = QLabel(c.t("UI_LABEL_COLOR_THEME").rstrip(":").upper())
        self.lbl_title.setObjectName("ComicPanelTitle")
        header.addWidget(self.lbl_title)
        header.addStretch()

        self.badge = QLabel()
        self.badge.setObjectName("ComicSpeechBadge")
        header.addWidget(self.badge)
        main_v.addLayout(header)

        # Centered container for swatches
        center_h = QHBoxLayout()
        center_h.addStretch()
        grid = QGridLayout()
        grid.setContentsMargins(0, 4, 0, 2)
        grid.setSpacing(14)
        self.swatches = []

        theme_names = c.t("UI_THEME_NAMES")
        for i, (k, hex_c) in enumerate(c.THEME_COLOR_MAP.items()):
            name = theme_names.get(k, k.capitalize())
            sw = ComicColorSwatch(k, name, hex_c, self)
            if k == selected_key:
                sw.setChecked(True)
                self.badge.setText(f"{name} • {hex_c}")
            sw.hovered.connect(lambda n, h: self.badge.setText(f"{n} • {h}"))
            sw.unhovered.connect(self._reset_badge)
            sw.clicked.connect(lambda checked=False, k=k, n=name, h=hex_c: self._on_select(k, n, h))
            grid.addWidget(sw, i // 6, i % 6)
            self.swatches.append(sw)

        center_h.addLayout(grid)
        center_h.addStretch()
        main_v.addLayout(center_h)
        self.update_styles(is_dark)

    def update_styles(self, is_dark):
        self.is_dark = is_dark
        self.bg_color = "#181b24" if is_dark else "#ffffff"
        title_col = "#f8fafc" if is_dark else "#0f172a"
        self.lbl_title.setStyleSheet(f"background: transparent; font-weight: 900; font-size: 13px; color: {title_col}; letter-spacing: 0.8px;")
        self.badge.setStyleSheet("""
            QLabel#ComicSpeechBadge {
                background-color: #fef3c7;
                color: #000000;
                border: 2.5px solid #000000;
                border-radius: 6px;
                padding: 4px 12px;
                font-weight: 800;
                font-size: 12px;
            }
        """)
        self._reset_badge()
        self.update()

    def _on_select(self, key, name, hex_c):
        for s in self.swatches:
            s.setChecked(s.key == key)
        self.badge.setText(f"{name} • {hex_c}")
        self.themeSelected.emit(key)

    def _reset_badge(self):
        for s in self.swatches:
            if s.isChecked():
                self.badge.setText(f"{s.name} • {s.hex_color}")
                return

    def setSelectedTheme(self, key):
        for s in self.swatches:
            if s.key == key:
                s.setChecked(True)
                self.badge.setText(f"{s.name} • {s.hex_color}")
            else:
                s.setChecked(False)

    def retranslate(self):
        theme_names = c.t("UI_THEME_NAMES")
        self.lbl_title.setText(c.t("UI_LABEL_COLOR_THEME").rstrip(":").upper())
        for s in self.swatches:
            s.name = theme_names.get(s.key, s.key.capitalize())
            s.setToolTip(f"{s.name} ({s.hex_color})")
        self._reset_badge()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = float(self.width()), float(self.height())
        r = 10.0

        # Hard comic shadow (box-shadow: 4px 4px 0px rgba(0, 0, 0, 1))
        p.setBrush(QColor("#000000"))
        p.setPen(Qt.NoPen)
        p.drawRoundedRect(QRectF(4.0, 4.0, w - 5.0, h - 5.0), r, r)

        # Panel body (background: #ffffff / #181b24, border: 3.5px solid #000)
        p.setBrush(QColor(self.bg_color))
        p.setPen(QPen(QColor("#000000"), 3.5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 5.0, h - 5.0), r, r)
        p.end()
        super().paintEvent(event)


class SettingsOptionCard(QFrame):
    """
    Horizontal card container for settings with neutral base background,
    soft illumination on hover, monochrome icon badge on the left,
    title/subtitle, and controls on the right.
    """
    def __init__(self, icon_path=None, title="", subtitle="", warning_note="", parent=None, app=None):
        super().__init__(parent)
        self.app = app
        self.setObjectName("SettingsOptionCard")
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        self.setMinimumHeight(96)
        self._icon_path = icon_path

        self._hover_opacity = 0.0
        self._hover_anim = QPropertyAnimation(self, b"hoverOpacity", self)
        self._hover_anim.setDuration(160)
        self._hover_anim.setEasingCurve(QEasingCurve.OutQuad)

        self._main_layout = QVBoxLayout(self)
        self._main_layout.setContentsMargins(20, 14, 20, 14)
        self._main_layout.setSpacing(8)

        # Top row: [Badge + Texts] ... [Control Widget]
        self.top_row = QHBoxLayout()
        self.top_row.setContentsMargins(0, 0, 0, 0)
        self.top_row.setSpacing(14)
        self._main_layout.addLayout(self.top_row)

        # 1. Left badge (monochrome icon inside subtle rounded square)
        if icon_path and os.path.exists(icon_path):
            self.badge = QLabel()
            self.badge.setFixedSize(46, 46)
            self.badge.setAlignment(Qt.AlignCenter)
            self.badge.setObjectName("SettingsCardIconBadge")
            self.top_row.addWidget(self.badge, 0, Qt.AlignVCenter)
        else:
            self.badge = None

        # 2. Texts column
        self.text_layout = QVBoxLayout()
        self.text_layout.setContentsMargins(0, 0, 0, 0)
        self.text_layout.setSpacing(3)
        self.text_layout.setAlignment(Qt.AlignVCenter)

        self.lbl_title = QLabel(title)
        self.lbl_title.setObjectName("SettingsCardTitle")
        self.text_layout.addWidget(self.lbl_title)

        if subtitle:
            self.lbl_subtitle = QLabel(subtitle)
            self.lbl_subtitle.setObjectName("SettingsCardSubtitle")
            self.lbl_subtitle.setWordWrap(True)
            self.text_layout.addWidget(self.lbl_subtitle)
        else:
            self.lbl_subtitle = None

        if warning_note:
            self.lbl_warning = QLabel(warning_note)
            self.lbl_warning.setObjectName("SettingsCardWarning")
            self.lbl_warning.setWordWrap(True)
            self.text_layout.addWidget(self.lbl_warning)
        else:
            self.lbl_warning = None

        self.top_row.addLayout(self.text_layout, 1)

        # 3. Control container on right
        self.ctrl_layout = QHBoxLayout()
        self.ctrl_layout.setContentsMargins(0, 0, 0, 0)
        self.ctrl_layout.setSpacing(10)
        self.ctrl_layout.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.top_row.addLayout(self.ctrl_layout, 0)

        self.update_styles()

    def update_styles(self):
        is_dark = getattr(self.app, "is_dark_mode", True) if self.app else True
        title_color = "#ffffff" if is_dark else "#0f172a"
        sub_color = "#94a3b8" if is_dark else "#475569"

        if self.badge and self._icon_path and os.path.exists(self._icon_path):
            orig_pix = QPixmap(self._icon_path)
            if not orig_pix.isNull():
                tinted = QPixmap(orig_pix.size())
                tinted.fill(Qt.transparent)
                tp = QPainter(tinted)
                tp.drawPixmap(0, 0, orig_pix)
                tp.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
                tp.fillRect(tinted.rect(), QColor("#ffffff" if is_dark else "#1e293b"))
                tp.end()
                self.badge.setPixmap(tinted.scaled(24, 24, Qt.KeepAspectRatio, Qt.SmoothTransformation))

        if self.lbl_title:
            is_bin_paths = (self.lbl_title.text() == c.t("UI_LABEL_BINARY_PATHS"))
            f_size = "17px" if is_bin_paths else "16px"
            self.lbl_title.setStyleSheet(f"font-weight: bold; font-size: {f_size}; color: {title_color}; background: transparent; border: none;")
        if self.lbl_subtitle:
            self.lbl_subtitle.setStyleSheet(f"font-size: 11.5px; color: {sub_color}; background: transparent; border: none;")
        if self.lbl_warning:
            self.lbl_warning.setStyleSheet("font-size: 12px; font-weight: 500; color: #f59e0b; background: transparent; border: none;")
        self.update()

    def setTitle(self, text):
        if self.lbl_title:
            self.lbl_title.setText(text)
            self.update_styles()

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

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)

        is_dark = getattr(self.app, "is_dark_mode", True) if self.app else True
        w, h = float(self.width()), float(self.height())
        radius = 12.0
        rect = QRectF(0.5, 0.5, w - 1.0, h - 1.0)

        # Base background + soft hover illumination
        if is_dark:
            bg_alpha = int(10 + 14 * self._hover_opacity)
            border_alpha = int(18 + 26 * self._hover_opacity)
            bg_color = QColor(255, 255, 255, bg_alpha)
            border_color = QColor(255, 255, 255, border_alpha)
        else:
            bg_alpha = int(14 + 18 * self._hover_opacity)
            border_alpha = int(32 + 36 * self._hover_opacity)
            bg_color = QColor(0, 0, 0, bg_alpha)
            border_color = QColor(0, 0, 0, border_alpha)

        p.setBrush(bg_color)
        p.setPen(QPen(border_color, 1.0))
        p.drawRoundedRect(rect, radius, radius)

        # Badge container
        if self.badge and self.badge.isVisible():
            b_geo = self.badge.geometry()
            b_rect = QRectF(float(b_geo.x()), float(b_geo.y()), float(b_geo.width()), float(b_geo.height()))
            badge_bg = QColor(255, 255, 255, 14) if is_dark else QColor(0, 0, 0, 16)
            badge_border = QColor(255, 255, 255, 22) if is_dark else QColor(0, 0, 0, 30)
            p.setBrush(badge_bg)
            p.setPen(QPen(badge_border, 1.0))
            p.drawRoundedRect(b_rect, 13.0, 13.0)

        p.end()
        super().paintEvent(event)


class SettingsSectionCard(QFrame):
    """
    Card container matching SettingsOptionCard design language:
    - 12px rounded corners
    - Translucent neutral fill + soft hover illumination
    - Clean title + optional subtitle header
    """
    def __init__(self, title="", subtitle="", parent=None, is_dark=True, app=None):
        super().__init__(parent)
        self.app = app
        self.is_dark = is_dark
        self.setObjectName("SettingsSectionCard")
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)

        self._hover_opacity = 0.0
        self._hover_anim = QPropertyAnimation(self, b"hoverOpacity", self)
        self._hover_anim.setDuration(160)
        self._hover_anim.setEasingCurve(QEasingCurve.OutQuad)

        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(18, 12, 18, 14)
        self.main_layout.setSpacing(10)

        if title or subtitle:
            self.header_layout = QVBoxLayout()
            self.header_layout.setContentsMargins(0, 0, 0, 0)
            self.header_layout.setSpacing(3)

            if title:
                self.lbl_title = QLabel(title)
                self.lbl_title.setStyleSheet(f"font-weight: bold; font-size: 16px; color: {'#ffffff' if is_dark else '#0f172a'}; background: transparent;")
                self.header_layout.addWidget(self.lbl_title)
            else:
                self.lbl_title = None

            if subtitle:
                self.lbl_subtitle = QLabel(subtitle)
                self.lbl_subtitle.setStyleSheet(f"font-size: 11.5px; color: {'#94a3b8' if is_dark else '#475569'}; background: transparent;")
                self.lbl_subtitle.setWordWrap(True)
                self.header_layout.addWidget(self.lbl_subtitle)
            else:
                self.lbl_subtitle = None

            self.main_layout.addLayout(self.header_layout)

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

    def setTitle(self, text):
        if hasattr(self, "lbl_title") and self.lbl_title:
            self.lbl_title.setText(text)

    def update_styles(self, is_dark=None):
        if is_dark is not None:
            self.is_dark = is_dark
        elif self.app:
            self.is_dark = getattr(self.app, "is_dark_mode", True)
        if hasattr(self, "lbl_title") and self.lbl_title:
            self.lbl_title.setStyleSheet(f"font-weight: bold; font-size: 16px; color: {'#ffffff' if self.is_dark else '#0f172a'}; background: transparent;")
        if hasattr(self, "lbl_subtitle") and self.lbl_subtitle:
            self.lbl_subtitle.setStyleSheet(f"font-size: 11.5px; color: {'#94a3b8' if self.is_dark else '#475569'}; background: transparent;")
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)

        w, h = float(self.width()), float(self.height())
        radius = 12.0
        rect = QRectF(0.5, 0.5, w - 1.0, h - 1.0)

        if self.is_dark:
            bg_alpha = int(10 + 14 * self._hover_opacity)
            border_alpha = int(18 + 26 * self._hover_opacity)
            bg_color = QColor(255, 255, 255, bg_alpha)
            border_color = QColor(255, 255, 255, border_alpha)
        else:
            bg_alpha = int(14 + 18 * self._hover_opacity)
            border_alpha = int(32 + 36 * self._hover_opacity)
            bg_color = QColor(0, 0, 0, bg_alpha)
            border_color = QColor(0, 0, 0, border_alpha)

        p.setBrush(bg_color)
        p.setPen(QPen(border_color, 1.0))
        p.drawRoundedRect(rect, radius, radius)
        p.end()
        
class ImagePreviewCard(QFrame):
    """
    Preview card displaying the currently loaded background or sticker image:
    - 10px rounded container with soft theme-reactive translucent fill.
    - Preserves aspect ratio with smooth bilinear filtering.
    - Informational badge with dimensions and file name.
    - Drag & drop support for dropping images directly into the preview area.
    - Clean empty state with icon and helpful hint when no image is loaded.
    """
    imageDropped = Signal(str)

    def __init__(self, placeholder_title="Sin imagen seleccionada",
                 placeholder_hint="Arrastra una imagen o pulsa en examinar",
                 parent=None, is_dark=True, app=None):
        super().__init__(parent)
        self.app = app
        self.placeholder_title = placeholder_title
        self.placeholder_hint = placeholder_hint
        self.is_dark = is_dark
        self.image_path = ""
        self._pixmap = None
        self._img_size_str = ""
        self._img_name_str = ""
        self._text_content = ""
        self._mode = "image"
        self._is_drag_over = False

        self.setFixedHeight(128)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setAcceptDrops(True)
        self.setMouseTracking(True)

    def set_is_dark(self, is_dark):
        self.is_dark = is_dark
        self.update()

    def set_placeholders(self, title, hint):
        self.placeholder_title = title
        self.placeholder_hint = hint
        self.update()

    def set_image(self, path):
        self._mode = "image"
        self.image_path = path or ""
        if self.image_path and os.path.exists(self.image_path):
            pix = QPixmap(self.image_path)
            if not pix.isNull():
                self._pixmap = pix
                self._img_size_str = f"{pix.width()} × {pix.height()} px"
                self._img_name_str = os.path.basename(self.image_path)
            else:
                self._pixmap = None
                self._img_size_str = ""
                self._img_name_str = ""
        else:
            self._pixmap = None
            self._img_size_str = ""
            self._img_name_str = ""
        self.update()

    def set_text_preview(self, text):
        self._mode = "text"
        self._text_content = text or ""
        self._pixmap = None
        self.update()

    def clear_image(self):
        self.set_image("")

    def clear_preview(self):
        self._mode = "image"
        self.image_path = ""
        self._pixmap = None
        self._img_size_str = ""
        self._img_name_str = ""
        self._text_content = ""
        self.update()

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                p = url.toLocalFile().lower()
                if any(p.endswith(ext) for ext in (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp")):
                    self._is_drag_over = True
                    event.acceptProposedAction()
                    self.update()
                    return
        event.ignore()

    def dragLeaveEvent(self, event):
        self._is_drag_over = False
        self.update()
        super().dragLeaveEvent(event)

    def dropEvent(self, event: QDropEvent):
        self._is_drag_over = False
        for url in event.mimeData().urls():
            p = url.toLocalFile()
            if any(p.lower().endswith(ext) for ext in (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp")):
                self.set_image(p)
                self.imageDropped.emit(p)
                event.acceptProposedAction()
                self.update()
                return
        event.ignore()
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)

        w = float(self.width())
        h = float(self.height())
        rect = QRectF(0.5, 0.5, w - 1.0, h - 1.0)
        radius = 10.0

        accent_hex = getattr(self.app, "current_accent_color", "#06b6d4") if self.app else "#06b6d4"
        accent_col = QColor(accent_hex)

        # Background container
        if self._is_drag_over:
            p.setBrush(QColor(accent_col.red(), accent_col.green(), accent_col.blue(), 30))
            p.setPen(QPen(accent_col, 2.0, Qt.DashLine))
            p.drawRoundedRect(rect, radius, radius)
        else:
            if self.is_dark:
                bg_col = QColor(0, 0, 0, 95)
                border_col = QColor(255, 255, 255, 28)
            else:
                bg_col = QColor(0, 0, 0, 14)
                border_col = QColor(0, 0, 0, 32)
            p.setBrush(bg_col)
            p.setPen(QPen(border_col, 1.0))
            p.drawRoundedRect(rect, radius, radius)

        # Draw content
        if self._mode == "image" and self._pixmap and not self._pixmap.isNull():
            pad = 8.0
            avail_w = w - pad * 2.0
            avail_h = h - pad * 2.0
            pw = float(self._pixmap.width())
            ph = float(self._pixmap.height())

            scale = min(avail_w / pw, avail_h / ph)
            dw = pw * scale
            dh = ph * scale
            dx = (w - dw) / 2.0
            dy = (h - dh) / 2.0
            thumb_rect = QRectF(dx, dy, dw, dh)

            # Draw image with rounded corners
            p.save()
            path = QPainterPath()
            path.addRoundedRect(thumb_rect, 6.0, 6.0)
            p.setClipPath(path)
            p.drawPixmap(QRect(int(dx), int(dy), int(dw), int(dh)), self._pixmap)
            p.restore()

            # Thumbnail border
            p.setPen(QPen(QColor(255, 255, 255, 45) if self.is_dark else QColor(0, 0, 0, 35), 1.0))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(thumb_rect, 6.0, 6.0)

            # Info badge in bottom-right
            if self._img_size_str:
                badge_text = f"{self._img_name_str}  •  {self._img_size_str}"
                font = QFont("Segoe UI", 8)
                font.setBold(True)
                p.setFont(font)
                fm = QFontMetrics(font)
                bw = fm.horizontalAdvance(badge_text) + 18
                bh = 22.0
                bx = w - bw - 12.0
                by = h - bh - 10.0
                badge_rect = QRectF(bx, by, bw, bh)

                p.setPen(Qt.NoPen)
                p.setBrush(QColor(10, 12, 16, 215) if self.is_dark else QColor(255, 255, 255, 225))
                p.drawRoundedRect(badge_rect, 11.0, 11.0)

                p.setPen(QColor("#f8fafc" if self.is_dark else "#0f172a"))
                p.drawText(badge_rect, Qt.AlignCenter, badge_text)
        elif self._mode == "text" and self._text_content:
            font = QFont("Segoe UI", 12)
            font.setBold(True)
            p.setFont(font)
            fm = QFontMetrics(font)
            bw = fm.horizontalAdvance(self._text_content) + 24
            bh = 34.0
            bx = (w - bw) / 2.0
            by = (h - bh) / 2.0
            t_rect = QRectF(bx, by, bw, bh)

            p.setPen(Qt.NoPen)
            p.setBrush(QColor(accent_col.red(), accent_col.green(), accent_col.blue(), 180))
            p.drawRoundedRect(t_rect, 8.0, 8.0)
            p.setPen(QColor("#ffffff"))
            p.drawText(t_rect, Qt.AlignCenter, self._text_content)
        else:
            center_x = w / 2.0
            center_y = h / 2.0

            icon_size = 28.0
            ix = center_x - icon_size / 2.0
            iy = center_y - 28.0

            icon_col = QColor("#94a3b8" if self.is_dark else "#64748b")
            p.setPen(QPen(icon_col, 1.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(QRectF(ix, iy, icon_size, 20.0), 3.0, 3.0)
            p.setBrush(icon_col)
            p.drawEllipse(QRectF(ix + 5.0, iy + 4.0, 4.0, 4.0))
            p.setBrush(Qt.NoBrush)
            m_path = QPainterPath()
            m_path.moveTo(ix + 3.0, iy + 17.0)
            m_path.lineTo(ix + 11.0, iy + 10.0)
            m_path.lineTo(ix + 18.0, iy + 15.0)
            m_path.lineTo(ix + 21.0, iy + 12.0)
            m_path.lineTo(ix + 25.0, iy + 17.0)
            p.drawPath(m_path)

            font_title = QFont("Segoe UI", 9)
            font_title.setBold(True)
            p.setFont(font_title)
            p.setPen(QColor("#cbd5e1" if self.is_dark else "#334155"))
            title_rect = QRectF(10.0, iy + 25.0, w - 20.0, 18.0)
            p.drawText(title_rect, Qt.AlignCenter, self.placeholder_title)

            font_sub = QFont("Segoe UI", 8)
            p.setFont(font_sub)
            p.setPen(QColor("#64748b" if self.is_dark else "#94a3b8"))
            sub_rect = QRectF(10.0, iy + 42.0, w - 20.0, 16.0)
            p.drawText(sub_rect, Qt.AlignCenter, self.placeholder_hint)

        p.end()


class TopBarModeButton(QPushButton):
    """
    Capsule pill mode button replicating the launcher top bar tabs:
    - Pill shape (radius = height / 2.0)
    - Active: accent color background, white bold text, multi-step accent glow in dark mode
    - Inactive: dark translucent / soft neutral gray background with subtle border
    - Hover: soft illumination transition
    - Click/Press: tactile sink compression animation
    """
    def __init__(self, text="", parent=None, app=None):
        super().__init__(text, parent)
        self.app = app
        self.setCheckable(True)
        self.setFixedHeight(36)
        self.setCursor(Qt.PointingHandCursor)
        self.setMouseTracking(True)

        self._accent = "#06b6d4"
        self._is_dark = True
        self._hover_opacity = 0.0
        self._sink_factor = 0.0

        self._hover_anim = QPropertyAnimation(self, b"hoverOpacity", self)
        self._hover_anim.setDuration(150)
        self._hover_anim.setEasingCurve(QEasingCurve.OutQuad)

        self._sink_anim = QPropertyAnimation(self, b"sinkFactor", self)
        self._sink_anim.setDuration(130)
        self._sink_anim.setEasingCurve(QEasingCurve.InOutQuad)

    def _get_hover_opacity(self):
        return self._hover_opacity

    def _set_hover_opacity(self, val):
        self._hover_opacity = float(val)
        self.update()

    hoverOpacity = Property(float, _get_hover_opacity, _set_hover_opacity)

    def _get_sink_factor(self):
        return self._sink_factor

    def _set_sink_factor(self, val):
        self._sink_factor = float(val)
        self.update()

    sinkFactor = Property(float, _get_sink_factor, _set_sink_factor)

    def set_accent_color(self, hex_color):
        self._accent = hex_color
        self.update()

    def set_is_dark(self, is_dark):
        self._is_dark = is_dark
        self.update()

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

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._sink_anim.stop()
            self._sink_anim.setStartValue(self._sink_factor)
            self._sink_anim.setEndValue(1.0)
            self._sink_anim.start()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        self._sink_anim.stop()
        self._sink_anim.setStartValue(self._sink_factor)
        self._sink_anim.setEndValue(0.0)
        self._sink_anim.start()
        super().mouseReleaseEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)

        w, h = float(self.width()), float(self.height())
        accent_c = QColor(self._accent)

        # Tactile sink compression offset (press animation)
        sink_inset = self._sink_factor * 1.6
        rect = QRectF(sink_inset + 2.0, sink_inset + 2.0, w - 2 * sink_inset - 4.0, h - 2 * sink_inset - 4.0)
        radius = rect.height() / 2.0

        if self.isChecked():
            # Active button: Accent background with multi-step glow (like top bar tabs)
            if self._is_dark:
                glow_steps = 8
                max_expand = 5.0
                max_alpha = 32
                for i in range(glow_steps, 0, -1):
                    t = i / float(glow_steps)
                    alpha = int(max_alpha * ((1.0 - t) ** 1.6))
                    if alpha <= 0:
                        continue
                    exp = max_expand * t
                    g_rect = rect.adjusted(-exp, -exp, exp, exp)
                    g_rad = g_rect.height() / 2.0
                    g_col = QColor(accent_c)
                    g_col.setAlpha(alpha)
                    p.setBrush(g_col)
                    p.setPen(Qt.NoPen)
                    p.drawRoundedRect(g_rect, g_rad, g_rad)
            else:
                # Soft shadow in light mode
                s_steps = 6
                for i in range(s_steps, 0, -1):
                    t = i / float(s_steps)
                    alpha = int(22 * ((1.0 - t) ** 1.5))
                    if alpha <= 0:
                        continue
                    s_rect = rect.adjusted(0.5 * t, 1.0 * t, 4.0 * t, 5.0 * t)
                    p.setBrush(QColor(0, 0, 0, alpha))
                    p.setPen(Qt.NoPen)
                    p.drawRoundedRect(s_rect, s_rect.height() / 2.0, s_rect.height() / 2.0)

            p.setBrush(accent_c)
            p.setPen(Qt.NoPen)
            p.drawRoundedRect(rect, radius, radius)
            text_color = QColor("#ffffff")
        else:
            # Inactive button: translucent neutral base + hover highlight
            if self._is_dark:
                base_alpha = int(14 + 18 * self._hover_opacity)
                border_alpha = int(24 + 30 * self._hover_opacity)
                bg_col = QColor(255, 255, 255, base_alpha)
                border_col = QColor(255, 255, 255, border_alpha)
                text_color = QColor("#ffffff" if self._hover_opacity > 0.5 else "#cbd5e1")
            else:
                base_alpha = int(16 + 20 * self._hover_opacity)
                border_alpha = int(36 + 36 * self._hover_opacity)
                bg_col = QColor(0, 0, 0, base_alpha)
                border_col = QColor(0, 0, 0, border_alpha)
                text_color = QColor("#0f172a" if self._hover_opacity > 0.5 else "#475569")

            p.setBrush(bg_col)
            p.setPen(QPen(border_col, 1.1))
            p.drawRoundedRect(rect, radius, radius)

        # Text
        f = p.font()
        f.setBold(True)
        f.setPointSize(10)
        p.setFont(f)
        p.setPen(text_color)
        p.drawText(rect, Qt.AlignCenter, self.text())

        p.end()


class GlassCapsuleSlider(QSlider):
    """
    Modern glass capsule slider replicating the CSS/JS design by Maxuiux:
    - Pill track with neutral muted background
    - Dynamic linear gradient progress synchronized with the active theme color
    - Capsule glass thumb with specular highlight, drop shadow, and active expansion response
    - Direct jump-to-position on mouse click and smooth dragging
    """
    def __init__(self, orientation=Qt.Horizontal, parent=None, app=None):
        super().__init__(orientation, parent)
        self.app = app
        self._accent = "#06b6d4"
        self._is_dark = True
        self._active_factor = 0.0
        self._hover_factor = 0.0
        self._is_dragging = False

        self.setMouseTracking(True)
        self.setFixedHeight(30)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setCursor(Qt.PointingHandCursor)

        self._active_anim = QPropertyAnimation(self, b"activeFactor", self)
        self._active_anim.setDuration(150)
        self._active_anim.setEasingCurve(QEasingCurve.OutQuad)

        self._hover_anim = QPropertyAnimation(self, b"hoverFactor", self)
        self._hover_anim.setDuration(150)
        self._hover_anim.setEasingCurve(QEasingCurve.OutQuad)

    def _get_active_factor(self):
        return self._active_factor

    def _set_active_factor(self, val):
        self._active_factor = float(val)
        self.update()

    activeFactor = Property(float, _get_active_factor, _set_active_factor)

    def _get_hover_factor(self):
        return self._hover_factor

    def _set_hover_factor(self, val):
        self._hover_factor = float(val)
        self.update()

    hoverFactor = Property(float, _get_hover_factor, _set_hover_factor)

    def set_accent_color(self, hex_color):
        self._accent = hex_color
        self.update()

    def set_is_dark(self, is_dark):
        self._is_dark = is_dark
        self.update()

    def _track_geometry(self):
        h = 10.0
        margin_x = 24.0
        y = (self.height() - h) / 2.0
        w = max(10.0, self.width() - 2 * margin_x)
        return margin_x, y, w, h

    def _pos_from_value(self, val):
        mx, my, tw, th = self._track_geometry()
        rng = self.maximum() - self.minimum()
        if rng <= 0:
            return mx
        ratio = (val - self.minimum()) / float(rng)
        ratio = max(0.0, min(1.0, ratio))
        return mx + ratio * tw

    def _value_from_pos(self, x):
        mx, my, tw, th = self._track_geometry()
        ratio = (x - mx) / float(tw)
        ratio = max(0.0, min(1.0, ratio))
        rng = self.maximum() - self.minimum()
        return int(round(self.minimum() + ratio * rng))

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

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._is_dragging = True
            val = self._value_from_pos(event.position().x())
            self.setValue(val)
            self._active_anim.stop()
            self._active_anim.setStartValue(self._active_factor)
            self._active_anim.setEndValue(1.0)
            self._active_anim.start()
            self.sliderPressed.emit()
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._is_dragging:
            val = self._value_from_pos(event.position().x())
            if val != self.value():
                self.setValue(val)
                self.sliderMoved.emit(val)
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self._is_dragging:
            self._is_dragging = False
            self._active_anim.stop()
            self._active_anim.setStartValue(self._active_factor)
            self._active_anim.setEndValue(0.0)
            self._active_anim.start()
            self.sliderReleased.emit()
            event.accept()
        else:
            super().mouseReleaseEvent(event)

    def wheelEvent(self, event):
        event.ignore()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)

        mx, ty, tw, th = self._track_geometry()
        val_pos = self._pos_from_value(self.value())

        # 1. Track background (pill)
        track_rect = QRectF(mx, ty, tw, th)
        r_track = th / 2.0
        track_bg = QColor("#282b35" if self._is_dark else "#D6D6DA")
        p.setPen(Qt.NoPen)
        p.setBrush(track_bg)
        p.drawRoundedRect(track_rect, r_track, r_track)

        # 2. Progress fill gradient (117deg matching accent)
        prog_w = max(0.0, val_pos - mx)
        if prog_w > 0:
            prog_rect = QRectF(mx, ty, prog_w, th)
            ac = QColor(self._accent)
            c_light = ac.lighter(125)
            c_dark = ac.darker(110)

            grad = QLinearGradient(mx, ty, mx + prog_w, ty + th)
            grad.setColorAt(0.0, c_light)
            grad.setColorAt(1.0, c_dark)

            p.setBrush(grad)
            p.drawRoundedRect(prog_rect, r_track, r_track)

        # 3. Glass Capsule Thumb
        base_w = 40.0
        base_h = 20.0
        # Active scaling: scaleX = 1.10, scaleY = 0.98
        w = base_w * (1.0 + 0.10 * self._active_factor)
        h = base_h * (1.0 - 0.02 * self._active_factor)
        r_thumb = h / 2.0

        cx = val_pos
        cy = ty + th / 2.0
        thumb_rect = QRectF(cx - w / 2.0, cy - h / 2.0, w, h)

        # Drop shadow
        shadow_steps = 5
        for i in range(shadow_steps, 0, -1):
            t = i / float(shadow_steps)
            alpha = int(28 * (1.0 - t))
            if alpha > 0:
                s_rect = thumb_rect.adjusted(-1.5 * t, 0.5 * t, 1.5 * t, 3.0 * t)
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(0, 0, 0, alpha))
                p.drawRoundedRect(s_rect, s_rect.height() / 2.0, s_rect.height() / 2.0)

        # Glass body gradient fill
        glass_grad = QLinearGradient(thumb_rect.topLeft(), thumb_rect.bottomLeft())
        if self._is_dark:
            top_c = QColor(255, 255, 255, int(230 - 30 * self._active_factor))
            bot_c = QColor(210, 225, 240, int(190 - 40 * self._active_factor))
        else:
            top_c = QColor(255, 255, 255, 255)
            bot_c = QColor(238, 242, 246, 245)

        glass_grad.setColorAt(0.0, top_c)
        glass_grad.setColorAt(1.0, bot_c)

        ac = QColor(self._accent)
        if self._active_factor > 0:
            border_c = QColor(ac.red(), ac.green(), ac.blue(), int(160 * self._active_factor + 60))
        else:
            border_c = QColor(255, 255, 255, 180) if self._is_dark else QColor(0, 0, 0, 40)

        p.setBrush(glass_grad)
        p.setPen(QPen(border_c, 1.2))
        p.drawRoundedRect(thumb_rect, r_thumb, r_thumb)

        # Top specular highlight sheen
        inner_sheen = QRectF(thumb_rect.x() + 3, thumb_rect.y() + 1.5, thumb_rect.width() - 6, thumb_rect.height() * 0.42)
        sheen_grad = QLinearGradient(inner_sheen.topLeft(), inner_sheen.bottomLeft())
        sheen_grad.setColorAt(0.0, QColor(255, 255, 255, 140))
        sheen_grad.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(sheen_grad)
        p.drawRoundedRect(inner_sheen, inner_sheen.height() / 2.0, inner_sheen.height() / 2.0)

        # Grip reflection detail (center notch / glass lens dot)
        p.setPen(Qt.NoPen)
        grip_col = QColor(ac.red(), ac.green(), ac.blue(), int(90 + 90 * self._active_factor))
        p.setBrush(grip_col)
        p.drawRoundedRect(QRectF(cx - 3.0, cy - 3.5, 6.0, 7.0), 2.0, 2.0)

        p.end()
