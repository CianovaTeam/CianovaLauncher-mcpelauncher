"""Google Play login widgets and version fetcher workers."""
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel,
                             QLineEdit, QPushButton, QFrame, QRadioButton,
                             QTabWidget, QWidget, QComboBox, QProgressBar,
                             QStackedWidget, QSizePolicy, QScrollArea, QBoxLayout)
from PySide6.QtCore import (Qt, QThread, Signal, QProcess, QTimer, QRectF, QRect,
                           QPoint, Property, QPropertyAnimation, QEasingCurve, QSize)
from PySide6.QtGui import (QDragEnterEvent, QDropEvent, QPainter, QColor, QFont, QPen, QPixmap,
                           QConicalGradient, QImage, QLinearGradient, QIcon, QFontMetrics)
import math
from src.utils.logger import logger
from src.utils.colors import hex_to_rgba, blend_colors, adjust_color
from src import constants as c
from src.utils.image_manager import ImageManager


def mask_google_email(email: str) -> str:
    """Mask email preserving only the first 2 letters before @ and the full domain."""
    if not email or "@" not in email:
        return "correo***@gmail.com"
    parts = email.split("@", 1)
    username, domain = parts[0], parts[1]
    if len(username) <= 2:
        masked_user = username + "***"
    else:
        masked_user = username[:2] + "***"
    return f"{masked_user}@{domain}"


class AdaptiveStackedWidget(QStackedWidget):
    """
    QStackedWidget that sizes its minimumSizeHint and sizeHint according
    to the active child page, preventing wide or tall inactive tabs from
    imposing excessive constraints on other tabs.
    """
    def minimumSizeHint(self):
        cw = self.currentWidget()
        if cw is not None:
            return cw.minimumSizeHint()
        return super().minimumSizeHint()

    def sizeHint(self):
        cw = self.currentWidget()
        if cw is not None:
            return cw.sizeHint()
        return super().sizeHint()


