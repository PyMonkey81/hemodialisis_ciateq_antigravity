"""Pruebas de requisitos clínicos (SW-RS-01) y riesgos GEMMA pendientes (RISK-007 a RISK-010)."""

from unittest.mock import MagicMock, patch
import pytest
from PySide6.QtWidgets import QApplication, QWidget

from _version import __version__
from core.state_manager import AppStateManager, GemmaState, TreatmentPhase
from core.treatment_controller import TreatmentController
from gui.therapy.dialysis_screenV2 import DialysisScreen
from gui.therapy.heparin_config_screenV2 import HeparinConfigScreen
from gui.therapy.heparin_coordinator import HeparinCoordinator
from gui.therapy.main_screen import MainScreen
from logic.calculos import convertir_litros_h_a_ml_min


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def test_rs08_version_matches_baseline(qapp):
    assert __version__ == "2.40.0"
    assert MainScreen().lbl_ver_val.text() == "v2.40.0"


def test_rs02_heparin_time_locked_during_running_and_paused(qapp):
    parent = QWidget()
    parent.state = MagicMock()
    parent.current_values = {"heparineInfusionEnabled": 1.0}

    hep = HeparinConfigScreen(parent=parent, values_dict=parent.current_values)

    for phase in (TreatmentPhase.RUNNING, TreatmentPhase.PAUSED):
        parent.state.current_phase = phase
        hep._update_heparin_dose_fields_enabled(True)
        assert not hep.input_heparin_auto_stop.isEnabled()

    parent.state.current_phase = TreatmentPhase.IDLE
    hep._update_heparin_dose_fields_enabled(True)
    assert hep.input_heparin_auto_stop.isEnabled()


def test_rs03_heparin_dosage_calculation_uses_hours_times_flow():
    parent = QWidget()
    parent.current_values = {
        "heparineInfusionEnabled": 1.0,
        "heparineAutoStopHours": 2.0,
        "heparineAutoStopMinutes": 30.0,
        "heparineTherapyFlow": 1.0,
    }
    hep = HeparinConfigScreen(parent=parent, values_dict=parent.current_values)
    sent = []
    hep.request_setpoint_change.connect(lambda tag, val: sent.append((tag, val)))

    hep._recalculate_therapy_dosage()
    assert parent.current_values["heparineTherapyDosage"] == pytest.approx(2.5)
    assert ("heparineTherapyDosage", 2.5) in sent


def test_rs04_uf_rate_limit_blocks_above_2_00_lh(qapp):
    parent = QWidget()
    parent.show_warning_message = MagicMock()
    parent.current_values = {"ultraFilterPumpSpeed": 0.0}
    ds = DialysisScreen(parent=parent, values_dict=parent.current_values)
    sent = []
    ds.request_setpoint_change.connect(lambda tag, val: sent.append((tag, val)))

    with patch("gui.therapy.dialysis_screenV2.NumpadDialog") as MockNumpad:
        inst = MockNumpad.return_value
        inst.exec.return_value = 1
        inst.get_value.return_value = 2.5
        ds._open_uf_rate_numpad()

    assert sent == []
    parent.show_warning_message.assert_called_once()

    with patch("gui.therapy.dialysis_screenV2.NumpadDialog") as MockNumpad:
        inst = MockNumpad.return_value
        inst.exec.return_value = 1
        inst.get_value.return_value = 1.5
        ds._open_uf_rate_numpad()

    assert sent == [("ultraFilterPumpSpeed", pytest.approx(convertir_litros_h_a_ml_min(1.5)))]


def test_risk007_timeout_in_running_pauses_bypass_and_closes_records_once():
    state = AppStateManager()
    state.set_gemma_state(GemmaState.F2)
    state.set_gemma_state(GemmaState.F1)

    main = MagicMock()
    main.state = state
    main.timer_manager = MagicMock()
    main.current_values = {
        "primingProcessStatus": 14,
        "heparineTherapyHours": 1,
        "heparineTherapyMinutes": 0,
    }
    main.dialysis_screen = MagicMock()

    ctrl = TreatmentController(main)
    ctrl.total_therapy_seconds = 3600
    ctrl.get_elapsed_seconds = MagicMock(return_value=3600)
    ctrl.pause_treatment = MagicMock()
    ctrl.close_therapy_records_on_timeout = MagicMock()

    ctrl.update_therapy_times()
    assert ctrl.bypass_pause_sent is True
    assert ctrl.therapy_finished_by_time is True
    ctrl.pause_treatment.assert_called_once()
    ctrl.close_therapy_records_on_timeout.assert_called_once()

    # Segunda llamada no debe volver a pausar ni cerrar registros
    ctrl.update_therapy_times()
    ctrl.pause_treatment.assert_called_once()
    ctrl.close_therapy_records_on_timeout.assert_called_once()


