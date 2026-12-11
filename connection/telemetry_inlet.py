import logging
import time
from collections import deque

from PySide6.QtCore import QDateTime, QTimer

from connection.bioz_urea_controller import BiozUreaController
from connection.conductivity_sensor_comm import PatternConductivity
from connection.mega_conductivity_sensor import MegaConductivitySensor
from core.state_manager import TreatmentPhase
from core.variables_map import VARIABLES
from gui.theme_manager import ThemeManager
from logic.calculos import (
    convertir_ciclos_a_flujo,
    convertir_ml_min_a_litros_h,
)
from utilities.platform_runtime import safe_int

logger = logging.getLogger(__name__)

LOCAL_SETPOINT_TAGS = {
    "heparineTherapyHours",
    "heparineTherapyMinutes",
}


class TelemetryInlet:
    def __init__(self, window):
        self.window = window

    def start_bioz(self):
        # lectura de sensores de bioimpedancia
        self.window.bioz_urea_controller = BiozUreaController()
        self.window.bioz_urea_controller.data_received.connect(self.window.update_value)
        self.window.bioz_urea_controller.start()

        # --- Inyección de dependencias al KtvController ---
        self.window.ktv_controller.set_dependencies(
            main_window=self.window,  # Referencia a sí mismo para usar sus métodos (show_operator_message, _write_setpoint, etc.)
            bioz_urea_controller=self.window.bioz_urea_controller,  # Referencia al controlador BioZ/Urea
            current_values_accessor=lambda: self.window.current_values,  # Función para obtener los current_values actualizados
            get_elapsed_therapy_minutes_accessor=lambda: self.window.treatment_controller.get_elapsed_therapy_minutes(),  # Función para obtener minutos de terapia
            write_setpoint_callback=self.window._write_setpoint,  # Callback para escribir setpoints
            write_bioz_command_callback=self.window.bioz_urea_controller.send_command,  # Callback para enviar comandos BioZ
            show_message_callback=self.window.show_operator_message,  # Callback para mostrar mensajes
        )

    def start_sensors(self):
        # Sensor de conductividad patrón
        self.window.pattern_sensor = PatternConductivity()
        self.window.pattern_sensor.data_received.connect(self.window.on_pattern_data)
        self.window.pattern_sensor.start()

        # Sensor de conductividad vía Arduino Mega
        self.window.mega_cond_sensor = MegaConductivitySensor()
        self.window.mega_cond_sensor.data_received.connect(self.window.on_mega_cond_data)
        self.window.mega_cond_sensor.start_reading()

    def update_value(self, tag: str, value: float):
        # Estos setpoints son locales de UI y no deben ser pisados por telemetría.
        # Solo deben cambiar por acción explícita del usuario.
        if tag in LOCAL_SETPOINT_TAGS:
            logger.debug("Ignorando actualización externa de setpoint local: %s=%s", tag, value)
            return

        # Verificar si este tag debe ser ignorado hasta cierto tiempo (para evitar que la
        # lectura vieja del firmware pise valores recién enviados)
        if tag in self.window.ignore_tags_until:
            if time.time() < self.window.ignore_tags_until[tag]:
                logger.debug(f"[HEPARIN-SYNC] Ignorando lectura de {tag}={value} (bloqueado hasta reconf. firmware)")
                return
            else:
                del self.window.ignore_tags_until[tag]

        # 1. Pre-procesamiento y conversión de unidades ANTES de guardar o enviar a alarmas
        if tag == "dialyCondControlOutput":
            value = value / 5.0

        elif tag == "ultraFilterPumpSpeed":
            try:
                # Convertimos directamente el 'value' entrante (ml/min -> L/h)
                value = convertir_ml_min_a_litros_h(value)
            except Exception as e:
                logger.error(f"Error converting UF flow: {e}")

        elif tag == "balanceChamberSetTiming":
            try:
                # Convertimos directamente el 'value' entrante (ciclos -> ml/min)
                value = convertir_ciclos_a_flujo(value)
            except Exception as e:
                logger.error(f"Error converting CB flow: {e}")

        # Calcular promedio de temperatura SOLO PARA DISPLAY (incluso si el valor no cambió)
        if tag == "dialyTempIFProcessData":
            if not hasattr(self.window, "temp_readings") or self.window.temp_readings is None:
                self.window.temp_readings = deque()
            current_time = time.monotonic()
            self.window.temp_readings.append((current_time, value))
            while self.window.temp_readings and (current_time - self.window.temp_readings[0][0]) > 3.0:
                self.window.temp_readings.popleft()
            if self.window.temp_readings:
                self.window.dialyTempIFProcessData_avg = (
                    sum(v for _, v in self.window.temp_readings) / len(self.window.temp_readings)
                )
            else:
                self.window.dialyTempIFProcessData_avg = value

        if tag == "primingProcessStatus" and safe_int(value, -1) == 1:
            self.window.state.priming_restart_blocked = False

        # Evita trabajo redundante cuando el valor entrante no cambia.
        previous_value = self.window.current_values.get(tag)
        if previous_value == value and not (
            tag == "primingProcessStatus" and self.window._last_priming_status != value
        ):
            return

        # 2. Actualizar el valor centralizado (Ya convertido de manera segura)
        self.window.current_values[tag] = value

        # Actualizar sistema de alarmas si existe
        if self.window.alarm_system:
            self.window.alarm_system.update_value_by_tag(tag, value)

        # Manejo del tratamiento seleccionado
        if tag == "treatmentModeSelection":
            self.window.refresh_treatment_selected()  # Llama al nuevo método para actualizar el label
            self.window._update_treatment_mode_label_state()
            if getattr(self.window.state, "power_outage_active", False) or getattr(
                self.window.state, "power_status_pending", False
            ):
                return
            try:
                status_code = safe_int(self.window.current_values.get("primingProcessStatus", 0), 0)
                treatment_mode = safe_int(value, 0)
                if hasattr(self.window, "hardware_mapper") and self.window.hardware_mapper is not None:
                    if hasattr(self.window.hardware_mapper, "get_gemma_state") and hasattr(self.window.state, "set_gemma_state"):
                        new_gemma, new_phase, display_text = self.window.hardware_mapper.get_gemma_state(status_code, treatment_mode)
                        if (
                            hasattr(self.window, "state")
                            and self.window.state is not None
                            and (new_gemma != self.window.state.current_gemma_state or new_phase != self.window.state.current_phase)
                        ):
                            if not self.window.state.set_gemma_state(
                                new_gemma,
                                reason=f"Hardware → {display_text}",
                                substate=display_text,
                                phase_override=new_phase,
                            ):
                                return
                            self.window._refresh_navigation_bar()
                        if hasattr(self.window, "current_process_status") and self.window.current_process_status is not None:
                            self.window.current_process_status.setText(display_text)
                    else:
                        new_phase = self.window.hardware_mapper.get_phase(status_code, treatment_mode)
                        display_text = self.window.hardware_mapper.get_display_text(status_code, treatment_mode)
                        if hasattr(self.window, "current_process_status") and self.window.current_process_status is not None:
                            self.window.current_process_status.setText(display_text)
                        if (
                            hasattr(self.window, "state")
                            and self.window.state is not None
                            and new_phase != self.window.state.current_phase
                        ):
                            self.window.state.set_phase(new_phase, f"Hardware → {display_text}")
                            self.window._refresh_navigation_bar()
            except Exception as e:
                logger.warning(f"Error sincronizando estado al cambiar modo de tratamiento: {e}")

        # Verificar si se completó el bolo pendiente o si se agotó la heparina cuando llega heparineCurrentDosage
        if tag == "heparineCurrentDosage":
            if hasattr(self.window, "heparin_config_screen") and self.window.heparin_config_screen is not None:
                if (
                    hasattr(self.window.heparin_config_screen, "current_values")
                    and isinstance(self.window.heparin_config_screen.current_values, dict)
                ):
                    self.window.heparin_config_screen.current_values[tag] = value
                self.window.heparin_config_screen._check_pending_bolus_completed()
                self.window.heparin_config_screen._check_heparin_depletion()

        # ────────────────────────────────────────────────────────────────
        # Manejo de primingProcessStatus (estado del proceso + horas de operación)
        # ────────────────────────────────────────────────────────────────
        if tag == "primingProcessStatus":
            if getattr(self.window.state, "power_outage_active", False) or getattr(
                self.window.state, "power_status_pending", False
            ):
                return
            try:
                status_code = int(value)
            except (TypeError, ValueError):
                logger.warning("primingProcessStatus inválido recibido: %r", value)
                return

            if status_code != self.window._last_priming_status:
                logger.info(f"Cambio de estado hardware: {self.window._last_priming_status} → {status_code}")
                self.window._last_priming_status = status_code

                # Limpiar banderas de terapia terminada cuando vuelve a bypass (14)
                if (
                    status_code == 14
                    and hasattr(self.window, 'treatment_controller')
                    and self.window.treatment_controller is not None
                ):
                    self.window.treatment_controller.therapy_finished_by_time = False
                    self.window.treatment_controller.bypass_pause_sent = False
                    logger.info("Banderas limpiadas al volver a estado 14 (bypass)")

                if not hasattr(self.window, "current_process_status") or self.window.current_process_status is None:
                    logger.warning("current_process_status no está inicializado; ignorando cambio de estado hardware.")
                    return

                if not hasattr(self.window, "state") or self.window.state is None:
                    logger.warning("state no está inicializado; ignorando cambio de estado hardware.")
                    return

                if not hasattr(self.window, "hardware_mapper") or self.window.hardware_mapper is None:
                    logger.warning("hardware_mapper no está inicializado; ignorando cambio de estado hardware.")
                    return

                treatment_mode = int(self.window.current_values.get("treatmentModeSelection", 0))

                # === NUEVA LÓGICA GEMMA ===
                if hasattr(self.window.hardware_mapper, "get_gemma_state") and hasattr(self.window.state, "set_gemma_state"):
                    new_gemma, new_phase, display_text = self.window.hardware_mapper.get_gemma_state(status_code, treatment_mode)
                else:
                    new_gemma = None
                    new_phase = self.window.hardware_mapper.get_phase(status_code, treatment_mode)
                    display_text = self.window.hardware_mapper.get_display_text(status_code, treatment_mode)

                # Si terapia se pausó por timeout y estado es 15 (PAUSED), mostrar "TERAPIA FINALIZADA"
                if status_code == 15 and (
                    (
                        hasattr(self.window, 'treatment_controller')
                        and self.window.treatment_controller is not None
                        and getattr(self.window.treatment_controller, 'therapy_finished_by_time', False)
                    )
                    or getattr(self.window.state, "current_substate", "") == "TERAPIA_FINALIZADA_BYPASS"
                ):
                    display_text = "TERAPIA\nFINALIZADA"
                    logger.info("Mostrando 'TERAPIA FINALIZADA' porque fue pausada por timeout")

                old_phase = self.window.state.current_phase  # ← Guardamos siempre el estado anterior
                old_gemma = getattr(self.window.state, "current_gemma_state", None)

                # Cambiar fase + acciones solo si realmente cambió
                if new_phase != old_phase or (new_gemma is not None and new_gemma != old_gemma):
                    if not (old_phase == TreatmentPhase.CLEANING and new_phase != TreatmentPhase.CLEANING):
                        reason = f"Hardware → {display_text}"
                        if new_gemma is not None and hasattr(self.window.state, "set_gemma_state"):
                            transition_ok = self.window.state.set_gemma_state(
                                new_gemma,
                                reason=reason,
                                substate=display_text,
                                phase_override=new_phase,
                            )
                        else:
                            transition_ok = self.window.state.set_phase(new_phase, reason)
                        if not transition_ok:
                            logger.warning("Estado de hardware ignorado por transición GEMMA no permitida.")
                            return
                        if hasattr(self.window, "screen_state_manager") and self.window.screen_state_manager is not None:
                            self.window.screen_state_manager.update_all_screens(new_phase)

                        # === CONTROL DEL TIMER DE TERAPIA SEGÚN HARDWARE ===
                        treatment_controller = getattr(self.window, 'treatment_controller', None)
                        if treatment_controller is not None:
                            if new_phase == TreatmentPhase.RUNNING:
                                treatment_controller.start_therapy_timer()

                                if not self.window.current_treatment_start:
                                    self.window.current_treatment_start = QDateTime.currentDateTime()
                                # Logger: nueva sesión o reanudación (incluye bypass vivo 14 <-> 9 en RUNNING)
                                is_resuming = old_phase in (TreatmentPhase.PAUSED, TreatmentPhase.RUNNING)
                                treatment_controller._setup_treatment_logger(is_resuming)

                            elif new_phase == TreatmentPhase.PAUSED:
                                treatment_controller.pause_therapy_timer()
                            elif new_phase == TreatmentPhase.READY and old_phase in (
                                TreatmentPhase.RUNNING,
                                TreatmentPhase.PAUSED,
                            ):
                                # Si el hardware vuelve a READY sin pasar por IDLE,
                                # se limpia la sesión previa para evitar arrastre de tiempo.
                                treatment_controller.prepare_new_treatment_session()
                                self.window.current_treatment_start = None

                self.window.current_process_status.setText(display_text)
                self.window._update_header_during_filter_fill()

                # === REGISTRO DE HISTORIAL AL FINALIZAR TRATAMIENTO ===
                if new_phase == TreatmentPhase.IDLE and old_phase in (
                    TreatmentPhase.RUNNING,
                    TreatmentPhase.PAUSED,
                    TreatmentPhase.READY,
                    TreatmentPhase.PREPARING,
                ):
                    logger.info("Hardware confirmó fin de tratamiento → Registrando historial")

                    treatment_controller = getattr(self.window, 'treatment_controller', None)
                    records_already_closed = bool(
                        treatment_controller and getattr(treatment_controller, 'therapy_records_closed', False)
                    )

                    if not records_already_closed:
                        if hasattr(self.window, 'register_treatment_session'):
                            self.window.register_treatment_session()
                            logger.debug("Historial de tratamiento registrado")
                    else:
                        logger.debug("Saltando registro: registros ya cerrados por timeout")

                    # Cerrar logger solo si no fue ya cerrado por timeout
                    if not records_already_closed:
                        if hasattr(self.window, 'treatment_logger') and self.window.treatment_logger:
                            self.window.treatment_logger.close()
                            self.window.treatment_logger = None

                    if treatment_controller is not None:
                        treatment_controller.stop_therapy_timer()
                        logger.debug("Timer de terapia detenido tras transición a IDLE")

                # Sincronizar timers del TimerManager
                timer_manager = getattr(self.window, 'timer_manager', None)
                if timer_manager is not None:
                    timer_manager.sync_with_hardware(status_code)

                # Mensaje especial para colocar filtro
                if status_code == 7 and self.window._last_status_prompt != 7:
                    # Usar QTimer.singleShot para no anidar diálogo dentro de lectura serial
                    QTimer.singleShot(0, self.window._show_filter_fill_dialog_main)
                    self.window._last_status_prompt = 7
                elif status_code != 7:
                    self.window._last_status_prompt = None

                # ==================== COLORES ====================
                tokens = ThemeManager.get_tokens()
                is_mono = bool(tokens.get("monochrome", False))
                is_dark = bool(tokens.get("is_dark", False))

                if is_mono:
                    self.window.current_process_status.setStyleSheet("""
                        QLabel {
                            color: #111827;
                            background: #9CA3AF;
                            font-weight: bold;
                            font-size: 25px;
                            border-radius: 10px;
                            border: 1px solid #6B7280;
                        }
                    """)
                elif is_dark:
                    if status_code in [15, 16]:
                        c_bg = tokens.get('danger', '#ef4444')
                        c_text = '#ffffff'
                    elif status_code in [6, 7, 13, 14]:
                        c_bg = tokens.get('success', '#10b981')
                        c_text = '#ffffff'
                    else:
                        c_bg = tokens.get('bg_card_alt', '#1E293B')
                        c_text = tokens.get('text_primary', '#F8FAFC')
                    self.window.current_process_status.setStyleSheet(f"""
                        QLabel {{
                            color: {c_text};
                            background: {c_bg};
                            font-weight: bold;
                            font-size: 25px;
                            border-radius: 10px;
                            border: 1px solid {tokens.get('border_card', '#334155')};
                        }}
                    """)
                else:
                    if status_code in [6, 7, 13]:
                        color = "#2bbd37"
                    elif status_code in [1, 2, 3, 4, 5, 8]:
                        color = "#06298a"
                    elif status_code == 14:
                        color = "#2bbd37"
                    elif status_code in [15, 16]:
                        color = "#ef4444"
                    else:
                        color = "#C6E3E6"

                    self.window.current_process_status.setStyleSheet(f"""
                        QLabel {{
                            color: #ffffff;
                            background: {color};
                            font-weight: bold;
                            font-size: 25px;
                            border-radius: 10px;
                        }}
                    """)

    def _get_temperature_display_value(self):
        """Retorna el promedio de temperatura de los últimos 3 segundos para display.
        El promedio se calcula una sola vez en update_value().
        Mantiene el valor raw en current_values para alarmas y perfiles."""
        if getattr(self.window, "temp_readings", None):
            return self.window.dialyTempIFProcessData_avg
        return self.window.current_values.get("dialyTempIFProcessData", 0.0)

    def on_pattern_data(self, tag: str, value: float):
        """Mapeo directo de alta velocidad de los datos del sensor patrón hacia el diccionario global"""
        mapping = {
            "patternCondSensor": (0x09, 0x02),
            "patternTempSensor": (0x09, 0x01),
            "patternCondRaw": (0x09, 0x00),
        }

        if tag in mapping:
            g, id_ = mapping[tag]
            VARIABLES[g][id_]["value"] = value

        self.window.current_values[tag] = value
        current_widget = self.window.screen_stack.currentWidget()
        if hasattr(current_widget, "update_values"):
            current_widget.update_values(self.window.current_values)

    def on_mega_cond_data(self, tag: str, value: float):
        """Recibe datos del sensor de conductividad vía Arduino Mega."""
        mapping = {
            "megaCondSensor": (0x0C, 0x00),
            "megaTempSensor": (0x0C, 0x01),
        }

        if tag in mapping:
            g, id_ = mapping[tag]
            VARIABLES[g][id_]["value"] = value

        self.window.current_values[tag] = value

        current_widget = self.window.screen_stack.currentWidget()
        if hasattr(current_widget, "update_values"):
            current_widget.update_values(self.window.current_values)
