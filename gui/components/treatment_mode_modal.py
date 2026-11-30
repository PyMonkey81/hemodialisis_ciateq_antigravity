from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QRadioButton,
    QVBoxLayout,
)

from gui.theme_manager import ThemeManager


TREATMENT_MODE_OPTIONS = [
    ("Hemodiálisis (HD)", 0),
    ("Hemodiafiltración (HDF)", 1),
    ("Ultrafiltración (UF Aislada)", 2),
    ("Desinfección / Limpieza", 3),
]


class TreatmentModeDialog(QDialog):
    """Popup modal para seleccionar el modo de tratamiento."""

    request_setpoint_change = Signal(str, float)

    def __init__(self, parent=None, current_mode: int = 0, confirm_stop_cleaning=None):
        super().__init__(parent)
        self._confirm_stop_cleaning = confirm_stop_cleaning
        self.selected_mode = None
        self.setWindowTitle("Selección de modo")
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog)
        self.setModal(True)
        self.setMinimumWidth(440)

        t = ThemeManager.get_tokens()
        is_mono = bool(t.get("monochrome", False))
        dialog_bg = t.get("bg_card", t.get("bg_main", "#ebebeb"))
        dialog_border = t.get("border_strong", t.get("border_card", "#9ca3af"))
        title_bg = t.get("bg_header", dialog_bg)
        text_primary = t.get("text_primary", "#1e293b")
        card_alt = t.get("bg_card_alt", "#ffffff")
        border_input = t.get("border_input", "#9ca3af")
        primary = t.get("primary", "#06298a")
        hover = t.get("table_sel_bg", t.get("primary_hover", "#e5e7eb"))
        cancel_bg = t.get("nav_btn_disabled", "#64748b")
        accept_bg = primary if is_mono else t.get("success", "#22c55e")
        btn_text = text_primary if is_mono else "#ffffff"

        self.setStyleSheet(f"""
            QDialog {{
                background-color: {dialog_bg};
                border: 2px solid {dialog_border};
                border-radius: 12px;
            }}
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)

        title_lbl = QLabel("Selección de modo")
        title_lbl.setAlignment(Qt.AlignCenter)
        title_lbl.setStyleSheet(f"""
            QLabel {{
                color: {text_primary};
                background-color: {title_bg};
                font-size: 24px;
                font-weight: bold;
                padding: 12px;
                border-radius: 8px;
            }}
        """)
        layout.addWidget(title_lbl)

        self.button_group = QButtonGroup(self)
        self.button_group.setExclusive(True)

        radio_style = f"""
            QRadioButton {{
                color: {text_primary};
                background-color: {card_alt};
                border: 2px solid {border_input};
                border-radius: 10px;
                padding: 14px 16px;
                font-size: 22px;
                font-weight: bold;
                spacing: 12px;
            }}
            QRadioButton:hover {{
                background-color: {hover};
            }}
            QRadioButton::indicator {{
                width: 24px;
                height: 24px;
            }}
        """

        try:
            selected_mode = int(current_mode)
        except (TypeError, ValueError):
            selected_mode = 0
        if selected_mode not in (0, 1, 2, 3):
            selected_mode = 0

        for label, mode_val in TREATMENT_MODE_OPTIONS:
            radio = QRadioButton(label)
            radio.setStyleSheet(radio_style)
            self.button_group.addButton(radio, mode_val)
            if mode_val == selected_mode:
                radio.setChecked(True)
            layout.addWidget(radio)

        actions = QHBoxLayout()
        actions.setSpacing(16)

        btn_cancel = QPushButton("Cancelar")
        btn_cancel.setFixedHeight(60)
        btn_cancel.setStyleSheet(f"""
            QPushButton {{
                font-size: 22px;
                font-weight: bold;
                background-color: {cancel_bg};
                color: {btn_text};
                border-radius: 10px;
                border: none;
            }}
            QPushButton:hover {{ background-color: {hover}; }}
        """)
        btn_cancel.clicked.connect(self.reject)

        btn_accept = QPushButton("Aceptar")
        btn_accept.setFixedHeight(60)
        btn_accept.setStyleSheet(f"""
            QPushButton {{
                font-size: 22px;
                font-weight: bold;
                background-color: {accept_bg};
                color: {btn_text};
                border-radius: 10px;
                border: none;
            }}
            QPushButton:hover {{ background-color: {hover}; }}
        """)
        btn_accept.clicked.connect(self._on_accept)

        actions.addWidget(btn_cancel)
        actions.addWidget(btn_accept)
        layout.addLayout(actions)

    def _on_accept(self):
        selected_id = self.button_group.checkedId()
        if selected_id not in (0, 1, 2, 3):
            self.accept()
            return
        if selected_id in (0, 1, 2) and callable(self._confirm_stop_cleaning):
            if not self._confirm_stop_cleaning():
                self.reject()
                return
        self.selected_mode = selected_id
        self.request_setpoint_change.emit("treatmentModeSelection", float(selected_id))
        self.accept()
