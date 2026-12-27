"""Sleek version selector widgets and GooglePlayTab."""
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel,
                             QLineEdit, QPushButton, QFrame, QRadioButton,
                             QTabWidget, QWidget, QComboBox, QProgressBar,
                             QStackedWidget, QSizePolicy, QScrollArea, QBoxLayout)
from PySide6.QtCore import (Qt, QThread, Signal, QProcess, QTimer, QRectF, QRect,
                           QPoint, Property, QPropertyAnimation, QEasingCurve, QSize)
from PySide6.QtGui import (QDragEnterEvent, QDropEvent, QPainter, QColor, QFont, QPen, QPixmap,
                           QConicalGradient, QImage, QLinearGradient, QIcon, QFontMetrics)
import os
from src.gui import custom_dialogs as messagebox
from src.utils.logger import logger
from src.utils.colors import hex_to_rgba, blend_colors, adjust_color
from src.utils.resource_path import resource_path
from src import constants as c
from src.utils.image_manager import ImageManager
from src.gui.install_login_widgets import (
    GooglePlayLoginButton,
    SessionCheckWorker,
    Tactile3DActionButton,
    VersionFetcher,
    mask_google_email,
)


class SleekDropdownTrigger(QPushButton):
    """Sleek pill button displaying current value with accent arrow."""
    def __init__(self, text="", app=None, parent=None):
        super().__init__(parent)
        self.app = app
        self._text = text
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(36)
        self.setMinimumWidth(116)
        self.setStyleSheet("background: transparent; border: none;")

    def setText(self, text):
        self._text = text
        self.update()

    def text(self):
        return self._text

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        accent = getattr(self.app, "current_accent_color", "#1f6aa5") if self.app else "#1f6aa5"
        is_dark = getattr(self.app, "is_dark_mode", True) if self.app else True
        accent_color = QColor(accent)

        w, h = float(self.width()), float(self.height())
        rect = QRectF(1, 1, w - 2, h - 2)

        if is_dark:
            bg_color = QColor(255, 255, 255, 18 if not self.underMouse() else 35)
            border_color = QColor(accent_color.red(), accent_color.green(), accent_color.blue(), 180 if self.underMouse() else 115)
        else:
            bg_color = QColor(0, 0, 0, 12 if not self.underMouse() else 24)
            border_color = QColor(accent_color.red(), accent_color.green(), accent_color.blue(), 160 if self.underMouse() else 95)

        painter.setBrush(bg_color)
        painter.setPen(QPen(border_color, 1.0))
        painter.drawRoundedRect(rect, 8, 8)

        font = painter.font()
        font.setBold(True)
        font.setPointSize(9)
        painter.setFont(font)
        painter.setPen(QColor("#ffffff" if is_dark else "#111214"))

        text_rect = QRect(12, 0, int(w - 32), int(h))
        painter.drawText(text_rect, Qt.AlignVCenter | Qt.AlignLeft, self._text)

        painter.setPen(accent_color)
        painter.drawText(QRect(int(w - 20), 0, 14, int(h)), Qt.AlignVCenter | Qt.AlignCenter, "▼")
        painter.end()


class SleekDropdownPopup(QWidget):
    """Floating animated dropdown menu for architecture and filter selection."""
    optionSelected = Signal(str)

    def __init__(self, options, current_text="", app=None, parent=None):
        super().__init__(parent, Qt.Popup | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.app = app
        self._options = options
        self._current_text = current_text
        self._anim = QPropertyAnimation(self, b"pos", self)
        self._anim.setDuration(140)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)

        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(8, 8, 8, 8)
        self._layout.setSpacing(4)
        self.setMinimumWidth(130)

        accent = getattr(self.app, "current_accent_color", "#1f6aa5") if self.app else "#1f6aa5"
        is_dark = getattr(self.app, "is_dark_mode", True) if self.app else True

        for opt in options:
            btn = QPushButton(opt)
            btn.setFixedHeight(34)
            btn.setCursor(Qt.PointingHandCursor)
            is_active = (opt == current_text)
            active_bg = blend_colors("#1c1c1c", accent, 0.16) if is_dark else blend_colors("#e9ecf0", accent, 0.12)
            hover_bg = blend_colors("#282828", accent, 0.25) if is_dark else blend_colors("#dfe3e8", accent, 0.20)
            btn.setStyleSheet(f"""
                QPushButton {{
                    background: {active_bg if is_active else 'transparent'};
                    color: {'#ffffff' if is_dark else '#111214'};
                    border: none;
                    border-radius: 6px;
                    text-align: left;
                    padding-left: 10px;
                    font-size: 11px;
                    font-weight: {'bold' if is_active else 'normal'};
                }}
                QPushButton:hover {{
                    background: {hover_bg};
                    font-weight: bold;
                }}
            """)
            def make_handler(o=opt):
                return lambda: self._on_select(o)
            btn.clicked.connect(make_handler(opt))
            self._layout.addWidget(btn)

    def _on_select(self, opt):
        self._current_text = opt
        self.optionSelected.emit(opt)
        self.close()

    def show_below(self, target_widget):
        p = target_widget.mapToGlobal(QPoint(0, target_widget.height() + 4))
        self.adjustSize()
        self.move(p.x(), p.y() - 10)
        self._anim.stop()
        self._anim.setStartValue(QPoint(p.x(), p.y() - 10))
        self._anim.setEndValue(p)
        self.show()
        self._anim.start()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        accent = getattr(self.app, "current_accent_color", "#1f6aa5") if self.app else "#1f6aa5"
        is_dark = getattr(self.app, "is_dark_mode", True) if self.app else True
        if is_dark:
            bg_color = QColor(blend_colors("#0e0e0e", accent, 0.05))
        else:
            bg_color = QColor(blend_colors("#ffffff", accent, 0.02))
        painter.setBrush(bg_color)
        painter.setPen(QPen(QColor(accent), 1.2))
        painter.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), 10, 10)
        painter.end()


