import logging
from PySide6.QtCore import QDateTime, QTimer

from core.state_manager import GemmaState, TreatmentPhase
from gui.components.floating_confirm import FloatingConfirmDialog
from logic.start_checklist import missing_start_items
from utilities.platform_runtime import safe_int

logger = logging.getLogger(__name__)


class TreatmentStart:
    def __init__(self, window):
        self.window = window

    def start_treatment(self):
        """
        Delegado seguro con validación de checklist.
        
        - Si fase es PAUSED: procede a reanudar sin validación
        - Si fase es READY: valida items requeridos, muestra faltas o diálogo de confirmación
        - Si fase es RUNNING: retorna sin hacer nada
        """
        if getattr(self.window, '_start_treatment_locked', False):
            return
        self.window._start_treatment_locked = True

        try:
            logger.info("=== BOTÓN INICIAR TRATAMIENTO PRESIONADO ===")
            
            if self.window.state.current_phase == TreatmentPhase.RUNNING:
                return
            
            # Si es PAUSED: proceder sin validación (es reanudar)
            if self.window.state.current_phase == TreatmentPhase.PAUSED:
                success = self.window.treatment_controller.start_treatment()
                if success:
                    self.window._pause_yellow_active = False
                    if hasattr(self.window, "update_led_bar_state"):
                        self.window.update_led_bar_state()
                    self.window._update_therapy_time_displays()
                    self.window.screen_state_manager.update_all_screens(self.window.state.current_phase)
                return
            
            # Si es READY: validar checklist
            if self.window.state.current_phase == TreatmentPhase.READY:
                missing = missing_start_items(self.window.current_values)
                
                if missing:
                    # Mostrar faltas una por línea
                    msg = "\n".join(missing)
                    self.window.show_ack_alert(msg)
                    return
                
                # Lista completa: mostrar diálogo de confirmación
                self.window._show_start_confirmation_dialog()
                return
            
        finally:
            self.window._start_treatment_locked = False

    def _show_start_confirmation_dialog(self):
        """
        Muestra diálogo flotante de confirmación antes de iniciar tratamiento.
        
        Muestra:
        - Paciente
        - Qb en mL/min
        - Temperatura
        - Conductividad
        - Tiempo de terapia (H:MM)
        - Qd como "programado"
        - Infusión de heparina (H:MM) si está encendida
        - UF en L/h (si existe, ya en L/h; mostrar con dos decimales)
        - Volumen jeringa si heparina encendida
        """
        dialog = FloatingConfirmDialog(self.window)
        
        # Construir texto de confirmación
        lines = []
        
        # Paciente
        patient_name = self.window.current_values.get("patient_name", "")
        if patient_name:
            lines.append(f"Paciente: {patient_name}")
        
        # Qb en mL/min
        qb = self.window.current_values.get("bloodFlowControlSetPoint")
        if qb:
            lines.append(f"Qb: {qb} mL/min")
        
        # Temperatura
        temp = self.window.current_values.get("dialyTempControlSetPoint")
        if temp:
            lines.append(f"Temperatura: {temp}°C")
        
        # Conductividad
        cond = self.window.current_values.get("dialyCondControlSetPoint")
        if cond:
            lines.append(f"Conductividad: {cond} mS/cm")
        
        # Tiempo de terapia (H:MM)
        therapy_h = int(self.window.current_values.get("heparineTherapyHours", 0) or 0)
        therapy_m = int(self.window.current_values.get("heparineTherapyMinutes", 0) or 0)
        lines.append(f"Tiempo de terapia: {therapy_h}:{therapy_m:02d}")
        
        # Qd como "programado"
        lines.append("Qd: Programado")
        
        # Infusión de heparina si está encendida (H:MM)
        heparin_enabled = self.window.current_values.get("heparineInfusionEnabled")
        if heparin_enabled != 0:
            infusion_h = int(self.window.current_values.get("heparineAutoStopHours", 0) or 0)
            infusion_m = int(self.window.current_values.get("heparineAutoStopMinutes", 0) or 0)
            lines.append(f"Infusión de heparina: {infusion_h}:{infusion_m:02d}")
        
        # UF en L/h (ya está en L/h, solo mostrar con dos decimales)
        uf_l_h = self.window.current_values.get("ultraFilterPumpSpeed")
        if uf_l_h is not None:
            lines.append(f"UF: {float(uf_l_h):.2f} L/h")
        
        # Volumen jeringa si heparina encendida
        if heparin_enabled != 0:
            syringe_vol = self.window.current_values.get("heparineSyringeVolume")
            if syringe_vol:
                lines.append(f"Volumen jeringa: {syringe_vol} mL")
        
        confirmation_text = "\n".join(lines)
        
        # Mostrar diálogo
        confirmed = dialog.show_confirm(
            text=confirmation_text,
            accept_text="Iniciar",
            cancel_text="Cancelar"
        )
        
        # Si se confirma, proceder con el arranque
        if confirmed:
            success = self.window.treatment_controller.start_treatment()
            if success:
                self.window._update_therapy_time_displays()
                self.window.screen_state_manager.update_all_screens(self.window.state.current_phase)

    def _show_filter_fill_dialog_main(self):
        """
        Muestra diálogo modal para confirmación de llenado de filtro.
        Llamado desde primingProcessStatus = 7 con QTimer.singleShot.
        
        Flujo:
        1. Primer diálogo: "Coloque el filtro..." (solo Aceptar, sin Cancelar)
        2. Si acepta → Segundo diálogo: "¿Confirma...?" (Aceptar + Cancelar)
           - Aceptar: manda dialyFilterFillButton=True, llama _start_filter()
           - Cancelar: vuelve al primer diálogo
        """
        from core.operator_messages import resolver

        def show_first_dialog():
            """Primer paso: instrucción simple sin Cancel (botón oculto)"""
            fase = getattr(getattr(self.window, "state", None), "current_phase", None)
            aviso = resolver("FILTRO_COLOCAR", fase)
            texto = aviso["texto"] if aviso else "Coloque el filtro. Cuando esté colocado, presione Aceptar."

            dialog = FloatingConfirmDialog(self.window)
            
            # Ocultar el botón Cancel antes de mostrar el diálogo
            if hasattr(dialog, 'btn_cancel'):
                dialog.btn_cancel.setVisible(False)
            
            confirmed = dialog.show_confirm(
                text=texto,
                accept_text="Aceptar",
                cancel_text="Cancelar"  # Texto presente pero botón oculto
            )
            
            if not confirmed:
                # Usuario no presionó Aceptar; reintentar
                QTimer.singleShot(100, show_first_dialog)
                return
            
            # Aceptar → mostrar segundo diálogo
            show_second_dialog()
        
        def show_second_dialog():
            """Segundo paso: confirmación con opción de cancelar"""
            fase = getattr(getattr(self.window, "state", None), "current_phase", None)
            aviso = resolver("FILTRO_CONFIRMAR", fase)
            texto = aviso["texto"] if aviso else "¿Confirma que el filtro ya está colocado?"

            dialog = FloatingConfirmDialog(self.window)
            
            # Mostrar el botón Cancel en el segundo diálogo
            if hasattr(dialog, 'btn_cancel'):
                dialog.btn_cancel.setVisible(True)
            
            confirmed = dialog.show_confirm(
                text=texto,
                accept_text="Aceptar",
                cancel_text="Cancelar"
            )
            
            if confirmed:
                # Aceptar: ejecutar el llenado
                self.window._write_boolean_command("dialyFilterFillButton", True)
                self.window._start_filter()
                logger.info("Llenado de filtro confirmado por usuario")
            else:
                # Cancelar: volver al primer diálogo
                logger.info("Usuario canceló; mostrando primer diálogo nuevamente")
                QTimer.singleShot(100, show_first_dialog)
        
        # Iniciar con el primer diálogo
        show_first_dialog()

    def _can_start_treatment(self) -> bool:
        """Lógica centralizada para habilitar Iniciar / Reanudar"""
        phase = self.window.state.current_phase
    
        # 1. Filtro rápido de fase
        if phase not in (TreatmentPhase.READY, TreatmentPhase.PAUSED):
            return False

        # 2. Verificación de condiciones físicas (necesarias para ambos estados)
        temp_actual = self.window.current_values.get("dialyTempIFProcessData", 0.0)
        temp_set    = self.window.current_values.get("dialyTempControlSetPoint", 0.0)
        cond_actual = self.window.current_values.get("dialyCondVariableData", 0.0)
        cond_set    = self.window.current_values.get("dialyCondControlSetPoint", 0.0)

        # Rango: Setpoint -1.5 hasta +3.0
        temp_ok = (temp_set - 5 <= temp_actual <= temp_set + 3.0)
        cond_ok = abs(cond_actual - cond_set) <= 2.0
        fisica_ok = temp_ok and cond_ok

        # 3. Lógica según fase
        if phase == TreatmentPhase.PAUSED:
            return fisica_ok

        if phase == TreatmentPhase.READY:
            # Si no se ha iniciado el proceso de llenado, bloqueamos
            if not self.window.filter_fill_waiting or self.window.filter_fill_start_time is None:
                return False
            
            # Verificar tiempo transcurrido
            elapsed = self.window.filter_fill_start_time.secsTo(QDateTime.currentDateTime())
            if elapsed < self.window.MIN_FILTER_FILL_WAIT_SECONDS:
                return False
        
            # Si pasó el tiempo y la física está OK, permitimos iniciar
            return fisica_ok

        return False

    def _start_filter(self):
        """Solo inicia el conteo de 90 segundos (NO verifica)"""
        try:                    
            self.window.filter_fill_start_time = QDateTime.currentDateTime()
            self.window.filter_fill_waiting = True
            logger.info(
                "[FILTER] Conteo de llenado iniciado a las %s",
                self.window.filter_fill_start_time.toString("HH:mm:ss"),
            )
        except Exception as e:
            logger.error(f"Error en _start_filter: {e}", exc_info=True)

    def _reset_filter_fill_flags(self):
        """Reinicia las banderas del llenado de filtro"""
        self.window.filter_fill_start_time = None
        self.window.filter_fill_waiting = False
        logger.info("Flags de llenado de filtro reiniciados")

    def _update_header_during_filter_fill(self):
        """
        Actualiza el encabezado cada segundo durante la espera de 90 s después del llenado de filtro.
        - Si estamos en estado 13 (READY) y aún no se cumplieron los 90 s: "PREPARANDO..."
        - Si ya pasaron los 90 s y _can_start_treatment() es True: "LISTO PARA\nINICIAR"
        - Si el estado deja de ser 13, no pisa el texto del mapa (hardware_state_mapper es la fuente de verdad)
        """
        # Solo actuar si estamos en estado 13 (READY)
        if self.window._last_priming_status != 13:
            return
        
        # Verificar si el hardware_mapper está disponible
        if not hasattr(self.window, "hardware_mapper") or self.window.hardware_mapper is None:
            return
        
        # Verificar si el label del encabezado está disponible
        if not hasattr(self.window, "current_process_status") or self.window.current_process_status is None:
            return
        
        # Si no estamos en la espera del llenado, no hacer nada
        if not self.window.filter_fill_waiting or self.window.filter_fill_start_time is None:
            return
        
        # Calcular tiempo transcurrido desde el inicio del llenado
        elapsed = self.window.filter_fill_start_time.secsTo(QDateTime.currentDateTime())
        
        # Determinar el texto que debe mostrar el encabezado
        if elapsed < self.window.MIN_FILTER_FILL_WAIT_SECONDS:
            # Aún no se han cumplido los 90 segundos: mostrar "PREPARANDO..."
            desired_text = "PREPARANDO..."
        elif self.window._can_start_treatment():
            # Ya pasaron los 90 s y se pueden iniciar condiciones: mostrar "LISTO PARA\nINICIAR"
            desired_text = "LISTO PARA\nINICIAR"
        else:
            # Pasaron los 90 s pero aún no hay condiciones de inicio: mantener "PREPARANDO..."
            desired_text = "PREPARANDO..."
        
        # Actualizar el encabezado si el texto es diferente
        current_text = self.window.current_process_status.text()
        if current_text != desired_text:
            self.window.current_process_status.setText(desired_text)

    def pause_treatment(self):
        """Delegado al TreatmentController, con confirmación si está en RUNNING."""
        if self.window.state.current_phase == TreatmentPhase.RUNNING:
            dialog = FloatingConfirmDialog(self.window)
            if not dialog.show_confirm(
                "¿Confirmas pausar el tratamiento?",
                accept_text="Aceptar",
                cancel_text="Cancelar",
            ):
                return
        success = self.window.treatment_controller.pause_treatment()
        if success:
            self.window._update_therapy_time_displays()
            self.window._update_treatment_mode_label_state()

    def stop_treatment(self):
        """Delegado al TreatmentController"""
        success = self.window.treatment_controller.stop_treatment()
        if success:
            self.window._update_therapy_time_displays()
            self.window._update_treatment_mode_label_state()
            self.window._reset_filter_fill_flags()

    def _on_state_changed(self, phase: TreatmentPhase, reason: str):
        """Callback principal de cambio de estado"""
        logger.info(f"Estado global cambiado: {phase.name} | {reason}")
        logger.debug("Fase actual: %s", phase.name)

        if phase == TreatmentPhase.RUNNING:
            # Recortar una sola vez el tiempo de heparina al entrar a RUNNING
            if not getattr(self.window, '_heparin_running_clamped', False):
                self.window._heparin_running_clamped = True
                self.window._validate_and_clamp_heparin_auto_stop_time()

        # Guardar el estado actual para la próxima comparación
        self.window._prev_treatment_phase = phase

        self.window._update_buttons_state()
        self.window._update_treatment_mode_label_state()
        self.window.screen_state_manager.update_all_screens(phase)  # MODIFICADO: Esto llamará a KTVScreen.update_state
        self.window.ktv_controller.update_app_state(
            phase,
            gemma_state=getattr(self.window.state, "current_gemma_state", None),
        )
        nibp_grafcet = getattr(self.window, "nibp_limits_grafcet", None)
        if nibp_grafcet is not None:
            nibp_grafcet.on_gemma_state_changed(getattr(self.window.state, "current_gemma_state", None))
        hep_grafcet = getattr(self.window, "heparin_auto_stop_grafcet", None)
        if hep_grafcet is not None:
            hep_grafcet.on_gemma_state_changed(getattr(self.window.state, "current_gemma_state", None))
        self.window._apply_nibp_auto_spo2_for_phase(phase)
        if phase not in (TreatmentPhase.RUNNING, TreatmentPhase.PAUSED):
            # Solo al terminar la sesión (IDLE/READY/etc.), NUNCA en PAUSED: el reloj de
            # terapia se congela en pausa, no reinicia, así que el índice tampoco debe hacerlo.
            self.window._nibp_auto_last_interval_index = -1
            self.window._heparin_running_clamped = False
        if phase != TreatmentPhase.PAUSED and getattr(self.window, "_pause_yellow_active", False):
            self.window._pause_yellow_active = False
            if hasattr(self.window, "update_led_bar_state"):
                self.window.update_led_bar_state()

    def _on_treatment_started(self, start_time):
        logger.info("Tratamiento INICIADO")
        self.window.is_treatment_running = True
        self.window.therapy_start_time = start_time
        self.window._heparin_auto_stop_latched = False
        summary_scr = getattr(self.window, "therapy_config_screen", None)
        if summary_scr is not None and hasattr(summary_scr, "unfreeze_summary"):
            summary_scr.unfreeze_summary()
        if hasattr(self.window, "session_tracker"):
            self.window.session_tracker.start_session(self.window.current_values)
        # Iniciar logger, bioz, etc. (ya lo tenés en start_treatment)
        self.window.ktv_controller.reset_on_treatment_start()  # Reiniciar estado del KtvController
        self.window.KTVScreen.reset_screen_data()  # Limpiar la pantalla KTV para el nuevo tratamiento

    def _on_treatment_paused(self):
        logger.info("Tratamiento PAUSADO")
        self.window.is_treatment_running = False
        self.window.ktv_controller.pause_measurement()  # Pausar cualquier medición de Kt/V en curso
        self.window._pause_yellow_active = True
        finished_by_time = bool(
            getattr(getattr(self.window, "treatment_controller", None), "therapy_finished_by_time", False)
        )
        if finished_by_time:
            return
        if hasattr(self.window, "_get_operator_alerts"):
            self.window._get_operator_alerts()._trigger_short_yellow_beep()
        elif hasattr(self.window, "update_led_bar_state"):
            self.window.update_led_bar_state()

    def _on_treatment_resumed(self):
        logger.info("Tratamiento REANUDADO")
        self.window.is_treatment_running = True
        self.window._pause_yellow_active = False
        if hasattr(self.window, "update_led_bar_state"):
            self.window.update_led_bar_state()
        self.window.ktv_controller.resume_measurement()  # Reanudar medición de Kt/V

    def _on_treatment_finished(self, interrupted: bool = False):
        if not interrupted and getattr(self.window.state, "current_gemma_state", None) == GemmaState.PZ:
            self.window.is_treatment_running = False
            return
        logger.info("Tratamiento %s", "INTERRUMPIDO" if interrupted else "FINALIZADO")
        self.window.is_treatment_running = False
        self.window.therapy_start_time = None
        self.window._heparin_auto_stop_latched = False
        self.window._heparin_running_clamped = False
        # Cerrar el último tramo de Kt/V antes de guardar el reporte.
        # El proyectado no sustituye al entregado.
        self.window.ktv_controller.finalize_delivered_dose()
        # 0. Capturar snapshot final y registrar sesión con reporte clínico antes de limpiar KTVScreen
        try:
            if hasattr(self.window, "session_tracker") and self.window.session_tracker.active:
                uf_rem_l = (
                    self.window.dialysis_screen._uf_removed_liters()
                    if hasattr(self.window, "dialysis_screen")
                    else 0.0
                )
                self.window.session_tracker.finish_session(
                    self.window.current_values,
                    elapsed_s=float(self.window.treatment_controller.get_elapsed_seconds()),
                    uf_removed_liters=uf_rem_l,
                )
            if interrupted:
                self.window.register_treatment_session(completion_status="Interrumpida por corte de energía")
            else:
                self.window.register_treatment_session()
        except Exception as e:
            logger.error(f"Error generando reporte clínico al finalizar tratamiento: {e}")
        summary_scr = getattr(self.window, "therapy_config_screen", None)
        if interrupted and summary_scr is not None and hasattr(summary_scr, "freeze_summary"):
            summary_scr.freeze_summary(interrupted=True)
        # 1. Guardar reporte Kt/V PRIMERO, antes de abortar (abort → reset_screen_data limpia ktv_records)
        if not interrupted:
            self.window.KTVScreen.save_final_report()
        # 2. Abortar medición en curso (puede disparar reset_screen_data, ya sin datos)
        self.window.ktv_controller.abort("Tratamiento finalizado")
        # 3. Limpiar pantalla KTV para próxima sesión conservando frecuencia configurada
        self.window.KTVScreen.reset_screen_data(preserve_frequency=True)
        if not interrupted and summary_scr is not None and hasattr(summary_scr, "freeze_summary"):
            summary_scr.freeze_summary()
        if hasattr(self.window, "show_therapy_config_screen"):
            self.window.show_therapy_config_screen()

    def _on_state_error(self, message: str):
        logger.error(f"Error de estado: {message}")
        self.window.show_ack_alert(message)
        self.window.ktv_controller.abort(f"Error de estado: {message}")  # Abortar Ktv por error global

    def get_therapy_duration_minutes(self) -> int:
        hours = safe_int(self.window.current_values.get("heparineTherapyHours", 0), 0)
        minutes = safe_int(self.window.current_values.get("heparineTherapyMinutes", 0), 0)
        return max(0, (hours * 60) + minutes)

    def get_remaining_therapy_minutes(self) -> float:
        total_seconds = self.window.get_therapy_duration_minutes() * 60
        if total_seconds <= 0:
            return 0.0

        elapsed_seconds = int(self.window.treatment_controller.get_elapsed_seconds())
        return max(0.0, (total_seconds - elapsed_seconds) / 60.0)
