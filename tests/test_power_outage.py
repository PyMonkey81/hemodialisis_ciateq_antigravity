import os
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QDateTime
from PySide6.QtWidgets import QApplication, QLabel, QWidget

from connection.telemetry_inlet import TelemetryInlet
from core.alarms import AlarmSystem
from core.hardware_state_mapper import HardwareStateMapper
from core.state_manager import AppStateManager, GEMMA_TO_PHASE, GemmaState, TreatmentPhase
from core.therapy_session_tracker import TherapySessionTracker
from core.treatment_controller import TreatmentController
from gui.appMainHemodialysis import HemodialysisHMI
from gui.session.active_alarms import ActiveAlarms, POWER_OUTAGE_ALARM
from gui.session.connection_presence import ConnectionPresence
from gui.session.hardware_state_sync import sync_state_with_hardware
from gui.session.priming_session import PrimingSession
from gui.session.session_recorder import SessionRecorder
import gui.session.session_recorder as session_recorder_module
from gui.shell.main_shell import MainShell
from gui.therapy.dialysis_screenV2 import DialysisScreen
from gui.therapy.therapy_config_screenV2 import TherapyConfigScreen
from gui.therapy.treatment_start import TreatmentStart
from utilities.power_monitor import PowerMonitor, PowerStatus
from utilities.therapy_report_generator import TherapyReportGenerator


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.mark.parametrize("previous", [
    GemmaState.A1, GemmaState.F2, GemmaState.F3, GemmaState.F4,
    GemmaState.A2, GemmaState.A4, GemmaState.A5, GemmaState.A6,
    GemmaState.D1, GemmaState.D2, GemmaState.F1, GemmaState.D3, GemmaState.A3,
])
def test_outage_and_restore_follow_gemma_without_resuming(previous, qapp):
    state = AppStateManager()
    state.current_gemma_state = previous
    state.current_phase = TreatmentPhase.READY if previous == GemmaState.F2 else GEMMA_TO_PHASE[previous]
    controller = Mock()
    alarms = Mock()
    treatment_start = Mock()
    window = SimpleNamespace(
        state=state,
        csv_logger=Mock(),
        current_process_status=Mock(),
        _write_boolean_command=Mock(),
        treatment_controller=controller,
        screen_state_manager=Mock(),
        ktv_controller=Mock(),
        KTVScreen=Mock(),
        _get_active_alarms=lambda: alarms,
        _get_treatment_start=lambda: treatment_start,
        _update_therapy_time_displays=Mock(),
        _update_treatment_mode_label_state=Mock(),
        _reset_filter_fill_flags=Mock(),
    )
    state.treatment_finished.connect(lambda: TreatmentStart(window)._on_treatment_finished())
    csv_logger = window.csv_logger

    HemodialysisHMI._on_power_outage_confirmed(window)

    assert state.current_gemma_state == GemmaState.PZ
    assert state.power_outage_active
    assert not state.set_gemma_state(GemmaState.A1, "Enlace serial conectado")
    alarms.set_power_outage_alarm.assert_called_once_with(True)
    if previous in (GemmaState.F1, GemmaState.D3, GemmaState.A3):
        controller.end_therapy.assert_called_once_with(interrupted=True)
        treatment_start._on_treatment_finished.assert_called_once_with(interrupted=True)
    else:
        controller.end_therapy.assert_not_called()
        treatment_start._on_treatment_finished.assert_not_called()

    HemodialysisHMI._on_power_restored(window)
    assert state.current_gemma_state == GemmaState.A1
    assert not state.power_outage_active
    assert not state.set_gemma_state(GemmaState.F1, "No reanudar")
    alarms.set_power_outage_alarm.assert_called_with(False)
    controller.start_treatment.assert_not_called()
    if previous == GemmaState.F2:
        csv_logger.close.assert_called_once_with()
        assert window.csv_logger is None
        window.current_process_status.setText.assert_called_once_with("ESPERA")
    else:
        csv_logger.close.assert_not_called()
        window.current_process_status.setText.assert_not_called()