class Tactile3DActionButton(QPushButton):
    """
    Tactile 3D push-down action button with rotating theme-adaptive conical glowing aura,
    subtle hover expansion, smooth hover slowdown, and mechanical 3D click response.
    Mirrors the main PLAY button design from PlayTab.
    """
    def __init__(self, text="INSTALAR AHORA", app=None, parent=None):
        super().__init__(parent)
        self.app = app
        self._text = text
        self._press_offset = 0.0
        self._button_scale = 1.0
        self._is_hovered = False
        self._is_pressed = False
        self._glow_angle = 0.0
        self._is_cancel_mode = False
        self._original_text = text
        self.setObjectName("ActionButton")
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(48)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setStyleSheet("background: transparent; border: none;")

        self._anim_offset = QPropertyAnimation(self, b"pressOffset", self)
        self._anim_offset.setEasingCurve(QEasingCurve.OutQuad)

        self._anim_scale = QPropertyAnimation(self, b"buttonScale", self)
        self._anim_scale.setEasingCurve(QEasingCurve.OutCubic)

        # Rotating glowing aura timer
        self._glow_timer = QTimer(self)
        self._glow_timer.timeout.connect(self._on_glow_tick)
        self._glow_timer.start(50)

    def set_cancel_mode(self, enabled: bool):
        self._is_cancel_mode = enabled
        if enabled:
            self._text = "CANCELAR"
            self.setEnabled(True)
        else:
            self._text = self._original_text
        self.update()

    def is_cancel_mode(self):
        return self._is_cancel_mode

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

    def setText(self, text):
        self._text = text
        if not self._is_cancel_mode:
            self._original_text = text
        self.update()

    def text(self):
        return self._text

    def _on_glow_tick(self):
        if not self.isEnabled():
            return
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
        if self.isEnabled():
            self._is_hovered = True
            self._animate_scale(1.015, 140)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._is_hovered = False
        self._is_pressed = False
        self._animate_scale(1.0, 140)
        if self._press_offset > 0:
            self._animate_offset(0.0, 80)
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and self.isEnabled():
            self._is_pressed = True
            self._animate_scale(1.0, 45)
            self._animate_offset(5.0, 40)
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        if self.isEnabled():
            self._is_pressed = False
            target_scale = 1.015 if self._is_hovered else 1.0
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

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)

        w = float(self.width())
        h = float(self.height())
        cx, cy = w / 2.0, h / 2.0

        painter.save()
        painter.translate(cx, cy)
        painter.scale(self._button_scale, self._button_scale)
        painter.translate(-cx, -cy)

        accent = getattr(self.app, "current_accent_color", "#1f6aa5") if self.app else "#1f6aa5"
        is_dark = getattr(self.app, "is_dark_mode", True) if self.app else True
        is_disabled = not self.isEnabled()

        if self._is_cancel_mode:
            accent = "#ef4444"

        c_accent = QColor(accent)
        base_h, base_s, base_v, _ = c_accent.getHsv()

        # 0. Rotating Glowing Conical Aura (when enabled)
        if not is_disabled:
            grad = QConicalGradient(cx, cy, self._glow_angle)
            if self._is_cancel_mode:
                theme_glow_stops = [
                    (0.00, QColor("#ef4444")),
                    (0.25, QColor("#f87171")),
                    (0.50, QColor("#dc2626")),
                    (0.75, QColor("#fca5a5")),
                    (1.00, QColor("#ef4444")),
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

            base_body_rect = QRectF(10.0, 6.0, w - 20.0, h - 14.0)
            n_steps = 10
            max_expand = 5.5
            for i in range(n_steps):
                t = float(i) / (n_steps - 1)
                expand = 0.5 + t * (max_expand - 0.5)
                alpha = int(140.0 * math.pow(1.0 - t, 1.8))
                if alpha <= 0:
                    continue
                glow_pen = QPen(grad, 1.5)
                painter.setPen(glow_pen)
                painter.setBrush(Qt.NoBrush)
                painter.setOpacity(alpha / 255.0)
                glow_rect = base_body_rect.adjusted(-expand, -expand, expand, expand)
                rad = 8.0 + expand * 0.8
                painter.drawRoundedRect(glow_rect, rad, rad)

            painter.setOpacity(1.0)

        if is_disabled:
            top_color_hex = "#36363c" if is_dark else "#d1d5db"
            top_highlight_hex = "#44444c" if is_dark else "#e5e7eb"
            bevel_color_hex = "#242428" if is_dark else "#9ca3af"
            socket_color_hex = "#18181c" if is_dark else "#6b7280"
        elif self._is_cancel_mode:
            top_color_hex = "#dc2626" if not self._is_hovered else "#ef4444"
            top_highlight_hex = "#fca5a5"
            bevel_color_hex = "#991b1b"
            socket_color_hex = "#450a0a"
        else:
            top_color_hex = adjust_color(accent, 24 if self._is_hovered and not self._is_pressed else 12)
            top_highlight_hex = adjust_color(accent, 60)
            bevel_color_hex = adjust_color(accent, -45)
            socket_color_hex = blend_colors("#0a0a0a", accent, 0.22)

        offset = float(self._press_offset) if not is_disabled else 0.0

        # 1. Base socket / chassis underneath
        socket_radius = 8.0
        socket_rect = QRectF(10.0, 8.0, w - 20.0, h - 16.0)
        painter.setBrush(QColor(socket_color_hex))
        painter.setPen(Qt.NoPen)
        painter.drawRoundedRect(socket_rect, socket_radius, socket_radius)

        # 2. 3D Bevel Body
        btn_radius = 6.0
        bevel_rect = QRectF(12.0, 5.0 + offset, w - 24.0, h - 16.0 - offset)
        painter.setBrush(QColor(bevel_color_hex))
        painter.drawRoundedRect(bevel_rect, btn_radius, btn_radius)

        # 3. Top Face
        top_h = h - 22.0
        top_rect = QRectF(12.0, 5.0 + offset, w - 24.0, top_h)
        painter.setBrush(QColor(top_color_hex))
        painter.drawRoundedRect(top_rect, btn_radius, btn_radius)

        # Inset highlight line at top edge
        highlight_pen = QPen(QColor(top_highlight_hex), 1.2)
        painter.setPen(highlight_pen)
        painter.drawLine(
            int(top_rect.left() + 6),
            int(top_rect.top() + 1),
            int(top_rect.right() - 6),
            int(top_rect.top() + 1)
        )

        # 4. Text
        font = QFont("Helvetica", 12, QFont.Weight.Bold)
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 1.6)
        painter.setFont(font)

        shadow_rect = QRectF(top_rect.x(), top_rect.y() + 1.2, top_rect.width(), top_rect.height())
        painter.setPen(QColor(0, 0, 0, 190))
        painter.drawText(shadow_rect, Qt.AlignCenter, self._text)

        painter.setPen(QColor("#ffffff") if not is_disabled else (QColor("#888888") if is_dark else QColor("#666666")))
        painter.drawText(top_rect, Qt.AlignCenter, self._text)

        painter.restore()
        painter.end()


