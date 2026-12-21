from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel,
                             QPushButton, QFrame, QStackedWidget, QComboBox,
                             QCheckBox, QTextEdit, QTextBrowser, QGridLayout,
                             QWidget, QScrollArea)
from PySide6.QtCore import Qt
from src import constants as c
from src.core import language_manager
from src.utils.colors import hex_to_rgba
from src.utils.image_manager import ImageManager
from src.utils.logger import logger
from src.gui.custom_dialogs import _find_theme
from src.gui.dialog_theme import (
    StepProgressBar,
    build_dialog_palette,
    build_dialog_qss,
    contrast_text,
)
from src.gui.install_dialog import InstallDialog
import os
import re


class SetupWizard(QDialog):
    """Multi-step wizard for first-run setup including language, legal, and appearance."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(c.t("UI_SETUP_WIZARD_TITLE"))
        self.resize(820, 700)
        self.setMinimumSize(720, 620)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)
        self.setModal(True)

        self.app = parent
        self.current_step = 0
        self.total_steps = 7  # Lang, Legal, Migration, Style, Install, Changelog, Summary
        self._mode, _ = _find_theme(parent)
        self._palette = self._make_palette(self._mode)
        self._title_labels = []

        self.setup_ui()

    def _current_accent(self):
        return getattr(self.app, "current_accent_color", None) or c.THEME_COLOR_MAP.get(
            self.app.config.get(c.CONFIG_KEY_COLOR_THEME, "blue"), "#1f6aa5"
        )

    def _make_palette(self, mode):
        """Return the shared theme-aware palette for the wizard."""
        return build_dialog_palette(mode, self._current_accent())

    def setup_ui(self):
        """Build the full wizard UI with header, stacked pages, and footer buttons."""
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(0)

        # Header Area (title + step pill + segmented progress)
        self.header_frame = QFrame()
        self.header_frame.setObjectName("DialogHeader")
        h_layout = QVBoxLayout(self.header_frame)
        h_layout.setContentsMargins(28, 16, 28, 14)
        h_layout.setSpacing(10)

        top_row = QHBoxLayout()
        top_row.setSpacing(12)
        self.lbl_title = QLabel(c.t("UI_SETUP_WELCOME_TITLE"))
        self.lbl_title.setObjectName("DialogTitle")
        self._title_labels.append(self.lbl_title)
        top_row.addWidget(self.lbl_title)
        top_row.addStretch()

        self.lbl_step = QLabel(c.t("UI_SETUP_STEP", current=1, total=self.total_steps))
        self.lbl_step.setObjectName("StepPill")
        top_row.addWidget(self.lbl_step)
        h_layout.addLayout(top_row)

        self.step_progress = StepProgressBar(
            accent=self._palette["accent"],
            track=hex_to_rgba("#ffffff" if not self._palette["light"] else "#000000", 0.12),
        )
        self.step_progress.set_step(1, self.total_steps)
        h_layout.addWidget(self.step_progress)
        self.main_layout.addWidget(self.header_frame)

        # Content Area (Stacked Widget)
        self.stack = QStackedWidget()
        self.main_layout.addWidget(self.stack, 1)

        self.create_lang_step()          # 0
        self.create_legal_step()         # 1
        self.create_migration_step()     # 2
        self.create_style_step()         # 3
        self.create_install_step()       # 4
        self.create_changelog_step()     # 5
        self.create_summary_step()       # 6

        # Footer Area (Buttons)
        self.footer_frame = QFrame()
        self.footer_frame.setObjectName("DialogFooter")
        self.footer_frame.setFixedHeight(80)
        f_layout = QHBoxLayout(self.footer_frame)
        f_layout.setContentsMargins(28, 0, 28, 0)
        f_layout.setSpacing(12)

        self.btn_back = QPushButton(c.t("UI_BUTTON_BACK"))
        self.btn_back.setObjectName("SecondaryButton")
        self.btn_back.setMinimumSize(132, 40)
        self.btn_back.setCursor(Qt.PointingHandCursor)
        self.btn_back.setEnabled(False)
        self.btn_back.clicked.connect(self.prev_step)
        f_layout.addWidget(self.btn_back)

        f_layout.addStretch()

        self.btn_next = QPushButton(c.t("UI_BUTTON_NEXT"))
        self.btn_next.setObjectName("ActionButton")
        self.btn_next.setMinimumSize(140, 40)
        self.btn_next.setCursor(Qt.PointingHandCursor)
        self.btn_next.clicked.connect(self.next_step)
        f_layout.addWidget(self.btn_next)

        self.main_layout.addWidget(self.footer_frame)

        self.apply_styles()
        self.update_buttons()

    def _page(self, margins=(32, 26, 32, 26), spacing=16):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(*margins)
        layout.setSpacing(spacing)
        return page, layout

    def _card(self, spacing=12, margins=(18, 16, 18, 16)):
        card = QFrame()
        card.setObjectName("DialogCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(*margins)
        layout.setSpacing(spacing)
        return card, layout

    def _hero_icon(self, glyph, size=68):
        badge = QLabel(glyph)
        badge.setObjectName("IconBadge")
        badge.setFixedSize(size, size)
        badge.setAlignment(Qt.AlignCenter)
        badge.setStyleSheet(f"font-size: {int(size * 0.46)}px;")
        return badge

    def create_lang_step(self):
        """Create the language selection wizard page."""
        page, l = self._page(margins=(40, 30, 40, 30), spacing=14)
        l.addStretch(1)

        icon_lbl = QLabel()
        icon_lbl.setPixmap(ImageManager.get_image("icon.png", size=(88, 88)))
        icon_lbl.setAlignment(Qt.AlignCenter)
        l.addWidget(icon_lbl)

        self.lbl_lang_title = QLabel(c.t("UI_SETUP_LANG_TITLE"))
        self.lbl_lang_title.setObjectName("HeroTitle")
        self._title_labels.append(self.lbl_lang_title)
        self.lbl_lang_title.setAlignment(Qt.AlignCenter)
        l.addWidget(self.lbl_lang_title)

        self.lbl_lang_sub = QLabel(c.t("UI_SETUP_WELCOME_SUB"))
        self.lbl_lang_sub.setObjectName("PageSubtitle")
        self.lbl_lang_sub.setWordWrap(True)
        self.lbl_lang_sub.setAlignment(Qt.AlignCenter)
        l.addWidget(self.lbl_lang_sub)

        l.addSpacing(8)

        self.combo_lang = QComboBox()
        langs = language_manager.get_available_languages()
        self.combo_lang.addItems(list(langs.values()))
        self.combo_lang.setFixedHeight(40)
        self.combo_lang.setMinimumWidth(300)
        self.combo_lang.setMaximumWidth(380)
        self.combo_lang.setCursor(Qt.PointingHandCursor)

        curr_lang = self.app.config.get(c.CONFIG_KEY_LANGUAGE, "en")
        self.combo_lang.setCurrentText(langs.get(curr_lang, "English"))
        self.combo_lang.currentTextChanged.connect(self.on_lang_change)

        l.addWidget(self.combo_lang, 0, Qt.AlignHCenter)
        l.addStretch(1)

        self.stack.addWidget(page)

    def create_legal_step(self):
        """Create the legal terms acceptance wizard page."""
        page, l = self._page(margins=(32, 24, 32, 24), spacing=12)

        self.lbl_legal_title = QLabel(c.t("UI_SETUP_LEGAL_TITLE"))
        self.lbl_legal_title.setObjectName("PageTitle")
        self._title_labels.append(self.lbl_legal_title)
        l.addWidget(self.lbl_legal_title)

        self.txt_legal = QTextEdit()
        self.txt_legal.setObjectName("DocumentView")
        self.txt_legal.setPlainText(getattr(c, "LEGAL_TEXT", ""))
        self.txt_legal.setReadOnly(True)
        l.addWidget(self.txt_legal, 1)

        self.cb_accept = QCheckBox(c.t("UI_SETUP_LEGAL_CHECK"))
        self.cb_accept.stateChanged.connect(self.validate_next)
        l.addWidget(self.cb_accept)

        self.stack.addWidget(page)

    def create_migration_step(self):
        """Create the migration tool wizard page."""
        page, l = self._page(margins=(40, 30, 40, 30), spacing=14)
        l.addStretch(1)

        l.addWidget(self._hero_icon("🚀"), 0, Qt.AlignHCenter)

        self.lbl_mig_title = QLabel(c.t("UI_SETUP_MIGRATION_TITLE"))
        self.lbl_mig_title.setObjectName("HeroTitle")
        self._title_labels.append(self.lbl_mig_title)
        self.lbl_mig_title.setAlignment(Qt.AlignCenter)
        l.addWidget(self.lbl_mig_title)

        self.lbl_mig_sub = QLabel(c.t("UI_SETUP_MIGRATION_SUB"))
        self.lbl_mig_sub.setObjectName("PageSubtitle")
        self.lbl_mig_sub.setWordWrap(True)
        self.lbl_mig_sub.setAlignment(Qt.AlignCenter)
        l.addWidget(self.lbl_mig_sub)

        l.addSpacing(10)

        self.btn_open_mig = QPushButton(f"🚀 {c.t('UI_BUTTON_OPEN_MIGRATION')}")
        self.btn_open_mig.setObjectName("ActionButton")
        self.btn_open_mig.setFixedHeight(54)
        self.btn_open_mig.setMaximumWidth(420)
        self.btn_open_mig.setCursor(Qt.PointingHandCursor)
        self.btn_open_mig.clicked.connect(lambda: self.app.open_migration_tool())
        l.addWidget(self.btn_open_mig, 0, Qt.AlignHCenter)

        l.addStretch(1)
        self.stack.addWidget(page)

    def create_style_step(self):
        """Create the appearance and theme customization wizard page."""
        page, l = self._page(margins=(32, 24, 32, 24), spacing=14)

        self.lbl_style_title = QLabel(c.t("UI_SETUP_APPEARANCE_TITLE"))
        self.lbl_style_title.setObjectName("PageTitle")
        self._title_labels.append(self.lbl_style_title)
        l.addWidget(self.lbl_style_title)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll_content = QWidget()
        scroll_content.setAutoFillBackground(False)
        content_layout = QVBoxLayout(scroll_content)
        content_layout.setContentsMargins(0, 0, 4, 0)
        content_layout.setSpacing(14)

        # Appearance mode card
        mode_card, mode_layout = self._card()
        self.lbl_app_mode = QLabel(c.t("UI_LABEL_APPEARANCE_MODE"))
        self.lbl_app_mode.setObjectName("CardTitle")
        mode_row = QHBoxLayout()
        mode_row.setSpacing(12)
        mode_row.addWidget(self.lbl_app_mode)
        mode_row.addStretch()
        self.combo_mode = QComboBox()
        self.combo_mode.setMinimumWidth(190)
        self.combo_mode.addItems(list(c.t("UI_APPEARANCE_MODES").values()))
        self.combo_mode.setCurrentText(
            c.t("UI_APPEARANCE_MODES").get(self.app.config.get(c.CONFIG_KEY_APPEARANCE, "Dark"))
        )
        self.combo_mode.currentTextChanged.connect(self.on_appearance_change)
        mode_row.addWidget(self.combo_mode)
        mode_layout.addLayout(mode_row)

        self.lbl_restart_note = QLabel(c.t("UI_SETUP_RESTART_NOTE"))
        self.lbl_restart_note.setObjectName("MutedLabel")
        self.lbl_restart_note.setWordWrap(True)
        mode_layout.addWidget(self.lbl_restart_note)
        content_layout.addWidget(mode_card)

        # Theme gallery card
        theme_card, theme_layout = self._card()
        self.lbl_app_color = QLabel(c.t("UI_LABEL_COLOR_THEME"))
        self.lbl_app_color.setObjectName("CardTitle")
        theme_layout.addWidget(self.lbl_app_color)

        grid = QGridLayout()
        grid.setContentsMargins(0, 4, 0, 0)
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(12)
        self.theme_btns = []
        themes = c.t("UI_COLOR_THEMES")
        current_theme = self.app.config.get(c.CONFIG_KEY_COLOR_THEME)
        for i, theme in enumerate(themes):
            btn = QPushButton()
            btn.setCheckable(True)
            btn.setFixedSize(46, 46)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setToolTip(c.t("UI_THEME_NAMES").get(theme, theme.capitalize()))
            btn.setAccessibleName(c.t("UI_THEME_NAMES").get(theme, theme.capitalize()))
            btn.clicked.connect(lambda checked, t=theme: self.on_theme_selected(t))
            grid.addWidget(btn, i // 6, i % 6)
            self.theme_btns.append((btn, theme))
        theme_layout.addLayout(grid)
        content_layout.addWidget(theme_card)

        # Version list style card
        list_card, list_layout = self._card()
        self.lbl_list_style = QLabel(c.t("UI_LABEL_VERSION_LIST_STYLE"))
        self.lbl_list_style.setObjectName("CardTitle")
        list_layout.addWidget(self.lbl_list_style)
        self.combo_list_style = QComboBox()
        curr_style = self.app.config.get(c.CONFIG_KEY_VERSION_LIST_STYLE, c.STYLE_LIST)
        self.combo_list_style.addItems(list(c.t("UI_LIST_STYLES").values()))
        self.combo_list_style.setCurrentText(c.t("UI_LIST_STYLES").get(curr_style, c.STYLE_LIST))
        list_layout.addWidget(self.combo_list_style)
        content_layout.addWidget(list_card)

        content_layout.addStretch(1)
        scroll.setWidget(scroll_content)
        l.addWidget(scroll, 1)
        self._paint_theme_buttons(current_theme)

        self.stack.addWidget(page)

    def create_install_step(self):
        """Create the initial APK installation wizard page."""
        page, l = self._page(margins=(40, 30, 40, 30), spacing=14)
        l.addStretch(1)

        l.addWidget(self._hero_icon("📥"), 0, Qt.AlignHCenter)

        self.lbl_inst_title = QLabel(c.t("UI_SETUP_INSTALL_TITLE"))
        self.lbl_inst_title.setObjectName("HeroTitle")
        self._title_labels.append(self.lbl_inst_title)
        self.lbl_inst_title.setAlignment(Qt.AlignCenter)
        l.addWidget(self.lbl_inst_title)

        self.lbl_inst_sub = QLabel(c.t("UI_SETUP_INSTALL_SUB"))
        self.lbl_inst_sub.setObjectName("PageSubtitle")
        self.lbl_inst_sub.setWordWrap(True)
        self.lbl_inst_sub.setAlignment(Qt.AlignCenter)
        l.addWidget(self.lbl_inst_sub)

        l.addSpacing(10)

        self.btn_install_wiz = QPushButton(f"📥 {c.t('UI_BUTTON_INSTALL_APK')}")
        self.btn_install_wiz.setObjectName("ActionButton")
        self.btn_install_wiz.setFixedHeight(56)
        self.btn_install_wiz.setMaximumWidth(420)
        self.btn_install_wiz.setCursor(Qt.PointingHandCursor)
        self.btn_install_wiz.clicked.connect(self._open_install_dialog)
        l.addWidget(self.btn_install_wiz, 0, Qt.AlignHCenter)

        l.addStretch(1)
        self.stack.addWidget(page)

    def create_changelog_step(self):
        """Create the changelog display wizard page."""
        page, l = self._page(margins=(32, 24, 32, 24), spacing=12)

        self.lbl_ch_title = QLabel(c.t("UI_SETUP_CHANGELOG_TITLE"))
        self.lbl_ch_title.setObjectName("PageTitle")
        self._title_labels.append(self.lbl_ch_title)
        l.addWidget(self.lbl_ch_title)

        self.txt_changelog = QTextBrowser()
        self.txt_changelog.setObjectName("DocumentView")
        self.txt_changelog.setReadOnly(True)
        self.txt_changelog.setFrameShape(QFrame.NoFrame)
        from src.utils.resource_path import resource_path
        try:
            path = resource_path("Docs/Changelog.md")
            if not os.path.exists(path):
                path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "Docs/Changelog.md")
            with open(path, "r", encoding="utf-8") as f:
                content = f.read()
        except Exception as e:
            logger.warning(f"Could not load changelog: {e}")
            content = "Error loading changelog."

        self.txt_changelog.setMarkdown(self._changelog_markdown(content))
        l.addWidget(self.txt_changelog, 1)

        self.stack.addWidget(page)

    def create_summary_step(self):
        """Create the final summary wizard page with finish instructions."""
        page, l = self._page(margins=(32, 24, 32, 24), spacing=14)

        head = QHBoxLayout()
        head.setSpacing(14)
        icon_lbl = QLabel()
        icon_lbl.setPixmap(ImageManager.get_image("icon.png", size=(56, 56)))
        head.addWidget(icon_lbl)
        self.lbl_sum_title = QLabel(c.t("UI_SETUP_FINISH_TITLE"))
        self.lbl_sum_title.setObjectName("HeroTitle")
        self._title_labels.append(self.lbl_sum_title)
        head.addWidget(self.lbl_sum_title)
        head.addStretch()
        l.addLayout(head)

        self.txt_sum_sub = QTextBrowser()
        self.txt_sum_sub.setObjectName("DocumentView")
        self.txt_sum_sub.setReadOnly(True)
        self.txt_sum_sub.setFrameShape(QFrame.NoFrame)
        self.txt_sum_sub.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.txt_sum_sub.setMinimumHeight(190)
        self.txt_sum_sub.setMarkdown(self._summary_markdown())
        l.addWidget(self.txt_sum_sub, 1)

        self.stack.addWidget(page)

    def _summary_markdown(self):
        """Markdown for the summary step without raw HTML tags.

        ``QTextBrowser.setMarkdown`` stops rendering at an unsupported inline
        tag such as ``<br>``, which used to leave the whole summary blank.
        """
        text = c.t("UI_SETUP_FINISH_SUB")
        return re.sub(r"<br\s*/?>", "\n", text, flags=re.IGNORECASE)

    def _changelog_markdown(self, content):
        """Keep the current version's section when the changelog has it."""
        version = str(c.VERSION_LAUNCHER)
        pattern = re.compile(
            r"^## \[" + re.escape(version) + r"\].*?(?=^## \[|\Z)",
            re.MULTILINE | re.DOTALL,
        )
        match = pattern.search(content)
        return match.group(0).strip() if match else content

    def _refresh_combo_texts(self):
        """Reload localized combo entries without changing the stored keys."""
        for combo, key_map, config_key, fallback in (
            (self.combo_mode, "UI_APPEARANCE_MODES", c.CONFIG_KEY_APPEARANCE, "Dark"),
            (self.combo_list_style, "UI_LIST_STYLES", c.CONFIG_KEY_VERSION_LIST_STYLE, c.STYLE_LIST),
        ):
            current = self.app.config.get(config_key, fallback)
            combo.blockSignals(True)
            combo.clear()
            combo.addItems(list(c.t(key_map).values()))
            combo.setCurrentText(c.t(key_map).get(current, combo.itemText(0)))
            combo.blockSignals(False)

    def _open_install_dialog(self):
        """Open the installer as a modal dialog on top of the wizard."""
        InstallDialog(self.app, dialog_parent=self).exec()

    def on_lang_change(self, display_name):
        """Handle language selection change and refresh all UI strings."""
        langs = language_manager.get_available_languages()
        lang_code = next((k for k, v in langs.items() if v == display_name), "en")
        self.app.config[c.CONFIG_KEY_LANGUAGE] = lang_code
        self.app.config_manager.save_config()

        language_manager.load_language(lang_code)
        self.refresh_all_strings()

    def on_appearance_change(self, display_name):
        """Handle appearance mode change and apply the new theme."""
        mode_key = next((k for k, v in c.t("UI_APPEARANCE_MODES").items() if v == display_name), "Dark")
        self._mode = mode_key
        self.app.config_manager.set(c.CONFIG_KEY_APPEARANCE, mode_key)
        self.app.apply_theme_settings()
        self.apply_styles()

    def on_theme_selected(self, theme_key):
        """Handle color theme selection and update the UI accent colors."""
        self.app.config_manager.set(c.CONFIG_KEY_COLOR_THEME, theme_key)
        self.app.apply_theme_settings()
        # The wizard has its own stylesheet (buttons, titles) built from the
        # accent, so it must be re-applied after the app accent changes.
        self.apply_styles()

    def _paint_theme_buttons(self, current):
        """Paint the color gallery, marking ``current`` as the selected theme."""
        if not getattr(self, "theme_btns", None):
            return
        for btn, key in self.theme_btns:
            color = c.THEME_COLOR_MAP.get(key, "#1f6aa5")
            border_c = self._palette["border"]
            selected = key == current
            border_w = 3 if selected else 2
            btn.setText("✓" if selected else "")
            btn.setStyleSheet(
                f"QPushButton {{ background-color: {color}; color: {contrast_text(color)}; "
                f"border-radius: 23px; border: {border_w}px solid {border_c}; "
                f"font-size: 16px; font-weight: 800; padding: 0; }}"
                f"QPushButton:hover {{ border-color: {self._palette['accent']}; }}"
            )

    def refresh_theme_gallery_styles(self):
        """Re-stylize the color theme gallery buttons for the current appearance mode."""
        self._paint_theme_buttons(self.app.config.get(c.CONFIG_KEY_COLOR_THEME))

    def refresh_all_strings(self):
        """Reload all UI text labels to reflect the currently selected language."""
        self.setWindowTitle(c.t("UI_SETUP_WIZARD_TITLE"))
        self.lbl_step.setText(c.t("UI_SETUP_STEP", current=self.current_step + 1, total=self.total_steps))
        self.btn_back.setText(c.t("UI_BUTTON_BACK"))
        self.btn_next.setText(c.t("UI_BUTTON_FINISH") if self.current_step == self.total_steps - 1 else c.t("UI_BUTTON_NEXT"))
        if self.current_step == 4:
            self.btn_next.setText(c.t("UI_BUTTON_SKIP"))

        # Labels
        self.lbl_lang_title.setText(c.t("UI_SETUP_LANG_TITLE"))
        self.lbl_lang_sub.setText(c.t("UI_SETUP_WELCOME_SUB"))
        self.lbl_legal_title.setText(c.t("UI_SETUP_LEGAL_TITLE"))
        self.cb_accept.setText(c.t("UI_SETUP_LEGAL_CHECK"))
        self.lbl_mig_title.setText(c.t("UI_SETUP_MIGRATION_TITLE"))
        self.lbl_mig_sub.setText(c.t("UI_SETUP_MIGRATION_SUB"))
        self.btn_open_mig.setText(f"🚀 {c.t('UI_BUTTON_OPEN_MIGRATION')}")
        self.lbl_style_title.setText(c.t("UI_SETUP_APPEARANCE_TITLE"))
        self.lbl_app_mode.setText(c.t("UI_LABEL_APPEARANCE_MODE"))
        self.lbl_restart_note.setText(c.t("UI_SETUP_RESTART_NOTE"))
        self.lbl_app_color.setText(c.t("UI_LABEL_COLOR_THEME"))
        self.lbl_list_style.setText(c.t("UI_LABEL_VERSION_LIST_STYLE"))
        self.lbl_inst_title.setText(c.t("UI_SETUP_INSTALL_TITLE"))
        self.lbl_inst_sub.setText(c.t("UI_SETUP_INSTALL_SUB"))
        self.lbl_ch_title.setText(c.t("UI_SETUP_CHANGELOG_TITLE"))
        self.lbl_sum_title.setText(c.t("UI_SETUP_FINISH_TITLE"))
        self._refresh_combo_texts()
        if hasattr(self, "txt_sum_sub"):
            self.txt_sum_sub.setMarkdown(self._summary_markdown())
        for btn, key in getattr(self, "theme_btns", []):
            label = c.t("UI_THEME_NAMES").get(key, key.capitalize())
            btn.setToolTip(label)
            btn.setAccessibleName(label)

        self.btn_install_wiz.setText(f"📥 {c.t('UI_BUTTON_INSTALL_APK')}")
        self.lbl_title.setText(c.t("UI_SETUP_WIZARD_TITLE") if self.current_step > 0 else c.t("UI_SETUP_WELCOME_TITLE"))

    def next_step(self):
        """Advance to the next wizard step or save and close on the final step."""
        if self.current_step < self.total_steps - 1:
            self.current_step += 1
            self.stack.setCurrentIndex(self.current_step)
            self.update_buttons()
        else:
            self.save_final_config()
            self.accept()

    def prev_step(self):
        """Go back to the previous wizard step."""
        if self.current_step > 0:
            self.current_step -= 1
            self.stack.setCurrentIndex(self.current_step)
            self.update_buttons()

    def update_buttons(self):
        """Update the back/next button text and enabled state for the current step."""
        self.btn_back.setEnabled(self.current_step > 0)

        # Logic for Skip button in step 4
        if self.current_step == 4:
            self.btn_next.setText(c.t("UI_BUTTON_SKIP"))
        elif self.current_step == self.total_steps - 1:
            self.btn_next.setText(c.t("UI_BUTTON_FINISH"))
        else:
            self.btn_next.setText(c.t("UI_BUTTON_NEXT"))

        self.lbl_title.setText(c.t("UI_SETUP_WIZARD_TITLE") if self.current_step > 0 else c.t("UI_SETUP_WELCOME_TITLE"))
        self.lbl_step.setText(c.t("UI_SETUP_STEP", current=self.current_step + 1, total=self.total_steps))
        if hasattr(self, "step_progress"):
            self.step_progress.set_step(self.current_step + 1, self.total_steps)
        self.validate_next()

    def validate_next(self):
        """Enable or disable the next button based on the current step's validation rules."""
        if self.current_step == 1:  # Legal step
            self.btn_next.setEnabled(self.cb_accept.isChecked())
        else:
            self.btn_next.setEnabled(True)

    def save_final_config(self):
        """Persist the final configuration values to the config file."""
        style_disp = self.combo_list_style.currentText()
        style_key = next((k for k, v in c.t("UI_LIST_STYLES").items() if v == style_disp), c.STYLE_LIST)
        self.app.config[c.CONFIG_KEY_VERSION_LIST_STYLE] = style_key
        self.app.config[c.CONFIG_KEY_ACCEPTED_TERMS] = True
        self.app.config[c.CONFIG_KEY_VERSION] = c.VERSION_LAUNCHER
        self.app.config_manager.save_config()
        from src.core.install_ops import refresh_version_list
        refresh_version_list(self.app)

    def apply_styles(self):
        """Apply theme-aware stylesheets to all wizard components."""
        self._palette = self._make_palette(self._mode)
        p = self._palette

        if hasattr(self, "step_progress"):
            track = hex_to_rgba("#ffffff" if not p["light"] else "#000000", 0.12)
            self.step_progress.set_colors(p["accent"], track)
        self._paint_theme_buttons(self.app.config.get(c.CONFIG_KEY_COLOR_THEME))

        # Fresh stylesheet (not appended: applying on every appearance/theme
        # change used to grow the QSS string and force duplicate re-polishes).
        self.setStyleSheet(build_dialog_qss(p))
