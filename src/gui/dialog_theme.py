"""Shared theme helpers for CianovaLauncher dialogs.

The main window derives its palette from a base grey blended with the live
accent colour.  Dialogs (first-run wizard, migration wizard, game config,
skin pack creator) reuse that same recipe here so every surface keeps the same
tonal hierarchy, spacing scale and control states in both Dark and Light mode.
"""

import re

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QWidget

from src.utils.colors import adjust_color, blend_colors, hex_to_rgba


def _coerce_qcolor(value, fallback):
    if isinstance(value, QColor):
        return value
    text = str(value or "").strip()
    rgba = re.match(r"rgba?\(([^)]+)\)", text, flags=re.IGNORECASE)
    if rgba:
        parts = [part.strip() for part in rgba.group(1).split(",")]
        try:
            r, g, b = (int(float(part)) for part in parts[:3])
            if len(parts) > 3:
                raw_alpha = float(parts[3])
                alpha = int(round(raw_alpha)) if raw_alpha > 1 else int(round(raw_alpha * 255))
            else:
                alpha = 255
            return QColor(r, g, b, max(0, min(255, alpha)))
        except (TypeError, ValueError):
            return fallback
    color = QColor(text)
    return color if color.isValid() else fallback


def _luminance(hex_color):
    value = (hex_color or "").lstrip("#")
    if len(value) == 3:
        value = "".join(ch * 2 for ch in value)
    if len(value) != 6:
        return 0
    try:
        r = int(value[0:2], 16)
        g = int(value[2:4], 16)
        b = int(value[4:6], 16)
    except ValueError:
        return 0
    return 0.299 * r + 0.587 * g + 0.114 * b


def contrast_text(hex_color):
    """Return a readable foreground for the given background colour."""
    return "#111214" if _luminance(hex_color) > 165 else "#ffffff"


def build_dialog_palette(mode, accent):
    """Build the semantic colour tokens shared by all themed dialogs."""
    light = mode != "Dark"
    if light:
        window = blend_colors("#f5f6f8", accent, 0.02)
        header = blend_colors("#e9ecf0", accent, 0.04)
        footer = blend_colors("#eef0f3", accent, 0.02)
        card = blend_colors("#ffffff", accent, 0.04)
        card_hover = blend_colors("#ffffff", accent, 0.07)
        input_bg = blend_colors("#ffffff", accent, 0.04)
        readonly = blend_colors("#f4f6f9", accent, 0.02)
        border = blend_colors("#d5d9e0", accent, 0.10)
        separator = "rgba(0, 0, 0, 0.09)"
        title = "#111214"
        text = "#212121"
        muted = "#5f6368"
        disabled_bg = "#e2e5ea"
        disabled_text = "#989ea8"
        success = "#16a34a"
        warning = "#d97706"
        danger = "#dc2626"
        accent_soft_alpha = 0.11
        accent_border_alpha = 0.45
        badge_alpha = 0.12
    else:
        window = blend_colors("#0e0e0e", accent, 0.035)
        header = blend_colors("#141414", accent, 0.05)
        footer = blend_colors("#111112", accent, 0.035)
        card = blend_colors("#171717", accent, 0.065)
        card_hover = blend_colors("#1d1d1d", accent, 0.10)
        input_bg = blend_colors("#1f1f1f", accent, 0.085)
        readonly = blend_colors("#171717", accent, 0.04)
        border = blend_colors("#303030", accent, 0.12)
        separator = "rgba(255, 255, 255, 0.08)"
        title = "#ffffff"
        text = "#dedede"
        muted = "#9aa0a6"
        disabled_bg = "#26282e"
        disabled_text = "#6b7280"
        success = "#4ade80"
        warning = "#fbbf24"
        danger = "#f87171"
        accent_soft_alpha = 0.16
        accent_border_alpha = 0.55
        badge_alpha = 0.16

    return {
        "mode": mode,
        "light": light,
        "accent": accent,
        "accent_hover": adjust_color(accent, 20),
        "accent_pressed": adjust_color(accent, -18),
        "accent_soft": hex_to_rgba(accent, accent_soft_alpha),
        "accent_soft_hover": hex_to_rgba(accent, accent_soft_alpha + 0.08),
        "accent_border": hex_to_rgba(accent, accent_border_alpha),
        "on_accent": "#ffffff",
        "window": window,
        "bg": window,
        "frame_bg": window,
        "header": header,
        "header_bg": header,
        "footer": footer,
        "footer_bg": footer,
        "card": card,
        "panel_bg": card,
        "item_bg": card,
        "card_hover": card_hover,
        "input_bg": input_bg,
        "view_bg": input_bg,
        "input_readonly": readonly,
        "input_readonly_bg": readonly,
        "border": border,
        "input_border": border,
        "separator": separator,
        "separator_color": separator,
        "title": title,
        "text_strong": title,
        "text": text,
        "view_text": text,
        "text_color": text,
        "muted": muted,
        "muted_color": muted,
        "disabled_bg": disabled_bg,
        "disabled_text": disabled_text,
        "success": success,
        "warning": warning,
        "danger": danger,
        "danger_soft": hex_to_rgba("#ef4444", 0.14),
        "badge_bg": hex_to_rgba(accent, badge_alpha),
        "flat_hover": "#3d434d" if light else "#e5e7eb",
    }