class GooglePlayLoginButton(QPushButton):
    """
    3D tactile Google Play sign-in button with mechanical push-down animation,
    hover scaling, theme border, and crisp Google favicon.
    """
    def __init__(self, text=None, app=None, parent=None):
        super().__init__(parent)
        self.app = app
        self._text = text if text is not None else c.t("UI_INSTALL_BTN_LOGIN")
        self._press_offset = 0.0
        self._button_scale = 1.0
        self._is_hovered = False
        self._is_pressed = False
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(44)
        self.setMinimumWidth(110)
        self.setStyleSheet("background: transparent; border: none;")

        self._icon = ImageManager.get_icon("google_favicon.svg")
        if self._icon.isNull():
            self._icon = ImageManager.get_icon("google_favicon.png")

        self._anim_press = QPropertyAnimation(self, b"pressOffset", self)
        self._anim_press.setDuration(90)
        self._anim_press.setEasingCurve(QEasingCurve.OutQuad)

        self._anim_scale = QPropertyAnimation(self, b"buttonScale", self)
        self._anim_scale.setDuration(120)
        self._anim_scale.setEasingCurve(QEasingCurve.OutCubic)

    def setText(self, text):
        self._text = text
        super().setText(text)
        self.updateGeometry()
        self.update()

    def sizeHint(self):
        font = self.font()
        font.setPointSize(9)
        font.setBold(True)
        fm = QFontMetrics(font)
        text_w = fm.horizontalAdvance(self._text)
        return QSize(text_w + 18 + 8 + 36, 44)

    def minimumSizeHint(self):
        return self.sizeHint()

    @Property(float)
    def pressOffset(self):
        return self._press_offset

    @pressOffset.setter
    def pressOffset(self, val):
        self._press_offset = float(val)
        self.update()

    @Property(float)
    def buttonScale(self):
        return self._button_scale

    @buttonScale.setter
    def buttonScale(self, val):
        self._button_scale = float(val)
        self.update()

    def setText(self, text):
        self._text = text
        self.update()

    def text(self):
        return self._text

    def enterEvent(self, event):
        self._is_hovered = True
        self._anim_scale.stop()
        self._anim_scale.setStartValue(self._button_scale)
        self._anim_scale.setEndValue(1.02)
        self._anim_scale.start()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._is_hovered = False
        self._is_pressed = False
        self._anim_scale.stop()
        self._anim_scale.setStartValue(self._button_scale)
        self._anim_scale.setEndValue(1.0)
        self._anim_scale.start()
        if self._press_offset > 0:
            self._anim_press.stop()
            self._anim_press.setStartValue(self._press_offset)
            self._anim_press.setEndValue(0.0)
            self._anim_press.start()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._is_pressed = True
            self._anim_press.stop()
            self._anim_press.setStartValue(self._press_offset)
            self._anim_press.setEndValue(1.0)
            self._anim_press.start()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        self._is_pressed = False
        self._anim_press.stop()
        self._anim_press.setStartValue(self._press_offset)
        self._anim_press.setEndValue(0.0)
        self._anim_press.start()
        super().mouseReleaseEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        accent = getattr(self.app, "current_accent_color", "#1f6aa5") if self.app else "#1f6aa5"
        is_dark = getattr(self.app, "is_dark_mode", True) if self.app else True
        accent_color = QColor(accent)

        w = float(self.width())
        h = float(self.height())

        # Scale & Mechanical 3D push
        painter.translate(w / 2.0, h / 2.0)
        painter.scale(self._button_scale, self._button_scale)
        painter.translate(-w / 2.0, -h / 2.0)

        sink_px = self._press_offset * 2.0
        margin_x = 5.0
        margin_y = 3.0
        btn_rect = QRectF(margin_x, margin_y + sink_px, w - margin_x * 2, h - margin_y * 2 - sink_px)
        radius = btn_rect.height() / 2.0

        bg_alpha = 60 if is_dark else 40
        if self._is_hovered:
            bg_alpha = 90 if is_dark else 70
        btn_bg = QColor(accent_color.red(), accent_color.green(), accent_color.blue(), bg_alpha)
        border_color = QColor(accent_color.red(), accent_color.green(), accent_color.blue(), 180 if is_dark else 150)

        painter.setBrush(btn_bg)
        painter.setPen(QPen(border_color, 1.5))
        painter.drawRoundedRect(btn_rect, radius, radius)

        # Text & Google Icon
        font = painter.font()
        font.setBold(True)
        font.setPointSize(9)
        painter.setFont(font)
        painter.setPen(QColor("#ffffff" if is_dark else "#111214"))

        icon_size = 18
        spacing = 8
        fm = painter.fontMetrics()
        text_w = fm.horizontalAdvance(self._text)
        total_w = text_w + spacing + icon_size
        start_x = max(10.0, (w - total_w) / 2.0)

        text_rect = QRect(int(start_x), int(margin_y + sink_px), text_w, int(h - margin_y * 2))
        painter.drawText(text_rect, Qt.AlignVCenter | Qt.AlignLeft, self._text)

        if not self._icon.isNull():
            icon_x = int(start_x + text_w + spacing)
            icon_y = int((h - icon_size) / 2.0 + sink_px)
            self._icon.paint(painter, QRect(icon_x, icon_y, icon_size, icon_size))

        painter.end()