class SleekCardSelector(QFrame):
    """Wireframe card with icon badge, title label and sleek dropdown trigger button."""
    currentTextChanged = Signal(str)

    def __init__(self, title, icon_name, options, default_value="", app=None, parent=None):
        super().__init__(parent)
        self.app = app
        self._options = options
        self._current_text = default_value or (options[0] if options else "")
        self.setObjectName("SleekCardSelector")
        self.setFixedHeight(64)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(12)

        # Icon badge
        self.badge_icon = QFrame()
        self.badge_icon.setFixedSize(38, 38)
        badge_layout = QVBoxLayout(self.badge_icon)
        badge_layout.setContentsMargins(0, 0, 0, 0)
        badge_layout.setAlignment(Qt.AlignCenter)

        self.lbl_icon = QLabel()
        self._raw_icon = ImageManager.get_icon(icon_name)
        self.lbl_icon.setAlignment(Qt.AlignCenter)
        self.lbl_icon.setStyleSheet("background: transparent; border: none;")
        badge_layout.addWidget(self.lbl_icon)
        layout.addWidget(self.badge_icon, 0, Qt.AlignVCenter)

        # Title
        self.lbl_title = QLabel(title)
        self.lbl_title.setWordWrap(True)
        layout.addWidget(self.lbl_title, 1, Qt.AlignVCenter)

        # Dropdown Trigger
        self.btn_trigger = SleekDropdownTrigger(self._current_text, app=self.app)
        self.btn_trigger.setMinimumWidth(75)
        self.btn_trigger.clicked.connect(self._open_dropdown)
        layout.addWidget(self.btn_trigger, 0, Qt.AlignVCenter)

        self.update_theme_styles()

    def update_theme_styles(self):
        is_dark = getattr(self.app, "is_dark_mode", True) if self.app else True
        accent = getattr(self.app, "current_accent_color", "#1f6aa5") if self.app else "#1f6aa5"
        self.setStyleSheet(f"""
            QFrame#SleekCardSelector {{
                background-color: {"rgba(255, 255, 255, 0.055)" if is_dark else "rgba(0, 0, 0, 0.04)"};
                border: 1px solid {hex_to_rgba(accent, 0.45) if is_dark else hex_to_rgba(accent, 0.35)};
                border-radius: 12px;
            }}
        """)
        self.badge_icon.setStyleSheet(f"""
            background-color: {"rgba(255, 255, 255, 0.08)" if is_dark else "rgba(0, 0, 0, 0.06)"};
            border-radius: 8px;
            border: 1px solid {"rgba(255, 255, 255, 0.12)" if is_dark else "rgba(0, 0, 0, 0.08)"};
        """)
        if not self._raw_icon.isNull():
            pix = self._raw_icon.pixmap(18, 18)
            if not is_dark:
                tinted = QPixmap(pix.size())
                tinted.fill(Qt.transparent)
                p_tint = QPainter(tinted)
                p_tint.drawPixmap(0, 0, pix)
                p_tint.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
                p_tint.fillRect(tinted.rect(), QColor("#111214"))
                p_tint.end()
                self.lbl_icon.setPixmap(tinted)
            else:
                self.lbl_icon.setPixmap(pix)
        self.lbl_title.setStyleSheet(f"font-size: 13px; font-weight: bold; color: {'#ffffff' if is_dark else '#18191c'}; background: transparent; border: none;")
        self.btn_trigger.update()

    def _open_dropdown(self):
        popup = SleekDropdownPopup(self._options, self._current_text, app=self.app, parent=self)
        popup.optionSelected.connect(self._on_option_selected)
        popup.show_below(self.btn_trigger)

    def _on_option_selected(self, opt):
        self._current_text = opt
        self.btn_trigger.setText(opt)
        self.currentTextChanged.emit(opt)

    def currentText(self):
        return self._current_text

    def setCurrentText(self, text):
        if text in self._options:
            self._current_text = text
            self.btn_trigger.setText(text)

    def addItems(self, items):
        self._options = list(items)
        if self._options:
            self._current_text = self._options[0]
            self.btn_trigger.setText(self._current_text)

    def setTitle(self, title):
        self.lbl_title.setText(title)


class VersionListItemButton(QPushButton):
    """Clean version option button with tiny minecraft grass logo and clean semantic name."""
    def __init__(self, display_text, version_data, is_beta=False, is_latest=False, is_selected=False, app=None, parent=None):
        super().__init__(parent)
        self.app = app
        self.version_data = version_data
        self.display_text = display_text
        self.is_beta = is_beta
        self.is_latest = is_latest
        self.is_selected = is_selected
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(38)
        self.setStyleSheet("background: transparent; border: none;")
        self._icon = ImageManager.get_icon("minecraft_logo.png")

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
        rect = self.rect().adjusted(2, 2, -2, -2)

        if self.is_selected:
            painter.setBrush(QColor(accent_color.red(), accent_color.green(), accent_color.blue(), 70 if is_dark else 40))
            painter.setPen(QPen(accent_color, 1.2))
            painter.drawRoundedRect(rect, 8, 8)
        elif self.underMouse():
            painter.setBrush(QColor(255, 255, 255, 20) if is_dark else QColor(0, 0, 0, 15))
            painter.setPen(Qt.NoPen)
            painter.drawRoundedRect(rect, 8, 8)

        # Draw tiny Minecraft Logo Icon
        icon_size = 20
        icon_x = 10
        icon_y = int((h - icon_size) / 2.0)
        if not self._icon.isNull():
            self._icon.paint(painter, icon_x, icon_y, icon_size, icon_size)

        # Draw Title
        painter.setPen(QColor("#ffffff" if is_dark else "#111214"))
        font = painter.font()
        font.setBold(self.is_selected or self.is_latest)
        font.setPointSize(10 if not self.is_latest else 9)
        painter.setFont(font)

        text_x = icon_x + icon_size + 10
        text_w = int(w - text_x - 70 if (self.is_beta or self.is_latest) else w - text_x - 12)
        painter.drawText(QRect(text_x, 0, text_w, int(h)), Qt.AlignVCenter | Qt.AlignLeft, self.display_text)

        # Optional Pill Tag (BETA / AUTO)
        if self.is_beta:
            tag_rect = QRectF(w - 62, (h - 20) / 2.0, 52, 20)
            painter.setBrush(QColor("#f59e0b" if is_dark else "#d97706"))
            painter.setPen(Qt.NoPen)
            painter.drawRoundedRect(tag_rect, 4, 4)
            painter.setPen(QColor("#ffffff"))
            f_tag = QFont(font)
            f_tag.setPointSize(8)
            f_tag.setBold(True)
            painter.setFont(f_tag)
            painter.drawText(tag_rect, Qt.AlignCenter, "BETA")
        elif self.is_latest:
            tag_rect = QRectF(w - 92, (h - 20) / 2.0, 84, 20)
            painter.setBrush(QColor(accent_color.red(), accent_color.green(), accent_color.blue(), 180))
            painter.setPen(Qt.NoPen)
            painter.drawRoundedRect(tag_rect, 4, 4)
            painter.setPen(QColor("#ffffff"))
            f_tag = QFont(font)
            f_tag.setPointSize(8)
            f_tag.setBold(True)
            painter.setFont(f_tag)
            painter.drawText(tag_rect, Qt.AlignCenter, "RECOMENDADA")

        painter.end()


