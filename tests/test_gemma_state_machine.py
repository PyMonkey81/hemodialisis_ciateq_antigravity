import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from types import SimpleNamespace

from core.hardware_state_mapper import HardwareStateMapper
from core.operator_messages import modo_de, modo_de_gemma
from core.state_manager import AppStateManager, GemmaFamily, GemmaState, TreatmentPhase
from core.treatment_controller import TreatmentController
from gui.screen_state_manager import ScreenStateManager
from gui.session.active_alarms import ActiveAlarms
from gui.session.cleaning_session import CleaningSession
from gui.session.hardware_state_sync import sync_state_with_hardware


class TestGemmaStateManager:
    def test_initial_state_is_a1_idle(self):
        sm = AppStateManager()
        assert sm.current_gemma_state == GemmaState.A1
        assert sm.current_gemma_state.family == GemmaFamily.A
        assert sm.current_phase == TreatmentPhase.IDLE

    def test_normal_therapy_cycle(self):
        sm = AppStateManager()
        assert sm.set_gemma_state(GemmaState.F2, "Inicio cebado", substate="LLENADO")
        assert sm.set_gemma_state(GemmaState.F2, "Listo", substate="READY", phase_override=TreatmentPhase.READY)
        assert sm.current_phase == TreatmentPhase.READY

        assert sm.set_gemma_state(GemmaState.F1, "Inicio terapia")
        assert sm.current_phase == TreatmentPhase.RUNNING

        assert sm.set_gemma_state(GemmaState.A3, "Pausa operador")
        assert sm.current_phase == TreatmentPhase.PAUSED

        assert sm.set_gemma_state(GemmaState.F1, "Reanudar terapia")
        assert sm.set_gemma_state(GemmaState.A2, "Fin de tiempo")
        assert sm.current_phase == TreatmentPhase.FINISHING

        assert sm.set_gemma_state(GemmaState.A4, "Parada obtenida")
        assert sm.set_gemma_state(GemmaState.A1, "Reposo inicial")
        assert sm.current_gemma_state == GemmaState.A1
        assert sm.current_phase == TreatmentPhase.IDLE

    def test_cleaning_cycle(self):
        sm = AppStateManager()
        assert sm.set_gemma_state(GemmaState.F3, "Limpieza iniciada")
        assert sm.current_phase == TreatmentPhase.CLEANING
        assert sm.set_gemma_state(GemmaState.A4, "Limpieza finalizada")
        assert sm.set_gemma_state(GemmaState.A1, "Vuelve a espera")

    def test_degraded_mode_d3_bypass_and_uf_off(self):
        sm = AppStateManager()
        assert sm.set_gemma_state(GemmaState.F2, "Preparar")
        assert sm.set_gemma_state(GemmaState.F1, "Terapia")
        assert sm.set_gemma_state(GemmaState.D3, "Bypass activo", substate="Bypass")
        assert sm.get_state_info()["is_degraded"] is True
        assert sm.current_phase == TreatmentPhase.RUNNING
        assert sm.set_gemma_state(GemmaState.F1, "Normalizado")
        assert sm.get_state_info()["is_degraded"] is False

    def test_illegal_transitions_are_blocked(self):
        sm = AppStateManager()
        # No se puede saltar de A1 directo a F1 sin preparación F2
        assert sm.set_gemma_state(GemmaState.F1, "Salto ilegal") is False
        assert sm.current_gemma_state == GemmaState.A1

        # En falla D1/D2 no se puede volver directo a A1 ni a F1 sin pasar por A5
        assert sm.set_gemma_state(GemmaState.D1, "Paro emergencia")
        assert sm.set_gemma_state(GemmaState.A1, "Reset directo prohibido") is False
        assert sm.set_gemma_state(GemmaState.D2, "Diagnóstico")
        assert sm.set_gemma_state(GemmaState.F1, "Reanudar prohibido") is False

    def test_fault_recovery_via_reset_to_idle(self):
        sm = AppStateManager()
        assert sm.set_gemma_state(GemmaState.F2, "Preparar")
        assert sm.set_gemma_state(GemmaState.F1, "Terapia")
        assert sm.set_gemma_state(GemmaState.D1, "Alarma crítica")
        assert sm.reset_to_idle("Recuperación controlada") is True
        assert sm.current_gemma_state == GemmaState.A1
        assert sm.current_phase == TreatmentPhase.IDLE

        codes = [entry["to_gemma"] for entry in sm.state_history]
        assert codes == ["F2", "F1", "D1", "D2", "A5", "A6", "A1"]