@pytest.mark.parametrize("previous", [GemmaState.F1, GemmaState.D3, GemmaState.A3, GemmaState.F2])
def test_serial_disconnect_before_confirmed_outage_keeps_previous_gemma(previous, qapp):
    state = AppStateManager()
    state.current_gemma_state = previous
    state.current_phase = TreatmentPhase.READY if previous == GemmaState.F2 else GEMMA_TO_PHASE[previous]
    controller = Mock()
    treatment_start = Mock()
    window = SimpleNamespace(
        state=state,
        csv_logger=None,
        is_treatment_running=True,
        _write_boolean_command=Mock(),
        treatment_controller=controller,
        screen_state_manager=Mock(),
        ktv_controller=Mock(),
        KTVScreen=Mock(),
        _get_active_alarms=lambda: Mock(),
        _get_treatment_start=lambda: treatment_start,
        _update_therapy_time_displays=Mock(),
        _update_treatment_mode_label_state=Mock(),
        _reset_filter_fill_flags=Mock(),
    )
    state.treatment_finished.connect(lambda: TreatmentStart(window)._on_treatment_finished())
    assert state.set_gemma_state(GemmaState.PZ, "Enlace serial desconectado")
    assert state.previous_gemma_before_pz == previous
    assert not window.is_treatment_running
    controller.end_therapy.assert_not_called()
    treatment_start._on_treatment_finished.assert_not_called()
    MainShell(window)._on_ktv_measurement_aborted("Enlace serial desconectado")
    window.KTVScreen.reset_screen_data.assert_not_called()

    HemodialysisHMI._on_power_outage_confirmed(window)
    assert state.current_gemma_state == GemmaState.PZ
    if previous in (GemmaState.F1, GemmaState.D3, GemmaState.A3):
        controller.end_therapy.assert_called_once_with(interrupted=True)
        treatment_start._on_treatment_finished.assert_called_once_with(interrupted=True)
    else:
        controller.end_therapy.assert_not_called()
        treatment_start._on_treatment_finished.assert_not_called()


def make_serial_outage_window():
    state = AppStateManager()
    state.current_gemma_state = GemmaState.F1
    state.current_phase = TreatmentPhase.RUNNING
    current = [PowerStatus(True, 80, "test")]
    monitor = PowerMonitor(status_reader=lambda: current[0])
    controller = Mock()
    treatment_start = Mock()
    alarms = Mock()
    window = SimpleNamespace(
        state=state,
        power_monitor=monitor,
        serial_comm=SimpleNamespace(is_connected=False),
        treatment_controller=controller,
        screen_state_manager=Mock(),
        ktv_controller=Mock(),
        KTVScreen=Mock(),
        alarm_system=None,
        active_alarms=[],
        screen_stack=SimpleNamespace(currentWidget=lambda: object()),
        comm_port_screen=object(), options_screen=object(), maintenance_screen=object(),
        network_config_screen=object(), theme_config_screen=object(),
        _apply_therapy_config_to_firmware=Mock(),
        refresh_treatment_selected=Mock(),
        _update_therapy_time_displays=Mock(),
        _update_treatment_mode_label_state=Mock(),
        _reset_filter_fill_flags=Mock(),
        show_home_screen=Mock(),
        _get_active_alarms=lambda: alarms,
        _get_treatment_start=lambda: treatment_start,
    )
    state.treatment_finished.connect(lambda: TreatmentStart(window)._on_treatment_finished())
    monitor.power_status_sampled.connect(lambda status: HemodialysisHMI._on_power_status_sampled(window, status))
    monitor.power_outage_confirmed.connect(lambda: HemodialysisHMI._on_power_outage_confirmed(window))
    monitor.power_restored.connect(lambda: HemodialysisHMI._on_power_restored(window))
    return window, monitor, current, controller, treatment_start, alarms