def test_risk008_therapy_time_change_rejected_when_invalid_in_running():
    window = MagicMock()
    window.current_values = {
        "heparineInfusionEnabled": 1.0,
        "heparineAutoStopHours": 2.0,
        "heparineAutoStopMinutes": 0.0,
    }
    window.treatment_controller = MagicMock()
    window.treatment_controller.therapy_records_closed = False
    window.treatment_controller.get_elapsed_seconds.return_value = 1800  # 30 min

    coord = HeparinCoordinator(window)

    # Rechazar duración menor o igual al tiempo transcurrido
    assert coord._validate_heparin_on_therapy_time_change(1800) is False
    # Rechazar si nueva duración restante (40 min) deja máximo de heparina (10 min) < 2:00
    assert coord._validate_heparin_on_therapy_time_change(4200) is False
    # Aceptar si nueva duración restante (160 min) permite heparina de 2:00 (max 130 min)
    assert coord._validate_heparin_on_therapy_time_change(11400) is True


def _running_controller(status_code: int, elapsed_s: int) -> tuple:
    state = AppStateManager()
    assert state.set_gemma_state(GemmaState.F2)
    assert state.set_gemma_state(GemmaState.F1)

    main = MagicMock()
    main.state = state
    main.current_values = {
        "primingProcessStatus": status_code,
        "heparineTherapyHours": 3.0,
        "heparineTherapyMinutes": 0.0,
        "heparineInfusionEnabled": 1.0,
        "heparineAutoStopHours": 2.0,
        "heparineAutoStopMinutes": 0.0,
    }
    ctrl = TreatmentController(main)
    ctrl.total_therapy_seconds = 3 * 3600
    ctrl.accumulated_therapy_seconds = elapsed_s
    main.treatment_controller = ctrl
    return main, ctrl, HeparinCoordinator(main)


def test_programmed_zero_while_running_pauses_once_and_marks_finished():
    main, ctrl, coord = _running_controller(status_code=14, elapsed_s=40 * 60)
    main.current_values["heparineTherapyHours"] = 0.0
    main.current_values["heparineTherapyMinutes"] = 0.0

    assert coord.write_local_setpoint("heparineTherapyHours", 0.0) is True
    assert ctrl.therapy_finished_by_time is True
    assert ctrl.bypass_pause_sent is True
    assert main.state.current_substate == "TERAPIA_FINALIZADA_BYPASS"
    main._write_boolean_command.assert_any_call("dialyModeOperationPause", True)
    main.show_ack_alert.assert_not_called()

    main._write_boolean_command.reset_mock()
    assert coord.write_local_setpoint("heparineTherapyMinutes", 0.0) is True
    main._write_boolean_command.assert_not_called()


def test_programmed_zero_while_already_paused_sets_finished_header():
    main, ctrl, coord = _running_controller(status_code=15, elapsed_s=40 * 60)
    main.state.set_gemma_state(GemmaState.A3)
    main.current_values["heparineTherapyHours"] = 0.0
    main.current_values["heparineTherapyMinutes"] = 0.0

    assert coord.write_local_setpoint("heparineTherapyMinutes", 0.0) is True
    assert ctrl.therapy_finished_by_time is True
    main.current_process_status.setText.assert_called_with("TERAPIA\nFINALIZADA")
    main._write_boolean_command.assert_not_called()


def test_programmed_time_below_elapsed_is_still_rejected():
    main, ctrl, coord = _running_controller(status_code=14, elapsed_s=40 * 60)
    main.current_values["heparineTherapyMinutes"] = 30.0

    assert coord.write_local_setpoint("heparineTherapyHours", 0.0) is False
    assert ctrl.bypass_pause_sent is False
    assert ctrl.therapy_finished_by_time is False
    main._write_boolean_command.assert_not_called()
    main.show_ack_alert.assert_called()


def test_risk009_heparin_disabled_skips_validation_and_latch():
    window = MagicMock()
    window.current_values = {
        "heparineInfusionEnabled": 0.0,
        "heparineAutoStopHours": 5.0,
        "heparineAutoStopMinutes": 0.0,
        "heparineTherapyHours": 1.0,
        "heparineTherapyMinutes": 0.0,
    }
    window._heparin_auto_stop_latched = False
    coord = HeparinCoordinator(window)
    coord._validate_and_clamp_heparin_auto_stop_time()

    assert window.current_values["heparineAutoStopHours"] == 5.0
    assert window._heparin_auto_stop_latched is False


def test_risk010_service_access_blocked_in_therapy_and_validates_code(qapp):
    scr = MainScreen()

    for blocked in (GemmaState.F1, GemmaState.D3, GemmaState.A3):
        scr.update_gemma_state(blocked)
        assert not scr.btn_service.isEnabled()

    scr.update_gemma_state(GemmaState.A1)
    assert scr.btn_service.isEnabled()

    granted = []
    scr.service_access_granted.connect(lambda: granted.append(True))

    with patch.object(MainScreen, "_load_or_create_service_code", return_value="2300"), \
         patch.object(scr, "_show_invalid_code_message") as mock_warn, \
         patch("gui.therapy.main_screen.NumpadDialog") as MockNumpad:
        dlg = MockNumpad.return_value
        dlg.exec.return_value = 1
        dlg.display.text.return_value = "9999"
        scr._on_service_clicked()
        assert granted == []
        mock_warn.assert_called_once()

        dlg.display.text.return_value = "2300"
        scr._on_service_clicked()
        assert granted == [True]