def build_dialog_qss(p):
    """Return the shared stylesheet for dialogs, cards, inputs and buttons."""
    accent = p["accent"]
    scroll_handle = hex_to_rgba(accent, 0.55)
    return f"""
        QDialog {{
            background-color: {p['window']};
            color: {p['text']};
            font-family: 'Segoe UI', 'Roboto', 'Noto Sans', sans-serif;
        }}
        QLabel {{
            color: {p['text']};
            background: transparent;
        }}
        QLabel#DialogTitle {{
            font-size: 20px;
            font-weight: 800;
            color: {p['title']};
        }}
        QLabel#PageTitle {{
            font-size: 19px;
            font-weight: 800;
            color: {p['title']};
        }}
        QLabel#HeroTitle {{
            font-size: 24px;
            font-weight: 800;
            color: {p['title']};
        }}
        QLabel#PageSubtitle, QLabel#MutedLabel {{
            color: {p['muted']};
            font-size: 12.5px;
        }}
        QLabel#SectionTitle {{
            font-size: 12px;
            font-weight: 800;
            color: {p['accent']};
            letter-spacing: 0.4px;
        }}
        QLabel#CardTitle {{
            font-size: 14px;
            font-weight: 700;
            color: {p['title']};
        }}
        QLabel#CardDesc {{
            color: {p['muted']};
            font-size: 11.5px;
        }}
        QLabel#StepPill {{
            background-color: {p['accent_soft']};
            color: {p['text']};
            border: 1px solid {p['accent_border']};
            border-radius: 12px;
            padding: 4px 12px;
            font-size: 11.5px;
            font-weight: 700;
        }}
        QLabel#IconBadge {{
            background-color: {p['badge_bg']};
            border: 1px solid {p['accent_border']};
            border-radius: 16px;
        }}
        QFrame#DialogHeader {{
            background-color: {p['header']};
            border-bottom: 1px solid {p['separator']};
        }}
        QFrame#DialogFooter {{
            background-color: {p['footer']};
            border-top: 1px solid {p['separator']};
        }}
        QFrame#DialogCard {{
            background-color: {p['card']};
            border: 1px solid {p['border']};
            border-radius: 12px;
        }}
        QFrame#InputPanel {{
            background-color: {p['input_readonly']};
            border: 1px solid {p['border']};
            border-radius: 10px;
        }}
        QFrame#SettingRow {{
            background: transparent;
            border: none;
        }}
        QTextEdit#DocumentView, QTextBrowser#DocumentView {{
            background-color: {p['input_bg']};
            border: 1px solid {p['border']};
            border-radius: 12px;
            padding: 12px;
            font-size: 12px;
        }}
        QPushButton {{
            background-color: {accent};
            color: {p['on_accent']};
            border: 1px solid {accent};
            border-radius: 8px;
            padding: 8px 16px;
            font-size: 13px;
            font-weight: 700;
        }}
        QPushButton:hover {{
            background-color: {p['accent_hover']};
            border-color: {p['accent_hover']};
        }}
        QPushButton:pressed {{
            background-color: {p['accent_pressed']};
            border-color: {p['accent_pressed']};
        }}
        QPushButton:focus {{
            border: 2px solid {p['title']};
        }}
        QPushButton:disabled {{
            background-color: {p['disabled_bg']};
            color: {p['disabled_text']};
            border: 1px solid {p['disabled_bg']};
        }}
        QPushButton#SecondaryButton {{
            background-color: {p['card']};
            color: {p['text']};
            border: 1px solid {p['border']};
        }}
        QPushButton#SecondaryButton:hover {{
            background-color: {p['card_hover']};
            border-color: {p['accent_border']};
            color: {p['title']};
        }}
        QPushButton#GhostButton {{
            background: transparent;
            color: {p['accent']};
            border: none;
            padding: 6px 10px;
        }}
        QPushButton#GhostButton:hover {{
            background-color: {p['accent_soft']};
            color: {p['title']};
        }}
        QPushButton#DangerButton {{
            background-color: transparent;
            color: {p['danger']};
            border: 1px solid {hex_to_rgba(p['danger'], 0.45)};
            padding: 5px 12px;
        }}
        QPushButton#DangerButton:hover {{
            background-color: {p['danger_soft']};
            border-color: {p['danger']};
        }}
        QPushButton#SecondaryButton:disabled,
        QPushButton#GhostButton:disabled,
        QPushButton#DangerButton:disabled {{
            background-color: {p['disabled_bg']};
            color: {p['disabled_text']};
            border: 1px solid {p['disabled_bg']};
        }}
        QLineEdit, QComboBox, QTextEdit, QTextBrowser, QSpinBox {{
            background-color: {p['input_bg']};
            color: {p['text']};
            border: 1px solid {p['border']};
            border-radius: 8px;
            padding: 7px 10px;
            font-size: 13px;
            selection-background-color: {accent};
            selection-color: {p['on_accent']};
        }}
        QLineEdit:focus, QComboBox:focus, QTextEdit:focus, QTextBrowser:focus, QSpinBox:focus {{
            border: 1px solid {accent};
        }}
        QLineEdit:read-only {{
            background-color: {p['input_readonly']};
            color: {p['muted']};
        }}
        QComboBox:hover {{
            border-color: {p['accent_border']};
        }}
        QComboBox::drop-down {{
            border: none;
            width: 28px;
            background: transparent;
        }}
        QComboBox QAbstractItemView {{
            background-color: {p['input_bg']};
            color: {p['text']};
            border: 1px solid {p['border']};
            border-radius: 8px;
            padding: 4px;
            outline: none;
            selection-background-color: {accent};
            selection-color: {p['on_accent']};
        }}
        QComboBox QAbstractItemView::item {{
            min-height: 28px;
            padding: 4px 8px;
            border-radius: 4px;
        }}
        QCheckBox, QRadioButton {{
            color: {p['text']};
            spacing: 9px;
            font-size: 13px;
            background: transparent;
        }}
        QCheckBox::indicator, QRadioButton::indicator {{
            width: 18px;
            height: 18px;
            border-radius: 5px;
            border: 2px solid {accent};
            background: {p['input_bg']};
        }}
        QRadioButton::indicator {{
            border-radius: 9px;
        }}
        QCheckBox::indicator:checked, QRadioButton::indicator:checked {{
            background: {accent};
        }}
        QSlider {{
            min-height: 24px;
        }}
        QSlider::groove:horizontal {{
            background: {p['border']};
            height: 6px;
            border-radius: 3px;
        }}
        QSlider::sub-page:horizontal {{
            background: {accent};
            border-radius: 3px;
        }}
        QSlider::handle:horizontal {{
            background: {accent};
            border: 2px solid {p['title']};
            width: 16px;
            height: 16px;
            margin: -6px 0;
            border-radius: 9px;
        }}
        QSlider::handle:horizontal:hover {{
            background: {p['accent_hover']};
        }}
        QTabWidget#ConfigTabs::pane {{
            border: none;
            background: transparent;
            top: -1px;
        }}
        QTabWidget#ConfigTabs QTabBar {{
            background: transparent;
        }}
        QTabWidget#ConfigTabs QTabBar::tab {{
            background-color: {p['card']};
            color: {p['muted']};
            border: 1px solid {p['border']};
            border-radius: 16px;
            padding: 7px 18px;
            margin-right: 8px;
            font-size: 12.5px;
            font-weight: 700;
        }}
        QTabWidget#ConfigTabs QTabBar::tab:hover:!selected {{
            background-color: {p['card_hover']};
            color: {p['text']};
        }}
        QTabWidget#ConfigTabs QTabBar::tab:selected {{
            background-color: {accent};
            color: {p['on_accent']};
            border-color: {accent};
        }}
        QScrollArea {{
            background: transparent;
            border: none;
        }}
        QScrollArea > QWidget > QWidget {{
            background: transparent;
        }}
        QScrollBar:vertical {{
            background: transparent;
            width: 8px;
            margin: 2px 0;
        }}
        QScrollBar::handle:vertical {{
            background: {scroll_handle};
            min-height: 28px;
            border-radius: 4px;
        }}
        QScrollBar::handle:vertical:hover {{
            background: {accent};
        }}
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
            height: 0;
        }}
        QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
            background: none;
        }}
        QScrollBar:horizontal {{
            background: transparent;
            height: 8px;
            margin: 0 2px;
        }}
        QScrollBar::handle:horizontal {{
            background: {scroll_handle};
            min-width: 24px;
            border-radius: 4px;
        }}
        QScrollBar::handle:horizontal:hover {{
            background: {accent};
        }}
        QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
            width: 0;
        }}
        QToolTip {{
            background-color: {p['header']};
            color: {p['title']};
            border: 1px solid {p['border']};
            border-radius: 6px;
            padding: 5px 9px;
            font-size: 11px;
        }}
    """