def test_serial_reconnect_during_confirmation_does_not_lose_interrupted_session(qapp):
    window, monitor, current, controller, treatment_start, alarms = make_serial_outage_window()
    connection = ConnectionPresence(window)
    connection._set_ui_connected_state(False)
    assert window.state.current_gemma_state == GemmaState.PZ
    window.serial_comm.is_connected = True
    connection._set_ui_connected_state(True)
    assert window.state.current_gemma_state == GemmaState.PZ
    monitor.poll_once(0)
    assert window.state.current_gemma_state == GemmaState.PZ
    current[0] = PowerStatus(None, None, "test")
    monitor.poll_once(1)
    assert window.state.current_gemma_state == GemmaState.PZ
    current[0] = PowerStatus(True, 80, "test")
    monitor.poll_once(2)
    monitor.poll_once(7)
    assert window.state.current_gemma_state == GemmaState.PZ
    controller.end_therapy.assert_called_once_with(interrupted=True)
    treatment_start._on_treatment_finished.assert_called_once_with(interrupted=True)
    current[0] = PowerStatus(False, 80, "test")
    monitor.poll_once(8)
    assert window.state.current_gemma_state == GemmaState.A1
    alarms.set_power_outage_alarm.assert_called_with(False)


@pytest.mark.parametrize("on_battery", [False, None])
def test_serial_reconnect_resolves_without_confirmed_outage(on_battery, qapp):
    window, monitor, current, controller, treatment_start, _ = make_serial_outage_window()
    connection = ConnectionPresence(window)
    connection._set_ui_connected_state(False)
    window.serial_comm.is_connected = True
    connection._set_ui_connected_state(True)
    current[0] = PowerStatus(on_battery, None, "test")
    monitor.poll_once(0)
    assert window.state.current_gemma_state == GemmaState.A1
    controller.end_therapy.assert_not_called()
    treatment_start._on_treatment_finished.assert_not_called()


def test_power_monitor_restoration_and_shutdown_thresholds(qapp, monkeypatch):
    current = [PowerStatus(True, 80, "test")]
    monitor = PowerMonitor(status_reader=lambda: current[0])
    outage = Mock()
    restored = Mock()
    shutdown = Mock()
    cancelled = Mock()
    monitor.power_outage_confirmed.connect(outage)
    monitor.power_restored.connect(restored)
    monitor.pc_shutdown_requested.connect(shutdown)
    monitor.pc_shutdown_cancelled.connect(cancelled)
    monkeypatch.setattr(monitor, "cancel_os_shutdown", Mock())

    monitor.poll_once(0)
    monitor.poll_once(5)
    outage.assert_called_once()
    current[0] = PowerStatus(None, None, "test")
    monitor.poll_once(5.5)
    restored.assert_not_called()
    current[0] = PowerStatus(False, 80, "test")
    monitor.poll_once(6)
    monitor.poll_once(7)
    restored.assert_called_once()
    shutdown.assert_not_called()

    current[0] = PowerStatus(True, 25, "test")
    monitor.poll_once(10)
    monitor.poll_once(15)
    monitor.poll_once(69)
    shutdown.assert_not_called()
    monitor.poll_once(70)
    shutdown.assert_called_once()
    current[0] = PowerStatus(False, 25, "test")
    monitor.poll_once(71)
    assert restored.call_count == 2
    cancelled.assert_called_once()

    current[0] = PowerStatus(True, 24, "test")
    monitor.poll_once(80)
    monitor.poll_once(85)
    assert shutdown.call_count == 2


def test_power_alarm_survives_alarm_reset_and_keeps_other_alarm_handling(qapp):
    state = AppStateManager()
    state.power_outage_active = True
    state.set_gemma_state(GemmaState.PZ)
    screen = Mock()
    window = SimpleNamespace(
        state=state,
        active_alarms=[(POWER_OUTAGE_ALARM, 0.0, "cian"), ("Otra", 1.0, "rojo")],
        alarms_screen=screen,
    )
    alarms = ActiveAlarms.__new__(ActiveAlarms)
    alarms.window = window
    alarms.clear_monitored_alarms()
    assert window.active_alarms == [(POWER_OUTAGE_ALARM, 0.0, "cian")]
    screen.on_alarm_changed.assert_called_once_with(-1, True, 0.0, POWER_OUTAGE_ALARM, "cian", None)
    alarms._sync_gemma_with_alarms(True, "Otra", "CRITICA")
    assert state.current_gemma_state == GemmaState.PZ