class TestHardwareGemmaMapper:
    def test_hardware_codes_map_to_expected_gemma_states(self):
        assert HardwareStateMapper.get_gemma_state(1, 0)[0] == GemmaState.A1
        assert HardwareStateMapper.get_gemma_state(2, 0)[0] == GemmaState.F2
        assert HardwareStateMapper.get_gemma_state(13, 0)[:2] == (GemmaState.F2, TreatmentPhase.READY)
        assert HardwareStateMapper.get_gemma_state(14, 0)[:2] == (GemmaState.F1, TreatmentPhase.RUNNING)
        assert HardwareStateMapper.get_gemma_state(15, 0)[:2] == (GemmaState.A3, TreatmentPhase.PAUSED)
        assert HardwareStateMapper.get_gemma_state(16, 0)[:2] == (GemmaState.A4, TreatmentPhase.IDLE)
        assert HardwareStateMapper.get_gemma_state(9, 0)[:3] == (
            GemmaState.D3,
            TreatmentPhase.RUNNING,
            "BYPASS DE DIALIZADO",
        )
        assert HardwareStateMapper.get_gemma_state(10, 0)[:3] == (
            GemmaState.A3,
            TreatmentPhase.PAUSED,
            "TANQUE / PAUSA",
        )
        assert HardwareStateMapper.get_gemma_state(11, 0)[:3] == (
            GemmaState.A3,
            TreatmentPhase.PAUSED,
            "CIERRE",
        )
        assert HardwareStateMapper.get_gemma_state(12, 0)[0] == GemmaState.D3
        assert HardwareStateMapper.get_gemma_state(6, 3)[:2] == (GemmaState.F3, TreatmentPhase.CLEANING)

    def test_live_bypass_and_preparing_statuses(self):
        assert HardwareStateMapper.PREPARING_STATUSES == {2, 3, 4, 5, 6, 7, 8, 12}
        assert HardwareStateMapper.get_phase(9) == TreatmentPhase.RUNNING
        assert HardwareStateMapper.get_display_text(9) == "BYPASS DE DIALIZADO"
        assert HardwareStateMapper.get_phase(10) == TreatmentPhase.PAUSED
        assert HardwareStateMapper.get_display_text(10) == "TANQUE / PAUSA"
        assert HardwareStateMapper.get_phase(11) == TreatmentPhase.PAUSED
        assert HardwareStateMapper.get_phase(11) != TreatmentPhase.IDLE
        assert HardwareStateMapper.get_display_text(11) == "CIERRE"
        assert HardwareStateMapper.get_phase(15) == TreatmentPhase.PAUSED
        assert HardwareStateMapper.get_display_text(15) == "PAUSA DE SANGRE"
        assert HardwareStateMapper.get_phase(16) == TreatmentPhase.IDLE
        assert HardwareStateMapper.get_phase(7) == TreatmentPhase.PREPARING
        assert HardwareStateMapper.get_display_text(7) == "COLOCAR FILTRO"
        assert HardwareStateMapper.should_count_operation_time(14) is True
        assert HardwareStateMapper.should_count_operation_time(9) is False
        assert HardwareStateMapper.should_count_operation_time(10) is False
        assert HardwareStateMapper.should_count_operation_time(11) is False


