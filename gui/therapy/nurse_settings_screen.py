# gui/therapy/nurse_settings_screen.py
"""Pantalla de Ajustes de enfermería (sin clave, sin tema)."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from gui.theme_manager import ThemeManager


class NurseSettingsScreen(QWidget):
    """Pantalla de ajustes accesible desde Diálisis sin contraseña."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.parent_window = parent
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self._setup_ui()

        tm = ThemeManager.instance()
        tm.theme_changed.connect(self.apply_theme_styles)
        self.apply_theme_styles(tm.current_theme_name)

    def _setup_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(36, 24, 36, 24)
        main_layout.setSpacing(18)

        header_row = QHBoxLayout()
        self.title_label = QLabel("AJUSTES")
        self.title_label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        header_row.addWidget(self.title_label)
        header_row.addStretch()

        self.btn_close = QPushButton("Cerrar")
        self.btn_close.setFixedSize(160, 48)
        if self.parent_window and hasattr(self.parent_window, "show_dialysis_screen"):
            self.btn_close.clicked.connect(self.parent_window.show_dialysis_screen)
        header_row.addWidget(self.btn_close)
        main_layout.addLayout(header_row)

        self.buttons_frame = QFrame()
        self.buttons_frame.setObjectName("card")
        buttons_layout = QGridLayout(self.buttons_frame)
        buttons_layout.setSpacing(20)
        buttons_layout.setContentsMargins(28, 28, 28, 28)

        self.btn_variables_monitor = QPushButton("Monitor de variables")
        self.btn_variables_monitor.setMinimumSize(260, 140)
        self.btn_variables_monitor.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        if self.parent_window and hasattr(self.parent_window, "show_real_time_var_screen"):
            self.btn_variables_monitor.clicked.connect(self.parent_window.show_real_time_var_screen)

        buttons_layout.addWidget(self.btn_variables_monitor, 0, 0, Qt.AlignLeft | Qt.AlignTop)
        buttons_layout.setColumnStretch(1, 1)
        buttons_layout.setRowStretch(1, 1)

        main_layout.addWidget(self.buttons_frame, 1)

    def apply_theme_styles(self, theme_name: str | None = None):
        tokens = ThemeManager.get_tokens(theme_name)
        is_mono = bool(tokens.get("monochrome", False))

        self.setStyleSheet(f"NurseSettingsScreen {{ background-color: {tokens['bg_main']}; }}")
        self.title_label.setStyleSheet(
            f"font-size: 26px; font-weight: bold; color: {tokens['text_primary']}; background: transparent;"
        )
        self.buttons_frame.setStyleSheet(
            f"QFrame#card {{ background-color: {tokens['bg_card']}; "
            f"border: 2px solid {tokens['border_card']}; border-radius: 16px; }}"
        )

        btn_bg = tokens["bg_card_alt"] if is_mono else tokens["nav_btn_bg"]
        btn_fg = tokens["text_primary"] if is_mono else "#ffffff"
        btn_border = f"2px solid {tokens['border_strong']}" if is_mono else "none"
        self.btn_variables_monitor.setStyleSheet(
            f"QPushButton {{ background-color: {btn_bg}; color: {btn_fg}; "
            f"border: {btn_border}; border-radius: 14px; font-size: 22px; font-weight: bold; padding: 16px; }}"
            f"QPushButton:hover {{ background-color: {tokens['primary_hover']}; }}"
            f"QPushButton:pressed {{ background-color: {tokens['primary_pressed']}; }}"
        )
        self.btn_close.setStyleSheet(
            f"QPushButton {{ background-color: {btn_bg}; color: {btn_fg}; "
            f"border: {btn_border}; border-radius: 10px; font-size: 18px; font-weight: bold; }}"
            f"QPushButton:hover {{ background-color: {tokens['primary_hover']}; }}"
        )