class StepProgressBar(QWidget):
    """Segmented progress indicator used in the header of wizard dialogs."""

    def __init__(self, accent="#1f6aa5", track="rgba(255, 255, 255, 0.12)", parent=None):
        super().__init__(parent)
        self._accent = _coerce_qcolor(accent, QColor("#1f6aa5"))
        self._track = _coerce_qcolor(track, QColor(255, 255, 255, 30))
        self._current = 1
        self._total = 1
        self.setFixedHeight(6)
        self.setMinimumWidth(120)
        self.setAccessibleName("Progress")

    def sizeHint(self):
        return QSize(260, 6)

    def set_colors(self, accent, track):
        self._accent = _coerce_qcolor(accent, self._accent)
        self._track = _coerce_qcolor(track, self._track)
        self.update()

    def set_step(self, current, total):
        self._total = max(1, int(total))
        self._current = max(1, min(int(current), self._total))
        self.setAccessibleName(f"{self._current}/{self._total}")
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.NoPen)

        width = float(self.width())
        height = float(self.height())
        gap = 4.0
        count = self._total
        segment_width = max(4.0, (width - gap * (count - 1)) / count)
        radius = height / 2.0

        for index in range(count):
            x = index * (segment_width + gap)
            painter.setBrush(self._accent if index < self._current else self._track)
            painter.drawRoundedRect(x, 0.0, segment_width, height, radius, radius)
        painter.end()