def test_power_alarm_uses_alarm_signals_and_survives_serial_changes(qapp):
    state = AppStateManager()
    state.power_outage_active = True
    state.set_gemma_state(GemmaState.PZ)
    config = Mock()
    config.get_enabled_tags.return_value = []
    config.get_severity.return_value = "amarillo"
    alarm_system = AlarmSystem(config)
    screen = Mock()
    window = SimpleNamespace(
        state=state,
        config_manager=config,
        alarm_system=alarm_system,
        active_alarms=[],
        alarms_screen=screen,
        buzzer_silenced_by_user=False,
        refresh_alarms_label=Mock(),
        update_led_bar_state=Mock(),
        screen_stack=SimpleNamespace(currentWidget=lambda: object()),
        comm_port_screen=object(), options_screen=object(), maintenance_screen=object(),
        network_config_screen=object(), theme_config_screen=object(),
        _apply_therapy_config_to_firmware=Mock(),
        refresh_treatment_selected=Mock(),
        _update_treatment_mode_label_state=Mock(),
        show_home_screen=Mock(),
    )
    alarms = ActiveAlarms.__new__(ActiveAlarms)
    alarms.window = window
    alarms.alarm_csv_logger = Mock()
    window._get_active_alarms = lambda: alarms
    alarm_system.alarm_changed.connect(alarms.handle_alarm)
    alarm_system.alarm_changed.connect(screen.on_alarm_changed)
    alarms.set_power_outage_alarm(True)
    assert window.active_alarms == [(POWER_OUTAGE_ALARM, 0.0, "amarillo")]
    connection = ConnectionPresence(window)
    connection._set_ui_connected_state(False)
    connection._set_ui_connected_state(True)
    assert state.current_gemma_state == GemmaState.PZ
    assert window.active_alarms == [(POWER_OUTAGE_ALARM, 0.0, "amarillo")]
    window.show_home_screen.assert_not_called()
    window.alarm_system = None
    state.power_outage_active = False
    state.set_gemma_state(GemmaState.A1)
    alarms.set_power_outage_alarm(False)
    assert window.active_alarms == []


def test_power_alarm_shows_without_serial_and_preserves_critical_priority(qapp):
    window = SimpleNamespace(
        active_alarms=[(POWER_OUTAGE_ALARM, 0.0, "cian")],
        status_label=QLabel(),
        footer_notice_label=QLabel(),
        serial_comm=None,
        _alarm_flash_toggle=True,
        _last_priming_status=-1,
    )
    shell = MainShell(window)
    shell.refresh_alarms_label()
    assert window.status_label.text() == "ALARMA"
    assert "AL-18" in window.footer_notice_label.text()
    window.active_alarms.append(("PRESIÓN CRÍTICA", 5.0, "rojo"))
    window._alarm_flash_toggle = True
    shell.refresh_alarms_label()
    assert window.status_label.text() == "ALARMA"
    assert window.footer_notice_label.text().startswith("PRESIÓN CRÍTICA")


def test_short_interrupted_session_is_saved_with_status(qapp, monkeypatch):
    reports = []
    window = SimpleNamespace(
        current_treatment_start=QDateTime.currentDateTime().addSecs(-10),
        treatment_controller=SimpleNamespace(get_elapsed_seconds=lambda: 10),
        current_values={},
        treatment_history=[],
        _treatment_map={0: "Hemodiálisis"},
        build_current_clinical_report=lambda **kwargs: reports.append(kwargs) or {},
    )
    monkeypatch.setattr(TherapyReportGenerator, "save_session_report_bundle", lambda report: {})
    recorder = SessionRecorder(window)
    recorder._save_treatment_history = Mock()
    recorder.register_treatment_session(completion_status="Interrumpida por corte de energía")
    assert reports[0]["completion_status"] == "Interrumpida por corte de energía"
    assert reports[0]["override_elapsed_s"] == 10.0
    assert window.treatment_history[0]["estado"] == "Interrumpida por corte de energía"
    recorder._save_treatment_history.assert_called_once()