class TestGemmaAlarmsAndControllerIntegration:
    def test_critical_alarm_drives_d1_d2_and_clear_moves_to_a5(self):
        sm = AppStateManager()
        sm.set_gemma_state(GemmaState.F2, "Preparar")
        sm.set_gemma_state(GemmaState.F1, "Terapia")

        fake_window = SimpleNamespace(
            state=sm,
            active_alarms=[],
            buzzer_silenced_by_user=False,
            screen_state_manager=SimpleNamespace(update_all_screens=lambda phase: None),
            refresh_alarms_label=lambda: None,
            update_led_bar_state=lambda: None,
        )
        alarms = ActiveAlarms(fake_window)
        alarms.handle_alarm(0, True, 500.0, "Presión Venosa Alta", "CRITICA", (0, 300))
        assert sm.current_gemma_state == GemmaState.D2
        assert sm.current_phase == TreatmentPhase.ERROR

        alarms.handle_alarm(0, False, 120.0, "Presión Venosa Alta", "CRITICA", (0, 300))
        assert sm.current_gemma_state == GemmaState.A5

    def test_start_treatment_blocked_during_active_fault(self):
        sm = AppStateManager()
        sm.set_gemma_state(GemmaState.D1, "Alarma crítica")

        errors = []
        fake_main = SimpleNamespace(
            state=sm,
            timer_manager=None,
            current_values={},
            show_error_message=lambda msg: errors.append(msg),
        )
        controller = TreatmentController(fake_main)
        assert controller.start_treatment() is False
        assert errors == ["No se puede iniciar terapia con falla activa"]

    def test_recover_from_fault_to_pause_and_to_idle(self):
        sm = AppStateManager()
        sm.set_gemma_state(GemmaState.F2, "Preparar")
        sm.set_gemma_state(GemmaState.F1, "Terapia")
        sm.set_gemma_state(GemmaState.D1, "Alarma")
        assert sm.recover_from_fault(resume_to_pause=True) is True
        assert sm.current_gemma_state == GemmaState.A3
        assert sm.current_phase == TreatmentPhase.PAUSED

        sm.set_gemma_state(GemmaState.D1, "Segunda alarma")
        assert sm.recover_from_fault(resume_to_pause=False) is True
        assert sm.current_gemma_state == GemmaState.A1
        assert sm.current_phase == TreatmentPhase.IDLE

    def test_hardware_state_sync_uses_gemma_mapper(self):
        sm = AppStateManager()
        sm.set_gemma_state(GemmaState.F2, "Preparar")
        updated = []
        fake_window = SimpleNamespace(
            current_values={"primingProcessStatus": 14, "treatmentModeSelection": 0},
            hardware_mapper=HardwareStateMapper(),
            state=sm,
            current_process_status=SimpleNamespace(setText=lambda txt: None),
            screen_state_manager=SimpleNamespace(update_all_screens=lambda phase: updated.append(phase)),
            _refresh_navigation_bar=lambda: None,
        )
        sync_state_with_hardware(fake_window)
        assert sm.current_gemma_state == GemmaState.F1
        assert updated == [TreatmentPhase.RUNNING]

    def test_screen_state_manager_propagates_gemma_state(self):
        calls = []

        class FakeScreen:
            def update_state(self, phase):
                calls.append(("phase", phase))

            def update_gemma_state(self, gemma_state):
                calls.append(("gemma", gemma_state))

        sm = AppStateManager()
        sm.set_gemma_state(GemmaState.F2, "Preparar")
        sm.set_gemma_state(GemmaState.F1, "Terapia")
        sm.set_gemma_state(GemmaState.D3, "Bypass")

        fake_window = SimpleNamespace(
            state=sm,
            dialysis_screen=FakeScreen(),
        )
        manager = ScreenStateManager(fake_window)
        manager.update_all_screens(sm.current_phase)
        assert ("phase", TreatmentPhase.RUNNING) in calls
        assert ("gemma", GemmaState.D3) in calls

    def test_cleaning_session_uses_gemma_f3_a4_a1(self):
        sm = AppStateManager()
        fake_window = SimpleNamespace(
            state=sm,
            cleaning_start_time=None,
            _start_cleaning_logger=lambda: None,
            _stop_cleaning_logger=lambda: None,
        )
        cs = CleaningSession(fake_window)
        cs._handle_cleaning_status_change(True)
        assert sm.current_gemma_state == GemmaState.F3
        assert sm.current_phase == TreatmentPhase.CLEANING

        cs._handle_cleaning_status_change(False)
        assert sm.current_gemma_state == GemmaState.A1
        assert sm.current_phase == TreatmentPhase.IDLE

    def test_pz_disconnect_and_reconnect(self):
        sm = AppStateManager()
        sm.set_gemma_state(GemmaState.F2, "Preparar")
        assert sm.set_gemma_state(GemmaState.PZ, "Desconectado") is True
        assert sm.current_gemma_state == GemmaState.PZ
        assert sm.set_gemma_state(GemmaState.A1, "Reconectado") is True
        assert sm.current_gemma_state == GemmaState.A1

    def test_modo_de_gemma(self):
        assert modo_de_gemma(GemmaState.A1) == "ESPERA"
        assert modo_de_gemma(GemmaState.F1) == "TERAPIA"
        assert modo_de_gemma(GemmaState.D3) == "TERAPIA"
        assert modo_de_gemma(GemmaState.F3) == "LIMPIEZA"

    def test_live_bypass_14_to_9_to_14_keeps_session_and_does_not_pause(self):
        from unittest.mock import Mock
        from connection.telemetry_inlet import TelemetryInlet

        sm = AppStateManager()
        sm.set_gemma_state(GemmaState.F2, "Preparar")
        sm.set_gemma_state(GemmaState.F1, "Terapia")

        controller = Mock()
        window = SimpleNamespace(
            state=sm,
            treatment_controller=controller,
            hardware_mapper=HardwareStateMapper(),
            current_values={"primingProcessStatus": 14, "treatmentModeSelection": 0},
            ignore_tags_until={},
            alarm_system=None,
            _last_priming_status=14,
            current_process_status=Mock(),
            current_treatment_start="started",
            _update_header_during_filter_fill=Mock(),
            screen_state_manager=SimpleNamespace(update_all_screens=lambda phase: None),
            register_treatment_session=Mock(),
            _write_boolean_command=Mock(),
        )
        telemetry = TelemetryInlet(window)

        telemetry.update_value("primingProcessStatus", 9)
        assert sm.current_gemma_state == GemmaState.D3
        assert sm.current_phase == TreatmentPhase.RUNNING
        controller.pause_treatment.assert_not_called()
        controller.pause_therapy_timer.assert_not_called()
        controller._setup_treatment_logger.assert_called_with(True)
        window._write_boolean_command.assert_not_called()

        telemetry.update_value("primingProcessStatus", 14)
        assert sm.current_gemma_state == GemmaState.F1
        assert sm.current_phase == TreatmentPhase.RUNNING
        controller._setup_treatment_logger.assert_called_with(True)
        window.register_treatment_session.assert_not_called()
        assert modo_de_gemma(GemmaState.D1) == "FALLO"
        assert modo_de(GemmaState.A5) == "FALLO"