class SleekSearchableVersionPopup(QWidget):
    """Floating searchable version selector drawer with smooth real-time filter."""
    versionPicked = Signal(object, str)

    def __init__(self, version_items, selected_data=None, app=None, parent=None):
        super().__init__(parent, Qt.Popup | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.app = app
        self._all_items = version_items
        self._selected_data = selected_data
        self._anim = QPropertyAnimation(self, b"pos", self)
        self._anim.setDuration(150)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)

        self.setFixedHeight(300)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(8)

        # 1. Search Box
        self.entry_search = QLineEdit()
        self.entry_search.setPlaceholderText(c.t("UI_INSTALL_SEARCH_PLACEHOLDER"))
        self.entry_search.setFixedHeight(34)
        is_dark = getattr(self.app, "is_dark_mode", True) if self.app else True
        accent = getattr(self.app, "current_accent_color", "#1f6aa5") if self.app else "#1f6aa5"
        input_bg = blend_colors("#181818", accent, 0.08) if is_dark else blend_colors("#f8f9fa", accent, 0.03)
        self.entry_search.setStyleSheet(f"""
            QLineEdit {{
                background-color: {input_bg};
                color: {"#ffffff" if is_dark else "#111214"};
                border: 1px solid {"rgba(255, 255, 255, 0.15)" if is_dark else "rgba(0, 0, 0, 0.15)"};
                border-radius: 8px;
                padding-left: 10px;
                font-size: 12px;
            }}
            QLineEdit:focus {{
                border: 1.5px solid {accent};
            }}
        """)
        self.entry_search.textChanged.connect(self._debounce_filter)
        main_layout.addWidget(self.entry_search)

        # 2. Scroll Area
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setStyleSheet("background: transparent; border: none;")

        self.list_container = QWidget()
        self.list_container.setStyleSheet("background: transparent;")
        self.list_layout = QVBoxLayout(self.list_container)
        self.list_layout.setContentsMargins(0, 0, 0, 0)
        self.list_layout.setSpacing(3)
        self.scroll_area.setWidget(self.list_container)
        main_layout.addWidget(self.scroll_area, 1)

        self._populate_list("")

    def _populate_list(self, query=""):
        while self.list_layout.count():
            item = self.list_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        q = query.strip().lower()
        matched = 0
        for info in self._all_items:
            disp = info["display"]
            vname = str(info["data"][1]) if info["data"] else ""
            if q and (q not in disp.lower() and q not in vname.lower()):
                continue

            is_sel = (self._selected_data == info["data"])
            btn = VersionListItemButton(
                info["display"],
                info["data"],
                is_beta=info.get("is_beta", False),
                is_latest=info.get("is_latest", False),
                is_selected=is_sel,
                app=self.app
            )
            def make_handler(d=info["data"], disp_text=info["display"]):
                return lambda: self._on_item_clicked(d, disp_text)
            btn.clicked.connect(make_handler())
            self.list_layout.addWidget(btn)
            matched += 1

        if matched == 0:
            lbl_empty = QLabel(c.t("UI_INSTALL_NO_VERSIONS_FOUND"))
            lbl_empty.setAlignment(Qt.AlignCenter)
            lbl_empty.setStyleSheet("color: #8c8c8c; font-size: 12px; padding: 20px;")
            self.list_layout.addWidget(lbl_empty)

        self.list_layout.addStretch()

    def _debounce_filter(self, text):
        # Debounce: the manifest has hundreds of entries; rebuilding the whole
        # list per keystroke also re-decodes each row's icon.
        if not hasattr(self, "_filter_timer"):
            self._filter_timer = QTimer(self)
            self._filter_timer.setSingleShot(True)
            self._filter_timer.setInterval(200)
            self._filter_timer.timeout.connect(self._run_pending_filter)
        self._pending_filter_text = text
        self._filter_timer.start()

    def _run_pending_filter(self):
        self._populate_list(getattr(self, "_pending_filter_text", ""))

    def _filter_list(self, text):
        self._populate_list(text)

    def _on_item_clicked(self, data, disp_text):
        self.versionPicked.emit(data, disp_text)
        self.close()

    def show_below(self, target_widget):
        p = target_widget.mapToGlobal(QPoint(0, target_widget.height() + 4))
        self.setFixedWidth(target_widget.width())
        self.move(p.x(), p.y() - 10)
        self._anim.stop()
        self._anim.setStartValue(QPoint(p.x(), p.y() - 10))
        self._anim.setEndValue(p)
        self.show()
        self._anim.start()
        self.entry_search.setFocus()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        accent = getattr(self.app, "current_accent_color", "#1f6aa5") if self.app else "#1f6aa5"
        is_dark = getattr(self.app, "is_dark_mode", True) if self.app else True
        if is_dark:
            bg_color = QColor(blend_colors("#0e0e0e", accent, 0.05))
        else:
            bg_color = QColor(blend_colors("#ffffff", accent, 0.02))
        painter.setBrush(bg_color)
        painter.setPen(QPen(QColor(accent), 1.5))
        painter.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), 12, 12)
        painter.end()


class SleekProgressCard(QFrame):
    """
    Sleek modern card showing download & extraction progress with
    percentage, status text, and an animated themed gradient progress bar.
    """
    def __init__(self, app=None, parent=None):
        super().__init__(parent)
        self.app = app
        self.setObjectName("SleekProgressCard")
        self.setFixedHeight(72)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(8)

        row_info = QHBoxLayout()
        row_info.setContentsMargins(0, 0, 0, 0)
        self.lbl_status = QLabel("Descargando...")
        self.lbl_pct = QLabel("0%")

        row_info.addWidget(self.lbl_status, 1, Qt.AlignLeft | Qt.AlignVCenter)
        row_info.addWidget(self.lbl_pct, 0, Qt.AlignRight | Qt.AlignVCenter)
        layout.addLayout(row_info)

        self.progress_bar = QProgressBar()
        self.progress_bar.setFixedHeight(8)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        layout.addWidget(self.progress_bar)

        self.update_theme_styles()

    def setProgress(self, val: int):
        self.progress_bar.setValue(val)
        self.lbl_pct.setText(f"{val}%")

    def setStatus(self, text: str):
        self.lbl_status.setText(text)

    def update_theme_styles(self):
        accent = getattr(self.app, "current_accent_color", "#1f6aa5") if self.app else "#1f6aa5"
        is_dark = getattr(self.app, "is_dark_mode", True) if self.app else True

        self.setStyleSheet(f"""
            QFrame#SleekProgressCard {{
                background-color: {"rgba(255, 255, 255, 0.055)" if is_dark else "rgba(0, 0, 0, 0.04)"};
                border: 1px solid {hex_to_rgba(accent, 0.45) if is_dark else hex_to_rgba(accent, 0.35)};
                border-radius: 12px;
            }}
        """)
        self.lbl_status.setStyleSheet(f"font-size: 12px; font-weight: bold; color: {'#ffffff' if is_dark else '#18191c'}; background: transparent; border: none;")
        self.lbl_pct.setStyleSheet(f"font-size: 12px; font-weight: bold; color: {accent}; background: transparent; border: none;")
        self.progress_bar.setStyleSheet(f"""
            QProgressBar {{
                background-color: {"rgba(0, 0, 0, 0.30)" if is_dark else "rgba(0, 0, 0, 0.08)"};
                border-radius: 4px;
                border: none;
            }}
            QProgressBar::chunk {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {accent}, stop:1 {adjust_color(accent, 35)});
                border-radius: 4px;
            }}
        """)


