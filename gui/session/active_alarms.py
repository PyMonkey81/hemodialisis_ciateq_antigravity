import logging
from typing import List, Tuple

from connection.led_bar_controller import LedBarController
from core.alarm_config_manager import AlarmConfigManager
from core.alarms import AlarmSystem
from core.state_manager import GemmaState
from utilities.alarm_csv_logger import AlarmCsvLogger, map_phase_label

logger = logging.getLogger(__name__)

CRITICAL_ALARM_LEVELS = {"CRITICA", "CRÍTICA", "CRITICAL", "ALTA", "HIGH"}
POWER_OUTAGE_ALARM = "CORTE DE ENERGÍA"


class ActiveAlarms:
    def __init__(self, window):
        self.window = window
        self.alarm_csv_logger = AlarmCsvLogger()

    def start_monitoring_stack(self):
        # ====================== CONFIGURACIÓN DE ALARMAS (Nueva Arquitectura) ======================
        self.window.config_manager = AlarmConfigManager()  # Gestor central con QSettings

        # Sistema de alarmas (solo monitorea lo que el técnico habilite)
        self.window.alarm_system = AlarmSystem(
            config_manager=self.window.config_manager
        )

        self.window.alarm_system.alarm_changed.connect(self.window.handle_alarm)
        self.window.alarm_system.new_event.connect(self.window.log_event)
        self.window.alarm_system.start_monitoring()
        self.window.active_alarms: List[Tuple[str, float, str]] = []  # La lista activa que usa el header label
        self.window.buzzer_silenced_by_user = False
        self.window._operator_alert_active = False
        self.window._operator_alert_cmd = None
        self.window._operator_dialog_open = False
        self.window._last_status_prompt = None

        self.window.led_bar = LedBarController()
        self.window.led_bar.start()

        art_gauge = getattr(self.window, "arterial_pressure_gauge", None)
        if art_gauge is not None and hasattr(art_gauge, "set_pressure_limits"):
            art_min, art_max = self.window.config_manager.get_limits("bloodArteryPressureData")
            if art_min is not None and art_max is not None:
                art_gauge.set_pressure_limits(art_min, art_max)

    def handleGlobalValueChange(self, tag: str, value: float):
        self.window.current_values[tag] = value  # Actualiza el valor global
        logger.debug("[GLOBAL] Valor actualizado: %s = %s", tag, value)

        # Sincroniza cambios locales (pantallas de configuración) con alarmas.
        if self.window.alarm_system:
            self.window.alarm_system.update_value_by_tag(tag, value)

        current_widget = self.window.screen_stack.currentWidget()
        if hasattr(current_widget, "update_values"):
            current_widget.update_values(self.window.current_values)

    def update_alarm_system_monitor_config(self):
        """
        Llamado al cambiar la configuración de monitoreo en la pantalla de servicio.
        """
        logger.info("Actualizando configuración del sistema de alarmas desde HMI (Recarga Solicitada).")
        # 1. Limpieza forzada de la interfaz
        self.clear_monitored_alarms()

        # 2. Recargar motor de alarmas
        self.window.alarm_system.reload_configuration()

        # 3. Refrescar interfaz visual
        self.window.refresh_alarms_label()
        self.window.update_led_bar_state()

    def set_power_outage_alarm(self, active: bool):
        level = self.window.config_manager.get_severity("dialyWaterTankFull")
        alarm_system = self.window.alarm_system
        if alarm_system is not None:
            alarm_system.alarm_changed.emit(-1, active, 0.0, POWER_OUTAGE_ALARM, level, None)
        else:
            self.handle_alarm(-1, active, 0.0, POWER_OUTAGE_ALARM, level, None)
            screen = getattr(self.window, "alarms_screen", None)
            if screen:
                screen.on_alarm_changed(-1, active, 0.0, POWER_OUTAGE_ALARM, level, None)

    def clear_monitored_alarms(self):
        preserved = [
            alarm for alarm in self.window.active_alarms
            if alarm[0] == POWER_OUTAGE_ALARM and getattr(self.window.state, "power_outage_active", False)
        ]
        self.window.active_alarms[:] = preserved
        screen = getattr(self.window, "alarms_screen", None)
        if screen:
            screen.reset_ui_state()
            for name, value, level in preserved:
                screen.on_alarm_changed(-1, True, value, name, level, None)

    def _log_alarm_edge(self, estado: str, idx, value, name, level, limits) -> None:
        """Registra en CSV únicamente el flanco de entrada/salida de active_alarms."""
        try:
            alarm_sys = getattr(self.window, "alarm_system", None)
            tags = getattr(alarm_sys, "tags", None) if alarm_sys is not None else None
            tag = (
                tags[idx]
                if isinstance(tags, (list, tuple)) and isinstance(idx, int) and 0 <= idx < len(tags)
                else ""
            )
            fase = map_phase_label(getattr(self.window, "state", None))
            self.alarm_csv_logger.log_edge(
                estado=estado,
                nombre=name,
                tag=tag,
                valor=value,
                limits=limits,
                severidad=level,
                fase=fase,
            )
        except Exception as exc:
            logger.error("Error registrando flanco de alarma en CSV: %s", exc)

    def handle_alarm(self, idx, active, value, name, level, limits):
        found_idx = -1  # buscar si la alarma ya está en la lista de alarmas activas
        for i, (alarm_name, _, _) in enumerate(self.window.active_alarms):
            if alarm_name == name:
                found_idx = i
                break

        if active:
            if found_idx == -1:
                # Es una alarma NUEVA que se acaba de activar -> añadir
                self.window.active_alarms.append((name, value, level))
                self.window.buzzer_silenced_by_user = False  # Resetear silencio por NUEVA alarma
                self._log_alarm_edge("ACTIVADA", idx, value, name, level, limits)
                if hasattr(self.window, "session_tracker"):
                    el_s = (
                        float(self.window.treatment_controller.get_elapsed_seconds())
                        if hasattr(self.window, "treatment_controller")
                        else 0.0
                    )
                    self.window.session_tracker.record_alarm(
                        f"{name} ({value:.1f})", elapsed_s=el_s, severity=level
                    )
            else:
                # La alarma ya estaba activa, solo actualizar su estado (valor/nivel)
                self.window.active_alarms[found_idx] = (name, value, level)
        else:
            if found_idx != -1:
                # La alarma se normalizó -> eliminar de la lista de activas
                self.window.active_alarms.pop(found_idx)
                self._log_alarm_edge("DESACTIVADA", idx, value, name, level, limits)

        # Si no quedan alarmas activas, resetear el silencio del buzzer
        if not self.window.active_alarms:
            self.window.buzzer_silenced_by_user = False

        self._sync_gemma_with_alarms(active, name, level)

        self.window.refresh_alarms_label()
        self.window.update_led_bar_state()

    def _sync_gemma_with_alarms(self, active: bool, name: str, level: str):
        """Sincroniza la familia D de GEMMA cuando hay alarmas críticas activas."""
        state = getattr(self.window, "state", None)
        if state is None or not hasattr(state, "set_gemma_state"):
            return
        if state.current_gemma_state == GemmaState.PZ:
            return

        level_upper = str(level).strip().upper()
        if active and level_upper in CRITICAL_ALARM_LEVELS:
            if state.current_gemma_state not in (GemmaState.D1, GemmaState.D2):
                if state.set_gemma_state(GemmaState.D1, reason=f"Alarma crítica: {name}", substate=name):
                    state.set_gemma_state(GemmaState.D2, reason=f"Diagnóstico de alarma: {name}", substate=name)
                    if hasattr(self.window, "screen_state_manager") and self.window.screen_state_manager:
                        self.window.screen_state_manager.update_all_screens(state.current_phase)
        elif not self.window.active_alarms and state.current_gemma_state in (GemmaState.D1, GemmaState.D2):
            if state.current_gemma_state == GemmaState.D1:
                state.set_gemma_state(GemmaState.D2, reason="Alarmas despejadas → diagnóstico")
            if state.set_gemma_state(GemmaState.A5, reason="Alarmas normalizadas; listo para recuperación"):
                if hasattr(self.window, "screen_state_manager") and self.window.screen_state_manager:
                    self.window.screen_state_manager.update_all_screens(state.current_phase)

    def _sync_alarm_values_from_current_state(self):
        """
        Empuja periódicamente al AlarmSystem los valores actuales para todos los
        tags de alarma habilitados. Esto desacopla el monitoreo del ritmo serial.
        """
        if not self.window.alarm_system:
            return

        for tag in self.window.alarm_system.tags:
            if tag in self.window.current_values:
                self.window.alarm_system.update_value_by_tag(tag, self.window.current_values.get(tag, 0.0))