def test_interrupted_report_and_history_are_persisted(qapp, tmp_path, monkeypatch):
    start = QDateTime.currentDateTime().addSecs(-10)

    def build_report(**kwargs):
        return TherapyReportGenerator.build_session_report(
            current_values={},
            elapsed_seconds=kwargs["override_elapsed_s"],
            completion_status=kwargs["completion_status"],
            start_time_str=kwargs["start_time_str"],
            end_time_str=kwargs["end_time_str"],
        )

    window = SimpleNamespace(
        current_treatment_start=start,
        treatment_controller=SimpleNamespace(get_elapsed_seconds=lambda: 10),
        current_values={},
        treatment_history=[],
        _treatment_map={0: "Hemodiálisis"},
        build_current_clinical_report=build_report,
    )
    monkeypatch.setattr(TherapyReportGenerator, "get_reports_backup_dir", lambda: tmp_path)
    monkeypatch.setattr(TherapyReportGenerator, "get_pdf_export_dir", lambda: tmp_path)
    monkeypatch.setattr(session_recorder_module, "get_runtime_data_path", lambda *parts: tmp_path.joinpath(*parts))
    SessionRecorder(window).register_treatment_session(completion_status="Interrumpida por corte de energía")
    history_path = tmp_path.joinpath("logs", "Historiales", "historial_tratamientos.json")
    history = json.loads(history_path.read_text(encoding="utf-8"))
    report = json.loads(Path(history[0]["report_json_path"]).read_text(encoding="utf-8"))
    assert history[0]["estado"] == "Interrumpida por corte de energía"
    assert report["completion_status"] == "Interrumpida por corte de energía"
    assert "Interrumpida por corte de energía" in TherapyReportGenerator.render_html_report(report)
    assert Path(history[0]["report_pdf_path"]).stat().st_size > 0


def test_existing_session_is_marked_interrupted_without_erasing_report_paths(qapp, monkeypatch):
    start = QDateTime.currentDateTime().addSecs(-90)
    old_record = {
        "fecha": start.toString("yyyy-MM-dd"),
        "hora_inicio": start.toString("HH:mm:ss"),
        "report_pdf_path": "existing.pdf",
    }
    window = SimpleNamespace(
        current_treatment_start=start,
        treatment_controller=SimpleNamespace(get_elapsed_seconds=lambda: 90),
        current_values={},
        treatment_history=[old_record],
        _treatment_map={0: "Hemodiálisis"},
        build_current_clinical_report=lambda **kwargs: {},
    )
    monkeypatch.setattr(TherapyReportGenerator, "save_session_report_bundle", lambda report: {})
    recorder = SessionRecorder(window)
    recorder._save_treatment_history = Mock()
    recorder.register_treatment_session(completion_status="Interrumpida por corte de energía")
    assert len(window.treatment_history) == 1
    assert old_record["estado"] == "Interrumpida por corte de energía"
    assert old_record["report_pdf_path"] == "existing.pdf"
    recorder._save_treatment_history.assert_called_once()


def test_active_therapy_is_stopped_and_recorded_once(qapp, monkeypatch):
    state = AppStateManager()
    state.current_gemma_state = GemmaState.F1
    state.current_phase = TreatmentPhase.RUNNING
    tracker = TherapySessionTracker()
    tracker.start_session({})
    report_args = []
    summary = Mock()
    window = SimpleNamespace(
        state=state,
        timer_manager=None,
        screen_state_manager=Mock(),
        current_values={},
        session_tracker=tracker,
        current_treatment_start=QDateTime.currentDateTime().addSecs(-10),
        treatment_history=[],
        _treatment_map={0: "Hemodiálisis"},
        therapy_config_screen=summary,
        ktv_controller=Mock(),
        KTVScreen=Mock(),
        _write_boolean_command=Mock(),
        show_info_message=Mock(),
        show_error_message=Mock(),
        show_therapy_config_screen=Mock(),
        _update_therapy_time_displays=Mock(),
        _update_treatment_mode_label_state=Mock(),
        _reset_filter_fill_flags=Mock(),
        _get_active_alarms=lambda: Mock(),
        build_current_clinical_report=lambda **kwargs: report_args.append(kwargs) or {},
    )
    controller = TreatmentController(window)
    controller.accumulated_therapy_seconds = 10
    window.treatment_controller = controller
    recorder = SessionRecorder(window)
    recorder._save_treatment_history = Mock()
    window.register_treatment_session = recorder.register_treatment_session
    treatment_start = TreatmentStart(window)
    window._get_treatment_start = lambda: treatment_start
    state.treatment_finished.connect(treatment_start._on_treatment_finished)
    monkeypatch.setattr(TherapyReportGenerator, "save_session_report_bundle", lambda report: {})

    HemodialysisHMI._on_power_outage_confirmed(window)

    assert state.current_gemma_state == GemmaState.PZ
    assert not tracker.active
    assert len(window.treatment_history) == 1
    assert window.treatment_history[0]["estado"] == "Interrumpida por corte de energía"
    assert report_args[0]["override_elapsed_s"] == 10.0
    summary.freeze_summary.assert_called_once_with(interrupted=True)
    window.show_therapy_config_screen.assert_called_once()
    window.KTVScreen.save_final_report.assert_called_once()
    assert window._write_boolean_command.call_count == 4
    window.show_info_message.assert_not_called()


