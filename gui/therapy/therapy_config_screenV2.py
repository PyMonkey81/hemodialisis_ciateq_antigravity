# gui/therapy/therapy_config_screenV2.py
# Pantalla de configuración de parámetros de terapia (sin selección de modo)

from datetime import datetime
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QGridLayout, QFrame, QSizePolicy
)
from PySide6.QtCore import Qt, Signal, QDateTime, QEvent

from gui.components.ui_components import ClickableLineEdit
from gui.components.numpad_modal import NumpadDialog
from gui.components.time_numpad_modal import TimeNumpadDialog
from gui.theme_manager import ThemeManager
from logic.calculos import (
    UF_MAX_LITROS_POR_HORA,
    UF_MAX_ML_POR_MINUTO,
    convertir_ciclos_a_flujo,
    convertir_litros_h_a_ml_min, 
    convertir_flujo_a_ciclos,
)
from logic.uf_volume import litros_removidos
from core.state_manager import TreatmentPhase
from utilities.platform_runtime import safe_float, safe_int

import logging
logger = logging.getLogger(__name__)

try:
    from core.variables_map import VARIABLES
except ImportError:
    VARIABLES = {0x01: {}, 0x02: {}}

class PushbuttonEvent(QPushButton):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setAttribute(Qt.WA_AcceptTouchEvents, True)
        self.setFocusPolicy(Qt.NoFocus) 


    def event(self, event):
        if event.type() == QEvent.Type.TouchBegin:
            self.setDown(True)
            self.pressed.emit()
            return True

        elif event.type() in (QEvent.Type.TouchEnd, QEvent.Type.TouchCancel):
            self.setDown(False)
            self.released.emit()
            return True

        return super().event(event)
    
