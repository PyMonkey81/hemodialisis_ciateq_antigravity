# gui/therapy/dialysis_screenV2.py

"""
Pantalla principal de monitorización y control de la terapia de diálisis,
modernizada visualmente y compatible con el sistema de temas dinámicos.
"""

from PySide6.QtWidgets import *
from PySide6.QtCore import Qt, Signal, QRectF
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPainterPath
import pyqtgraph as pg
import numpy as np
from collections import deque
from gui.components.numpad_modal import NumpadDialog
from gui.components.ui_components import LabeledParameterWidget, LabeledTimeInput
from gui.components.floating_confirm import FloatingConfirmDialog
from gui.theme_manager import ThemeManager
from core.state_manager import GemmaState, TreatmentPhase
from utilities.platform_runtime import safe_float, safe_int
from logic.calculos import UF_MAX_LITROS_POR_HORA, UF_MAX_ML_POR_MINUTO
import logging

logger = logging.getLogger(__name__)

try:
    from logic.calculos import (
        calcular_tasa_uf_desde_objetivo,
        calculo_ptm,
        convertir_ciclos_a_flujo,
        convertir_flujo_a_ciclos,
        convertir_litros_h_a_ml_min,
    )
except ImportError:
    def calculo_ptm(a, b, c, d): return 0.0
    def convertir_ciclos_a_flujo(v): return 0.0
    def convertir_flujo_a_ciclos(v): return 0.0
    def convertir_litros_h_a_ml_min(v): return 0.0
    def calcular_tasa_uf_desde_objetivo(g, r, m): return None

try:
    from logic.uf_volume import litros_removidos
except ImportError:
    def litros_removidos(pulsos): return 0.0

try:
    from core.variables_map import VARIABLES
except ImportError:
    VARIABLES = {0x01: {}, 0x02: {}}


class PressureWaveformWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.max_points = 300
        self.arterial_history = deque([-120.0] * self.max_points, maxlen=self.max_points)
        self.venous_history = deque([110.0] * self.max_points, maxlen=self.max_points)

        self.bg_color = QColor("#fcfcfc")
        self.grid_color = QColor("#64748b")
        self.art_color = QColor("#ef4444")
        self.ven_color = QColor("#0284c7")
        self.panel_bg = QColor("#2d3e58")

        tm = ThemeManager.instance()
        tm.theme_changed.connect(lambda _t: self.update())

    def add_values(self, arterial, venous):
        self.arterial_history.append(safe_float(arterial, 0.0))
        self.venous_history.append(safe_float(venous, 0.0))
        self.update()

    def paintEvent(self, event):
        if self.width() < 100 or self.height() < 100:
            return

        tokens = ThemeManager.get_tokens()
        self.bg_color = QColor(tokens["plot_bg"])
        self.grid_color = QColor(tokens["plot_grid"])
        self.art_color = QColor(tokens["val_blood"])
        self.ven_color = QColor(tokens["val_venous"])
        axis_color = QColor(tokens["plot_axis"])

        painter = QPainter(self)
        try:
            painter.setRenderHint(QPainter.Antialiasing)

            width = self.width()
            height = self.height()
            graph_width = max(1, width - 8)

            # 1. Dibujar fondo total redondeado
            painter.setPen(Qt.NoPen)
            painter.setBrush(self.bg_color)
            painter.drawRoundedRect(0, 0, width, height, 10, 10)

            # 2. Dibujar rejilla (Grid)
            grid_pen = QPen(self.grid_color, 1, Qt.DashLine)
            painter.setPen(grid_pen)

            def to_y(val):
                if val is None or not isinstance(val, (int, float)):
                    return None
                val_clamped = max(-300.0, min(300.0, val))
                percentage = (val_clamped + 300.0) / 600.0
                return int(height - 15 - percentage * (height - 30))

            for val in [-200, -100, 0, 100, 200]:
                y_pos = to_y(val)
                if y_pos is not None:
                    painter.drawLine(0, y_pos, graph_width, y_pos)
                    painter.setPen(QPen(axis_color, 1))
                    painter.setFont(QFont("Consolas", 10, QFont.Bold))
                    painter.drawText(8, y_pos - 4, f"{val} mmHg")
                    painter.setPen(grid_pen)

            for step in range(1, 6):
                x_pos = int((step / 6) * graph_width)
                painter.drawLine(x_pos, 12, x_pos, height - 12)

            # 3. Dibujar trayectorias de ondas con trazo más nítido (2.5 px)
            art_path = QPainterPath()
            if len(self.arterial_history) > 1:
                first_valid = None
                for val in self.arterial_history:
                    if val is not None and isinstance(val, (int, float)):
                        first_valid = val
                        break
                if first_valid is not None:
                    y_pos = to_y(first_valid)
                    if y_pos is not None:
                        art_path.moveTo(0, y_pos)
                        for i, val in enumerate(self.arterial_history):
                            if val is not None and isinstance(val, (int, float)):
                                y = to_y(val)
                                if y is not None:
                                    x = int((i / (self.max_points - 1)) * graph_width)
                                    art_path.lineTo(x, y)
            painter.setPen(QPen(self.art_color, 2.5))
            painter.drawPath(art_path)

            ven_path = QPainterPath()
            if len(self.venous_history) > 1:
                first_valid = None
                for val in self.venous_history:
                    if val is not None and isinstance(val, (int, float)):
                        first_valid = val
                        break
                if first_valid is not None:
                    y_pos = to_y(first_valid)
                    if y_pos is not None:
                        ven_path.moveTo(0, y_pos)
                        for i, val in enumerate(self.venous_history):
                            if val is not None and isinstance(val, (int, float)):
                                y = to_y(val)
                                if y is not None:
                                    x = int((i / (self.max_points - 1)) * graph_width)
                                    ven_path.lineTo(x, y)
            painter.setPen(QPen(self.ven_color, 2.5))
            painter.drawPath(ven_path)

            # 4. Leyenda pequeña sin números en esquina superior derecha
            painter.setFont(QFont("Segoe UI", 11, QFont.Bold))
            painter.setPen(QPen(self.art_color))
            painter.drawText(width - 170, 22, "● Arterial")
            painter.setPen(QPen(self.ven_color))
            painter.drawText(width - 85, 22, "● Venosa")
        finally:
            painter.end()


class SimpleValueDisplay(QWidget):
    """
    Widget compuesto para mostrar un parámetro clínico o temporizador de forma estandarizada.
    """

    def __init__(self, label_text: str, initial_value: str = "0.0", units: str = "", is_critical: bool = False):
        super().__init__()
        self.is_critical = is_critical
        self.setFixedHeight(92)

        self.frame = QFrame()

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.addWidget(self.frame)

        frame_layout = QVBoxLayout(self.frame)
        frame_layout.setContentsMargins(10, 8, 10, 8)
        frame_layout.setSpacing(4)

        tag_text = f"{label_text} ({units})" if units else label_text

        self.label_tag_units = QLabel(tag_text)
        self.label_tag_units.setAlignment(Qt.AlignCenter)

        self.label_value = QLabel(initial_value)
        self.label_value.setAlignment(Qt.AlignCenter)

        frame_layout.addWidget(self.label_tag_units)
        frame_layout.addWidget(self.label_value)

        tm = ThemeManager.instance()
        tm.theme_changed.connect(self.apply_theme_styles)
        self.apply_theme_styles(tm.current_theme_name)

    def apply_theme_styles(self, theme_name: str | None = None):
        tokens = ThemeManager.get_tokens(theme_name)
        bg = "#FEF08A" if self.is_critical and not tokens.get("is_dark") else tokens["bg_card_alt"]
        self.frame.setStyleSheet(f"""
            QFrame {{
                background-color: {bg};
                border: 1.5px solid {tokens['border_card']};
                border-radius: 12px;
            }}
        """)
        self.label_tag_units.setStyleSheet(
            f"border: none; color: {tokens['text_secondary']}; font-weight: 700; font-size: 16px;"
        )
        self.label_value.setStyleSheet(
            f"border: none; color: {tokens['primary']}; font-family: Consolas, monospace; "
            f"font-weight: bold; font-size: 34px;"
        )

    def set_value(self, value):
        if isinstance(value, (int, float)):
            text = f"{value:.1f}" if value >= 10 else f"{value:.2f}"
        else:
            text = str(value)
        self.label_value.setText(text)

    def set_time_value(self, time_str: str):
        self.label_value.setText(time_str)


class ClickableValueLabel(QLabel):
    clicked = Signal()

    def mousePressEvent(self, event):
        if self.isEnabled() and event.button() == Qt.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)