def test_hardware_telemetry_cannot_resume_after_outage(qapp):
    state = AppStateManager()
    state.power_outage_active = True
    state.set_gemma_state(GemmaState.PZ)
    controller = Mock()
    window = SimpleNamespace(
        state=state,
        treatment_controller=controller,
        hardware_mapper=HardwareStateMapper(),
        current_values={"primingProcessStatus": 1, "treatmentModeSelection": 0},
        ignore_tags_until={},
        alarm_system=None,
        _last_priming_status=1,
        current_process_status=Mock(),
        _update_header_during_filter_fill=Mock(),
    )
    telemetry = TelemetryInlet(window)
    telemetry.update_value("primingProcessStatus", 14)
    assert state.current_gemma_state == GemmaState.PZ
    controller.start_therapy_timer.assert_not_called()
    state.power_outage_active = False
    assert state.set_gemma_state(GemmaState.A1)
    telemetry.update_value("primingProcessStatus", 15)
    assert state.current_gemma_state == GemmaState.A1
    controller.pause_therapy_timer.assert_not_called()
    window.current_process_status.setText.assert_not_called()


def make_priming_outage_window():
    state = AppStateManager()
    state.set_gemma_state(GemmaState.F2)
    window = SimpleNamespace(
        state=state,
        csv_logger=Mock(),
        _write_boolean_command=Mock(),
        treatment_controller=Mock(),
        screen_state_manager=Mock(),
        ktv_controller=Mock(),
        KTVScreen=Mock(),
        hardware_mapper=HardwareStateMapper(),
        current_values={"primingProcessStatus": 2, "treatmentModeSelection": 0},
        ignore_tags_until={},
        alarm_system=None,
        _last_priming_status=2,
        _last_status_prompt=None,
        current_process_status=QLabel("LLENADO DE TANQUE"),
        register_treatment_session=Mock(),
        _get_active_alarms=lambda: alarms,
        _get_treatment_start=lambda: treatment_start,
        _update_header_during_filter_fill=Mock(),
        _update_treatment_mode_label_state=Mock(),
        _refresh_navigation_bar=Mock(),
        refresh_treatment_selected=Mock(),
    )
    alarms = Mock()
    treatment_start = Mock()
    return window, alarms, treatment_start


def test_priming_outage_stops_without_session_and_ignores_stale_status(qapp):
    window, alarms, treatment_start = make_priming_outage_window()
    csv_logger = window.csv_logger
    HemodialysisHMI._on_power_outage_confirmed(window)
    csv_logger.close.assert_called_once_with()
    assert window.csv_logger is None

    assert window._write_boolean_command.call_args_list == [
        call("dialyStopDialysisButt", True),
        call("dialyStartDialysisButt", False),
    ]
    assert window.state.current_gemma_state == GemmaState.PZ
    alarms.set_power_outage_alarm.assert_called_once_with(True)
    window.treatment_controller.end_therapy.assert_not_called()
    window.treatment_controller.stop_treatment.assert_not_called()
    treatment_start._on_treatment_finished.assert_not_called()
    window.register_treatment_session.assert_not_called()

    HemodialysisHMI._on_power_restored(window)
    assert window.state.current_gemma_state == GemmaState.A1
    assert window.current_process_status.text() == "ESPERA"
    telemetry = TelemetryInlet(window)
    telemetry.update_value("primingProcessStatus", 3)
    assert window.current_process_status.text() == "ESPERA"
    telemetry.update_value("primingProcessStatus", 13)
    assert window.current_process_status.text() == "ESPERA"
    telemetry.update_value("treatmentModeSelection", 1)
    sync_state_with_hardware(window)
    assert window.state.current_gemma_state == GemmaState.A1
    assert window.current_process_status.text() == "ESPERA"
    assert window.state.priming_restart_blocked
    alarms.set_power_outage_alarm.assert_called_with(False)
    window.register_treatment_session.assert_not_called()