class TherapyConfigScreen(QWidget):
    """
    Pantalla de configuración de parámetros numéricos para la terapia.
    Solo inputs de heparina, flujos, temperatura, conductividad, sodio y duración.
    """
    valueChanged = Signal(str, float)  # Emite el tag y el nuevo valor
    request_setpoint_change = Signal(str, float)
    request_boolean_change = Signal(str, bool)    


    def __init__(self, parent=None, values_dict=None):
        super().__init__(parent)
        self.parent_window = parent
        self.current_values = values_dict if values_dict is not None else {}         
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        # self.setStyleSheet("background: #0f172a;")
        self.write_hold_off = {}
        self.toggle_hold_off = {}
        self.status_code = 0.0
        self._field_labels = []
        self._frozen_summary = None
        self._summary_interrupted = False

        self.setup_ui()
        try:
            ThemeManager.instance().theme_changed.connect(self._on_theme_changed)
        except Exception:
            pass



    def setup_ui(self):
        # ==================== CARGA DE ESTILOS Y CONFIGURACIÓN ====================
        baseline = ThemeManager.get_therapy_config_baseline() or {}
        colors = baseline.get("colors", {})
        dims = baseline.get("dimensions", {})
        typo = baseline.get("typography", {})
        layout_cfg = baseline.get("layout", {})

        btn_w, btn_h = dims.get("pump_button", [120, 80])
        input_w, input_h = dims.get("input_field", [120, 50])

        label_font_size = typo.get("section_label", {}).get("size", 26)
        label_min_height = typo.get("section_label", {}).get("min_height", 50)
        self.input_font_size = typo.get("input", {}).get("size", 24)
        self.input_font_family = typo.get("input", {}).get("family", 'Consolas, "Courier New", monospace')
        self.button_font_size = typo.get("button", {}).get("size", 20)
        title_font_size = typo.get("title", {}).get("size", 42)

        self.style_enabled = """
            QPushButton {{ background: {enabled_bg}; color: {button_text}; font-weight: bold; font-size: {button_size}px; border-radius: 15px; border: 3px solid {button_border}; }}
            QPushButton:pressed {{ background: {pressed_bg}; }}
        """.format(
            enabled_bg=colors.get("button_enabled_bg", "#39ec21"),
            button_text=colors.get("button_text", "#ffffff"),
            button_size=self.button_font_size,
            button_border=colors.get("button_border", "#06298a"),
            pressed_bg=colors.get("button_pressed_bg", "#334155"),
        )

        self.style_disabled = """
            QPushButton {{ background: {disabled_bg}; color: {disabled_text}; font-weight: bold; font-size: {button_size}px; border-radius: 15px; border: 3px solid {button_border}; }}
        """.format(
            disabled_bg=colors.get("button_disabled_bg", "#334155"),
            disabled_text=colors.get("button_disabled_text", "#94a3b8"),
            button_size=self.button_font_size,
            button_border=colors.get("button_border", "#06298a"),
        )

        self.style_stop_enabled = """
             QPushButton {{ background: {stop_bg}; color: {button_text}; font-weight: bold; font-size: {button_size}px; border-radius: 15px; border: 3px solid {button_border}; }}
             QPushButton:pressed {{ background: {pressed_bg}; }}
        """.format(
            stop_bg=colors.get("button_stop_bg", "#DD2911"),
            button_text=colors.get("button_text", "#ffffff"),
            button_size=self.button_font_size,
            button_border=colors.get("button_border", "#06298a"),
            pressed_bg=colors.get("button_pressed_bg", "#334155"),
        )

        # ==================== LAYOUT PRINCIPAL ====================
        main_layout = QVBoxLayout(self)
        main_layout.setSpacing(16)
        main_layout.setContentsMargins(18, 18, 18, 18)

        # ===================== CARD PRINCIPAL: RESUMEN =====================
        summary_card = QFrame()
        summary_card.setObjectName("card")
        summary_layout = QVBoxLayout(summary_card)
        summary_layout.setContentsMargins(24, 20, 24, 20)
        summary_layout.setSpacing(14)

        self.lbl_title = QLabel("Resumen de la terapia")
        self.lbl_title.setObjectName("card_title")
        summary_layout.addWidget(self.lbl_title)

        self.lbl_completed_banner = QLabel("Terapia concluida correctamente")
        self.lbl_completed_banner.setAlignment(Qt.AlignCenter)
        self.lbl_completed_banner.setVisible(False)
        summary_layout.addWidget(self.lbl_completed_banner)

        self._summary_value_labels = {}
        summary_grid = QGridLayout()
        summary_grid.setHorizontalSpacing(28)
        summary_grid.setVerticalSpacing(20)

        lbl_patient_name = QLabel("Paciente:")
        self._field_labels.append(lbl_patient_name)
        lbl_patient_val = QLabel("—")
        lbl_patient_val.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        lbl_patient_val.setWordWrap(True)
        self._summary_value_labels["patient_name"] = lbl_patient_val
        summary_grid.addWidget(lbl_patient_name, 0, 0)
        summary_grid.addWidget(lbl_patient_val, 0, 1, 1, 3)

        summary_items = [
            ("start_time", "Hora de inicio:"),
            ("end_time", "Hora de fin:"),
            ("uf_final", "Ultrafiltración final:"),
            ("effective_time", "Tiempo efectivo:"),
            ("programmed_time", "Tiempo programado:"),
            ("blood_treated", "Sangre tratada:"),
            ("qb", "Flujo de sangre (Qb):"),
            ("qd", "Flujo de diálisis (Qd):"),
            ("sodium", "Sodio:"),
            ("temperature", "Temperatura del dializador:"),
            ("conductivity", "Conductividad:"),
            ("ktv", "Kt/V alcanzado:"),
            ("heparin_total", "Total de heparina:"),
        ]

        for idx, (key, label_text) in enumerate(summary_items):
            row = 1 + (idx // 2)
            col_offset = (idx % 2) * 2
            lbl_name = QLabel(label_text)
            self._field_labels.append(lbl_name)
            lbl_val = QLabel("—")
            lbl_val.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self._summary_value_labels[key] = lbl_val
            summary_grid.addWidget(lbl_name, row, col_offset)
            summary_grid.addWidget(lbl_val, row, col_offset + 1)

        summary_grid.setColumnStretch(0, 1)
        summary_grid.setColumnStretch(1, 1)
        summary_grid.setColumnStretch(2, 1)
        summary_grid.setColumnStretch(3, 1)
        summary_layout.addLayout(summary_grid, 1)

        self.lbl_manual_return_note = QLabel(
            "El retorno de la sangre sigue siendo manual.\nDesde la pantalla principal activando la bomba de sangre"
        )
        self.lbl_manual_return_note.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.lbl_manual_return_note.setVisible(False)
        summary_layout.addWidget(self.lbl_manual_return_note)

        nav_row = QHBoxLayout()
        nav_row.setSpacing(15)
        self.btn_start_disinfection = QPushButton("Iniciar desinfección")
        self.btn_start_disinfection.setFixedSize(260, 84)
        self.btn_start_disinfection.setVisible(False)
        if self.parent_window and hasattr(self.parent_window, "show_cleanning_config_screen"):
            self.btn_start_disinfection.clicked.connect(self.parent_window.show_cleanning_config_screen)
        nav_row.addWidget(self.btn_start_disinfection)

        nav_row.addStretch(1)
        self.btn_history = QPushButton("HISTORIAL DE\nTERAPIAS")
        self.btn_history.setFixedSize(260, 84)
        if self.parent_window and hasattr(self.parent_window, "show_history_screen"):
            self.btn_history.clicked.connect(self.parent_window.show_history_screen)

        self.btn_close = QPushButton("Cerrar")
        self.btn_close.setFixedSize(220, 84)
        if self.parent_window and hasattr(self.parent_window, "show_dialysis_screen"):
            self.btn_close.clicked.connect(self.parent_window.show_dialysis_screen)

        nav_row.addWidget(self.btn_history)
        nav_row.addWidget(self.btn_close)
        summary_layout.addLayout(nav_row)

        main_layout.addWidget(summary_card)

        try:
            ThemeManager.instance().theme_changed.connect(lambda _t: self._apply_theme_styles())
        except Exception:
            pass
        self._apply_theme_styles()
        self.refresh_summary()

    def _on_theme_changed(self, _theme_name: str):
        self._apply_theme_styles()

    def _apply_theme_styles(self):
        t = ThemeManager.get_tokens()
        bg_card = t.get("bg_card", "#ffffff")
        bg_input = t.get("bg_input", "#e2e8f0")
        text_primary = t.get("text_primary", "#0f172a")
        text_secondary = t.get("text_secondary", "#334155")
        border = t.get("border", "#cbd5e1")
        border_strong = t.get("border_strong", "#64748b")
        accent = t.get("accent", "#3b82f6")
        btn_bg = t.get("btn_primary_bg", "#0f172a")

        label_style = f"font-family: 'Segoe UI', Arial, sans-serif; font-size: 32px; color: {text_secondary}; font-weight: 600;"
        for lbl in self._field_labels:
            lbl.setStyleSheet(label_style)

        val_style = f"font-family: {self.input_font_family}; font-size: 44px; color: {text_primary}; font-weight: bold;"
        for lbl_val in getattr(self, "_summary_value_labels", {}).values():
            lbl_val.setStyleSheet(val_style)

        if hasattr(self, "lbl_completed_banner"):
            banner_color = "#b45309" if self._summary_interrupted else "#16a34a"
            self.lbl_completed_banner.setStyleSheet(
                f"background-color: {banner_color}; color: #ffffff; font-size: 20px; font-weight: bold; "
                "border-radius: 10px; padding: 10px 16px;"
            )
        if hasattr(self, "lbl_manual_return_note"):
            self.lbl_manual_return_note.setStyleSheet(
                f"font-family: 'Segoe UI', Arial, sans-serif; font-size: 20px; color: {text_secondary}; font-style: italic;"
            )

        input_style = f"""
            ClickableLineEdit {{
                font-family: {self.input_font_family};
                font-size: {self.input_font_size}px;
                color: {text_primary};
                background: {bg_input};
                border: 2px solid {border_strong};
                border-radius: 8px;
                padding: 5px;
                min-width: 120px;
            }}
            ClickableLineEdit:focus {{
                border: 2px solid {accent};
                background: {bg_card};
            }}
        """
        is_mono = bool(t.get("monochrome", False))
        is_dark = bool(t.get("is_dark", False))
        if is_mono:
            self.style_enabled = f"""
                QPushButton {{ background: #D9E0E8; color: #374151; font-weight: bold; font-size: {self.button_font_size}px; border-radius: 15px; border: 2px solid #C5CDD6; }}
                QPushButton:hover {{ background: {t.get('primary_hover', '#C5CED6')}; }}
                QPushButton:pressed {{ background: {t.get('primary_pressed', '#B0B8C4')}; }}
            """
            self.style_stop_enabled = f"""
                QPushButton {{ background: #D9E0E8; color: #374151; font-weight: bold; font-size: {self.button_font_size}px; border-radius: 15px; border: 2px solid #C5CDD6; }}
                QPushButton:hover {{ background: {t.get('primary_hover', '#C5CED6')}; }}
                QPushButton:pressed {{ background: {t.get('primary_pressed', '#B0B8C4')}; }}
            """
            self.style_disabled = f"""
                QPushButton {{ background: {t.get('btn_disabled_bg', '#E5E7EB')}; color: {t.get('btn_disabled_text', '#B0B8C2')}; font-weight: bold; font-size: {self.button_font_size}px; border-radius: 15px; border: 1px solid {t.get('border_card', '#D1D5DB')}; }}
            """
            self.profile_btn_style = f"""
                QPushButton {{ background: #D9E0E8; color: #374151; font-weight: bold; font-size: 20px; border-radius: 12px; border: 2px solid #C5CDD6; min-height: 48px; padding: 4px 12px; }}
                QPushButton:hover {{ background: {t.get('primary_hover', '#C5CED6')}; }}
                QPushButton:pressed {{ background: {t.get('primary_pressed', '#B0B8C4')}; }}
            """
            self.profile_btn_active_style = f"""
                QPushButton {{ background: #9CA3AF; color: #111827; font-weight: bold; font-size: 20px; border-radius: 12px; border: 2px solid #6B7280; min-height: 48px; padding: 4px 12px; }}
            """
        elif is_dark:
            self.style_enabled = f"""
                QPushButton {{ background: {t.get('primary', '#3b82f6')}; color: #FFFFFF; font-weight: bold; font-size: {self.button_font_size}px; border-radius: 15px; border: 2px solid {t.get('primary_hover', '#60a5fa')}; }}
                QPushButton:pressed {{ background: {t.get('primary_pressed', '#1d4ed8')}; }}
            """
            self.style_stop_enabled = f"""
                QPushButton {{ background: {t.get('danger', '#ef4444')}; color: #FFFFFF; font-weight: bold; font-size: {self.button_font_size}px; border-radius: 15px; border: 2px solid {t.get('border_card', '#334155')}; }}
                QPushButton:pressed {{ background: #991b1b; }}
            """
            self.style_disabled = f"""
                QPushButton {{ background: {t.get('btn_disabled_bg', '#1E293B')}; color: {t.get('btn_disabled_text', '#64748B')}; font-weight: bold; font-size: {self.button_font_size}px; border-radius: 15px; border: 1px solid {t.get('border_card', '#334155')}; }}
            """
            self.profile_btn_style = f"""
                QPushButton {{ background: {t.get('nav_btn_bg', '#1E293B')}; color: #FFFFFF; font-weight: bold; font-size: 20px; border-radius: 12px; border: 2px solid {t.get('border_card', '#334155')}; min-height: 48px; padding: 4px 12px; }}
                QPushButton:pressed {{ background: {t.get('primary', '#3b82f6')}; }}
            """
            self.profile_btn_active_style = f"""
                QPushButton {{ background: {t.get('primary', '#3b82f6')}; color: #FFFFFF; font-weight: bold; font-size: 20px; border-radius: 12px; border: 2px solid {t.get('primary_hover', '#60a5fa')}; min-height: 48px; padding: 4px 12px; }}
            """
        else:
            self.style_enabled = f"""
                QPushButton {{ background: #39ec21; color: #ffffff; font-weight: bold; font-size: {self.button_font_size}px; border-radius: 15px; border: 3px solid #06298a; }}
                QPushButton:pressed {{ background: #334155; }}
            """
            self.style_stop_enabled = f"""
                QPushButton {{ background: #DD2911; color: #ffffff; font-weight: bold; font-size: {self.button_font_size}px; border-radius: 15px; border: 3px solid #06298a; }}
                QPushButton:pressed {{ background: #334155; }}
            """
            self.style_disabled = f"""
                QPushButton {{ background: #334155; color: #94a3b8; font-weight: bold; font-size: {self.button_font_size}px; border-radius: 15px; border: 3px solid #06298a; }}
            """
            self.profile_btn_style = f"""
                QPushButton {{ background: {btn_bg}; color: #ffffff; font-weight: bold; font-size: 20px; border-radius: 12px; border: 2px solid {accent}; min-height: 48px; padding: 4px 12px; }}
                QPushButton:pressed {{ background: {accent}; }}
            """
            self.profile_btn_active_style = """
                QPushButton { background: #16a34a; color: #ffffff; font-weight: bold; font-size: 20px; border-radius: 12px; border: 2px solid #14532d; min-height: 48px; padding: 4px 12px; }
                QPushButton:pressed { background: #15803d; }
            """

        if hasattr(self, "btn_filter_fill"):
            self.btn_filter_fill.setStyleSheet(self.style_enabled)
        if hasattr(self, "btn_history"):
            self.btn_history.setStyleSheet(self.profile_btn_style)
        if hasattr(self, "btn_close"):
            self.btn_close.setStyleSheet(self.profile_btn_style)
        if hasattr(self, "btn_start_disinfection"):
            self.btn_start_disinfection.setStyleSheet(self.profile_btn_style)

        self.setStyleSheet(f"""
            QWidget {{ background-color: transparent; }}
            QFrame#card {{
                background-color: {bg_card};
                border: 1px solid {border};
                border-radius: 14px;
            }}
            QLabel#card_title {{
                font-family: 'Segoe UI', Arial, sans-serif;
                color: {text_primary};
                font-size: 36px;
                font-weight: bold;
                border-bottom: 1px solid {border};
                padding-bottom: 10px;
                margin-bottom: 12px;
            }}
            QFrame#card QLabel {{
                font-family: 'Segoe UI', Arial, sans-serif;
            }}
        """)


    def _start_filter_fill(self):
        try:
            logger.info("Comando Start de llenado de filtro")
            self.on_user_boolean_command("dialyFilterFillButton",True)
            if hasattr(self.parent_window, '_start_filter'):
                self.parent_window._start_filter()
            self.setFocus()
        except Exception as e:
            logger.error(f"Error en _start_filter_fill: {e}",exc_info=True)

    def _update_filter_fill_button_state(self, enable: bool):
        """
        Habilita/deshabilita botón de llenado de filtro.
        En estado 7, oculta el botón pero mantiene la tarjeta visible.
        """
        if enable:
            self.btn_filter_fill.setEnabled(True)
            self.btn_filter_fill.setStyleSheet(self.style_enabled)
            self.btn_filter_fill.hide()  # Ocultar botón (la tarjeta se mantiene visible)
            logger.info("Botón Llenado de Filtro → OCULTO (Estado 7, diálogo modal en control)")
        else:
            self.btn_filter_fill.setEnabled(False)
            self.btn_filter_fill.setStyleSheet(self.style_disabled)
            self.btn_filter_fill.hide()  # Mantener oculto cuando no se necesita
            logger.debug("Botón Llenado de Filtro → DESHABILITADO Y OCULTO")

    def _handle_single_pump_toggle(self, tag: str, enabled: bool):
        if enabled:
            logger.info(f"Enviando comando START para {tag}")
            self.on_user_boolean_command(tag, True)
            # self.toggle_hold_off[tag] = QDateTime.currentMSecsSinceEpoch() + 1000
        else:
            logger.info(f"Enviando comando STOP para {tag}")
            self.on_user_boolean_command(tag, False)
            # self.toggle_hold_off[tag] = QDateTime.currentMSecsSinceEpoch() + 1000

    def _handle_dual_pump_toggle(self, start_tag: str, stop_tag:str, enabled: bool):
        if enabled:
            logger.info(f"Enviando comando START para {start_tag}")
            self.on_user_boolean_command(start_tag, True)
            self.on_user_boolean_command(stop_tag, False)
            # self.toggle_hold_off[start_tag] = QDateTime.currentMSecsSinceEpoch() + 1000
        else:
            logger.info(f"Enviando comando STOP para {stop_tag}")
            self.on_user_boolean_command(stop_tag, True)
            self.on_user_boolean_command(start_tag, False)
            # self.toggle_hold_off[stop_tag] = QDateTime.currentMSecsSinceEpoch() + 1000
            
    def open_numpad(self, tag: str, input_widget: ClickableLineEdit, title: str):
        current_text = input_widget.text().strip()
        dialog = NumpadDialog(self, initial_value=current_text, title=title, step=1)
        if dialog.exec():
            new_value = dialog.get_value()
            if new_value is not None:
                float_val = float(new_value)
                input_widget.setText(str(new_value))   
                self.current_values[tag] = float_val                         
                self.on_user_input_setpoint(tag, float_val)  #solicitar cambio en comunicación serial
                self.write_hold_off[tag] = QDateTime.currentMSecsSinceEpoch() + 300 
                if hasattr(input_widget, 'clearFocus'):
                    input_widget.clearFocus()
                self.setFocus()


    def open_time_numpad(self, input_widget: ClickableLineEdit,
                         tag_hours: str = None, tag_minutes: str = None,
                         title: str = "Config. Tiempo"):
        current_text = input_widget.text()
       
        dialog = TimeNumpadDialog(self, initial_hh_mm="", title=title)

        if dialog.exec():
            hours, minutes = dialog.get_hours_minutes()
            if hours is not None and minutes is not None:
                input_widget.setText(f"{hours:02d}:{minutes:02d}")
                input_widget.clearFocus()  
                if tag_hours:
                    self.current_values[tag_hours] = float(hours)
                    self.parent_window.current_values[tag_hours] = float(hours)   
                if tag_minutes:
                    self.current_values[tag_minutes] = float(minutes)
                    self.parent_window.current_values[tag_minutes] = float(minutes)
                if tag_hours and tag_minutes:
                    self.on_user_input_setpoint(tag_hours, float(hours))
                    self.on_user_input_setpoint(tag_minutes, float(minutes))
                  

    def _update_time_display(self, widget: ClickableLineEdit, tag_hours: str, tag_minutes: str):
        if not widget.hasFocus():
            hours = int(self.current_values.get(tag_hours, 0))
            minutes = int(self.current_values.get(tag_minutes, 0))
            widget.setText(f"{hours:02d}:{minutes:02d}")

    def update_values(self, new_values: dict):
        """Actualiza los valores del resumen si no está congelado."""
        if self._frozen_summary is not None:
            return
        self.current_values = new_values
        self.refresh_summary()

        if hasattr(self, 'parent_window') and hasattr(self.parent_window, 'state'):
            self.update_state(self.parent_window.state.current_phase)

    def freeze_summary(
        self, elapsed_seconds: int | None = None, end_time_str: str | None = None, interrupted: bool = False
    ):
        """Congela los 14 datos del resumen al concluir la terapia."""
        if self._frozen_summary is not None and not interrupted:
            return
        self._summary_interrupted = interrupted
        self.lbl_completed_banner.setText(
            "Sesión interrumpida por corte de energía" if interrupted else "Terapia concluida correctamente"
        )
        self._apply_theme_styles()
        if self._frozen_summary is not None:
            return
        snapshot = self._compute_summary_values(
            elapsed_seconds_override=elapsed_seconds,
            end_time_override=end_time_str,
            is_finished=True,
        )
        self._frozen_summary = snapshot
        self._apply_summary_snapshot(snapshot, is_finished=True)

    def unfreeze_summary(self):
        """Libera el resumen congelado al iniciar una nueva sesión."""
        self._frozen_summary = None
        self._summary_interrupted = False
        self.lbl_completed_banner.setText("Terapia concluida correctamente")
        self._apply_theme_styles()
        if hasattr(self, "lbl_completed_banner"):
            self.lbl_completed_banner.setVisible(False)
        if hasattr(self, "btn_start_disinfection"):
            self.btn_start_disinfection.setVisible(False)
        if hasattr(self, "lbl_manual_return_note"):
            self.lbl_manual_return_note.setVisible(False)
        self.refresh_summary()

    def _compute_summary_values(
        self,
        elapsed_seconds_override: int | None = None,
        end_time_override: str | None = None,
        is_finished: bool = False,
    ) -> dict[str, str]:
        values = self.current_values or {}
        ctrl = getattr(self.parent_window, "treatment_controller", None)
        tracker = getattr(self.parent_window, "session_tracker", None)

        patient_name = str(values.get("patient_name") or "").strip() or "—"

        start_dt = getattr(tracker, "start_dt", None) if tracker is not None else None
        start_time = start_dt.strftime("%H:%M:%S") if start_dt is not None else "—"

        end_dt = getattr(tracker, "end_dt", None) if tracker is not None else None
        if end_time_override:
            end_time = end_time_override
        elif is_finished and end_dt is not None:
            end_time = end_dt.strftime("%H:%M:%S")
        elif is_finished:
            end_time = datetime.now().strftime("%H:%M:%S")
        else:
            end_time = "—"

        if "ultraFilterCycleCount" in values and values.get("ultraFilterCycleCount") is not None:
            pulses = safe_int(values.get("ultraFilterCycleCount"), 0)
            uf_ml = litros_removidos(pulses) * 1000.0
            uf_final_txt = f"{uf_ml:.0f} mL"
        else:
            uf_final_txt = "—"

        elapsed_sec = None
        if elapsed_seconds_override is not None and elapsed_seconds_override > 0:
            elapsed_sec = int(elapsed_seconds_override)
        elif ctrl is not None and hasattr(ctrl, "get_elapsed_seconds"):
            sec = ctrl.get_elapsed_seconds()
            if sec is not None and sec > 0:
                elapsed_sec = int(sec)
        if elapsed_sec is not None:
            effective_time_txt = (
                f"{elapsed_sec // 3600:02d}:{(elapsed_sec % 3600) // 60:02d}:{elapsed_sec % 60:02d}"
            )
        else:
            effective_time_txt = "—"

        if "heparineTherapyHours" in values or "heparineTherapyMinutes" in values:
            prog_h = safe_int(values.get("heparineTherapyHours", 0), 0)
            prog_m = safe_int(values.get("heparineTherapyMinutes", 0), 0)
            programmed_time_txt = f"{prog_h:02d}:{prog_m:02d}:00" if (prog_h > 0 or prog_m > 0) else "—"
        else:
            programmed_time_txt = "—"

        raw_qb = values.get("bloodFlowVariableData")
        if raw_qb is None:
            raw_qb = values.get("bloodFlowControlSetPoint")
        qb_val = safe_float(raw_qb, 0.0) if raw_qb is not None else None
        qb_txt = f"{qb_val:.0f} mL/min" if qb_val is not None else "—"

        if qb_val is not None and qb_val > 0 and elapsed_sec is not None and elapsed_sec > 0:
            blood_liters = (qb_val * (elapsed_sec / 60.0)) / 1000.0
            blood_treated_txt = f"{blood_liters:.2f} L"
        else:
            blood_treated_txt = "—"

        raw_qd = values.get("balanceChamberSetTiming")
        if raw_qd is not None:
            qd_num = safe_float(raw_qd, 0.0)
            qd_flow = convertir_ciclos_a_flujo(qd_num) if 0.0 < qd_num < 50.0 else qd_num
            qd_txt = f"{qd_flow:.0f} mL/min"
        else:
            qd_txt = "—"

        raw_na = values.get("dialySodiumSetPoint") or values.get("sodium") or values.get("na")
        cond_prof = getattr(self.parent_window, "conductivity_profile", None)
        if raw_na is not None:
            sodium_txt = f"{safe_float(raw_na, 0.0):.1f} mEq/L"
        elif cond_prof is not None and getattr(cond_prof, "enabled", False):
            sodium_txt = (
                f"{getattr(cond_prof, 'start_conductivity', 0.0):.2f}–"
                f"{getattr(cond_prof, 'end_conductivity', 0.0):.2f} mS/cm"
            )
        else:
            sodium_txt = "—"

        raw_temp = values.get("dialyTempIFProcessData")
        temp_txt = f"{safe_float(raw_temp, 0.0):.1f} °C" if raw_temp is not None else "—"

        raw_cond = values.get("dialyCondVariableData")
        cond_txt = f"{safe_float(raw_cond, 0.0):.2f} mS/cm" if raw_cond is not None else "—"

        raw_ktv = values.get("ktv_acumulado")
        ktv_txt = f"{safe_float(raw_ktv, 0.0):.2f}" if raw_ktv is not None else "—"

        raw_hep = values.get("heparineTherapyDosage")
        hep_txt = f"{safe_float(raw_hep, 0.0):.2f} mL" if raw_hep is not None else "—"

        return {
            "patient_name": patient_name,
            "start_time": start_time,
            "end_time": end_time,
            "uf_final": uf_final_txt,
            "effective_time": effective_time_txt,
            "programmed_time": programmed_time_txt,
            "blood_treated": blood_treated_txt,
            "qb": qb_txt,
            "qd": qd_txt,
            "sodium": sodium_txt,
            "temperature": temp_txt,
            "conductivity": cond_txt,
            "ktv": ktv_txt,
            "heparin_total": hep_txt,
        }

    def _apply_summary_snapshot(self, snapshot: dict[str, str], is_finished: bool):
        labels = getattr(self, "_summary_value_labels", {})
        for key, lbl in labels.items():
            lbl.setText(snapshot.get(key, "—"))
        if hasattr(self, "lbl_completed_banner"):
            self.lbl_completed_banner.setVisible(is_finished)
        if hasattr(self, "btn_start_disinfection"):
            self.btn_start_disinfection.setVisible(is_finished)
            gemma = getattr(getattr(self.parent_window, "state", None), "current_gemma_state", None)
            self.btn_start_disinfection.setEnabled(getattr(gemma, "code", None) != "PZ")
        if hasattr(self, "lbl_manual_return_note"):
            self.lbl_manual_return_note.setVisible(is_finished)

    def refresh_summary(self):
        """Actualiza los campos del Resumen de la terapia (respeta el snapshot congelado)."""
        labels = getattr(self, "_summary_value_labels", {})
        if not labels:
            return

        if self._frozen_summary is not None:
            self._apply_summary_snapshot(self._frozen_summary, is_finished=True)
            return

        ctrl = getattr(self.parent_window, "treatment_controller", None)
        gemma_state = getattr(getattr(self.parent_window, "state", None), "current_gemma_state", None)
        gemma_code = getattr(gemma_state, "code", None)
        is_finished = bool(
            getattr(ctrl, "therapy_finished_by_time", False)
            or getattr(ctrl, "therapy_records_closed", False)
            or gemma_code in ("A2", "A4")
        )
        snapshot = self._compute_summary_values(is_finished=is_finished)
        self._apply_summary_snapshot(snapshot, is_finished=is_finished)
        




    def _handle_cb_flow_input(self):
        """
        Maneja el input del usuario:
        1. Abre el numpad para pedir mL/min.
        2. Convierte mL/min -> Ciclos/timing.
        3. Escribe el valor en ciclos a la máquina.
        """
        current_text = self.input_dialysate_flow.text().strip() if hasattr(self, "input_dialysate_flow") else ""
        dialog = NumpadDialog(self, initial_value=current_text, title="Flujo Dializante (mL/min)", step=50)
        
        if dialog.exec():
            # El usuario ingresó un valor en mL/min (ej: 500)
            value_str = dialog.get_value()
            flow_ml_min = float(value_str)
            if flow_ml_min < 200.0 or flow_ml_min > 800.0:  # aqui se cambian los limites 
                if self.parent_window and hasattr(self.parent_window, "show_warning_message"):
                    self.parent_window.show_warning_message("Flujo de dializante fuera de rango (200 a 800 mL/min).", 4000)
                return
            if hasattr(self.input_dialysate_flow, 'setText'):
                self.input_dialysate_flow.setText(str(value_str))

            self.setFocus()
            
            try:
                cycles_value = convertir_flujo_a_ciclos(flow_ml_min)
                tag = "balanceChamberSetTiming"
                self.on_user_input_setpoint(tag, cycles_value)
                print(f"Flujo {flow_ml_min} mL/min convertido a {cycles_value} ciclos/timing y enviado a la máquina.")                               
                self.write_hold_off["balanceChamberSetTiming"] = QDateTime.currentMSecsSinceEpoch() + 3000
                
            except Exception as e:
                logger.error(f"Error convirtiendo flujo a ciclos: {e}")


  

    def _handle_uf_flow_input(self):
        """Handle UF flow input (L/h → ml/min)."""

        # 1. Obtener el valor actual del widget para mostrarlo en el numpad
        current_uf_l_h = float(self.current_values.get("ultraFilterPumpSpeed", 0.0) or 0.0)
        current_text = f"{current_uf_l_h:g}" if current_uf_l_h > 0 else "0"

        dialog = NumpadDialog(self, initial_value=current_text, title="Flujo UF (L/h)", step=0.1)

        if dialog.exec():
            new_value_str = dialog.get_value()

            if new_value_str is not None:
                try:
                    # 2. Convertir a float una sola vez y validar
                    val_float = float(new_value_str)

                    if val_float < 0.0 or val_float > 2.0:
                        if self.parent_window:
                            if hasattr(self.parent_window, "show_catalog_message"):
                                self.parent_window.show_catalog_message("UF_FUERA_RANGO", max_rate="2.00")
                            elif hasattr(self.parent_window, "show_ack_alert"):
                                self.parent_window.show_ack_alert("Flujo UF fuera de rango (0 a 2.00 L/h)")
                            elif hasattr(self.parent_window, "show_warning_message"):
                                self.parent_window.show_warning_message(
                                    "Flujo UF fuera de rango (0 a 2.00 L/h)", 4000
                                )
                        return
                    val_float = max(0.0, val_float)

                    if self.parent_window and hasattr(self.parent_window, "prepare_uf_manual_rate"):
                        if not self.parent_window.prepare_uf_manual_rate(val_float, show_message=True):
                            return
                    elif self.parent_window and hasattr(self.parent_window, "set_uf_goal"):
                        removed, remaining = self.parent_window.get_uf_recalculation_inputs()
                        if remaining <= 0:
                            if hasattr(self.parent_window, "show_catalog_message"):
                                self.parent_window.show_catalog_message("UF_SIN_TIEMPO")
                            else:
                                self.parent_window.show_ack_alert("No queda tiempo de terapia para recalcular la UF.")
                            return
                        goal = round(removed + val_float * remaining / 60.0, 2)
                        if not self.parent_window.set_uf_goal(goal, show_message=True):
                            return

                    # 3. Actualizar la interfaz inmediatamente
                    if hasattr(self, "lbl_input_UF") and hasattr(self.lbl_input_UF, 'setText'):
                        self.lbl_input_UF.setText(f"{val_float:.2f}")

                    # 4. Realizar el cálculo matemático con el número, NO con el texto
                    ml_min = min(convertir_litros_h_a_ml_min(val_float), UF_MAX_ML_POR_MINUTO)

                    # 6. Enviar al controlador
                    self.current_values["ultraFilterPumpSpeed"] = val_float
                    self.on_user_input_setpoint("ultraFilterPumpSpeed", ml_min)

                    # 7. Bloquear actualización de lectura por 3 segundos para dar tiempo al PLC
                    self.write_hold_off["ultraFilterPumpSpeed"] = QDateTime.currentMSecsSinceEpoch() + 3000

                except ValueError:
                    logger.error(f"El valor ingresado no es un número válido: {new_value_str}")
                except Exception as e:
                    logger.error(f"Error convirtiendo flujo UF: {e}")



    def _update_input_display(self, widget: ClickableLineEdit, tag_or_value, precision: int = 1):
        if widget.hasFocus():
            return
        val_to_show = 0.0
        if isinstance(tag_or_value, str):
            val_to_show = self.current_values.get(tag_or_value, 0.0)
        elif isinstance(tag_or_value, (int, float)):
            val_to_show = tag_or_value

        widget.setText(f"{val_to_show:.{precision}f}")

    def on_user_input_setpoint(self, tag, value):
        self.request_setpoint_change.emit(tag, value)

    def on_user_boolean_command(self, tag, state):
        self.request_boolean_change.emit(tag, state)
        print("confirmado")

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
                return

        if hasattr(self.parent_window, "show_conductivity_profile_screen"):
            self.parent_window.show_conductivity_profile_screen()

    def _refresh_conductivity_profile_button(self):
        if not hasattr(self, "btn_conductivity_profile"):
            return

        is_active = False
        if self.parent_window and hasattr(self.parent_window, "is_conductivity_profile_active"):
            is_active = bool(self.parent_window.is_conductivity_profile_active())

        if is_active:
            self.btn_conductivity_profile.setText("Perfil Na+ ACTIVO")
            self.btn_conductivity_profile.setStyleSheet(self.profile_btn_active_style)
        else:
            self.btn_conductivity_profile.setText("Perfil Na+")
            self.btn_conductivity_profile.setStyleSheet(self.profile_btn_style)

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
                self.parent_window.show_ack_alert(msg)
                return

        if hasattr(self.parent_window, "show_uf_profile_screen"):
            self.parent_window.show_uf_profile_screen()

    def _refresh_uf_profile_button(self):
        if not hasattr(self, "btn_uf_profile"):
            return

        is_active = False
        if self.parent_window and hasattr(self.parent_window, "is_uf_profile_active"):
            is_active = bool(self.parent_window.is_uf_profile_active())

        if is_active:
            self.btn_uf_profile.setText("Perfil UF ACTIVO")
            self.btn_uf_profile.setStyleSheet(self.profile_btn_active_style)
        else:
            self.btn_uf_profile.setText("Perfil UF")
            self.btn_uf_profile.setStyleSheet(self.profile_btn_style)

    def update_state(self, phase: TreatmentPhase):
        """Actualiza el resumen según la fase del tratamiento."""
        self.refresh_summary()

    def update_gemma_state(self, gemma_state):
        """Actualiza el resumen según el estado GEMMA."""
        self.refresh_summary()

    def showEvent(self, event):
        super().showEvent(event)
        self.refresh_summary()
        self.setFocus()
