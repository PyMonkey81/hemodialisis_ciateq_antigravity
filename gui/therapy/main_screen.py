# gui/therapy/main_screen.py
# Home / Welcome screen displayed at startup (stacked index 0)

"""
Pantalla de inicio / bienvenida de la interfaz HMI modernizada y compatible con temas.
"""

from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton, QSizePolicy
from PySide6.QtCore import Qt, Signal
import json
import logging
from _version import __version__
from core.state_manager import GemmaState
from gui.components.floating_message import FloatingMessage
from gui.components.numpad_modal import NumpadDialog
from gui.theme_manager import ThemeManager
from utilities.platform_runtime import get_runtime_data_path

logger = logging.getLogger(__name__)

_TERAPIA_ALLOWED_GEMMA = frozenset({
    GemmaState.A1,
    GemmaState.A2,
    GemmaState.A3,
    GemmaState.A4,
    GemmaState.A5,
    GemmaState.A6,
    GemmaState.PZ,
    GemmaState.F2,
    GemmaState.F4,
})

_SERVICE_SHUTDOWN_ALLOWED_GEMMA = frozenset({
    GemmaState.A1,
    GemmaState.A4,
    GemmaState.A6,
    GemmaState.PZ,
    GemmaState.F4,
})


class MainScreen(QWidget):
    """
    Widget principal de bienvenida de la máquina de hemodiálisis.
    """

    service_access_granted = Signal()
    dialysis_requested = Signal()
    shutdown_requested = Signal()

    def __init__(self):
        super().__init__()
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setup_ui()

        tm = ThemeManager.instance()
        tm.theme_changed.connect(self.apply_theme_styles)
        self.apply_theme_styles(tm.current_theme_name)
        self.update_gemma_state(GemmaState.A1)

    def setup_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(60, 40, 60, 40)
        main_layout.addStretch(1)

        # Tarjeta central hero
        self.hero_card = QFrame()
        self.hero_card.setMaximumWidth(1200)
        hero_layout = QVBoxLayout(self.hero_card)
        hero_layout.setContentsMargins(60, 50, 60, 50)
        hero_layout.setSpacing(16)

        # Badge superior institucional
        self.badge_label = QLabel("TECNOLOGÍA MÉDICA • CIATEQ A.C.")
        self.badge_label.setAlignment(Qt.AlignCenter)
        hero_layout.addWidget(self.badge_label, alignment=Qt.AlignCenter)

        # Título principal
        self.title_label = QLabel("SISTEMA DE HEMODIÁLISIS")
        self.title_label.setAlignment(Qt.AlignCenter)
        hero_layout.addWidget(self.title_label)

        # Subtítulo / Marca
        self.subtitle_label = QLabel("Yeztli")
        self.subtitle_label.setAlignment(Qt.AlignCenter)
        hero_layout.addWidget(self.subtitle_label)

        # Separador decorativo
        self.divider = QFrame()
        self.divider.setFixedHeight(3)
        self.divider.setFixedWidth(260)
        hero_layout.addWidget(self.divider, alignment=Qt.AlignCenter)

        hero_layout.addSpacing(16)

        # Tarjetas de metadatos inferiores
        meta_row = QHBoxLayout()
        meta_row.setSpacing(24)

        self.dev_card = QFrame()
        dev_layout = QVBoxLayout(self.dev_card)
        dev_layout.setContentsMargins(24, 18, 24, 18)
        self.lbl_dev_caption = QLabel("DESARROLLADO POR")
        self.lbl_dev_caption.setAlignment(Qt.AlignCenter)
        self.lbl_dev_val = QLabel("CIATEQ A.C.")
        self.lbl_dev_val.setAlignment(Qt.AlignCenter)
        dev_layout.addWidget(self.lbl_dev_caption)
        dev_layout.addWidget(self.lbl_dev_val)

        self.ver_card = QFrame()
        ver_layout = QVBoxLayout(self.ver_card)
        ver_layout.setContentsMargins(24, 18, 24, 18)
        self.lbl_ver_caption = QLabel("VERSIÓN DE SOFTWARE")
        self.lbl_ver_caption.setAlignment(Qt.AlignCenter)
        self.lbl_ver_val = QLabel(f"v{__version__}")
        self.lbl_ver_val.setAlignment(Qt.AlignCenter)
        ver_layout.addWidget(self.lbl_ver_caption)
        ver_layout.addWidget(self.lbl_ver_val)

        self.mode_card = QFrame()
        mode_layout = QVBoxLayout(self.mode_card)
        mode_layout.setContentsMargins(24, 18, 24, 18)
        self.lbl_mode_caption = QLabel("MODALIDADES CLÍNICAS")
        self.lbl_mode_caption.setAlignment(Qt.AlignCenter)
        self.lbl_mode_val = QLabel("HD • HDF • UF")
        self.lbl_mode_val.setAlignment(Qt.AlignCenter)
        mode_layout.addWidget(self.lbl_mode_caption)
        mode_layout.addWidget(self.lbl_mode_val)

        meta_row.addWidget(self.dev_card)
        meta_row.addWidget(self.ver_card)
        meta_row.addWidget(self.mode_card)
        hero_layout.addLayout(meta_row)

        main_layout.addWidget(self.hero_card, alignment=Qt.AlignCenter)
        main_layout.addSpacing(24)

        # Tarjeta inferior centrada con acciones principales
        self.actions_card = QFrame()
        actions_layout = QHBoxLayout(self.actions_card)
        actions_layout.setContentsMargins(28, 20, 28, 20)
        actions_layout.setSpacing(24)

        self.btn_therapy = QPushButton("Terapia")
        self.btn_therapy.setFixedSize(240, 82)
        self.btn_therapy.clicked.connect(self.dialysis_requested.emit)

        self.btn_service = QPushButton("Servicio")
        self.btn_service.setFixedSize(240, 82)
        self.btn_service.clicked.connect(self._on_service_clicked)

        self.btn_shutdown = QPushButton("Apagar")
        self.btn_shutdown.setFixedSize(240, 82)
        self.btn_shutdown.clicked.connect(self.shutdown_requested.emit)

        actions_layout.addWidget(self.btn_therapy)
        actions_layout.addWidget(self.btn_service)
        actions_layout.addWidget(self.btn_shutdown)

        main_layout.addWidget(self.actions_card, alignment=Qt.AlignCenter)
        main_layout.addStretch(1)
        logger.info("MainScreen initialized successfully.")

    def showEvent(self, event):
        super().showEvent(event)
        state = getattr(self.window(), "state", None)
        gemma_state = getattr(state, "current_gemma_state", None) if state is not None else None
        if gemma_state is not None:
            self.update_gemma_state(gemma_state)

    def update_gemma_state(self, gemma_state):
        if gemma_state is None:
            return
        self.btn_therapy.setEnabled(gemma_state in _TERAPIA_ALLOWED_GEMMA)
        can_service_or_shutdown = gemma_state in _SERVICE_SHUTDOWN_ALLOWED_GEMMA
        self.btn_service.setEnabled(can_service_or_shutdown)
        self.btn_shutdown.setEnabled(can_service_or_shutdown)

    @staticmethod
    def _load_or_create_service_code() -> str:
        cfg_path = get_runtime_data_path("config", "service_access.json")
        if not cfg_path.exists():
            cfg_path.parent.mkdir(parents=True, exist_ok=True)
            with open(cfg_path, "w", encoding="utf-8") as f:
                json.dump({"code": "2300"}, f, indent=2)
            return "2300"
        try:
            with open(cfg_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            return str(data.get("code", "2300"))
        except Exception:
            return "2300"

    def _show_invalid_code_message(self):
        main_win = self.window()
        if main_win is not None and hasattr(main_win, "show_warning_message"):
            main_win.show_warning_message("Código incorrecto", 3000)
        else:
            FloatingMessage(self).show_warning_message("Código incorrecto", 3000)

    def _on_service_clicked(self):
        expected_code = self._load_or_create_service_code()
        dialog = NumpadDialog(self.window(), initial_value="", title="Código de Servicio")
        if dialog.exec():
            entered = dialog.display.text().strip()
            if entered == expected_code:
                logger.info("[SERVICE-ACCESS] Código correcto, abriendo pantalla de servicio")
                self.service_access_granted.emit()
                return
        self._show_invalid_code_message()

    def apply_theme_styles(self, theme_name: str | None = None):
        tokens = ThemeManager.get_tokens(theme_name)
        self.setStyleSheet(f"background-color: {tokens['bg_main']}; border-radius: 15px;")

        self.hero_card.setStyleSheet(
            f"QFrame {{ background-color: {tokens['bg_card']}; "
            f"border: 2px solid {tokens['border_card']}; border-radius: 24px; }}"
        )
        self.badge_label.setStyleSheet(
            f"background-color: {tokens['bg_card_alt']}; color: {tokens['primary']}; "
            f"font-size: 16px; font-weight: bold; letter-spacing: 2px; "
            f"padding: 6px 20px; border-radius: 14px; border: 1px solid {tokens['border_card']};"
        )
        self.title_label.setStyleSheet(
            f"font-size: 50px; font-weight: bold; color: {tokens['text_primary']}; "
            f"background: transparent; border: none; padding-top: 8px;"
        )
        if bool(tokens.get("monochrome", False)):
            brand_color = tokens.get("text_primary", "#374151")
        else:
            brand_color = "#9F1239" if not tokens.get("is_dark") else "#FB7185"
        self.subtitle_label.setStyleSheet(
            f"font-size: 62px; font-weight: bold; color: {brand_color}; "
            f"background: transparent; border: none;"
        )
        self.divider.setStyleSheet(
            f"background-color: {tokens['primary']}; border: none; border-radius: 2px;"
        )

        subcard_style = (
            f"QFrame {{ background-color: {tokens['bg_card_alt']}; "
            f"border: 1px solid {tokens['border_card']}; border-radius: 16px; }}"
        )
        caption_style = (
            f"font-size: 15px; font-weight: bold; color: {tokens['text_muted']}; "
            f"border: none; background: transparent;"
        )
        val_style = (
            f"font-size: 26px; font-weight: bold; color: {tokens['text_primary']}; "
            f"border: none; background: transparent;"
        )

        for card in (self.dev_card, self.ver_card, self.mode_card):
            card.setStyleSheet(subcard_style)
        for cap in (self.lbl_dev_caption, self.lbl_ver_caption, self.lbl_mode_caption):
            cap.setStyleSheet(caption_style)
        for val in (self.lbl_dev_val, self.lbl_ver_val, self.lbl_mode_val):
            val.setStyleSheet(val_style)

        if hasattr(self, "actions_card"):
            self.actions_card.setStyleSheet(
                f"QFrame {{ background-color: {tokens['bg_card']}; "
                f"border: 2px solid {tokens['border_card']}; border-radius: 20px; }}"
            )
            btn_bg = tokens.get("nav_btn_bg", "#06298a")
            btn_fg = tokens.get("text_primary", "#374151") if bool(tokens.get("monochrome", False)) else "#ffffff"
            disabled_bg = tokens.get("btn_disabled_bg", "#cbd5e1")
            disabled_fg = tokens.get("btn_disabled_text", "#64748b")
            shutdown_bg = btn_bg if bool(tokens.get("monochrome", False)) else tokens.get("danger", "#DD2911")
            primary_btn_style = f"""
                QPushButton {{
                    background-color: {btn_bg};
                    color: {btn_fg};
                    font-size: 26px;
                    font-weight: bold;
                    border-radius: 12px;
                    border: none;
                }}
                QPushButton:disabled {{
                    background-color: {disabled_bg};
                    color: {disabled_fg};
                }}
            """
            shutdown_btn_style = f"""
                QPushButton {{
                    background-color: {shutdown_bg};
                    color: {btn_fg};
                    font-size: 26px;
                    font-weight: bold;
                    border-radius: 12px;
                    border: none;
                }}
                QPushButton:disabled {{
                    background-color: {disabled_bg};
                    color: {disabled_fg};
                }}
            """
            self.btn_therapy.setStyleSheet(primary_btn_style)
            self.btn_service.setStyleSheet(primary_btn_style)
            self.btn_shutdown.setStyleSheet(shutdown_btn_style)