class DialysisScreen(QWidget):

    request_boolean_change = Signal(str, bool)
    request_setpoint_change = Signal(str, float)

    def __init__(self, parent=None, values_dict=None):
        super().__init__(parent)
        self.parent_window = parent
        self.current_values = values_dict if values_dict is not None else {}
        self.themed_sublabels: list[QLabel] = []
        self.themed_unit_labels: list[QLabel] = []
        self._last_air_bubble_state = 0.0
        self._manual_return_active = False
        self._manual_return_air_notified = False
        self.last_valid_nibp_hr = None
        self.last_spo2_pulse = None

        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setAutoFillBackground(True)

        # Historial para gráficas
        self.history_length = 600
        nan_array = [np.nan] * self.history_length
        self.venous_pressure_history = deque(nan_array, maxlen=self.history_length)
        self.arterial_pressure_history = deque(nan_array, maxlen=self.history_length)
        self.time_axis = np.arange(-self.history_length + 1, 1, dtype=np.float32)

        self.setup_ui()

        tm = ThemeManager.instance()
        tm.theme_changed.connect(self.apply_theme_styles)
        self.apply_theme_styles(tm.current_theme_name)

    def setup_ui(self):
        layout = QGridLayout(self)
        layout.setSpacing(14)
        layout.setContentsMargins(16, 14, 16, 14)

        layout.setRowStretch(0, 2)
        layout.setRowStretch(1, 1)
        layout.setColumnStretch(0, 1)
        layout.setColumnStretch(1, 1)

        grid_params = QGridLayout()
        grid_params.setSpacing(14)
        grid_params.setRowStretch(0, 1)
        for column in range(4):
            grid_params.setColumnStretch(column, 1)

        # ==================== CARD 1: CIRCUITO DE SANGRE ====================
        self.blood_card = QFrame()
        self.blood_card.setObjectName("card")
        self.blood_card.setMinimumHeight(295)
        blood_layout = QVBoxLayout(self.blood_card)
        blood_layout.setContentsMargins(16, 14, 16, 14)
        blood_layout.setSpacing(10)
        

        self.blood_title = QLabel("CIRCUITO DE SANGRE")
        self.blood_title.setObjectName("card_title")
        blood_layout.addWidget(self.blood_title)

        bfr_layout = QHBoxLayout()
        bfr_v = QVBoxLayout()
        bfr_v.setSpacing(4)
        lbl_bfr_cap = QLabel("FLUJO DE SANGRE (Qb)")
        lbl_bfr_cap.setAlignment(Qt.AlignCenter)
        self.themed_sublabels.append(lbl_bfr_cap)
        bfr_v.addWidget(lbl_bfr_cap)

        bfr_value_row = QHBoxLayout()
        bfr_value_row.setSpacing(6)
        self.bfr_value = ClickableValueLabel("0")
        self.bfr_value.setObjectName("bfr_value_large")
        self.bfr_value.setCursor(Qt.PointingHandCursor)
        self.bfr_value.clicked.connect(self._open_blood_flow_numpad)
        bfr_unit = QLabel("mL/min")
        self.themed_unit_labels.append(bfr_unit)
        bfr_value_row.addStretch()
        bfr_value_row.addWidget(self.bfr_value)
        bfr_value_row.addWidget(bfr_unit)
        bfr_value_row.addStretch()
        bfr_v.addLayout(bfr_value_row)
        bfr_layout.addLayout(bfr_v)
        blood_layout.addLayout(bfr_layout)

        bfr_controls_layout = QHBoxLayout()
        bfr_controls_layout.setSpacing(20)
        self.btn_bfr_minus = QPushButton("−")
        self.btn_bfr_minus.setFixedSize(100, 62)
        self.btn_bfr_minus.setStyleSheet(self._button_style("nav", True))
        self.btn_bfr_minus.clicked.connect(lambda: self._step_blood_flow(-50.0))

        self.btn_bfr_plus = QPushButton("+")
        self.btn_bfr_plus.setFixedSize(100, 62)
        self.btn_bfr_plus.setStyleSheet(self._button_style("nav", True))
        self.btn_bfr_plus.clicked.connect(lambda: self._step_blood_flow(50.0))

        self.blood_flow_buttons = [self.btn_bfr_minus, self.btn_bfr_plus]
        bfr_controls_layout.addStretch()
        bfr_controls_layout.addWidget(self.btn_bfr_minus)
        bfr_controls_layout.addWidget(self.btn_bfr_plus)
        bfr_controls_layout.addStretch()
        blood_layout.addLayout(bfr_controls_layout)

        self.lbl_blood_pump_title = QLabel("Bomba de sangre")
        self.lbl_blood_pump_title.setAlignment(Qt.AlignCenter)
        self.themed_sublabels.append(self.lbl_blood_pump_title)
        blood_layout.addWidget(self.lbl_blood_pump_title)

        pump_btn_row = QHBoxLayout()
        pump_btn_row.addStretch()
        self.btn_blood_pump_toggle = QPushButton("Encender")
        self.btn_blood_pump_toggle.setFixedSize(220, 62)
        self.btn_blood_pump_toggle.clicked.connect(self._on_blood_pump_toggle_clicked)
        pump_btn_row.addWidget(self.btn_blood_pump_toggle)
        pump_btn_row.addStretch()
        blood_layout.addLayout(pump_btn_row)

        self.manual_return_notice_label = QLabel("Reinfusión manual. Vigile la línea venosa.")
        self.manual_return_notice_label.setAlignment(Qt.AlignCenter)
        self.manual_return_notice_label.setWordWrap(True)
        self.manual_return_notice_label.setStyleSheet(
            "background-color: #fef3c7; color: #92400e; border: 1px solid #f59e0b; "
            "border-radius: 6px; padding: 4px 8px; font-weight: bold; font-size: 13px;"
        )
        self.manual_return_notice_label.setVisible(False)
        blood_layout.addWidget(self.manual_return_notice_label)
        blood_layout.addStretch(1)
        

        grid_params.addWidget(self.blood_card, 0, 0)

        # ==================== CARD 2: CIRCUITO DIALIZADOR ====================
        self.dialysate_card = QFrame()
        self.dialysate_card.setObjectName("card")
        self.dialysate_card.setMinimumHeight(295)
        dialysate_layout = QVBoxLayout(self.dialysate_card)
        dialysate_layout.setContentsMargins(16, 14, 16, 14)
        dialysate_layout.setSpacing(10)

        self.dialysate_title = QLabel("CIRCUITO DIALIZADOR")
        self.dialysate_title.setObjectName("card_title")
        dialysate_layout.addWidget(self.dialysate_title)

        temp_layout = QHBoxLayout()
        temp_v = QVBoxLayout()
        temp_v.setSpacing(4)
        lbl_temp_cap = QLabel("TEMPERATURA DIALIZADO")
        self.themed_sublabels.append(lbl_temp_cap)
        temp_v.addWidget(lbl_temp_cap)

        temp_value_row = QHBoxLayout()
        temp_value_row.setSpacing(6)
        self.temp_value = ClickableValueLabel("0.0")
        self.temp_value.setObjectName("val_large_green")
        self.temp_value.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.temp_value.setCursor(Qt.PointingHandCursor)
        self.temp_value.clicked.connect(self._open_temperature_numpad)
        temp_unit = QLabel("°C")
        self.themed_unit_labels.append(temp_unit)
        temp_value_row.addWidget(self.temp_value)
        temp_value_row.addWidget(temp_unit)
        temp_value_row.addStretch()
        temp_v.addLayout(temp_value_row)
        temp_layout.addLayout(temp_v)
        dialysate_layout.addLayout(temp_layout)

        dfr_layout = QVBoxLayout()
        dfr_layout.setSpacing(2)
        dfr_label = QLabel("Flujo Dializado:")
        self.themed_sublabels.append(dfr_label)
        dfr_layout.addWidget(dfr_label)
        self.dfr_val_label = ClickableValueLabel("500 mL/min")
        self.dfr_val_label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.dfr_val_label.setCursor(Qt.PointingHandCursor)
        self.dfr_val_label.clicked.connect(self._open_dialysate_flow_numpad)
        dfr_layout.addWidget(self.dfr_val_label)
        dialysate_layout.addLayout(dfr_layout)

        cond_layout = QVBoxLayout()
        cond_layout.setSpacing(2)
        cond_label = QLabel("Conductividad:")
        self.themed_sublabels.append(cond_label)
        cond_layout.addWidget(cond_label)
        self.cond_val = ClickableValueLabel("14.1 mS/cm")
        self.cond_val.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.cond_val.setCursor(Qt.PointingHandCursor)
        self.cond_val.clicked.connect(self._open_conductivity_numpad)
        cond_layout.addWidget(self.cond_val)
        dialysate_layout.addLayout(cond_layout)

        grid_params.addWidget(self.dialysate_card, 0, 1)

        # ==================== CARD 3: ULTRAFILTRACIÓN ====================
        self.uf_card = QFrame()
        self.uf_card.setObjectName("card")
        self.uf_card.setMinimumHeight(295)
        uf_layout = QVBoxLayout(self.uf_card)
        uf_layout.setContentsMargins(16, 14, 16, 14)
        uf_layout.setSpacing(10)

        self.uf_title = QLabel("ULTRAFILTRACIÓN (UF)")
        self.uf_title.setObjectName("card_title")
        uf_layout.addWidget(self.uf_title)

        meta_layout = QHBoxLayout()
        meta_v = QVBoxLayout()
        meta_v.setSpacing(4)
        lbl_meta_cap = QLabel("OBJETIVO TOTAL UF")
        self.themed_sublabels.append(lbl_meta_cap)
        meta_v.addWidget(lbl_meta_cap)

        meta_value_row = QHBoxLayout()
        meta_value_row.setSpacing(6)
        self.uf_goal_val = ClickableValueLabel("0.00")
        self.uf_goal_val.setObjectName("val_large_cyan")
        self.uf_goal_val.setCursor(Qt.PointingHandCursor)
        self.uf_goal_val.clicked.connect(self._open_uf_goal_numpad)
        uf_goal_unit = QLabel("L")
        self.themed_unit_labels.append(uf_goal_unit)
        meta_value_row.addWidget(self.uf_goal_val)
        meta_value_row.addWidget(uf_goal_unit)
        meta_value_row.addStretch()
        meta_v.addLayout(meta_value_row)
        meta_layout.addLayout(meta_v)
        meta_layout.addStretch()
        uf_layout.addLayout(meta_layout)
        
        ufr_layout = QHBoxLayout()
        ufr_label = QLabel("Tasa de UF:")
        self.themed_sublabels.append(ufr_label)
        ufr_layout.addWidget(ufr_label)
        self.uf_rate_val = ClickableValueLabel("0.00 L/hora")
        self.uf_rate_val.setCursor(Qt.PointingHandCursor)
        self.uf_rate_val.clicked.connect(self._open_uf_rate_numpad)
        self.ufr_val = self.uf_rate_val
        ufr_layout.addStretch()
        ufr_layout.addWidget(self.uf_rate_val)
        uf_layout.addLayout(ufr_layout)

        rem_layout = QHBoxLayout()
        rem_label = QLabel("UF Removida:")
        self.themed_sublabels.append(rem_label)
        rem_layout.addWidget(rem_label)
        self.uf_rem_val = QLabel("0.00 L")
        rem_layout.addStretch()
        rem_layout.addWidget(self.uf_rem_val)
        uf_layout.addLayout(rem_layout)

        # pulse_layout = QHBoxLayout()
        # pulse_label = QLabel("Pulsos UF (temp):")
        # self.themed_sublabels.append(pulse_label)
        # pulse_layout.addWidget(pulse_label)
        # self.uf_pulse_val = QLabel("0")
        # pulse_layout.addStretch()
        # pulse_layout.addWidget(self.uf_pulse_val)
        # uf_layout.addLayout(pulse_layout)

        ktv_layout = QHBoxLayout()
        ktv_label = QLabel("Kt/V Acumulado:")
        self.themed_sublabels.append(ktv_label)
        ktv_layout.addWidget(ktv_label)
        self.ktv_val = QLabel("0.00")
        ktv_layout.addStretch()
        ktv_layout.addWidget(self.ktv_val)
        uf_layout.addLayout(ktv_layout)

        grid_params.addWidget(self.uf_card, 0, 2)

        # ==================== COLUMNA 4: SIGNOS VITALES Y TIEMPO ====================
        columna_4_layout = QVBoxLayout()
        columna_4_layout.setSpacing(10)

        self.vitals_card = QFrame()
        self.vitals_card.setObjectName("card")
        self.vitals_card.setMinimumHeight(215)
        vitals_layout = QVBoxLayout(self.vitals_card)
        vitals_layout.setContentsMargins(14, 12, 14, 12)
        vitals_layout.setSpacing(6)

        self.vitals_title = QLabel("SIGNOS VITALES")
        self.vitals_title.setObjectName("card_title")
        vitals_layout.addWidget(self.vitals_title)

        nibp_layout = QHBoxLayout()
        lbl_nibp = QLabel("P.A.:")
        self.themed_sublabels.append(lbl_nibp)
        nibp_layout.addWidget(lbl_nibp)
        self.nibp_value = QLabel("-- / --")
        self.nibp_value.setObjectName("nibp_value_large")
        nibp_layout.addStretch()
        nibp_layout.addWidget(self.nibp_value)
        vitals_layout.addLayout(nibp_layout)

        hr_layout = QHBoxLayout()
        lbl_hr = QLabel("FC:")
        self.themed_sublabels.append(lbl_hr)
        hr_layout.addWidget(lbl_hr)
        self.hr_value = QLabel("--")
        self.hr_value.setObjectName("hr_value_large")
        hr_layout.addStretch()
        hr_layout.addWidget(self.hr_value)
        self.hr_unit = QLabel("lpm")
        hr_layout.addWidget(self.hr_unit)
        vitals_layout.addLayout(hr_layout)

        spo2_layout = QHBoxLayout()
        lbl_spo2 = QLabel("SpO2:")
        self.themed_sublabels.append(lbl_spo2)
        spo2_layout.addWidget(lbl_spo2)
        self.spo2_value = QLabel("-- %")
        self.spo2_value.setObjectName("spo2_value_large")
        spo2_layout.addStretch()
        spo2_layout.addWidget(self.spo2_value)
        vitals_layout.addLayout(spo2_layout)

        self.spo2_status_label = QLabel("")
        vitals_layout.addWidget(self.spo2_status_label)
        vitals_layout.addStretch(1)

        vitals_btns_layout = QVBoxLayout()
        vitals_btns_layout.setContentsMargins(8, 8, 8, 8)
        vitals_btns_layout.setSpacing(12)

        self.btn_nibp_measure = QPushButton("MEDIR\nAHORA")
        self.btn_nibp_measure.setFixedHeight(64)
        self.btn_nibp_measure.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.btn_nibp_measure.clicked.connect(self._on_nibp_measure_clicked)

        self.btn_nibp_config = QPushButton("CONFIG.")
        self.btn_nibp_config.setFixedHeight(64)
        self.btn_nibp_config.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.btn_nibp_config.clicked.connect(self._open_nibp_program_dialog)

        vitals_top_row = QHBoxLayout()
        vitals_top_row.setContentsMargins(0, 0, 0, 0)
        vitals_top_row.setSpacing(12)
        vitals_top_row.addWidget(self.btn_nibp_measure, 1)
        vitals_top_row.addWidget(self.btn_nibp_config, 1)

        self.btn_nibp_history = QPushButton("HISTORIAL")
        self.btn_nibp_history.setMinimumHeight(80)
        self.btn_nibp_history.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.btn_nibp_history.clicked.connect(
            lambda: self.parent_window.show_nibp_history_screen()
            if self.parent_window and hasattr(self.parent_window, "show_nibp_history_screen")
            else None
        )

        self.btn_nibp_limits = QPushButton("LÍMITES")
        self.btn_nibp_limits.setMinimumHeight(80)
        self.btn_nibp_limits.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.btn_nibp_limits.clicked.connect(
            lambda: self.parent_window.show_nibp_limits_screen()
            if self.parent_window and hasattr(self.parent_window, "show_nibp_limits_screen")
            else None
        )

        vitals_bottom_row = QHBoxLayout()
        vitals_bottom_row.setContentsMargins(0, 0, 0, 0)
        vitals_bottom_row.setSpacing(18)
        vitals_bottom_row.addWidget(self.btn_nibp_history)
        vitals_bottom_row.addWidget(self.btn_nibp_limits)

        vitals_btns_layout.addLayout(vitals_top_row)
        vitals_btns_layout.addLayout(vitals_bottom_row)
        vitals_layout.addLayout(vitals_btns_layout)

        self.remaining_time_display = SimpleValueDisplay("T. Restante", "00:00", "")

        columna_4_layout.addWidget(self.vitals_card, 1)
        grid_params.addLayout(columna_4_layout, 0, 3)

        layout.addLayout(grid_params, 0, 0, 1, 2)

        # ==================== ÁREA GRÁFICA ====================
        self.pressure_plot = PressureWaveformWidget()
        self.pressure_plot.setMinimumHeight(310)
        self.graph_container = QFrame()
        self.graph_container.setObjectName("graph_card")
        graph_layout = QVBoxLayout(self.graph_container)
        graph_layout.setContentsMargins(10, 10, 10, 10)
        graph_layout.addWidget(self.pressure_plot)
        layout.addWidget(self.graph_container, 1, 1, 1, 1)

        # ==================== BOTONES DE CONTROL ====================
        buttons_row_layout = QHBoxLayout()
        buttons_row_layout.setContentsMargins(0, 0, 0, 0)
        buttons_row_layout.setSpacing(12)

        self.buttons_container = QFrame()
        self.buttons_container.setMinimumWidth(300)
        self.buttons_container.setObjectName("card")

        main_buttons_grid = QGridLayout(self.buttons_container)
        main_buttons_grid.setSpacing(10)
        main_buttons_grid.setContentsMargins(14, 14, 14, 14)
        for i in range(3):
            main_buttons_grid.setColumnStretch(i, 1)

        self.side_buttons_container = QFrame()
        self.side_buttons_container.setObjectName("card")
        self.side_buttons_container.setFixedWidth(180)
        self.side_buttons_container.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Preferred)

        side_buttons_col = QVBoxLayout(self.side_buttons_container)
        side_buttons_col.setSpacing(10)
        side_buttons_col.setContentsMargins(14, 14, 14, 14)

        self.action_buttons = {}
        self.stop_treatment_callback = getattr(self.parent_window, "stop_treatment", lambda: None)

        # Bloque principal 3x3
        main_button_config = [
            ("INICIAR", "#16a34a", getattr(self.parent_window, "start_treatment", lambda: None)),
            ("PAUSAR", "#f59e0b", getattr(self.parent_window, "pause_treatment", lambda: None)),
            ("REINFUNDIR", "nav", self._on_manual_return_clicked),
            ("INICIO DE\nCEBADO", "nav", getattr(self.parent_window, "start_priming", lambda: None)),
            ("DETENER\nCEBADO", "nav", getattr(self.parent_window, "stop_priming", lambda: None)),
            ("FINALIZAR\nTERAPIA", "#DD2911", getattr(self.parent_window, "_confirm_end_therapy", lambda: None)),
            ("PERFILES", "nav", self._open_profiles_dialog),
            ("Kt/V", "nav", getattr(self.parent_window, "show_ktv_screen", lambda: None)),
            ("RESUMEN\nTERAPIA", "nav", self.show_therapy_config),
        ]

        for i, (text, color_role, callback) in enumerate(main_button_config):
            btn = QPushButton("Reinfusión" if text == "REINFUNDIR" else text)
            btn.setFixedHeight(78)
            btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            btn.setProperty("color_role", color_role)
            if callback is not None:
                btn.clicked.connect(callback)
            if text == "REINFUNDIR":
                btn.setEnabled(False)
                self.btn_manual_return = btn
            self.action_buttons[text] = btn
            main_buttons_grid.addWidget(btn, i // 3, i % 3)

        # Tarjeta lateral independiente con 3 botones verticales
        side_button_config = [
            ("HEPARINA", "nav", self.show_heparin_config_screen),
            ("APLICAR\nBOLO", "nav", self.apply_bolus_clicked),
            ("SILENCIAR\nALARMA", "#D9534F", self.silence_alarms),
        ]

        for text, color_role, callback in side_button_config:
            btn = QPushButton(text)
            btn.setFixedSize(152, 78)
            btn.setProperty("color_role", color_role)
            btn.clicked.connect(callback)
            self.action_buttons[text] = btn
            side_buttons_col.addWidget(btn)

        buttons_row_layout.addWidget(self.buttons_container, 1)
        buttons_row_layout.addWidget(self.side_buttons_container, 0)

        layout.addLayout(buttons_row_layout, 1, 0, 1, 1)

    def apply_theme_styles(self, theme_name: str | None = None):
        tokens = ThemeManager.get_tokens(theme_name)
        palette = self.palette()
        palette.setColor(self.backgroundRole(), QColor(tokens["bg_main"]))
        self.setPalette(palette)
        self.setStyleSheet(f"DialysisScreen {{ background-color: {tokens['bg_main']}; }}")

        card_style = (
            f"QFrame#card, QFrame#graph_card {{ background-color: {tokens['bg_card']}; "
            f"border: 2px solid {tokens['border_card']}; border-radius: 16px; }}"
        )
        for card in (
            self.blood_card, self.dialysate_card, self.uf_card,
            self.vitals_card, self.graph_container, self.buttons_container,
            self.side_buttons_container
        ):
            card.setStyleSheet(card_style)

        lbl_size = tokens.get("font_size_param_label", "25px")
        val_size = tokens.get("font_size_param_val", "30px")
        unit_size = tokens.get("font_size_param_unit", "22px")
        large_size = tokens.get("font_size_val_large", "52px")
        title_size = tokens.get("font_size_card_title", "20px")
        vital_size = tokens.get("font_size_vital_val", "24px")

        title_style = (
            f"color: {tokens['title_color']}; font-size: {title_size}; font-weight: bold; "
            f"background: transparent; border: none; border-bottom: 2px solid {tokens['border_card']}; "
            f"padding-bottom: 6px; margin-bottom: 4px;"
        )
        for t_lbl in (self.blood_title, self.dialysate_title, self.uf_title, self.vitals_title):
            t_lbl.setFixedHeight(40)
            t_lbl.setStyleSheet(title_style)

        sublabel_style = f"font-size: {lbl_size}; color: {tokens['text_secondary']}; font-weight: 600; border: none;"
        for lbl in self.themed_sublabels:
            lbl.setStyleSheet(sublabel_style)

        unit_style = f"font-size: {unit_size}; color: {tokens['text_muted']}; font-weight: 600; border: none;"
        for u_lbl in self.themed_unit_labels:
            u_lbl.setStyleSheet(unit_style)

        mono = ThemeManager.DEFAULT_MONOSPACE_FONTS
        self.bfr_value.setStyleSheet(
            f"QLabel#bfr_value_large {{ color: {tokens['val_blood']}; font-family: {mono}; font-size: 110px; font-weight: bold; border: none; }}"
        )
        self.temp_value.setStyleSheet(
            f"QLabel#val_large_green {{ color: {tokens['val_temp']}; font-family: {mono}; font-size: 78px; font-weight: bold; border: none; }}"
        )
        self.uf_goal_val.setStyleSheet(
            f"QLabel#val_large_cyan {{ color: {tokens['val_uf']}; font-family: {mono}; font-size: 78px; font-weight: bold; border: none; }}"
        )

        val_secondary_style = (
            f"color: {tokens['val_venous']}; font-weight: bold; font-family: {mono}; font-size: 42px; border: none;"
        )
        for v_lbl in (self.cond_val, self.dfr_val_label, self.uf_rate_val, self.uf_rem_val, self.ktv_val):
            v_lbl.setStyleSheet(val_secondary_style)

        # self.uf_pulse_val.setStyleSheet(
        #     f"color: {tokens['warning']}; font-weight: bold; font-family: {mono}; font-size: 24px; border: none;"
        # )

        vital_large_size = "64px"
        self.nibp_value.setStyleSheet(
            f"QLabel#nibp_value_large {{ color: {tokens['val_vital_bp']}; font-weight: bold; font-size: {vital_large_size}; font-family: {mono}; border: none; }}"
        )
        self.hr_value.setStyleSheet(
            f"QLabel#hr_value_large {{ color: {tokens['val_vital_hr']}; font-weight: bold; font-size: {vital_large_size}; font-family: {mono}; border: none; }}"
        )
        self.hr_unit.setStyleSheet(f"color: {tokens['text_muted']}; font-size: 16px; margin-left: 4px; border: none;")
        self.spo2_value.setStyleSheet(
            f"QLabel#spo2_value_large {{ color: {tokens['val_vital_spo2']}; font-weight: bold; font-size: {vital_large_size}; font-family: {mono}; border: none; }}"
        )
        self.spo2_status_label.setStyleSheet(f"color: {tokens['text_muted']}; font-size: 16px; border: none;")

        is_mono = bool(tokens.get("monochrome", False))
        if is_mono:
            self.profile_btn_style = f"""
                QPushButton {{ background: #D9E0E8; color: #374151; font-weight: bold; font-size: 18px; border-radius: 10px; border: 2px solid #C5CDD6; min-height: 38px; padding: 4px 10px; }}
                QPushButton:hover {{ background: {tokens.get('primary_hover', '#C5CED6')}; }}
                QPushButton:pressed {{ background: {tokens.get('primary_pressed', '#B0B8C4')}; }}
            """
            self.profile_btn_active_style = """
                QPushButton { background: #9CA3AF; color: #111827; font-weight: bold; font-size: 18px; border-radius: 10px; border: 2px solid #6B7280; min-height: 38px; padding: 4px 10px; }
            """
        elif bool(tokens.get("is_dark", False)):
            self.profile_btn_style = f"""
                QPushButton {{ background: {tokens.get('nav_btn_bg', '#1E293B')}; color: #FFFFFF; font-weight: bold; font-size: 18px; border-radius: 10px; border: 2px solid {tokens.get('border_card', '#334155')}; min-height: 38px; padding: 4px 10px; }}
                QPushButton:pressed {{ background: {tokens.get('primary', '#3b82f6')}; }}
            """
            self.profile_btn_active_style = f"""
                QPushButton {{ background: {tokens.get('primary', '#3b82f6')}; color: #FFFFFF; font-weight: bold; font-size: 18px; border-radius: 10px; border: 2px solid {tokens.get('primary_hover', '#60a5fa')}; min-height: 38px; padding: 4px 10px; }}
            """
        else:
            self.profile_btn_style = f"""
                QPushButton {{ background: {tokens['nav_btn_bg']}; color: #ffffff; font-weight: bold; font-size: 18px; border-radius: 10px; border: 2px solid {tokens['primary']}; min-height: 38px; padding: 4px 10px; }}
                QPushButton:pressed {{ background: {tokens['primary']}; }}
            """
            self.profile_btn_active_style = """
                QPushButton { background: #16a34a; color: #ffffff; font-weight: bold; font-size: 18px; border-radius: 10px; border: 2px solid #14532d; min-height: 38px; padding: 4px 10px; }
                QPushButton:pressed { background: #15803d; }
            """
        self._refresh_conductivity_profile_button()
        self._refresh_uf_profile_button()

        btn_nibp_fg = tokens['text_primary'] if is_mono else "#ffffff"
        btn_nibp_border = f"1px solid {tokens['border_input']}" if is_mono else f"1px solid {tokens['border_card']}"
        vitals_btn_style = f"""
            QPushButton {{
                background-color: {tokens['nav_btn_bg']};
                color: {btn_nibp_fg};
                font-size: 20px;
                font-weight: bold;
                border-radius: 8px;
                padding: 4px 4px;
                border: {btn_nibp_border};
            }}
            QPushButton:hover {{ background-color: {tokens['primary_hover'] if is_mono else tokens['primary']}; }}
            QPushButton:disabled {{
                background-color: {tokens.get('btn_disabled_bg', '#cbd5e1')};
                color: {tokens.get('btn_disabled_text', '#64748b')};
            }}
        """
        for v_btn in (self.btn_nibp_measure, self.btn_nibp_config, self.btn_nibp_history, self.btn_nibp_limits):
            v_btn.setStyleSheet(vitals_btn_style)

        for btn in getattr(self, "blood_flow_buttons", []):
            btn.setStyleSheet(self._button_style("nav", btn.isEnabled()))

        for text, btn in self.action_buttons.items():
            role = btn.property("color_role")
            bg = tokens["nav_btn_bg"] if role == "nav" else role
            btn.setStyleSheet(self._button_style(bg, btn.isEnabled()))

        self._update_blood_pump_button_state()
        self.set_nibp_available(self._is_nibp_available())

    def update_values(self, new_values: dict):
        """Update all displayed values."""
        self.current_values = new_values

        uf_rate_l_h = safe_float(self.current_values.get("ultraFilterPumpSpeed", 0.0), 0.0)
        self.uf_rate_val.setText(f"{uf_rate_l_h:.2f} L/hora")

        uf_goal = safe_float(self.current_values.get("uf_goal_liters", 0.0), 0.0)
        self.uf_goal_val.setText(f"{uf_goal:.2f}")

        uf_pulse_count = safe_float(self.current_values.get("ultraFilterCycleCount", 0.0), 0.0)
        uf_removed = litros_removidos(int(uf_pulse_count))
        self.uf_rem_val.setText(f"{uf_removed:.2f} L")

        # pulse_display = int(uf_pulse_count) if uf_pulse_count is not None else 0
        # self.uf_pulse_val.setText(str(pulse_display))

        venous_pressure = safe_float(self.current_values.get("bloodVenousPressureData", 0.0), 0.0)
        arterial_pressure = safe_float(self.current_values.get("bloodArteryPressureData", 0.0), 0.0)
        self.pressure_plot.add_values(arterial_pressure, venous_pressure)

        pd_in = self.current_values.get("dialyPresIFProcessData", 0.0)
        pd_out = self.current_values.get("dialyPresOFProcessData", 0.0)
        try:
            ptm_calculated = calculo_ptm(pd_in, pd_out, arterial_pressure, venous_pressure)
        except Exception:
            ptm_calculated = 0.0
        self.current_values["CALC_PTM"] = ptm_calculated

        parameter_mapping = {
            "dialyCondVariableData":    self.cond_val,
            "bloodFlowVariableData":    self.bfr_value,
            "balanceChamberSetTiming":  self.dfr_val_label,
            "dialyTempIFProcessData":   self.temp_value,
            "ktv_projectado":           self.ktv_val,
        }

        for tag, widget in parameter_mapping.items():
            if tag == "dialyTempIFProcessData":
                if hasattr(self, 'parent_window') and hasattr(self.parent_window, '_get_temperature_display_value'):
                    value = self.parent_window._get_temperature_display_value()
                else:
                    value = self.current_values.get(tag, 0.0)
            else:
                value = self.current_values.get(tag, 0.0)
            self._set_label_value(tag, widget, value)

        if hasattr(self, 'parent_window') and hasattr(self.parent_window, 'state'):
            self.update_state(self.parent_window.state.current_phase)
        else:
            self._update_blood_pump_button_state()
            self._update_manual_return_button_state()
        self.set_nibp_available(self._is_nibp_available())
        self._refresh_conductivity_profile_button()
        self._refresh_uf_profile_button()

    def _uf_removed_liters(self) -> float:
        pulses = int(safe_float(self.current_values.get("ultraFilterCycleCount", 0.0), 0.0))
        return float(litros_removidos(pulses))


    def _time_to_decimal_hours(self, time_str: str) -> float:
        try:
            if ":" not in time_str:
                return 0.0
            h, m = map(int, time_str.split(":"))
            return h + (m / 60.0)
        except Exception:
            return 0.0

    def update_air_bubble_indicator(self, value):
        if not hasattr(self, "air_indicator") or self.air_indicator is None:
            return
        tokens = ThemeManager.get_tokens()
        is_mono = bool(tokens.get("monochrome", False))
        if value == 1.0 or value == 1:
            self.air_indicator.setText("¡BURBUJA DE AIRE!")
            bg_col = tokens['nav_btn_active'] if is_mono else tokens['danger']
            fg_col = tokens['text_primary'] if is_mono else "#ffffff"
            border_style = f"1px solid {tokens['border_strong']}" if is_mono else "none"
        else:
            self.air_indicator.setText("DETECTOR DE AIRE: OK")
            bg_col = tokens['primary'] if is_mono else tokens['success']
            fg_col = tokens['text_primary'] if is_mono else "#ffffff"
            border_style = f"1px solid {tokens['border_input']}" if is_mono else "none"

        self.air_indicator.setStyleSheet(f"""
            background-color: {bg_col};
            color: {fg_col};
            font-weight: bold;
            border-radius: 8px;
            font-size: 18px;
            border: {border_style};
        """)

    def apply_bolus_clicked(self):
        """Delegado para aplicar bolo desde botonera de Diálisis."""
        if self.parent_window and hasattr(self.parent_window, 'heparin_config_screen'):
            self.parent_window.heparin_config_screen.apply_bolus()

    def show_heparin_config_screen(self):
        if self.parent_window and hasattr(self.parent_window, "show_heparin_config_screen"):
            self.parent_window.show_heparin_config_screen()

    def silence_alarms(self):
        """Llama a acknowledge_all_alarms() y silencia el buzzer de límites NIBP si está activo."""
        if self.parent_window and hasattr(self.parent_window, 'alarms_screen'):
            alarms_screen = self.parent_window.alarms_screen
            if hasattr(alarms_screen, 'acknowledge_all_alarms'):
                alarms_screen.acknowledge_all_alarms()
        if self.parent_window:
            nibp_grafcet = getattr(self.parent_window, "nibp_limits_grafcet", None)
            if nibp_grafcet is not None and getattr(nibp_grafcet, "alarm_active", False):
                nibp_grafcet.silence_buzzer()
                if hasattr(self.parent_window, "update_led_bar_state"):
                    self.parent_window.update_led_bar_state()

    def _on_nibp_measure_clicked(self):
        if self.parent_window:
            if hasattr(self.parent_window, "_on_nibp_measure_requested"):
                self.parent_window._on_nibp_measure_requested()
            if hasattr(self.parent_window, "_on_nibp_measure_requested_for_history"):
                self.parent_window._on_nibp_measure_requested_for_history()

    def _is_nibp_available(self) -> bool:
        if not self.parent_window:
            return False
        nibp = getattr(self.parent_window, "nibp", None)
        if nibp is None:
            return False
        enabled = bool(getattr(nibp, "_is_enabled", True))
        connected = bool(getattr(nibp, "is_connected", False))
        return enabled and connected

    def set_nibp_available(self, available: bool):
        gemma_state = getattr(getattr(self.parent_window, "state", None), "current_gemma_state", None)
        code = getattr(gemma_state, "code", None)
        effective = bool(available) and code not in ("PZ", "F3", "D1", "D2", "A5")
        if hasattr(self, "btn_nibp_measure") and self.btn_nibp_measure is not None:
            self.btn_nibp_measure.setEnabled(effective)
        if hasattr(self, "btn_nibp_config") and self.btn_nibp_config is not None:
            self.btn_nibp_config.setEnabled(effective)

    def set_nibp_measure_enabled(self, enabled: bool):
        if hasattr(self, "btn_nibp_measure") and self.btn_nibp_measure is not None:
            self.btn_nibp_measure.setEnabled(bool(enabled) and self._is_nibp_available())

    def update_nibp_error(self, error_code: str, error_text: str):
        if error_code == "M15" and "fallo repetido" in error_text:
            self.set_nibp_measure_enabled(False)
        else:
            self.set_nibp_measure_enabled(True)

    def clear_nibp_error(self):
        self.set_nibp_measure_enabled(True)

    def _format_display_value(self, tag: str, value):
        val_float = safe_float(value, 0.0)

        if tag in {"bloodArteryPressureData", "bloodVenousPressureData"}:
            try:
                return f"{val_float:.1f} mmHg"
            except (TypeError, ValueError):
                return str(val_float)

        if tag == "CALC_PTM":
            try:
                return f"{val_float:.2f} mmHg"
            except (TypeError, ValueError):
                return str(val_float)

        if tag == "dialyCondVariableData":
            try:
                return f"{val_float:.2f} mS/cm"
            except (TypeError, ValueError):
                return str(val_float)

        if tag == "bloodFlowVariableData":
            try:
                return f"{val_float:.0f}"
            except (TypeError, ValueError):
                return str(val_float)

        if tag == "balanceChamberSetTiming":
            try:
                return f"{val_float:.0f} mL/min"
            except (TypeError, ValueError):
                return str(val_float)

        if tag == "dialyTempIFProcessData":
            try:
                return f"{val_float:5.1f}"
            except (TypeError, ValueError):
                return str(val_float)

        if tag in {"UF Total", "uf_goal_liters"}:
            try:
                return f"{val_float:.2f} L"
            except (TypeError, ValueError):
                return str(val_float)

        if tag in {"ktv_acumulado", "ktv_projectado"}:
            try:
                return f"{val_float:.2f}"
            except (TypeError, ValueError):
                return str(val_float)

        return str(val_float)

    def _set_label_value(self, tag: str, widget: QLabel, value):
        widget.setText(self._format_display_value(tag, value))

    def _button_style(self, background_color: str, enabled: bool = True):
        tokens = ThemeManager.get_tokens()
        if bool(tokens.get("monochrome", False)):
            if not enabled:
                return f"""
                    QPushButton {{
                        background: {tokens['btn_disabled_bg']};
                        color: {tokens['btn_disabled_text']};
                        font-weight: bold;
                        font-size: 20px;
                        border-radius: 12px;
                        border: 2px solid {tokens['border_card']};
                    }}
                """
            return f"""
                QPushButton {{
                    background: #D9E0E8;
                    color: #6B7280;
                    font-weight: bold;
                    font-size: 20px;
                    border-radius: 12px;
                    border: 2px solid #C5CDD6;
                }}
                QPushButton:hover {{
                    background: {tokens['primary_hover']};
                    color: #6B7280;
                }}
                QPushButton:pressed {{
                    background: {tokens['primary_pressed']};
                    color: #6B7280;
                }}
            """

        if not enabled:
            return f"""
                QPushButton {{
                    background: {tokens['btn_disabled_bg']};
                    color: {tokens['btn_disabled_text']};
                    font-weight: bold;
                    font-size: 20px;
                    border-radius: 12px;
                    border: 2px solid {tokens['border_card']};
                }}
            """

        resolved_bg = tokens["nav_btn_bg"] if background_color in ("nav", "#06298a") else background_color
        return f"""
            QPushButton {{
                background: {resolved_bg};
                color: #ffffff;
                font-weight: bold;
                font-size: 20px;
                border-radius: 12px;
                border: 2px solid {tokens['border_strong']};
            }}
            QPushButton:hover {{
                background: {tokens['primary']};
            }}
            QPushButton:pressed {{
                background: {tokens['primary_pressed']};
            }}
        """

    def on_user_boolean_command(self, tag, state):
        self.request_boolean_change.emit(tag, state)

    def set_start_stop_buttons_state(self, enable_start: bool, enable_stop: bool, enable_pause: bool):
        tokens = ThemeManager.get_tokens()
        btn_iniciar = self.action_buttons.get("INICIAR")
        btn_detener = self.action_buttons.get("DETENER")
        btn_pausar = self.action_buttons.get("PAUSAR")

        if btn_iniciar:
            btn_iniciar.setEnabled(enable_start)
            btn_iniciar.setStyleSheet(self._button_style(tokens["success"], enable_start))

        if btn_detener:
            btn_detener.setEnabled(enable_stop)
            btn_detener.setStyleSheet(self._button_style(tokens["danger"], enable_stop))

        if btn_pausar:
            btn_pausar.setEnabled(enable_pause)
            btn_pausar.setStyleSheet(self._button_style(tokens["warning"], enable_pause))

    def show_therapy_config(self):
        if self.parent_window and hasattr(self.parent_window, "show_therapy_config_screen"):
            self.parent_window.show_therapy_config_screen()

    def show_patient_config(self):
        if self.parent_window and hasattr(self.parent_window, "show_patient_config_screen"):
            self.parent_window.show_patient_config_screen()

    def update_therapy_times(self, elapsed_str: str, remaining_str: str):
        if hasattr(self, 'elapsed_time_display') and self.elapsed_time_display:
            self.elapsed_time_display.set_time_value(elapsed_str)
        if hasattr(self, 'remaining_time_display') and self.remaining_time_display:
            self.remaining_time_display.set_time_value(remaining_str)

    def update_nibp_measurement(self, sys_mmhg: int, dia_mmhg: int, map_mmhg: int, hr_bpm: int):
        if sys_mmhg >= 0 and dia_mmhg >= 0:
            self.nibp_value.setText(f"{sys_mmhg} / {dia_mmhg}")
        else:
            self.nibp_value.setText("-- / --")

        if hr_bpm >= 0:
            self.last_valid_nibp_hr = hr_bpm
            self._update_hr_display()
        else:
            self._update_hr_display()

    def update_spo2(self, data):
        if not data:
            self.spo2_value.setText("-- %")
            self.spo2_status_label.setText("")
            self._update_hr_display()
            return

        value = data.get("spo2")
        self.spo2_value.setText(f"{value} %" if value is not None else "-- %")

        pr = data.get("pr")
        if pr is not None and isinstance(pr, (int, float)) and not isinstance(pr, bool):
            self.last_spo2_pulse = pr
        self._update_hr_display()

        if data.get("sensor_off"):
            status_text = "Sensor desconectado"
        elif data.get("no_finger"):
            status_text = "Sin dedo"
        elif data.get("no_pulse"):
            status_text = "Sin pulso"
        elif data.get("searching"):
            status_text = "Buscando…"
        elif data.get("signal_weak"):
            status_text = "Señal débil"
        else:
            status_text = ""
        self.spo2_status_label.setText(status_text)

    def _update_hr_display(self):
        spo2_enabled = False
        if hasattr(self, "parent_window") and hasattr(self.parent_window, "nibp_screen"):
            nibp_screen = self.parent_window.nibp_screen
            if hasattr(nibp_screen, "_config") and isinstance(nibp_screen._config, dict):
                spo2_enabled = bool(nibp_screen._config.get("spo2_enabled", False))

        if (
            spo2_enabled
            and hasattr(self, "last_spo2_pulse")
            and self.last_spo2_pulse is not None
            and isinstance(self.last_spo2_pulse, (int, float))
            and not isinstance(self.last_spo2_pulse, bool)
        ):
            self.hr_value.setText(str(int(self.last_spo2_pulse)))
        elif (
            getattr(self, "last_valid_nibp_hr", None) is not None
            and self.last_valid_nibp_hr >= 0
        ):
            self.hr_value.setText(str(self.last_valid_nibp_hr))
        else:
            self.hr_value.setText("--")

    def on_spo2_checkbox_changed(self):
        self._update_hr_display()

    def _open_nibp_program_dialog(self):
        from gui.therapy.nibp_config_screen import INTERVAL_OPTIONS_MIN

        nibp_screen = getattr(self.parent_window, "nibp_screen", None)
        if nibp_screen is not None and hasattr(nibp_screen, "_load_config"):
            nibp_screen._config = nibp_screen._load_config()
            if hasattr(nibp_screen, "_apply_config_to_ui"):
                nibp_screen._apply_config_to_ui()
            cfg = dict(nibp_screen._config)
        else:
            cfg = {"interval_min": 15, "spo2_enabled": False}

        tokens = ThemeManager.get_tokens()
        is_mono = bool(tokens.get("monochrome", False))
        dialog_bg = tokens.get("bg_card", tokens.get("bg_main", "#ebebeb"))
        dialog_border = tokens.get("border_strong", tokens.get("border_card", "#9ca3af"))
        text_primary = tokens.get("text_primary", "#1e293b")
        bg_input = tokens.get("bg_input", "#e2e8f0")
        accent = tokens.get("accent", "#3b82f6")
        accept_bg = tokens.get("success", "#16a34a")
        accept_fg = text_primary if is_mono else "#ffffff"
        cancel_bg = tokens.get("bg_card_alt", "#D9E0E8") if is_mono else tokens.get("nav_btn_bg", "#0f172a")
        cancel_fg = text_primary if is_mono else "#ffffff"

        dialog = QDialog(self.window())
        dialog.setWindowTitle("Programar presión arterial")
        dialog.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog)
        dialog.setModal(True)
        dialog.setStyleSheet(f"""
            QDialog {{
                background-color: {dialog_bg};
                border: 2px solid {dialog_border};
                border-radius: 12px;
            }}
        """)

        dlg_layout = QVBoxLayout(dialog)
        dlg_layout.setContentsMargins(24, 24, 24, 24)
        dlg_layout.setSpacing(16)

        title_lbl = QLabel("Programar presión arterial")
        title_lbl.setAlignment(Qt.AlignCenter)
        title_lbl.setStyleSheet(
            f"color: {text_primary}; font-size: 24px; font-weight: bold; background: transparent; border: none;"
        )
        dlg_layout.addWidget(title_lbl)

        radio_style = f"""
            QRadioButton {{ color: {text_primary}; font-size: 20px; font-weight: 600; background: transparent; spacing: 10px; }}
            QRadioButton::indicator {{ width: 26px; height: 26px; border: 2px solid {dialog_border}; border-radius: 13px; background: {bg_input}; }}
            QRadioButton::indicator:checked {{ background-color: {accent}; border-color: {accent}; }}
        """
        saved_interval = cfg.get("interval_min", 15)
        if saved_interval not in INTERVAL_OPTIONS_MIN:
            saved_interval = INTERVAL_OPTIONS_MIN[0]

        interval_group = QButtonGroup(dialog)
        interval_radios = {}
        for minutes in INTERVAL_OPTIONS_MIN:
            rb = QRadioButton(f"{minutes} minutos")
            rb.setStyleSheet(radio_style)
            rb.setChecked(minutes == saved_interval)
            interval_group.addButton(rb, minutes)
            interval_radios[minutes] = rb
            dlg_layout.addWidget(rb)

        chk_spo2 = QCheckBox("SpO2")
        chk_spo2.setStyleSheet(f"""
            QCheckBox {{ color: {text_primary}; font-size: 20px; font-weight: bold; background: transparent; spacing: 10px; }}
            QCheckBox::indicator {{ width: 28px; height: 28px; border: 2px solid {dialog_border}; border-radius: 4px; background: {bg_input}; }}
            QCheckBox::indicator:checked {{ background-color: {accent}; border-color: {accent}; }}
        """)
        chk_spo2.setChecked(bool(cfg.get("spo2_enabled", False)))
        if nibp_screen is not None and hasattr(nibp_screen, "_on_chk_spo2_toggled"):
            chk_spo2.toggled.connect(nibp_screen._on_chk_spo2_toggled)
        dlg_layout.addWidget(chk_spo2)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(14)

        btn_accept = QPushButton("Aceptar")
        btn_accept.setFixedHeight(64)
        btn_accept.setCursor(Qt.PointingHandCursor)
        btn_accept.setStyleSheet(
            f"QPushButton {{ background-color: {accept_bg}; color: {accept_fg}; font-size: 20px; font-weight: bold; border-radius: 10px; border: none; }}"
        )
        btn_accept.clicked.connect(dialog.accept)

        btn_cancel = QPushButton("Cancelar")
        btn_cancel.setFixedHeight(64)
        btn_cancel.setCursor(Qt.PointingHandCursor)
        btn_cancel.setStyleSheet(
            f"QPushButton {{ background-color: {cancel_bg}; color: {cancel_fg}; font-size: 20px; font-weight: bold; border-radius: 10px; border: none; }}"
        )
        btn_cancel.clicked.connect(dialog.reject)

        btn_row.addWidget(btn_accept, 1)
        btn_row.addWidget(btn_cancel, 1)
        dlg_layout.addLayout(btn_row)

        dialog.resize(440, 460)
        if dialog.exec() == QDialog.Accepted and nibp_screen is not None:
            selected_interval = interval_group.checkedId()
            if selected_interval not in INTERVAL_OPTIONS_MIN:
                selected_interval = saved_interval
            nibp_screen._config["interval_min"] = selected_interval
            nibp_screen._config["auto_during_therapy"] = True
            nibp_screen._save_config()
            if hasattr(nibp_screen, "_apply_config_to_ui"):
                nibp_screen._apply_config_to_ui()
            nibp_screen.settings_applied.emit(dict(nibp_screen._config))

    def set_priming_buttons_state(self, enable_start_priming: bool, enable_stop_priming: bool):
        btn_start_priming = (
            self.action_buttons.get("INICIO DE\nCEBADO")
            or self.action_buttons.get("INICIAR\nCEBADO")
            or self.action_buttons.get("INICIAR CEBADO")
        )
        btn_stop_priming = self.action_buttons.get("DETENER\nCEBADO") or self.action_buttons.get("DETENER CEBADO")

        if btn_start_priming:
            btn_start_priming.setEnabled(enable_start_priming)
            btn_start_priming.setStyleSheet(self._button_style("nav", enable_start_priming))

        if btn_stop_priming:
            btn_stop_priming.setEnabled(enable_stop_priming)
            btn_stop_priming.setStyleSheet(self._button_style("nav", enable_stop_priming))

    def _emit_blood_flow_setpoint(self, new_value: float):
        value = max(0.0, float(new_value))
        self.current_values["bloodFlowControlSetPoint"] = value
        self.request_setpoint_change.emit("bloodFlowControlSetPoint", value)

    def _step_blood_flow(self, delta: float):
        current = safe_float(self.current_values.get("bloodFlowControlSetPoint", 0.0), 0.0)
        self._emit_blood_flow_setpoint(max(0.0, current + delta))

    def _open_blood_flow_numpad(self):
        current = safe_float(self.current_values.get("bloodFlowControlSetPoint", 0.0), 0.0)
        dialog = NumpadDialog(self, initial_value=f"{current:g}", title="Flujo de Sangre (Qb)", step=50)
        if dialog.exec():
            new_value = dialog.get_value()
            if new_value is not None:
                self._emit_blood_flow_setpoint(max(0.0, float(new_value)))

    def _open_temperature_numpad(self):
        current = safe_float(self.current_values.get("dialyTempControlSetPoint", 0.0), 0.0)
        current_int = int(round(current))
        dialog = NumpadDialog(
            self,
            initial_value=str(current_int),
            title="Temperatura",
            step=1,
            allow_decimal=False,
        )
        if dialog.exec():
            new_value = dialog.get_value()
            if new_value is not None:
                temp_int = int(round(max(0.0, float(new_value))))
                self.current_values["dialyTempControlSetPoint"] = float(temp_int)
                self.request_setpoint_change.emit("dialyTempControlSetPoint", float(temp_int))

    def _show_uf_warning(self, msg: str, clave: str | None = None, **campos):
        if self.parent_window:
            if clave and hasattr(self.parent_window, "show_catalog_message"):
                self.parent_window.show_catalog_message(clave, **campos)
            elif hasattr(self.parent_window, "show_ack_alert"):
                self.parent_window.show_ack_alert(msg)
            elif hasattr(self.parent_window, "show_warning_message"):
                self.parent_window.show_warning_message(msg, 4000)

    def _get_uf_recalculation_inputs(self) -> tuple[float, float]:
        if self.parent_window and hasattr(self.parent_window, "get_uf_recalculation_inputs"):
            return self.parent_window.get_uf_recalculation_inputs()
        hours = safe_float(self.current_values.get("heparineTherapyHours", 0.0), 0.0)
        minutes = safe_float(self.current_values.get("heparineTherapyMinutes", 0.0), 0.0)
        return 0.0, max(0.0, (hours * 60.0) + minutes)

    def _open_uf_goal_numpad(self):
        current = safe_float(self.current_values.get("uf_goal_liters", 0.0), 0.0)
        dialog = NumpadDialog(self, initial_value=f"{current:g}", title="Objetivo Total de UF (L)", step=0.1)
        if dialog.exec():
            new_value = dialog.get_value()
            if new_value is not None:
                goal_l = max(0.0, float(new_value))
                if self.parent_window and hasattr(self.parent_window, "is_uf_profile_active") and self.parent_window.is_uf_profile_active():
                    if self.parent_window.set_uf_goal(goal_l, show_message=True):
                        self.uf_goal_val.setText(f"{goal_l:.2f}")
                        self.uf_rate_val.setText(f"{self.current_values['ultraFilterPumpSpeed']:.2f} L/hora")
                    return
                removed_liters, remaining_minutes = self._get_uf_recalculation_inputs()
                res = calcular_tasa_uf_desde_objetivo(goal_l, removed_liters, remaining_minutes)
                if res is None:
                    self._show_uf_warning("No queda tiempo de terapia para recalcular la UF.", clave="UF_SIN_TIEMPO")
                    return
                rate_l_h, ml_min = res
                if max(0.0, goal_l - removed_liters) / (remaining_minutes / 60.0) > UF_MAX_LITROS_POR_HORA:
                    self._show_uf_warning("Flujo UF fuera de rango (máximo 4.00 L/h)", clave="UF_FUERA_RANGO", max_rate="4.00")
                    return
                if self.parent_window and hasattr(self.parent_window, "set_uf_goal"):
                    if not self.parent_window.set_uf_goal(goal_l, show_message=True):
                        return
                else:
                    self.current_values["uf_goal_liters"] = goal_l
                self.uf_goal_val.setText(f"{goal_l:.2f}")
                self.current_values["ultraFilterPumpSpeed"] = rate_l_h
                self.uf_rate_val.setText(f"{rate_l_h:.2f} L/hora")
                self.request_setpoint_change.emit("ultraFilterPumpSpeed", min(ml_min, UF_MAX_ML_POR_MINUTO))

    def _open_uf_rate_numpad(self):
        current_l_h = safe_float(self.current_values.get("ultraFilterPumpSpeed", 0.0), 0.0)
        dialog = NumpadDialog(self, initial_value=f"{current_l_h:g}", title="Tasa de UF (L/h)", step=0.1)
        if dialog.exec():
            new_value = dialog.get_value()
            if new_value is not None:
                val_l_h = float(new_value)
                if val_l_h > UF_MAX_LITROS_POR_HORA:
                    self._show_uf_warning("Flujo UF fuera de rango (máximo 4.00 L/h)", clave="UF_FUERA_RANGO", max_rate="4.00")
                    return
                val_l_h = max(0.0, val_l_h)
                removed_liters, remaining_minutes = self._get_uf_recalculation_inputs()
                if remaining_minutes <= 0.0:
                    self._show_uf_warning("No queda tiempo de terapia para recalcular la UF.")
                    return
                hours_left = remaining_minutes / 60.0
                new_goal = round(removed_liters + (val_l_h * hours_left), 2)
                if self.parent_window and hasattr(self.parent_window, "prepare_uf_manual_rate"):
                    if not self.parent_window.prepare_uf_manual_rate(val_l_h, show_message=True):
                        return
                    new_goal = self.current_values["uf_goal_liters"]
                elif self.parent_window and hasattr(self.parent_window, "set_uf_goal"):
                    if not self.parent_window.set_uf_goal(new_goal, show_message=True):
                        return
                else:
                    self.current_values["uf_goal_liters"] = new_goal
                ml_min = convertir_litros_h_a_ml_min(val_l_h)
                self.uf_goal_val.setText(f"{new_goal:.2f}")
                self.current_values["ultraFilterPumpSpeed"] = val_l_h
                self.uf_rate_val.setText(f"{val_l_h:.2f} L/hora")
                self.request_setpoint_change.emit("ultraFilterPumpSpeed", min(ml_min, UF_MAX_ML_POR_MINUTO))

    def _open_dialysate_flow_numpad(self):
        raw_timing = safe_float(self.current_values.get("balanceChamberSetTiming", 0.0), 0.0)
        initial_flow = convertir_ciclos_a_flujo(raw_timing) if 0.0 < raw_timing < 50.0 else raw_timing
        initial_str = f"{initial_flow:.0f}" if initial_flow > 0 else "0"
        dialog = NumpadDialog(self, initial_value=initial_str, title="Flujo Dializante (mL/min)", step=50)
        if dialog.exec():
            new_value = dialog.get_value()
            if new_value is not None:
                flow_ml_min = max(0.0, float(new_value))
                cycles_value = convertir_flujo_a_ciclos(flow_ml_min)
                self.dfr_val_label.setText(f"{flow_ml_min:.0f} mL/min")
                self.request_setpoint_change.emit("balanceChamberSetTiming", cycles_value)

    def _open_conductivity_numpad(self):
        current = safe_float(self.current_values.get("dialyCondControlSetPoint", 0.0), 0.0)
        dialog = NumpadDialog(self, initial_value=f"{current:g}", title="Conductividad (mS/cm)", step=0.1)
        if dialog.exec():
            new_value = dialog.get_value()
            if new_value is not None:
                cond_val = max(0.0, float(new_value))
                self.current_values["dialyCondControlSetPoint"] = cond_val
                self.request_setpoint_change.emit("dialyCondControlSetPoint", cond_val)

    def _open_profiles_dialog(self):
        tokens = ThemeManager.get_tokens()
        is_mono = bool(tokens.get("monochrome", False))
        dialog_bg = tokens.get("bg_card", tokens.get("bg_main", "#ebebeb"))
        dialog_border = tokens.get("border_strong", tokens.get("border_card", "#9ca3af"))
        text_primary = tokens.get("text_primary", "#1e293b")
        close_bg = tokens.get("bg_card_alt", "#D9E0E8") if is_mono else tokens.get("nav_btn_bg", "#0f172a")
        close_fg = text_primary if is_mono else "#ffffff"

        dialog = QDialog(self.window())
        dialog.setWindowTitle("Perfiles")
        dialog.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog)
        dialog.setModal(True)
        dialog.setStyleSheet(f"""
            QDialog {{
                background-color: {dialog_bg};
                border: 2px solid {dialog_border};
                border-radius: 12px;
            }}
        """)

        dlg_layout = QVBoxLayout(dialog)
        dlg_layout.setContentsMargins(24, 24, 24, 24)
        dlg_layout.setSpacing(16)

        title_lbl = QLabel("Perfiles")
        title_lbl.setAlignment(Qt.AlignCenter)
        title_lbl.setStyleSheet(
            f"color: {text_primary}; font-size: 24px; font-weight: bold; background: transparent; border: none;"
        )
        dlg_layout.addWidget(title_lbl)

        self._dlg_btn_conductivity_profile = QPushButton("Perfil Na+")
        self._dlg_btn_conductivity_profile.setFixedHeight(74)
        self._dlg_btn_conductivity_profile.setCursor(Qt.PointingHandCursor)

        self._dlg_btn_uf_profile = QPushButton("Perfil UF")
        self._dlg_btn_uf_profile.setFixedHeight(74)
        self._dlg_btn_uf_profile.setCursor(Qt.PointingHandCursor)

        def _refresh_dialog_buttons():
            cond_active = bool(
                self.parent_window
                and hasattr(self.parent_window, "is_conductivity_profile_active")
                and self.parent_window.is_conductivity_profile_active()
            )
            if cond_active:
                self._dlg_btn_conductivity_profile.setText("Perfil Na+ ACTIVO")
                self._dlg_btn_conductivity_profile.setStyleSheet(self.profile_btn_active_style)
            else:
                self._dlg_btn_conductivity_profile.setText("Perfil Na+")
                self._dlg_btn_conductivity_profile.setStyleSheet(self.profile_btn_style)

            uf_active = bool(
                self.parent_window
                and hasattr(self.parent_window, "is_uf_profile_active")
                and self.parent_window.is_uf_profile_active()
            )
            if uf_active:
                self._dlg_btn_uf_profile.setText("Perfil UF ACTIVO")
                self._dlg_btn_uf_profile.setStyleSheet(self.profile_btn_active_style)
            else:
                self._dlg_btn_uf_profile.setText("Perfil UF")
                self._dlg_btn_uf_profile.setStyleSheet(self.profile_btn_style)

        def _on_cond():
            self._on_open_conductivity_profile()
            _refresh_dialog_buttons()

        def _on_uf():
            self._on_open_uf_profile()
            _refresh_dialog_buttons()

        self._dlg_btn_conductivity_profile.clicked.connect(_on_cond)
        self._dlg_btn_uf_profile.clicked.connect(_on_uf)
        _refresh_dialog_buttons()

        dlg_layout.addWidget(self._dlg_btn_conductivity_profile)
        dlg_layout.addWidget(self._dlg_btn_uf_profile)

        btn_close = QPushButton("Cerrar")
        btn_close.setFixedHeight(58)
        btn_close.setCursor(Qt.PointingHandCursor)
        btn_close.setStyleSheet(
            f"QPushButton {{ background-color: {close_bg}; color: {close_fg}; font-size: 20px; font-weight: bold; border-radius: 10px; border: none; }}"
        )
        btn_close.clicked.connect(dialog.close)
        dlg_layout.addWidget(btn_close)

        dialog.resize(420, 340)
        try:
            dialog.exec()
        finally:
            self._dlg_btn_conductivity_profile = None
            self._dlg_btn_uf_profile = None

    def _on_open_conductivity_profile(self):
        if not self.parent_window:
            return
        if (
            hasattr(self.parent_window, "can_configure_conductivity_profile")
            and hasattr(self.parent_window, "is_conductivity_profile_active")
            and hasattr(self.parent_window, "disable_conductivity_profile")
        ):
            can_open, _msg = self.parent_window.can_configure_conductivity_profile()
            if not can_open and self.parent_window.is_conductivity_profile_active():
                self.parent_window.disable_conductivity_profile(show_message=True)
                self._refresh_conductivity_profile_button()
                return
        if hasattr(self.parent_window, "show_conductivity_profile_screen"):
            self.parent_window.show_conductivity_profile_screen()
            self._refresh_conductivity_profile_button()

    def _refresh_conductivity_profile_button(self):
        btn = getattr(self, "_dlg_btn_conductivity_profile", None)
        if btn is None:
            return
        is_active = False
        if self.parent_window and hasattr(self.parent_window, "is_conductivity_profile_active"):
            is_active = bool(self.parent_window.is_conductivity_profile_active())
        if is_active:
            btn.setText("Perfil Na+ ACTIVO")
            btn.setStyleSheet(self.profile_btn_active_style)
        else:
            btn.setText("Perfil Na+")
            btn.setStyleSheet(self.profile_btn_style)

    def _on_open_uf_profile(self):
        if not self.parent_window:
            return
        if (
            hasattr(self.parent_window, "can_configure_uf_profile")
            and hasattr(self.parent_window, "is_uf_profile_active")
            and hasattr(self.parent_window, "disable_uf_profile")
        ):
            can_open, msg = self.parent_window.can_configure_uf_profile()
            if not can_open:
                self._show_uf_warning(msg)
                return
        if hasattr(self.parent_window, "show_uf_profile_screen"):
            self.parent_window.show_uf_profile_screen()
            self._refresh_uf_profile_button()

    def _refresh_uf_profile_button(self):
        btn = getattr(self, "_dlg_btn_uf_profile", None)
        if btn is None:
            return
        is_active = False
        if self.parent_window and hasattr(self.parent_window, "is_uf_profile_active"):
            is_active = bool(self.parent_window.is_uf_profile_active())
        if is_active:
            btn.setText("Perfil UF ACTIVO")
            btn.setStyleSheet(self.profile_btn_active_style)
        else:
            btn.setText("Perfil UF")
            btn.setStyleSheet(self.profile_btn_style)

    def _set_uf_values_enabled(self, enabled: bool):
        for lbl in (
            getattr(self, "uf_goal_val", None),
            getattr(self, "uf_rate_val", None),
            getattr(self, "cond_val", None),
            getattr(self, "dfr_val_label", None),
        ):
            if lbl is not None:
                lbl.setEnabled(enabled)
                lbl.setCursor(Qt.PointingHandCursor if enabled else Qt.ArrowCursor)
        btn_profiles = self.action_buttons.get("PERFILES")
        if btn_profiles is not None:
            btn_profiles.setEnabled(enabled)
            tokens = ThemeManager.get_tokens()
            btn_profiles.setStyleSheet(self._button_style(tokens["nav_btn_bg"], enabled))

    def _set_blood_flow_buttons_enabled(self, enabled: bool):
        if hasattr(self, "bfr_value") and self.bfr_value is not None:
            self.bfr_value.setEnabled(enabled)
            self.bfr_value.setCursor(Qt.PointingHandCursor if enabled else Qt.ArrowCursor)
        for btn in getattr(self, "blood_flow_buttons", []):
            btn.setEnabled(enabled)
            btn.setStyleSheet(self._button_style("nav", enabled))

    def _is_blood_pump_running(self) -> bool:
        pump_start_state = safe_int(self.current_values.get("bloodPumpStartButton", 0), 0)
        pump_stop_state = safe_int(self.current_values.get("bloodPumpStopButton", 0), 0)
        return pump_start_state == 1 and pump_stop_state == 0

    def _handle_dual_pump_toggle(self, start_tag: str, stop_tag: str, enabled: bool):
        if enabled:
            logger.info(f"Enviando comando Encender para {start_tag}")
            self.on_user_boolean_command(start_tag, True)
            self.on_user_boolean_command(stop_tag, False)
        else:
            logger.info(f"Enviando comando Detener para {stop_tag}")
            self.on_user_boolean_command(stop_tag, True)
            self.on_user_boolean_command(start_tag, False)

    def _on_blood_pump_toggle_clicked(self):
        if self._is_blood_pump_running():
            self._handle_dual_pump_toggle("bloodPumpStartButton", "bloodPumpStopButton", False)
        else:
            self._handle_dual_pump_toggle("bloodPumpStartButton", "bloodPumpStopButton", True)

    def _update_blood_pump_button_state(self):
        btn = getattr(self, "btn_blood_pump_toggle", None)
        if btn is None:
            return
        state_mgr = getattr(self.parent_window, "state", None)
        current_phase = getattr(state_mgr, "current_phase", None)
        gemma_state = getattr(state_mgr, "current_gemma_state", None)
        raw_status = self.current_values.get("primingProcessStatus")
        status_code = safe_int(raw_status, 1) if raw_status is not None else 1

        is_running = self._is_blood_pump_running()
        btn.setText("Detener" if is_running else "Encender")

        blocked = (
            current_phase == TreatmentPhase.RUNNING
            or status_code == 14
            or gemma_state in (GemmaState.F1, GemmaState.D3)
        )
        enabled = not blocked
        btn.setEnabled(enabled)

        tokens = ThemeManager.get_tokens()
        is_mono = bool(tokens.get("monochrome", False))
        if not enabled:
            btn.setStyleSheet(self._button_style(tokens["success"], False))
        elif is_running:
            stop_bg = tokens["danger"] if is_mono else "#DD2911"
            btn.setStyleSheet(self._button_style(stop_bg, True))
        else:
            btn.setStyleSheet(self._button_style(tokens["success"], True))

    def _is_air_bubble_active(self) -> bool:
        val = self.current_values.get("airBubbleInBloodDetected", 0)
        if isinstance(val, bool):
            return val
        return safe_float(val, 0.0) != 0.0

    def _show_air_bubble_alarm(self):
        self.update_air_bubble_indicator(1)
        if self.parent_window and hasattr(self.parent_window, "show_error_message"):
            self.parent_window.show_error_message(
                "¡ALARMA! Aire en la línea de retorno (burbuja detectada).",
                5000,
            )

    def _is_manual_return_status_allowed(self) -> bool:
        if int(self.current_values.get("treatmentModeSelection", 0) or 0) == 3:
            return False
        raw_status = self.current_values.get("primingProcessStatus")
        if raw_status is not None:
            return safe_int(raw_status, 0) in (14, 15)
        phase = getattr(getattr(self.parent_window, "state", None), "current_phase", None)
        return phase in (TreatmentPhase.RUNNING, TreatmentPhase.PAUSED)

    def _update_manual_return_button_state(self):
        btn = self.action_buttons.get("REINFUNDIR")
        if btn is None:
            return

        air_active = self._is_air_bubble_active()
        status_allowed = self._is_manual_return_status_allowed()

        if air_active:
            if self._manual_return_active:
                self._manual_return_active = False
                self.on_user_boolean_command("bloodReturnManual", False)
                if not self._manual_return_air_notified:
                    self._manual_return_air_notified = True
                    self._show_air_bubble_alarm()
        else:
            self._manual_return_air_notified = False
            if not status_allowed and self._manual_return_active:
                self._manual_return_active = False
                self.on_user_boolean_command("bloodReturnManual", False)

        if self._manual_return_active and status_allowed and not air_active:
            btn.setText("Parar bomba")
            if hasattr(self, "manual_return_notice_label"):
                self.manual_return_notice_label.setText("Reinfusión manual. Vigile la línea venosa.")
                self.manual_return_notice_label.setVisible(True)
        else:
            btn.setText("Reinfusión")
            if hasattr(self, "manual_return_notice_label"):
                self.manual_return_notice_label.setVisible(False)

        enabled = status_allowed and not air_active
        btn.setEnabled(enabled)
        tokens = ThemeManager.get_tokens()
        if self._manual_return_active and enabled:
            bg = tokens["danger"]
        else:
            role = btn.property("color_role")
            bg = tokens["nav_btn_bg"] if role == "nav" else role
        btn.setStyleSheet(self._button_style(bg, enabled))

    def _on_manual_return_clicked(self):
        if self._is_air_bubble_active():
            if self._manual_return_active:
                self._manual_return_active = False
                self.on_user_boolean_command("bloodReturnManual", False)
            self._show_air_bubble_alarm()
            self._update_manual_return_button_state()
            return

        if not self._is_manual_return_status_allowed():
            self._update_manual_return_button_state()
            return

        if self._manual_return_active:
            self._manual_return_active = False
            self.on_user_boolean_command("bloodReturnManual", False)
            self._update_manual_return_button_state()
            return

        dialog_parent = self.window() or self.parent_window or self
        dialog = FloatingConfirmDialog(dialog_parent)
        confirmed = dialog.show_confirm(
            text=(
                "Conecte el salino a la línea arterial y vigile la línea venosa. "
                "La bomba irá hacia adelante, despacio. Usted la detiene."
            ),
            accept_text="Aceptar",
            cancel_text="Cancelar",
        )
        if not confirmed:
            return

        if self._is_air_bubble_active() or not self._is_manual_return_status_allowed():
            if self._is_air_bubble_active():
                self._show_air_bubble_alarm()
            self._update_manual_return_button_state()
            return

        self._manual_return_active = True
        self.on_user_boolean_command("bloodReturnManual", True)
        self._update_manual_return_button_state()

    def _set_end_therapy_button_enabled(self, enabled: bool):
        btn_end = self.action_buttons.get("FINALIZAR\nTERAPIA")
        if btn_end:
            btn_end.setEnabled(enabled)
            btn_end.setStyleSheet(self._button_style("#DD2911", enabled))

    def update_state(self, phase: TreatmentPhase):
        treatment_mode_selection = self.current_values.get("treatmentModeSelection", 0.0)
        if int(treatment_mode_selection or 0) == 3:
            self.set_priming_buttons_state(False, False)
            self.set_start_stop_buttons_state(False, False, False)
            self._set_end_therapy_button_enabled(False)
            self._set_blood_flow_buttons_enabled(False)
            self._set_uf_values_enabled(False)
            self._update_manual_return_button_state()
            return

        self._set_blood_flow_buttons_enabled(phase not in (TreatmentPhase.CLEANING, TreatmentPhase.ERROR))
        self._set_uf_values_enabled(phase not in (TreatmentPhase.CLEANING, TreatmentPhase.ERROR))

        if hasattr(self.parent_window, '_can_start_treatment'):
            can_start = self.parent_window._can_start_treatment()
        else:
            temp_actual = self.current_values.get("dialyTempIFProcessData", 0.0) or 0.0
            temp_set = self.current_values.get("dialyTempControlSetPoint", 0.0) or 0.0
            cond_actual = self.current_values.get("dialyCondVariableData", 0.0) or 0.0
            cond_set = self.current_values.get("dialyCondControlSetPoint", 0.0) or 0.0

            temp_ok = (temp_actual - temp_set <= 2.0) and (temp_set - temp_actual <= 5.0)
            cond_ok = abs(cond_actual - cond_set) <= 2.0
            can_start = temp_ok and cond_ok

        if phase == TreatmentPhase.RUNNING:
            self.set_priming_buttons_state(False, False)
            self.set_start_stop_buttons_state(False, True, True)
        elif phase == TreatmentPhase.PAUSED:
            self.set_priming_buttons_state(False, False)
            self.set_start_stop_buttons_state(can_start, True, False)
        elif phase == TreatmentPhase.READY:
            self.set_priming_buttons_state(False, True)
            self.set_start_stop_buttons_state(can_start, False, False)
        elif phase == TreatmentPhase.PREPARING:
            self.set_priming_buttons_state(False, True)
            self.set_start_stop_buttons_state(False, False, False)
        elif phase == TreatmentPhase.IDLE:
            self.set_priming_buttons_state(True, False)
            self.set_start_stop_buttons_state(False, False, False)

        end_enabled = phase in (
            TreatmentPhase.PREPARING,
            TreatmentPhase.READY,
            TreatmentPhase.RUNNING,
            TreatmentPhase.PAUSED,
        )
        gemma_state = getattr(getattr(self.parent_window, "state", None), "current_gemma_state", None)
        gemma_code = getattr(gemma_state, "code", None)
        if gemma_code in ("A5", "D3"):
            end_enabled = True
        elif gemma_code in ("D1", "D2", "F4", "PZ", "F3"):
            end_enabled = False
        self._set_end_therapy_button_enabled(end_enabled)
        self._update_blood_pump_button_state()
        self._update_manual_return_button_state()
        self.set_nibp_available(self._is_nibp_available())

    def update_gemma_state(self, gemma_state):
        """Aplica restricciones específicas de GEMMA (D1/D2/A5/PZ/F4/D3)."""
        code = getattr(gemma_state, "code", None)
        self._set_blood_flow_buttons_enabled(code not in ("PZ", "F3", "D1", "D2", "A5"))
        self._set_uf_values_enabled(code not in ("PZ", "F3", "D1", "D2", "A5"))
        if code in ("PZ", "D1", "D2", "A5", "F4"):
            self.set_priming_buttons_state(False, False)
            self.set_start_stop_buttons_state(False, False, False)
        elif code == "D3":
            self.set_priming_buttons_state(False, False)
            self.set_start_stop_buttons_state(False, True, True)
        elif code == "A1":
            can_prime = int(self.current_values.get("treatmentModeSelection", 0) or 0) != 3
            self.set_priming_buttons_state(can_prime, False)
            self.set_start_stop_buttons_state(False, False, False)
        else:
            self.set_priming_buttons_state(False, False)
            self.set_start_stop_buttons_state(False, False, False)

        if code in ("A5", "D3"):
            self._set_end_therapy_button_enabled(True)
        elif code in ("D1", "D2", "F4", "PZ", "F3"):
            self._set_end_therapy_button_enabled(False)
        self._update_blood_pump_button_state()
        self._update_manual_return_button_state()
        self.set_nibp_available(self._is_nibp_available())