@pytest.mark.parametrize("standby", [1, "1"])
def test_priming_outage_block_clears_on_standby_even_if_unchanged(qapp, standby):
    window, _, _ = make_priming_outage_window()
    HemodialysisHMI._on_power_outage_confirmed(window)
    HemodialysisHMI._on_power_restored(window)
    telemetry = TelemetryInlet(window)
    window.current_values["primingProcessStatus"] = standby
    assert window.state.priming_restart_blocked
    telemetry.update_value("primingProcessStatus", standby)
    assert not window.state.priming_restart_blocked
    telemetry.update_value("primingProcessStatus", 3)
    assert window.state.current_gemma_state == GemmaState.F2


def test_operator_can_restart_priming_with_unchanged_hardware_status(qapp, monkeypatch):
    window, _, _ = make_priming_outage_window()
    HemodialysisHMI._on_power_outage_confirmed(window)
    HemodialysisHMI._on_power_restored(window)
    window.serial_comm = SimpleNamespace(is_connected=True)
    window.csv_logger = None
    window.parameter_mapping = {}
    window.show_success_message = Mock()
    window.show_dialysis_screen = Mock()
    monkeypatch.setattr("gui.session.priming_session.CsvLogger", Mock())
    PrimingSession(window).start_priming()
    assert not window.state.priming_restart_blocked
    TelemetryInlet(window).update_value("primingProcessStatus", 2)
    assert window.state.current_gemma_state == GemmaState.F2


def test_priming_start_button_is_enabled_after_return_to_a1(qapp):
    parent = QWidget()
    parent.state = AppStateManager()
    parent.start_priming = Mock()
    screen = DialysisScreen(parent=parent)
    button = screen.action_buttons["INICIO DE\nCEBADO"]
    screen.update_state(TreatmentPhase.IDLE)
    screen.update_gemma_state(GemmaState.PZ)
    assert not button.isEnabled()
    screen.update_state(TreatmentPhase.IDLE)
    screen.update_gemma_state(GemmaState.A1)
    assert button.isEnabled()
    button.click()
    parent.start_priming.assert_called_once()
    screen.current_values["treatmentModeSelection"] = 3
    screen.update_gemma_state(GemmaState.A1)
    assert not button.isEnabled()


def test_standby_during_outage_allows_priming_after_restoration(qapp):
    window, _, _ = make_priming_outage_window()
    HemodialysisHMI._on_power_outage_confirmed(window)
    telemetry = TelemetryInlet(window)
    telemetry.update_value("primingProcessStatus", 1)
    assert not window.state.priming_restart_blocked
    assert window.state.current_gemma_state == GemmaState.PZ
    HemodialysisHMI._on_power_restored(window)
    assert window.current_process_status.text() == "ESPERA"
    telemetry.update_value("primingProcessStatus", 3)
    assert window.state.current_gemma_state == GemmaState.F2


def test_interrupted_summary_keeps_manual_return_and_resets(qapp):
    parent = QWidget()
    parent.current_values = {}
    parent.state = SimpleNamespace(current_phase=TreatmentPhase.IDLE, current_gemma_state=GemmaState.PZ)
    parent.treatment_controller = SimpleNamespace(therapy_finished_by_time=False, therapy_records_closed=False)
    summary = TherapyConfigScreen(parent=parent, values_dict={})
    summary.freeze_summary(interrupted=True)
    assert summary.lbl_completed_banner.text() == "Sesión interrumpida por corte de energía"
    assert not summary.lbl_manual_return_note.isHidden()
    assert not summary.btn_start_disinfection.isEnabled()
    assert "manual" in summary.lbl_manual_return_note.text().lower()
    summary.refresh_summary()
    assert summary.lbl_completed_banner.text() == "Sesión interrumpida por corte de energía"
    summary.freeze_summary()
    assert summary.lbl_completed_banner.text() == "Sesión interrumpida por corte de energía"
    summary.unfreeze_summary()
    assert summary.lbl_completed_banner.text() == "Terapia concluida correctamente"
