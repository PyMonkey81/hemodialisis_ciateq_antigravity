from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from gui.components.time_numpad_modal import TimeNumpadDialog
from gui.theme_manager import ThemeManager


class TherapyTimeInfoDialog(QDialog):
    """Popup modal con información de tiempos y edición de Tiempo Programado."""

    request_setpoint_change = Signal(str, float)

    def __init__(
        self,
        parent=None,
        current_values: dict | None = None,
        remaining_str: str = "00:00:00",
        elapsed_str: str = "00:00:00",
        allow_edit_programmed: bool = True,
    ):
        super().__init__(parent)
        self._current_values = current_values if isinstance(current_values, dict) else {}
        self.setWindowTitle("Información de Tiempos")
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog)
        self.setModal(True)
        self.setMinimumWidth(480)

        t = ThemeManager.get_tokens()
        is_mono = bool(t.get("monochrome", False))
        dialog_bg = t.get("bg_card", t.get("bg_main", "#ebebeb"))
        dialog_border = t.get("border_strong", t.get("border_card", "#9ca3af"))
        title_bg = t.get("bg_header", dialog_bg)
        text_primary = t.get("text_primary", "#1e293b")
        text_secondary = t.get("text_secondary", "#334155")
        card_alt = t.get("bg_card_alt", "#ffffff")
        border_input = t.get("border_input", "#9ca3af")
        hover = t.get("table_sel_bg", t.get("primary_hover", "#e5e7eb"))
        close_bg = t.get("bg_card_alt", "#D9E0E8") if is_mono else t.get("danger", "#ef4444")
        close_fg = text_primary if is_mono else "#ffffff"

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

        # Cabecera con título y cruz para cerrar
        header = QHBoxLayout()
        header.setSpacing(10)

        title_lbl = QLabel("Información de Tiempos")
        title_lbl.setAlignment(Qt.AlignCenter)
        title_lbl.setStyleSheet(f"""
            QLabel {{
                color: {text_primary};
                background-color: {title_bg};
                font-size: 24px;
                font-weight: bold;
                padding: 10px 14px;
                border-radius: 8px;
            }}
        """)

        btn_close = QPushButton("✕")
        btn_close.setFixedSize(48, 48)
        btn_close.setCursor(Qt.PointingHandCursor)
        btn_close.setStyleSheet(f"""
            QPushButton {{
                background-color: {close_bg};
                color: {close_fg};
                font-size: 22px;
                font-weight: bold;
                border-radius: 8px;
                border: none;
            }}
            QPushButton:hover {{ background-color: {hover}; }}
        """)
        btn_close.clicked.connect(self.close)

        header.addWidget(title_lbl, 1)
        header.addWidget(btn_close)
        layout.addLayout(header)

        row_label_style = f"color: {text_secondary}; font-size: 22px; font-weight: bold; background: transparent;"
        readonly_val_style = (
            f"color: {text_primary}; background-color: {card_alt}; border: 1px solid {border_input}; "
            f"border-radius: 8px; padding: 10px 14px; font-family: Consolas, monospace; font-size: 26px; font-weight: bold;"
        )
        editable_btn_style = f"""
            QPushButton {{
                color: {text_primary};
                background-color: {card_alt};
                border: 2px solid {t.get('primary', border_input)};
                border-radius: 8px;
                padding: 10px 14px;
                font-family: Consolas, monospace;
                font-size: 26px;
                font-weight: bold;
            }}
            QPushButton:hover {{ background-color: {hover}; }}
            QPushButton:disabled {{
                color: {t.get('text_muted', '#94a3b8')};
                border-color: {border_input};
            }}
        """

        # Fila 1: Tiempo Restante (solo lectura)
        row1 = QHBoxLayout()
        lbl1 = QLabel("Tiempo Restante:")
        lbl1.setStyleSheet(row_label_style)
        self.lbl_remaining = QLabel(remaining_str)
        self.lbl_remaining.setAlignment(Qt.AlignCenter)
        self.lbl_remaining.setMinimumWidth(170)
        self.lbl_remaining.setStyleSheet(readonly_val_style)
        row1.addWidget(lbl1, 1)
        row1.addWidget(self.lbl_remaining)
        layout.addLayout(row1)

        # Fila 2: Tiempo Programado (editable con TimeNumpadDialog)
        row2 = QHBoxLayout()
        lbl2 = QLabel("Tiempo Programado:")
        lbl2.setStyleSheet(row_label_style)
        self.btn_programmed = QPushButton(self._formatted_programmed())
        self.btn_programmed.setMinimumWidth(170)
        self.btn_programmed.setCursor(Qt.PointingHandCursor if allow_edit_programmed else Qt.ArrowCursor)
        self.btn_programmed.setEnabled(bool(allow_edit_programmed))
        self.btn_programmed.setStyleSheet(editable_btn_style)
        self.btn_programmed.clicked.connect(self._edit_programmed_time)
        row2.addWidget(lbl2, 1)
        row2.addWidget(self.btn_programmed)
        layout.addLayout(row2)

        # Fila 3: Tiempo Efectivo (solo lectura)
        row3 = QHBoxLayout()
        lbl3 = QLabel("Tiempo Efectivo:")
        lbl3.setStyleSheet(row_label_style)
        self.lbl_effective = QLabel(elapsed_str)
        self.lbl_effective.setAlignment(Qt.AlignCenter)
        self.lbl_effective.setMinimumWidth(170)
        self.lbl_effective.setStyleSheet(readonly_val_style)
        row3.addWidget(lbl3, 1)
        row3.addWidget(self.lbl_effective)
        layout.addLayout(row3)

    def _formatted_programmed(self) -> str:
        hours = int(self._current_values.get("heparineTherapyHours", 0) or 0)
        minutes = int(self._current_values.get("heparineTherapyMinutes", 0) or 0)
        return f"{hours:02d}:{minutes:02d}:00"

    def update_times(self, remaining_str: str | None = None, elapsed_str: str | None = None):
        if remaining_str is not None:
            self.lbl_remaining.setText(remaining_str)
        if elapsed_str is not None:
            self.lbl_effective.setText(elapsed_str)
        self.btn_programmed.setText(self._formatted_programmed())

    def _edit_programmed_time(self):
        dialog = TimeNumpadDialog(self, initial_hh_mm="", title="Tiempo de Terapia (hh:mm)")
        if dialog.exec():
            hours, minutes = dialog.get_hours_minutes()
            if hours is not None and minutes is not None:
                self._current_values["heparineTherapyHours"] = float(hours)
                self._current_values["heparineTherapyMinutes"] = float(minutes)
                self.request_setpoint_change.emit("heparineTherapyHours", float(hours))
                self.request_setpoint_change.emit("heparineTherapyMinutes", float(minutes))
                self.btn_programmed.setText(self._formatted_programmed())
                self.accept()