class SessionCheckWorker(QThread):
    """Runs google session verification off the UI thread.

    check_google_session() falls back to a gplayver subprocess with a 3 s
    timeout when no token files exist (exactly the situation while the user
    is logging in) — calling it from the 1 s poll timer froze the GUI.
    """
    done = Signal(bool)

    def __init__(self, app, parent=None):
        super().__init__(parent)
        self.app = app

    def run(self):
        result = False
        try:
            logic = getattr(self.app, "logic", None)
            if logic:
                if hasattr(logic, "check_google_session"):
                    result = logic.check_google_session(self.app)
                elif hasattr(logic, "is_google_authenticated"):
                    result = logic.is_google_authenticated(self.app)
        except Exception:
            result = False
        self.done.emit(bool(result))


# Shared implementation (retries + jsDelivr mirror + disk cache fallback).
from src.utils.remote_json import (  # noqa: E402
    fetch_remote_json_with_cache as _fetch_remote_json_with_cache,
)


class VersionFetcher(QThread):
    """Thread that fetches available version data from a remote manifest URL."""
    finished = Signal(list)
    error = Signal(str)

    def __init__(self, arch):
        """Initialize the fetcher with the target CPU architecture."""
        super().__init__()
        self.arch = arch

    def run(self):
        """Fetch version manifest data and emit finished or error signal."""
        try:
            url = c.VERSION_MANIFEST_URL.format(arch=self.arch)
            data = _fetch_remote_json_with_cache(
                url=url,
                cache_filename=f"versions.{self.arch}.json.min",
                timeout=6,
                max_retries=3
            )
            if isinstance(data, list):
                self.finished.emit(data)
            else:
                self.error.emit(c.t("UI_INSTALL_INVALID_MANIFEST"))
        except Exception as e:
            logger.error(f"Error loading versions: {e}")
            self.error.emit(str(e))


class VersionWarningsFetcher(QThread):
    """Thread that fetches version compatibility warnings from a remote JSON."""
    finished = Signal(list)
    error = Signal(str)

    def run(self):
        try:
            data = _fetch_remote_json_with_cache(
                url=c.VERSION_WARNINGS_URL,
                cache_filename="version-warnings.json",
                timeout=5,
                max_retries=3
            )
            if isinstance(data, dict):
                self.finished.emit(data.get("warnings", []))
            elif isinstance(data, list):
                self.finished.emit(data)
            else:
                self.finished.emit([])
        except Exception as e:
            logger.warning(f"Failed to fetch version warnings: {e}")
            self.finished.emit([])