class SleekInstanceNameDialog(QDialog):
    """Modern popup dialog to specify custom instance name or use default."""
    def __init__(self, default_name="latest", app=None, parent=None):
        super().__init__(parent, Qt.FramelessWindowHint | Qt.Dialog)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.app = app
        self.default_name = default_name
        self.selected_name = default_name
        self.setFixedSize(440, 240)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)

        card = QFrame()
        card.setObjectName("InstanceNameCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)

        lbl_title = QLabel(c.t("UI_INSTALL_INSTANCE_NAME_TITLE"))
        layout.addWidget(lbl_title)

        lbl_sub = QLabel(c.t("UI_INSTALL_INSTANCE_NAME_SUB", default_name=default_name))
        lbl_sub.setWordWrap(True)
        layout.addWidget(lbl_sub)

        self.entry_name = QLineEdit()
        self.entry_name.setText(default_name)
        self.entry_name.setFixedHeight(38)
        layout.addWidget(self.entry_name)

        row_buttons = QHBoxLayout()
        row_buttons.setSpacing(10)

        self.btn_cancel = QPushButton(c.t("UI_CANCEL"))
        self.btn_cancel.setFixedHeight(36)
        self.btn_cancel.setCursor(Qt.PointingHandCursor)
        self.btn_cancel.clicked.connect(self.reject)

        self.btn_default = QPushButton(c.t("UI_BUTTON_DEFAULT"))
        self.btn_default.setFixedHeight(36)
        self.btn_default.setCursor(Qt.PointingHandCursor)
        self.btn_default.clicked.connect(self._use_default)

        self.btn_confirm = QPushButton(c.t("UI_BUTTON_INSTALL_NOW") if c.t("UI_BUTTON_INSTALL_NOW") else "Instalar")
        self.btn_confirm.setFixedHeight(36)
        self.btn_confirm.setCursor(Qt.PointingHandCursor)
        self.btn_confirm.clicked.connect(self._use_custom)

        row_buttons.addWidget(self.btn_cancel)
        row_buttons.addWidget(self.btn_default)
        row_buttons.addWidget(self.btn_confirm)
        layout.addLayout(row_buttons)

        main_layout.addWidget(card)

        # Style based on theme
        accent = getattr(self.app, "current_accent_color", "#1f6aa5") if self.app else "#1f6aa5"
        is_dark = getattr(self.app, "is_dark_mode", True) if self.app else True
        card.setStyleSheet(f"""
            QFrame#InstanceNameCard {{
                background-color: {"#16171a" if is_dark else "#f4f6f8"};
                border: 1.5px solid {hex_to_rgba(accent, 0.50)};
                border-radius: 14px;
            }}
        """)
        lbl_title.setStyleSheet(f"font-size: 16px; font-weight: bold; color: {'#ffffff' if is_dark else '#111214'}; background: transparent; border: none;")
        lbl_sub.setStyleSheet(f"font-size: 12px; color: {'#8ea3b0' if is_dark else '#4b5563'}; background: transparent; border: none;")
        self.entry_name.setStyleSheet(f"""
            QLineEdit {{
                background-color: {"rgba(0, 0, 0, 0.35)" if is_dark else "rgba(0, 0, 0, 0.05)"};
                color: {'#ffffff' if is_dark else '#111214'};
                border: 1px solid {hex_to_rgba(accent, 0.40)};
                border-radius: 8px;
                padding: 0 10px;
                font-size: 13px;
                font-weight: 500;
            }}
            QLineEdit:focus {{
                border: 1.5px solid {accent};
            }}
        """)
        self.btn_cancel.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                color: {'#8ea3b0' if is_dark else '#6b7280'};
                border: 1px solid {'rgba(255, 255, 255, 0.15)' if is_dark else 'rgba(0, 0, 0, 0.15)'};
                border-radius: 8px;
                font-size: 12px;
                font-weight: bold;
                padding: 0 12px;
            }}
            QPushButton:hover {{
                background: rgba(239, 68, 68, 0.15);
                color: #ef4444;
                border: 1px solid #ef4444;
            }}
        """)
        self.btn_default.setStyleSheet(f"""
            QPushButton {{
                background: {"rgba(255, 255, 255, 0.08)" if is_dark else "rgba(0, 0, 0, 0.06)"};
                color: {'#ffffff' if is_dark else '#111214'};
                border: 1px solid {'rgba(255, 255, 255, 0.18)' if is_dark else 'rgba(0, 0, 0, 0.12)'};
                border-radius: 8px;
                font-size: 12px;
                font-weight: bold;
                padding: 0 12px;
            }}
            QPushButton:hover {{
                background: {"rgba(255, 255, 255, 0.15)" if is_dark else "rgba(0, 0, 0, 0.12)"};
            }}
        """)
        self.btn_confirm.setStyleSheet(f"""
            QPushButton {{
                background: {accent};
                color: white;
                border: none;
                border-radius: 8px;
                font-size: 12px;
                font-weight: bold;
                padding: 0 16px;
            }}
            QPushButton:hover {{
                background: {adjust_color(accent, 20)};
            }}
        """)

    def _use_default(self):
        self.selected_name = self.default_name
        self.accept()

    def _use_custom(self):
        entered = self.entry_name.text().strip()
        self.selected_name = entered if entered else self.default_name
        self.accept()


class SleekVersionSelectorCard(QFrame):
    """Full-width version selector card with star badge, clean title, and searchable dropdown."""
    currentIndexChanged = Signal(int)

    def __init__(self, app=None, parent=None):
        super().__init__(parent)
        self.app = app
        self._items = []
        self._current_index = 0
        self.setObjectName("SleekVersionSelectorCard")
        self.setFixedHeight(72)
        self.setCursor(Qt.PointingHandCursor)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 12, 16, 12)
        layout.setSpacing(12)

        # Star Icon Badge
        self.badge_icon = QFrame()
        self.badge_icon.setFixedSize(38, 38)
        badge_layout = QVBoxLayout(self.badge_icon)
        badge_layout.setContentsMargins(0, 0, 0, 0)
        badge_layout.setAlignment(Qt.AlignCenter)

        self.lbl_icon = QLabel()
        self._raw_icon = ImageManager.get_icon("star_pixel.svg")
        self.lbl_icon.setAlignment(Qt.AlignCenter)
        self.lbl_icon.setStyleSheet("background: transparent; border: none;")
        badge_layout.addWidget(self.lbl_icon)
        layout.addWidget(self.badge_icon, 0, Qt.AlignVCenter)

        # Text Column (Title on top, Selected Version + Icon on bottom)
        col_text = QVBoxLayout()
        col_text.setContentsMargins(0, 0, 0, 0)
        col_text.setSpacing(2)

        self.lbl_title = QLabel(c.t("UI_INSTALL_SELECT_VERSION"))
        col_text.addWidget(self.lbl_title)

        row_sel = QHBoxLayout()
        row_sel.setContentsMargins(0, 0, 0, 0)
        row_sel.setSpacing(6)

        self.lbl_mc_icon = QLabel()
        mc_pix = ImageManager.get_image("minecraft_logo.png", (16, 16))
        if mc_pix and not mc_pix.isNull():
            self.lbl_mc_icon.setPixmap(mc_pix)
        self.lbl_mc_icon.setStyleSheet("background: transparent; border: none;")
        row_sel.addWidget(self.lbl_mc_icon, 0, Qt.AlignVCenter)

        self.lbl_selected_version = QLabel(c.t("UI_INSTALL_LOADING_VERSIONS"))
        row_sel.addWidget(self.lbl_selected_version, 1, Qt.AlignVCenter)

        col_text.addLayout(row_sel)
        layout.addLayout(col_text, 1)

        # Arrow indicator
        self.lbl_arrow = QLabel("▼")
        layout.addWidget(self.lbl_arrow, 0, Qt.AlignVCenter)

        self.update_theme_styles()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and self.isEnabled() and self._items:
            self._open_popup()
        super().mousePressEvent(event)

    def _open_popup(self):
        curr_data = self.currentData()
        popup = SleekSearchableVersionPopup(self._items, selected_data=curr_data, app=self.app, parent=self)
        popup.versionPicked.connect(self._on_version_picked)
        popup.show_below(self)

    def _on_version_picked(self, data, display_text):
        for idx, it in enumerate(self._items):
            if it["data"] == data:
                self._current_index = idx
                self.lbl_selected_version.setText(display_text)
                self.currentIndexChanged.emit(idx)
                break

    def clear(self):
        self._items = []
        self._current_index = 0
        self.lbl_selected_version.setText(c.t("UI_INSTALL_LOADING_VERSIONS"))

    def addItem(self, display_text, data=None):
        is_latest = (data and data[1] == "latest")
        is_beta = "[BETA]" in display_text
        clean_text = display_text.replace(" [BETA]", "")
        self._items.append({
            "display": clean_text,
            "data": data,
            "is_beta": is_beta,
            "is_latest": is_latest
        })
        if len(self._items) == 1:
            self._current_index = 0
            self.lbl_selected_version.setText(clean_text)

    def setEnabled(self, enabled):
        super().setEnabled(enabled)
        self.update()

    def count(self):
        return len(self._items)

    def currentData(self):
        if 0 <= self._current_index < len(self._items):
            return self._items[self._current_index]["data"]
        return None

    def currentText(self):
        if 0 <= self._current_index < len(self._items):
            return self._items[self._current_index]["display"]
        return ""

    def currentIndex(self):
        return self._current_index

    def setCurrentIndex(self, idx):
        if 0 <= idx < len(self._items):
            self._current_index = idx
            self.lbl_selected_version.setText(self._items[idx]["display"])
            self.currentIndexChanged.emit(idx)

    def itemData(self, index):
        if 0 <= index < len(self._items):
            return self._items[index]["data"]
        return None

    def update_theme_styles(self):
        is_dark = getattr(self.app, "is_dark_mode", True) if self.app else True
        accent = getattr(self.app, "current_accent_color", "#1f6aa5") if self.app else "#1f6aa5"
        self.setStyleSheet(f"""
            QFrame#SleekVersionSelectorCard {{
                background-color: {"rgba(255, 255, 255, 0.055)" if is_dark else "rgba(0, 0, 0, 0.04)"};
                border: 1px solid {hex_to_rgba(accent, 0.45) if is_dark else hex_to_rgba(accent, 0.35)};
                border-radius: 12px;
            }}
        """)
        self.badge_icon.setStyleSheet(f"""
            background-color: {"rgba(255, 255, 255, 0.08)" if is_dark else "rgba(0, 0, 0, 0.06)"};
            border-radius: 8px;
            border: 1px solid {"rgba(255, 255, 255, 0.12)" if is_dark else "rgba(0, 0, 0, 0.08)"};
        """)
        if not self._raw_icon.isNull():
            pix = self._raw_icon.pixmap(18, 18)
            if not is_dark:
                tinted = QPixmap(pix.size())
                tinted.fill(Qt.transparent)
                p_tint = QPainter(tinted)
                p_tint.drawPixmap(0, 0, pix)
                p_tint.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
                p_tint.fillRect(tinted.rect(), QColor("#111214"))
                p_tint.end()
                self.lbl_icon.setPixmap(tinted)
            else:
                self.lbl_icon.setPixmap(pix)

        self.lbl_title.setStyleSheet(f"font-size: 13px; font-weight: bold; color: {'#ffffff' if is_dark else '#18191c'}; background: transparent; border: none;")
        self.lbl_selected_version.setStyleSheet(f"font-size: 11px; color: {'#8ea3b0' if is_dark else '#3c4049'}; background: transparent; border: none;")
        self.lbl_arrow.setStyleSheet(f"font-size: 11px; font-weight: bold; color: {accent}; background: transparent; border: none;")

    def retranslate_ui(self):
        if hasattr(self, "lbl_title"):
            self.lbl_title.setText(c.t("UI_INSTALL_SELECT_VERSION"))
        if not self._items:
            self.lbl_selected_version.setText(c.t("UI_INSTALL_LOADING_VERSIONS"))
        elif 0 <= self._current_index < len(self._items):
            it = self._items[self._current_index]
            if it.get("is_latest"):
                it["display"] = c.t("UI_INSTALL_LATEST_AUTO")
                self.lbl_selected_version.setText(it["display"])


class SteveWatermarkWidget(QWidget):
    """
    Subtle low-contrast watermark illustration of Steve with Diamond Ore,
    tinted and feathered into the background canvas with theme-adaptive accent blending.
    """
    def __init__(self, app=None, parent=None):
        super().__init__(parent)
        self.app = app
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setStyleSheet("background: transparent; border: none;")
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumHeight(0)

        path = resource_path("steve_ore.png")
        self._pixmap = QPixmap(path) if os.path.exists(path) else None

    def paintEvent(self, event):
        if not self._pixmap or self._pixmap.isNull():
            return

        w, h = float(self.width()), float(self.height())
        if w < 30.0 or h < 30.0:
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        w, h = float(self.width()), float(self.height())
        target_h = min(h + 10, 160.0)
        accent = getattr(self.app, "current_accent_color", "#1f6aa5") if self.app else "#1f6aa5"
        is_dark = getattr(self.app, "is_dark_mode", True) if self.app else True
        cache_key = (int(target_h), accent, is_dark)

        if getattr(self, "_cached_key", None) != cache_key or getattr(self, "_cached_img", None) is None:
            scaled_pm = self._pixmap.scaledToHeight(int(target_h), Qt.SmoothTransformation)

            # Create blended and feathered image
            img = QImage(scaled_pm.size(), QImage.Format_ARGB32_Premultiplied)
            img.fill(Qt.transparent)
            p_img = QPainter(img)
            p_img.setRenderHint(QPainter.RenderHint.Antialiasing)
            p_img.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            p_img.drawPixmap(0, 0, scaled_pm)

            # Soft accent color overlay tint
            p_img.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceAtop)
            tint_color = QColor(accent)
            tint_color.setAlpha(65 if is_dark else 45)
            p_img.fillRect(img.rect(), tint_color)

            # Soft left-to-right and top-to-bottom feathering mask
            grad_x = QLinearGradient(0, 0, img.width(), 0)
            grad_x.setColorAt(0.00, QColor(0, 0, 0, 0))
            grad_x.setColorAt(0.18, QColor(0, 0, 0, 120))
            grad_x.setColorAt(0.45, QColor(0, 0, 0, 255))
            grad_x.setColorAt(0.85, QColor(0, 0, 0, 255))
            grad_x.setColorAt(1.00, QColor(0, 0, 0, 160))

            grad_y = QLinearGradient(0, 0, 0, img.height())
            grad_y.setColorAt(0.00, QColor(0, 0, 0, 0))
            grad_y.setColorAt(0.20, QColor(0, 0, 0, 140))
            grad_y.setColorAt(0.50, QColor(0, 0, 0, 255))
            grad_y.setColorAt(0.85, QColor(0, 0, 0, 255))
            grad_y.setColorAt(1.00, QColor(0, 0, 0, 180))

            p_img.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
            p_img.fillRect(img.rect(), grad_x)
            p_img.fillRect(img.rect(), grad_y)
            p_img.end()

            self._cached_key = cache_key
            self._cached_img = img
        else:
            img = self._cached_img

        # Position on the right side
        target_x = max(0.0, w - float(img.width()) - 15.0)
        target_y = max(0.0, h - float(img.height()) - 5.0)

        # Draw with low contrast opacity (opaco y bajo ~ 0.22 in dark, 0.16 in light)
        painter.setOpacity(0.22 if is_dark else 0.16)
        painter.drawImage(int(target_x), int(target_y), img)
        painter.end()


class GooglePlayTab(QWidget):
    """Tab widget for searching and installing versions from Google Play."""

    def __init__(self, parent_dialog):
        super().__init__()
        self.dialog = parent_dialog
        self.app = parent_dialog.parent_app
        self.all_versions_data = []
        self.fetcher = None
        self.setup_ui()
        self.load_versions("x86_64")

    def setup_ui(self):
        """Build the UI layout for the Google Play tab."""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 2, 0, 2)
        layout.setSpacing(10)

        # 1. Login Capsule Frame (Thick, with rounded corners, Google G badge, branding text & tactile 3D button)
        self.card_google_login = QFrame()
        self.card_google_login.setObjectName("GoogleLoginCard")
        self.card_google_login.setMinimumHeight(74)
        
        self.login_card_layout = QHBoxLayout(self.card_google_login)
        self.login_card_layout.setContentsMargins(12, 8, 12, 8)
        self.login_card_layout.setSpacing(10)

        # White Rounded Icon Badge
        self.badge_google = QFrame()
        self.badge_google.setFixedSize(44, 44)
        self.badge_google.setStyleSheet("background-color: #ffffff; border-radius: 11px; border: 1px solid rgba(0, 0, 0, 0.08);")
        badge_layout = QVBoxLayout(self.badge_google)
        badge_layout.setContentsMargins(0, 0, 0, 0)
        badge_layout.setAlignment(Qt.AlignCenter)

        self.lbl_google_icon = QLabel()
        g_pix = ImageManager.get_image("google_favicon.svg", (26, 26)) or ImageManager.get_image("google_favicon.png", (26, 26))
        if g_pix and not g_pix.isNull():
            self.lbl_google_icon.setPixmap(g_pix)
        self.lbl_google_icon.setAlignment(Qt.AlignCenter)
        self.lbl_google_icon.setStyleSheet("background: transparent; border: none;")
        badge_layout.addWidget(self.lbl_google_icon)
        self.login_card_layout.addWidget(self.badge_google, 0, Qt.AlignVCenter)

        # Text Column (Title + Subtitle)
        col_google_text = QVBoxLayout()
        col_google_text.setContentsMargins(0, 0, 0, 0)
        col_google_text.setSpacing(2)

        self.lbl_google_title = QLabel(c.t("UI_INSTALL_GOOGLE_TITLE"))
        self.lbl_google_title.setWordWrap(True)
        col_google_text.addWidget(self.lbl_google_title)

        self.lbl_google_sub = QLabel(c.t("UI_INSTALL_GOOGLE_SUB"))
        self.lbl_google_sub.setWordWrap(True)
        col_google_text.addWidget(self.lbl_google_sub)

        self.login_card_layout.addLayout(col_google_text, 1)

        # 3D Tactile Login Button
        self.btn_login = GooglePlayLoginButton(text=c.t("UI_INSTALL_BTN_LOGIN"), app=self.app)
        self.btn_login.clicked.connect(self.do_login)
        self.login_card_layout.addWidget(self.btn_login, 0, Qt.AlignVCenter)

        layout.addWidget(self.card_google_login)

        # Row below login card: Mini status badge (left) + Remove account button (right)
        self.row_session_info = QHBoxLayout()
        self.row_session_info.setContentsMargins(4, 0, 4, 0)
        self.row_session_info.setSpacing(10)

        self.badge_session_status = QFrame()
        self.badge_session_status.setObjectName("BadgeSessionStatus")
        self.badge_session_status.setFixedHeight(28)
        badge_status_layout = QHBoxLayout(self.badge_session_status)
        badge_status_layout.setContentsMargins(10, 0, 12, 0)
        badge_status_layout.setSpacing(8)

        self.dot_session_status = QLabel()
        self.dot_session_status.setFixedSize(8, 8)
        self.dot_session_status.setStyleSheet("background-color: #ef4444; border-radius: 4px; border: none;")
        badge_status_layout.addWidget(self.dot_session_status, 0, Qt.AlignVCenter)

        self.lbl_session_status = QLabel(c.t("UI_INSTALL_NO_SESSION"))
        self.lbl_session_status.setStyleSheet("font-size: 11px; font-weight: bold; color: #ef4444; background: transparent; border: none;")
        badge_status_layout.addWidget(self.lbl_session_status, 0, Qt.AlignVCenter)

        self.row_session_info.addWidget(self.badge_session_status, 0, Qt.AlignVCenter)
        self.row_session_info.addStretch(1)

        self.btn_remove_account = QPushButton(c.t("UI_INSTALL_BTN_REMOVE_ACCOUNT"))
        self.btn_remove_account.setCursor(Qt.PointingHandCursor)
        self.btn_remove_account.setFixedHeight(28)
        self.btn_remove_account.setStyleSheet("""
            QPushButton {
                background-color: rgba(239, 68, 68, 0.12);
                color: #ef4444;
                border: 1px solid rgba(239, 68, 68, 0.35);
                border-radius: 14px;
                padding: 0 14px;
                font-size: 11px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: rgba(239, 68, 68, 0.25);
                border: 1px solid #ef4444;
                color: #ff6b6b;
            }
            QPushButton:pressed {
                background-color: rgba(239, 68, 68, 0.40);
            }
        """)
        self.btn_remove_account.clicked.connect(self.do_remove_account)
        self.row_session_info.addWidget(self.btn_remove_account, 0, Qt.AlignVCenter)

        layout.addLayout(self.row_session_info)

        # 2. Side-by-side Row: Arquitectura Card (Left) & Filtrar Versiones Card (Right)
        self.selectors_layout = QHBoxLayout()
        self.selectors_layout.setContentsMargins(0, 0, 0, 0)
        self.selectors_layout.setSpacing(12)

        self.card_arch = SleekCardSelector(c.t("UI_COMPAT_ARCH_LABEL"), "cpu_pixel.svg", ["x86_64", "x86"], default_value="x86_64", app=self.app)
        self.card_arch.setFixedHeight(64)
        self.card_arch.currentTextChanged.connect(self.load_versions)
        self.combo_arch = self.card_arch
        self.selectors_layout.addWidget(self.card_arch, 1)

        self.card_filter = SleekCardSelector(
            c.t("UI_LABEL_FILTER_VERSIONS").rstrip(":"),
            "filter_pixel.svg",
            [c.t("UI_FILTER_STABLE"), c.t("UI_FILTER_ALL"), c.t("UI_FILTER_BETA")],
            default_value=c.t("UI_FILTER_STABLE"),
            app=self.app
        )
        self.card_filter.setFixedHeight(64)
        self.card_filter.currentTextChanged.connect(self.apply_filter)
        self.combo_filter = self.card_filter
        self.selectors_layout.addWidget(self.card_filter, 1)

        layout.addLayout(self.selectors_layout)

        # 3. Full-width Version Selector Card with Searchable Dropdown Popup
        self.card_version = SleekVersionSelectorCard(app=self.app)
        self.card_version.setFixedHeight(72)
        self.card_version.currentIndexChanged.connect(self._on_version_selected)
        self.combo_versions = self.card_version
        layout.addWidget(self.card_version)

        # Watermark illustration of Steve with Diamond Ore (on the right)
        self.watermark = SteveWatermarkWidget(app=self.app)
        layout.addWidget(self.watermark, 1)

        # Progress Section Card
        self.card_progress = SleekProgressCard(app=self.app)
        self.card_progress.hide()
        layout.addWidget(self.card_progress)

        # Subtle hint divider: "──────── Sign in to continue ────────"
        self.box_login_hint = QWidget()
        box_hint_layout = QHBoxLayout(self.box_login_hint)
        box_hint_layout.setContentsMargins(8, 2, 8, 2)
        box_hint_layout.setSpacing(12)

        self.line_left = QFrame()
        self.line_left.setFrameShape(QFrame.HLine)
        self.line_left.setFrameShadow(QFrame.Plain)
        self.line_left.setFixedHeight(1)

        self.lbl_login_hint = QLabel(c.t("UI_INSTALL_LOGIN_HINT"))
        self.lbl_login_hint.setAlignment(Qt.AlignCenter)

        self.line_right = QFrame()
        self.line_right.setFrameShape(QFrame.HLine)
        self.line_right.setFrameShadow(QFrame.Plain)
        self.line_right.setFixedHeight(1)

        box_hint_layout.addWidget(self.line_left, 1)
        box_hint_layout.addWidget(self.lbl_login_hint, 0, Qt.AlignCenter)
        box_hint_layout.addWidget(self.line_right, 1)
        layout.addWidget(self.box_login_hint)

        self.btn_download = Tactile3DActionButton(text=c.t("UI_BUTTON_INSTALL_NOW"), app=self.app)
        self.btn_download.clicked.connect(self.start_download_flow)
        layout.addWidget(self.btn_download)

        # Apply theme-aware styling
        self.update_theme_styles()

        # Call this LAST to ensure btn_download exists
        self.update_session_status()

    def minimumSizeHint(self):
        return QSize(260, 320)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        w = self.width()
        if hasattr(self, "selectors_layout"):
            if w < 480:
                self.selectors_layout.setDirection(QBoxLayout.Direction.TopToBottom)
            else:
                self.selectors_layout.setDirection(QBoxLayout.Direction.LeftToRight)
        if hasattr(self, "login_card_layout") and hasattr(self, "badge_google"):
            if w < 440:
                self.login_card_layout.setDirection(QBoxLayout.Direction.TopToBottom)
                self.badge_google.hide()
            else:
                self.login_card_layout.setDirection(QBoxLayout.Direction.LeftToRight)
                self.badge_google.show()

    def do_remove_account(self):
        """Confirm and clear Google Play session from disk."""
        confirm = messagebox.askyesno(
            self,
            c.t("UI_INSTALL_REMOVE_ACCOUNT_TITLE"),
            c.t("UI_INSTALL_REMOVE_ACCOUNT_CONFIRM")
        )
        if confirm:
            if hasattr(self.app.logic, "remove_google_session"):
                self.app.logic.remove_google_session(self.app)
            self.update_session_status()

    def update_theme_styles(self):
        """Update Google Login Card and selector styling based on current theme."""
        is_dark = getattr(self.app, "is_dark_mode", True) if self.app else True
        accent = getattr(self.app, "current_accent_color", "#1f6aa5") if self.app else "#1f6aa5"
        if hasattr(self, "card_google_login"):
            self.card_google_login.setStyleSheet(f"""
                QFrame#GoogleLoginCard {{
                    background-color: {hex_to_rgba(accent, 0.15) if is_dark else hex_to_rgba(accent, 0.08)};
                    border: 1.5px solid {hex_to_rgba(accent, 0.45) if is_dark else hex_to_rgba(accent, 0.30)};
                    border-radius: 14px;
                }}
            """)
        if hasattr(self, "lbl_google_title"):
            self.lbl_google_title.setStyleSheet(
                f"font-size: 13px; font-weight: bold; color: {'#ffffff' if is_dark else '#18191c'}; background: transparent; border: none;"
            )
        if hasattr(self, "lbl_google_sub"):
            self.lbl_google_sub.setStyleSheet(
                f"font-size: 11px; color: {'#8ea3b0' if is_dark else '#4b5563'}; background: transparent; border: none;"
            )
        if hasattr(self, "btn_login"):
            self.btn_login.update()
        if hasattr(self, "card_arch"):
            self.card_arch.update_theme_styles()
        if hasattr(self, "card_filter"):
            self.card_filter.update_theme_styles()
        if hasattr(self, "card_version"):
            self.card_version.update_theme_styles()
        if hasattr(self, "watermark"):
            self.watermark.update()
        if hasattr(self, "card_progress"):
            self.card_progress.update_theme_styles()
        if hasattr(self, "line_left"):
            line_color = "rgba(255, 255, 255, 0.12)" if is_dark else "rgba(0, 0, 0, 0.12)"
            self.line_left.setStyleSheet(f"background-color: {line_color}; border: none;")
        if hasattr(self, "line_right"):
            line_color = "rgba(255, 255, 255, 0.12)" if is_dark else "rgba(0, 0, 0, 0.12)"
            self.line_right.setStyleSheet(f"background-color: {line_color}; border: none;")
        if hasattr(self, "lbl_login_hint"):
            text_color = "rgba(255, 255, 255, 0.45)" if is_dark else "rgba(0, 0, 0, 0.50)"
            self.lbl_login_hint.setStyleSheet(f"font-size: 11px; font-weight: 500; color: {text_color}; background: transparent; border: none;")

        if hasattr(self, "btn_download"):
            self.btn_download.update()
        self.update_session_status()

    def do_login(self):
        """Launch the Google login flow and monitor for session token."""
        # Avoid double-launch
        if getattr(self, "_login_proc", None) and hasattr(self._login_proc, "state") and self._login_proc.state() == QProcess.Running:
            return

        def _on_finished(code):
            self.update_session_status()

        if hasattr(self.app, "logic") and hasattr(self.app.logic, "launch_google_login"):
            self._login_proc = self.app.logic.launch_google_login(self.app, on_finished=_on_finished)
        elif hasattr(self.app, "logic") and hasattr(self.app.logic, "start_google_login_flow"):
            self._login_proc = self.app.logic.start_google_login_flow(self.app)

        if not hasattr(self, "_login_poll_timer") or not self._login_poll_timer:
            self._login_poll_timer = QTimer(self)
            self._login_poll_timer.setInterval(1000)
            self._login_poll_timer.timeout.connect(self._check_login_status)
        self._login_poll_timer.start()

    def _check_login_status(self):
        """Periodic poll to check if the user completed authentication in the browser."""
        def on_poll_auth(auth):
            if auth:
                if hasattr(self, "_login_poll_timer") and self._login_poll_timer.isActive():
                    self._login_poll_timer.stop()
                self.update_session_status()

        self._run_session_check(on_poll_auth)

    def update_session_status(self):
        """Update session status pill and button state (verification off-thread)."""
        logic = getattr(self.app, "logic", None) if self.app else None
        if logic and (hasattr(logic, "check_google_session") or hasattr(logic, "is_google_authenticated")):
            self._run_session_check(self._apply_session_status)
        else:
            self._apply_session_status(False)

    def _run_session_check(self, on_done):
        """Run session verification in a QThread.

        check_google_session() falls back to a gplayver subprocess (3 s
        timeout) when no token files exist — it froze the GUI thread when
        called from update_session_status/_check_login_status.
        """
        worker = getattr(self, "_session_worker", None)
        if worker and worker.isRunning():
            return
        self._session_worker = SessionCheckWorker(self.app)
        self._session_worker.done.connect(on_done)
        self._session_worker.finished.connect(
            lambda w=self._session_worker: self._clear_session_worker(w))
        self._session_worker.start()

    def _clear_session_worker(self, w):
        if getattr(self, "_session_worker", None) is w:
            self._session_worker = None

    def _apply_session_status(self, is_authenticated):
        try:
            raw_email = ""
            logic = getattr(self.app, "logic", None) if self.app else None
            if logic and is_authenticated:
                if hasattr(logic, "get_google_session_email"):
                    raw_email = logic.get_google_session_email(self.app) or ""
                elif hasattr(logic, "get_google_email"):
                    raw_email = logic.get_google_email(self.app) or ""

            is_dark = getattr(self.app, "is_dark_mode", True) if self.app else True

            if is_authenticated:
                masked = mask_google_email(raw_email)
                if hasattr(self, "btn_login"):
                    self.btn_login.setText(c.t("UI_INSTALL_BTN_SWITCH_ACCOUNT"))
                if hasattr(self, "lbl_session_status"):
                    self.lbl_session_status.setText(c.t("UI_INSTALL_LOGGED_IN", masked=masked))
                    self.lbl_session_status.setStyleSheet(
                        f"font-size: 11px; font-weight: bold; color: {'#2ed573' if is_dark else '#16a34a'}; background: transparent; border: none;"
                    )
                if hasattr(self, "dot_session_status"):
                    self.dot_session_status.setStyleSheet("background-color: #2ed573; border-radius: 4px; border: none;")
                if hasattr(self, "btn_remove_account"):
                    self.btn_remove_account.setVisible(True)
                if hasattr(self, "btn_download"):
                    if not self.btn_download.is_cancel_mode():
                        self.btn_download.setEnabled(True)
                if hasattr(self, "box_login_hint"):
                    self.box_login_hint.setVisible(False)
            else:
                if hasattr(self, "btn_login"):
                    self.btn_login.setText(c.t("UI_INSTALL_BTN_LOGIN"))
                if hasattr(self, "lbl_session_status"):
                    self.lbl_session_status.setText(c.t("UI_INSTALL_NO_SESSION"))
                    self.lbl_session_status.setStyleSheet(
                        f"font-size: 11px; font-weight: bold; color: {'#ef4444' if is_dark else '#dc2626'}; background: transparent; border: none;"
                    )
                if hasattr(self, "dot_session_status"):
                    self.dot_session_status.setStyleSheet("background-color: #ef4444; border-radius: 4px; border: none;")
                if hasattr(self, "btn_remove_account"):
                    self.btn_remove_account.setVisible(False)
                if hasattr(self, "btn_download"):
                    if not self.btn_download.is_cancel_mode():
                        self.btn_download.setEnabled(False)
                if hasattr(self, "box_login_hint"):
                    self.box_login_hint.setVisible(True)

            if hasattr(self, "btn_download"):
                self.btn_download.update()
        except Exception as e:
            logger.warning(f"Failed to update session status: {e}")

    def load_versions(self, arch):
        """Fetch available versions for the given architecture in a background thread."""
        # Stop any ongoing fetch
        if self.fetcher and self.fetcher.isRunning():
            self.fetcher.terminate()
            self.fetcher.wait()

        self.all_versions_data = []
        self.combo_versions.clear()
        self.combo_versions.addItem(c.t("UI_LABEL_SEARCHING"))
        self.combo_versions.setEnabled(False)

        self.fetcher = VersionFetcher(arch)
        self.fetcher.finished.connect(self.on_versions_loaded)
        self.fetcher.error.connect(self.on_versions_error)
        self.fetcher.start()

    def on_versions_loaded(self, data):
        """Handle successfully loaded version data and apply the current filter."""
        self.all_versions_data = data
        self.apply_filter()

    def on_versions_error(self, err):
        """Display an error message when version loading fails."""
        logger.error(f"Error loading versions: {err}")
        self.combo_versions.clear()
        self.combo_versions.addItem(c.t("UI_INSTALL_ERROR_LOAD_NET"))
        self.combo_versions.setEnabled(True)

    def _on_version_selected(self, index):
        """Warn the user as soon as a flagged version is picked from the combo,
        not only when the download button is pressed."""
        if index < 0:
            return
        version_data = self.combo_versions.itemData(index)
        if not version_data:
            return
        version_name = version_data[1]
        if version_name == "latest":
            return
        warning = self.dialog.get_warning_for_version(version_name)
        if not warning:
            return
        messagebox.showwarning(
            self,
            c.t("UI_INSTALL_COMPAT_WARN_TITLE"),
            c.t("UI_INSTALL_COMPAT_WARN_MSG", version=version_name, warning=warning)
        )

    def apply_filter(self, _text=None):
        """Filter the version list by stable/beta/all and populate the combo box."""
        self.combo_versions.clear()
        self.combo_versions.setEnabled(True)
        
        if not self.all_versions_data:
            return

        filter_type = self.combo_filter.currentText()

        # "Latest (auto)" — vcode=0 → app_logic omits -v so Google picks
        # whichever version is currently being offered. Most reliable path:
        self.combo_versions.addItem(c.t("UI_INSTALL_LATEST_AUTO"), (0, "latest"))

        # data is list of lists [[vcode, vname, isbeta], ...]
        # Reversed to show newest first
        for ver in reversed(self.all_versions_data):
            is_beta = len(ver) > 2 and bool(ver[2])

            if filter_type == c.t("UI_FILTER_STABLE") and is_beta:
                continue
            if filter_type == c.t("UI_FILTER_BETA") and not is_beta:
                continue

            # Clean semantic version without noisy internal code numbers
            display = f"Minecraft Bedrock v{ver[1]}"
            if is_beta:
                display += " [BETA]"
            self.combo_versions.addItem(display, (ver[0], ver[1])) # Store both code and name


    def start_download_flow(self):
        """Begin downloading and installing the selected Google Play version."""
        if self.btn_download.is_cancel_mode():
            self.card_progress.setStatus(c.t("UI_INSTALL_CANCELING_DOWNLOAD"))
            if hasattr(self.app, "logic") and hasattr(self.app.logic, "cancel_google_install"):
                self.app.logic.cancel_google_install(self.app)
            return

        version_data = self.combo_versions.currentData()
        if not version_data:
            logger.warning("start_download_flow: no version selected")
            return

        version_code, version_name = version_data
        arch = self.combo_arch.currentText()

        warning = self.dialog.get_warning_for_version(version_name)
        if warning:
            messagebox.showwarning(
                self,
                c.t("UI_INSTALL_COMPAT_WARN_TITLE"),
                c.t("UI_INSTALL_COMPAT_WARN_MSG", version=version_name, warning=warning)
            )

        # Instance name selection popup dialog
        name_dialog = SleekInstanceNameDialog(default_name=version_name, app=self.app, parent=self)
        if name_dialog.exec() != QDialog.Accepted:
            return
        instance_name = name_dialog.selected_name

        # Determine target mode/path
        mode_key = self.dialog.target_mode_val
        is_target_flatpak = (mode_key == c.MODE_INSTALL_FLATPAK)
        target_root = self.dialog.get_target_root()
        flatpak_id = self.dialog.entry_flatpak_id.text().strip() if is_target_flatpak else None

        logger.info(f"start_download_flow: vcode={version_code} vname={version_name} instance={instance_name} "
              f"arch={arch} mode={mode_key} target_root={target_root} flatpak_id={flatpak_id}")

        self.btn_download.set_cancel_mode(True)
        self.card_progress.setProgress(0)
        self.card_progress.setStatus(c.t("UI_STATUS_DOWNLOADING"))
        self.card_progress.show()

        # This will call logic to start gplaydl and then extraction
        self.app.logic.download_and_install_google(
            self.app, version_code, version_name, arch,
            target_root, is_target_flatpak, flatpak_id,
            progress_callback=self.update_progress,
            status_callback=self.card_progress.setStatus,
            finished_callback=self.on_finished,
            instance_name=instance_name
        )

    def update_progress(self, value):
        """Update the progress card to the given percentage value."""
        self.card_progress.setProgress(value)

    def on_finished(self, success, message):
        """Handle completion of the download and install process."""
        self.btn_download.set_cancel_mode(False)
        self.card_progress.hide()
        self.update_session_status()
        if success:
            messagebox.showinfo(self, c.t("UI_SUCCESS_TITLE"), message)
            self.dialog.accept()
        else:
            if not getattr(self.app, "_install_cancelled", False):
                messagebox.showerror(self, c.t("UI_ERROR_TITLE"), message)

    def retranslate_ui(self):
        if hasattr(self, "lbl_google_title"):
            self.lbl_google_title.setText(c.t("UI_INSTALL_GOOGLE_TITLE"))
        if hasattr(self, "lbl_google_sub"):
            self.lbl_google_sub.setText(c.t("UI_INSTALL_GOOGLE_SUB"))
        if hasattr(self, "btn_remove_account"):
            self.btn_remove_account.setText(c.t("UI_INSTALL_BTN_REMOVE_ACCOUNT"))
        if hasattr(self, "card_arch"):
            self.card_arch.setTitle(c.t("UI_COMPAT_ARCH_LABEL"))
        if hasattr(self, "card_filter"):
            self.card_filter.setTitle(c.t("UI_LABEL_FILTER_VERSIONS").rstrip(":"))
        if hasattr(self, "card_version") and hasattr(self.card_version, "retranslate_ui"):
            self.card_version.retranslate_ui()
        if hasattr(self, "lbl_login_hint"):
            self.lbl_login_hint.setText(c.t("UI_INSTALL_LOGIN_HINT"))
        if hasattr(self, "btn_download") and not self.btn_download.is_cancel_mode():
            self.btn_download.setText(c.t("UI_BUTTON_INSTALL_NOW"))
        self.update_session_status()
