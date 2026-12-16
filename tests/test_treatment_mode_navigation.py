import os
import sys
from unittest.mock import MagicMock, patch

import pytest

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QDialog, QPushButton, QWidget
from core.state_manager import GemmaState, TreatmentPhase
from gui.components.treatment_mode_modal import TreatmentModeDialog
from gui.shell.main_shell import MainShell


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


def _make_shell():
    window = MagicMock()
    window.serial_comm = MagicMock()
    window.serial_comm.is_connected = True
    window.state = MagicMock()
    window.state.current_phase = TreatmentPhase.IDLE
    window.state.current_gemma_state = GemmaState.A1
    window.current_values = {
        "treatmentModeSelection": 0,
        "primingProcessStatus": 0,
        "dialyTempIFProcessData": 36.5,
        "dialyTempControlSetPoint": 36.5,
        "dialyCondVariableData": 14.0,
        "dialyCondControlSetPoint": 14.0,
    }
    window.hardware_mapper = MagicMock()
    window.hardware_mapper.is_preparing.return_value = False
    window._can_start_treatment.return_value = False
    window._build_header_label_style.return_value = ""
    window.BTN_ACTIVE_STYLE = "active"
    window.BTN_ENABLED_DEFAULT_STYLE = "default"
    window.BTN_DISABLED_STYLE = "disabled"
    window.BTN_ENABLED_START_TREATMENT_STYLE = "start"
    window.BTN_ENABLED_END_THERAPY_STYLE = "end"

    window.treatment_mode_selected = QPushButton()
    window.screen_stack = MagicMock()
    window._main_screen = QWidget()
    window.dialysis_screen = QWidget()
    window.cleaning_screen = QWidget()
    window.options_screen = QWidget()
    window.alarms_screen = QWidget()
    window.history_screen = QWidget()
    window.KTVScreen = QWidget()
    window.patient_config_screen = QWidget()
    window.therapy_config_screen = QWidget()
    window.conductivity_profile_screen = QWidget()
    window.uf_profile_screen = QWidget()
    window.heparin_config_screen = QWidget()
    window.manual_mode_screen = QWidget()
    window.test_panel_screen = QWidget()
    window.calibration_screen = QWidget()
    window.network_config_screen = QWidget()
    window.comm_port_screen = QWidget()
    window.maintenance_screen = QWidget()
    window._cleanning_config_screen = QWidget()
    window.alarm_service_screen_config = QWidget()
    window.theme_config_screen = QWidget()

    window.left_content = MagicMock()
    window.right_content = MagicMock()

    shell = MainShell(window)
    window._update_treatment_mode_label_state = shell._update_treatment_mode_label_state
    window._update_buttons_state = shell._update_buttons_state
    return window, shell


def test_treatment_mode_dialog_options_and_cancel(qapp):
    dlg = TreatmentModeDialog(current_mode=2)
    assert dlg.windowTitle() == "Selección de modo"
    assert dlg.button_group.exclusive() is True
    assert dlg.button_group.checkedId() == 2

    emitted = []
    dlg.request_setpoint_change.connect(lambda k, v: emitted.append((k, v)))
    dlg.reject()
    assert emitted == []


def test_label_enabled_in_idle_preparing_paused_cleaning_and_disabled_in_running_ready(qapp):
    window, shell = _make_shell()

    for phase, preparing, expected in [
        (TreatmentPhase.IDLE, False, True),
        (TreatmentPhase.PREPARING, False, True),
        (TreatmentPhase.PREPARING, True, False),
        (TreatmentPhase.CLEANING, False, True),
        (TreatmentPhase.RUNNING, False, False),
        (TreatmentPhase.PAUSED, False, False),
        (TreatmentPhase.READY, False, False),
    ]:
        window.state.current_phase = phase
        window.hardware_mapper.is_preparing.return_value = preparing
        shell._update_treatment_mode_label_state()
        assert window.treatment_mode_selected.isEnabled() is expected


def test_click_opens_dialog_only_in_allowed_phases(qapp):
    window, shell = _make_shell()
    with patch.object(shell, "_open_treatment_mode_dialog") as mock_open:
        for phase, preparing, should_open in [
            (TreatmentPhase.IDLE, False, True),
            (TreatmentPhase.PREPARING, False, True),
            (TreatmentPhase.PREPARING, True, False),
            (TreatmentPhase.CLEANING, False, True),
            (TreatmentPhase.RUNNING, False, False),
            (TreatmentPhase.PAUSED, False, False),
            (TreatmentPhase.READY, False, False),
        ]:
            mock_open.reset_mock()
            window.state.current_phase = phase
            window.hardware_mapper.is_preparing.return_value = preparing
            shell._on_treatment_mode_label_click()
            assert mock_open.called is should_open


def test_accept_mode_3_writes_and_opens_cleaning_screen(qapp):
    window, shell = _make_shell()
    with patch("gui.shell.main_shell.TreatmentModeDialog") as MockDlg, \
         patch.object(shell, "show_cleaning_screen") as mock_clean, \
         patch.object(shell, "show_dialysis_screen") as mock_dialysis:
        inst = MockDlg.return_value
        inst.exec.return_value = QDialog.Accepted
        inst.selected_mode = 3

        shell._open_treatment_mode_dialog()
        mock_clean.assert_called_once()
        mock_dialysis.assert_not_called()


def test_accept_dialysis_mode_from_cleaning_requires_confirmation(qapp):
    window, shell = _make_shell()
    window.state.current_phase = TreatmentPhase.CLEANING
    window.current_values["treatmentModeSelection"] = 3

    with patch.object(shell, "_confirm_stop_cleaning", return_value=False) as mock_confirm, \
         patch.object(shell, "show_dialysis_screen") as mock_dialysis:
        dlg = TreatmentModeDialog(
            parent=None,
            current_mode=3,
            confirm_stop_cleaning=shell._confirm_stop_cleaning,
        )
        emitted = []
        dlg.request_setpoint_change.connect(lambda k, v: emitted.append((k, v)))
        dlg.button_group.button(0).setChecked(True)
        dlg._on_accept()

        mock_confirm.assert_called_once()
        assert emitted == []
        mock_dialysis.assert_not_called()


def test_accept_dialysis_mode_from_cleaning_confirmed_writes_and_navigates(qapp):
    window, shell = _make_shell()
    window.state.current_phase = TreatmentPhase.IDLE
    window.current_values["treatmentModeSelection"] = 3
    window.current_values["primingProcessStatus"] = 6

    with patch("gui.shell.main_shell.FloatingConfirmDialog") as MockConfirm, \
         patch.object(shell, "show_dialysis_screen") as mock_dialysis:
        MockConfirm.return_value.show_confirm.return_value = True

        def fake_exec():
            # Simulate selecting mode 1 and accepting
            return QDialog.Accepted

        with patch("gui.shell.main_shell.TreatmentModeDialog") as MockDlg:
            inst = MockDlg.return_value
            inst.selected_mode = 1
            inst.exec.side_effect = fake_exec
            shell._open_treatment_mode_dialog()

            kwargs = MockDlg.call_args.kwargs
            assert kwargs["confirm_stop_cleaning"] is not None
            assert kwargs["confirm_stop_cleaning"]() is True
            MockConfirm.return_value.show_confirm.assert_called_once_with(
                text="La limpieza está en curso. ¿Detener este modo y volver a la pantalla de diálisis?",
                accept_text="Aceptar",
                cancel_text="Cancelar",
            )
            mock_dialysis.assert_called_once()


def test_main_shell_has_no_global_nav_bar(qapp):
    window, shell = _make_shell()
    assert not hasattr(shell, "_refresh_navigation_bar")
    assert not hasattr(shell, "_highlight_active_nav_button")
    assert not hasattr(shell, "_get_current_screen_nav_text")
    shell.show_cleaning_screen()
    window.screen_stack.setCurrentWidget.assert_called_with(window.cleaning_screen)


def test_status_label_hidden_on_home_visible_off_home_and_alarms_return(qapp):
    window, shell = _make_shell()
    window.status_label = QPushButton("RECONECTANDO")
    window.current_process_status = QPushButton("PROCESO: --")
    window.status_label.show()
    window.current_process_status.show()
    window.screen_stack.currentWidget.return_value = window._main_screen

    shell._apply_home_chrome()
    assert window.status_label.isHidden() is True
    assert window.current_process_status.isHidden() is True

    window.screen_stack.currentWidget.return_value = window.dialysis_screen
    shell._apply_home_chrome()
    assert window.status_label.isHidden() is False
    assert window.current_process_status.isHidden() is False

    # Origin saved before switching to alarms_screen
    window.screen_stack.currentWidget.return_value = window.history_screen
    shell.show_alarms_screen()
    window.screen_stack.setCurrentWidget.assert_called_with(window.alarms_screen)

    # Tapping again while already on alarms_screen preserves original origin
    window.screen_stack.currentWidget.return_value = window.alarms_screen
    shell.show_alarms_screen()
    shell.return_from_alarms_screen()
    window.screen_stack.setCurrentWidget.assert_called_with(window.history_screen)

    # Fallback to dialysis_screen when no origin or origin is alarms_screen
    shell._alarms_origin_screen = None
    with patch.object(shell, "show_dialysis_screen") as mock_dialysis:
        shell.return_from_alarms_screen()
        mock_dialysis.assert_called_once()


def test_alarms_screen_has_regresar_button_left_of_reset(qapp):
    from gui.therapy.alarms_screen import AlarmsScreen

    class DummyParent(QWidget):
        def __init__(self):
            super().__init__()
            self.return_from_alarms_screen = MagicMock()

    parent = DummyParent()
    screen = AlarmsScreen(parent=parent)
    assert hasattr(screen, "btn_back")
    assert screen.btn_back.text() == "Regresar"
    assert screen.btn_back.height() == screen.btn_reset_pumps.height()
    screen.btn_back.click()
    parent.return_from_alarms_screen.assert_called_once()


def test_dialysis_screen_end_therapy_button_and_gemma_states(qapp):
    from gui.therapy.dialysis_screenV2 import DialysisScreen

    class DummyParent(QWidget):
        def __init__(self):
            super().__init__()
            self._confirm_end_therapy = MagicMock()
            self.start_treatment = MagicMock()
            self.pause_treatment = MagicMock()
            self.start_priming = MagicMock()
            self.stop_priming = MagicMock()
            self.show_ktv_screen = MagicMock()
            self.state = MagicMock()
            self.state.current_gemma_state = GemmaState.A1

    parent = DummyParent()
    screen = DialysisScreen(parent=parent)
    btn_end = screen.action_buttons["FINALIZAR\nTERAPIA"]
    btn_silence = screen.action_buttons["SILENCIAR\nALARMA"]
    assert btn_end.height() == 78
    assert btn_end.height() == btn_silence.height()
    assert btn_end.property("color_role") == "#DD2911"

    btn_end.click()
    parent._confirm_end_therapy.assert_called_once()

    for phase, expected in [
        (TreatmentPhase.PREPARING, True),
        (TreatmentPhase.READY, True),
        (TreatmentPhase.RUNNING, True),
        (TreatmentPhase.PAUSED, True),
        (TreatmentPhase.IDLE, False),
        (TreatmentPhase.CLEANING, False),
        (TreatmentPhase.ERROR, False),
    ]:
        parent.state.current_gemma_state = GemmaState.A1
        screen.update_state(phase)
        assert btn_end.isEnabled() is expected

    for gemma, expected in [
        (GemmaState.A5, True),
        (GemmaState.D3, True),
        (GemmaState.D1, False),
        (GemmaState.D2, False),
        (GemmaState.F4, False),
    ]:
        screen.update_gemma_state(gemma)
        assert btn_end.isEnabled() is expected


def test_main_screen_gemma_buttons_and_logo_button_navigation(qapp):
    from PySide6.QtWidgets import QLabel, QStackedWidget
    from gui.appMainHemodialysis import LogoButton
    from gui.therapy.main_screen import MainScreen

    screen = MainScreen()
    assert type(screen.subtitle_label) is QLabel
    assert not hasattr(screen, "_service_tap_count")

    dialysis_calls = []
    shutdown_calls = []
    screen.dialysis_requested.connect(lambda: dialysis_calls.append(True))
    screen.shutdown_requested.connect(lambda: shutdown_calls.append(True))

    terapia_allowed = {
        GemmaState.A1, GemmaState.A2, GemmaState.A3, GemmaState.A4,
        GemmaState.A5, GemmaState.A6, GemmaState.PZ, GemmaState.F2, GemmaState.F4,
    }
    service_shutdown_allowed = {
        GemmaState.A1, GemmaState.A4, GemmaState.A6, GemmaState.PZ, GemmaState.F4,
    }

    for gs in GemmaState:
        screen.update_gemma_state(gs)
        assert screen.btn_therapy.isEnabled() is (gs in terapia_allowed)
        assert screen.btn_service.isEnabled() is (gs in service_shutdown_allowed)
        assert screen.btn_shutdown.isEnabled() is (gs in service_shutdown_allowed)

    screen.update_gemma_state(GemmaState.A1)
    screen.btn_therapy.click()
    screen.btn_shutdown.click()
    assert dialysis_calls == [True]
    assert shutdown_calls == [True]

    # LogoButton: solo desde dialysis_screen según primingProcessStatus y treatmentModeSelection
    class DummyWin(QWidget):
        def __init__(self):
            super().__init__()
            self.current_values = {}
            self.screen_stack = QStackedWidget()
            self.dialysis_screen = QWidget()
            self.other_screen = QWidget()
            self.screen_stack.addWidget(self.dialysis_screen)
            self.screen_stack.addWidget(self.other_screen)

    win = DummyWin()
    home_calls = []
    logo = LogoButton(
        icon_path="",
        home_callback=lambda: home_calls.append(True),
        screen_stack=win.screen_stack,
        parent=win,
    )

    win.screen_stack.setCurrentWidget(win.other_screen)
    logo._handle_short_press()
    assert home_calls == []

    win.screen_stack.setCurrentWidget(win.dialysis_screen)
    for status, mode, expected in [
        (None, None, True),   # default status=1 (ESPERA)
        (1, 0, True),
        (10, 0, True),
        (13, 0, True),
        (15, 0, True),
        (16, 0, True),
        (14, 0, False),       # terapia en curso
        (9, 0, False),        # terapia degradada
        (12, 0, False),       # terapia degradada
        (2, 3, False),        # limpieza
        (3, 3, False),
        (4, 3, False),
        (5, 3, False),
        (6, 3, False),
        (2, 0, True),         # cebado en modo diálisis sí puede volver a Inicio
    ]:
        home_calls.clear()
        win.current_values = {}
        if status is not None:
            win.current_values["primingProcessStatus"] = status
        if mode is not None:
            win.current_values["treatmentModeSelection"] = mode
        logo._handle_short_press()
        assert bool(home_calls) is expected


def test_close_buttons_and_history_button_across_screens(qapp):
    from gui.therapy.therapy_config_screenV2 import TherapyConfigScreen
    from gui.therapy.heparin_config_screenV2 import HeparinConfigScreen
    from gui.therapy.patient_config_screen import PatientConfigScreen
    from gui.therapy.ktv_screen import KTVScreen
    from gui.service.options_screen import OptionsScreen
    from gui.service.history_screen import HistoryScreen

    class DummyParent(QWidget):
        def __init__(self):
            super().__init__()
            self.current_values = {}
            self.treatment_history = []
            self.cleaning_history = []
            self.show_dialysis_screen = MagicMock()
            self.show_history_screen = MagicMock()
            self.show_therapy_config_screen = MagicMock()
            self.show_options_screen = MagicMock()

    parent = DummyParent()

    tc = TherapyConfigScreen(parent=parent)
    tc.btn_close.click()
    tc.btn_history.click()
    assert parent.show_dialysis_screen.call_count == 1
    assert parent.show_history_screen.call_count == 1

    pat = PatientConfigScreen(parent=parent)
    pat.btn_close.click()
    assert parent.show_dialysis_screen.call_count == 2

    ktv = KTVScreen(parent=parent)
    ktv.btn_close.click()
    assert parent.show_dialysis_screen.call_count == 3

    opt = OptionsScreen(parent=parent)
    opt.btn_close.click()
    assert parent.show_dialysis_screen.call_count == 4

    hist = HistoryScreen(parent=parent)
    hist.btn_close.click()
    parent.show_therapy_config_screen.assert_called_once()


def test_servicio_child_screens_close_to_options_screen(qapp):
    from gui.components.real_time_variables import RealTimeVariablesMonitor
    from gui.configuration.alarm_screen_service_config import AlarmScreenServiceConfig
    from gui.configuration.cleanning_config_screen import CleanningConfigScreen
    from gui.service.calibration_screen import CalibrationScreen
    from gui.service.comm_port_screen import CommPortScreen
    from gui.service.maintenance_screen import MaintenanceScreen
    from gui.service.manual_mode_screen import ManualModeScreen
    from gui.service.network_config_screen import NetworkConfigScreen
    from gui.service.test_panel_screen import TestPanelScreen

    class DummyParent(QWidget):
        def __init__(self):
            super().__init__()
            self.current_values = {}
            self.show_options_screen = MagicMock()
            self.show_calibration_screen = MagicMock()
            self.show_manual_mode_screen = MagicMock()

    parent = DummyParent()
    cfg_mgr = MagicMock()
    cfg_mgr.get_all.return_value = {}

    screens = [
        TestPanelScreen(parent=parent),
        ManualModeScreen(parent=parent),
        CalibrationScreen(parent=parent),
        NetworkConfigScreen(parent=parent),
        RealTimeVariablesMonitor(parent=parent),
        CommPortScreen(parent=parent),
        MaintenanceScreen(parent=parent),
        AlarmScreenServiceConfig(cfg_mgr, parent=parent),
        CleanningConfigScreen(parent=parent),
    ]
    for scr in screens:
        scr.btn_close.click()
    assert parent.show_options_screen.call_count == len(screens)


def test_nibp_split_between_servicio_and_dialysis_vitals(qapp):
    from gui.service.options_screen import OptionsScreen
    from gui.therapy.dialysis_screenV2 import DialysisScreen
    from gui.therapy.nibp_config_screen import NibpConfigScreen
    from gui.therapy.nibp_history_screen import NibpChartScreen, NibpHistoryScreen
    from gui.therapy.nibp_limits_screen import NibpLimitsScreen

    class DummyParent(QWidget):
        def __init__(self):
            super().__init__()
            self.current_values = {}
            self.state = MagicMock()
            self.state.current_gemma_state = GemmaState.A1
            self.show_options_screen = MagicMock()
            self.show_dialysis_screen = MagicMock()
            self.show_nibp_screen = MagicMock()
            self.show_nibp_history_screen = MagicMock()
            self.show_nibp_chart_screen = MagicMock()
            self.show_nibp_limits_screen = MagicMock()
            self._on_nibp_measure_requested = MagicMock()
            self._on_nibp_measure_requested_for_history = MagicMock()
            self.start_treatment = MagicMock()
            self.pause_treatment = MagicMock()
            self.start_priming = MagicMock()
            self.stop_priming = MagicMock()
            self.show_ktv_screen = MagicMock()
            self._confirm_end_therapy = MagicMock()

    parent = DummyParent()

    opt = OptionsScreen(parent=parent)
    dev_btns = [b for b in opt.option_buttons if "Configuración de" in b.text()]
    assert len(dev_btns) == 1
    dev_btns[0].click()
    parent.show_nibp_screen.assert_called_once()

    nibp_cfg = NibpConfigScreen(parent=parent)
    assert not hasattr(nibp_cfg, "btn_measure_now")
    assert not hasattr(nibp_cfg, "btn_history")
    assert not hasattr(nibp_cfg, "btn_limits")
    assert not hasattr(nibp_cfg, "lbl_sys")
    assert hasattr(nibp_cfg, "btn_apply_all")
    assert hasattr(nibp_cfg, "btn_reset")
    nibp_cfg.btn_close.click()
    parent.show_options_screen.assert_called_once()

    dialysis = DialysisScreen(parent=parent)
    parent.dialysis_screen = dialysis
    assert not hasattr(dialysis, "time_card")
    assert not hasattr(dialysis, "elapsed_time_display")
    assert not hasattr(dialysis, "btn_nibp_screen")

    dialysis.btn_nibp_measure.click()
    parent._on_nibp_measure_requested.assert_called_once()
    parent._on_nibp_measure_requested_for_history.assert_called_once()

    dialysis.btn_nibp_history.click()
    parent.show_nibp_history_screen.assert_called_once()

    dialysis.btn_nibp_limits.click()
    parent.show_nibp_limits_screen.assert_called_once()

    dialysis.update_nibp_error("M15", "Error M15: fallo repetido")
    assert dialysis.btn_nibp_measure.isEnabled() is False
    nibp_cfg.clear_error()
    assert dialysis.btn_nibp_measure.isEnabled() is True

    hist = NibpHistoryScreen(parent=parent)
    chart = NibpChartScreen(parent=parent)
    limits = NibpLimitsScreen(parent=parent)
    hist.on_close_clicked()
    chart.on_close_clicked()
    limits.on_close_clicked()
    assert parent.show_dialysis_screen.call_count == 3


def test_blood_pump_toggle_moved_to_dialysis_screen(qapp):
    from gui.therapy.dialysis_screenV2 import DialysisScreen
    from gui.therapy.therapy_config_screenV2 import TherapyConfigScreen

    class DummyParent(QWidget):
        def __init__(self):
            super().__init__()
            self.current_values = {"primingProcessStatus": 1}
            self.state = MagicMock()
            self.state.current_phase = TreatmentPhase.IDLE
            self.state.current_gemma_state = GemmaState.A1
            self.show_dialysis_screen = MagicMock()
            self.show_history_screen = MagicMock()
            self.start_treatment = MagicMock()
            self.pause_treatment = MagicMock()
            self.start_priming = MagicMock()
            self.stop_priming = MagicMock()
            self.show_ktv_screen = MagicMock()
            self._confirm_end_therapy = MagicMock()

    parent = DummyParent()
    tc = TherapyConfigScreen(parent=parent)
    assert not hasattr(tc, "btn_start_blood_pump")
    assert not hasattr(tc, "btn_stop_blood_pump")
    assert not hasattr(tc, "_update_bloop_pump_controls_state")
    assert hasattr(tc, "btn_history")
    assert hasattr(tc, "btn_close")
    assert tc.lbl_title.text() == "Resumen de la terapia"

    dialysis = DialysisScreen(parent=parent, values_dict=parent.current_values)
    assert dialysis.lbl_blood_pump_title.text() == "Bomba de sangre"
    btn = dialysis.btn_blood_pump_toggle

    cmds = []
    dialysis.request_boolean_change.connect(lambda tag, val: cmds.append((tag, val)))

    # Detenida -> "Encender"
    dialysis.update_values({"primingProcessStatus": 1, "bloodPumpStartButton": 0, "bloodPumpStopButton": 1})
    assert btn.text() == "Encender"
    assert btn.isEnabled() is True
    btn.click()
    assert cmds == [("bloodPumpStartButton", True), ("bloodPumpStopButton", False)]

    # En marcha -> "Detener"
    cmds.clear()
    dialysis.update_values({"primingProcessStatus": 1, "bloodPumpStartButton": 1, "bloodPumpStopButton": 0})
    assert btn.text() == "Detener"
    assert btn.isEnabled() is True
    btn.click()
    assert cmds == [("bloodPumpStopButton", True), ("bloodPumpStartButton", False)]

    # Deshabilitada en RUNNING o primingProcessStatus == 14
    parent.state.current_phase = TreatmentPhase.RUNNING
    parent.state.current_gemma_state = GemmaState.F1
    dialysis.update_values({"primingProcessStatus": 14, "bloodPumpStartButton": 1, "bloodPumpStopButton": 0})
    assert btn.isEnabled() is False

    # Habilitada en pausa (15) y colocar filtro (7)
    parent.state.current_phase = TreatmentPhase.PAUSED
    parent.state.current_gemma_state = GemmaState.A3
    dialysis.update_values({"primingProcessStatus": 15, "bloodPumpStartButton": 0, "bloodPumpStopButton": 1})
    assert btn.isEnabled() is True

    parent.state.current_phase = TreatmentPhase.PREPARING
    parent.state.current_gemma_state = GemmaState.A2
    dialysis.update_values({"primingProcessStatus": 7, "bloodPumpStartButton": 0, "bloodPumpStopButton": 1})
    assert btn.isEnabled() is True


def test_devices_config_and_ktv_readonly_frequency(qapp):
    from PySide6.QtWidgets import QLabel
    from core.ktv.ktv_controller import KtvController
    from gui.therapy.ktv_screen import KTVScreen
    from gui.therapy.nibp_config_screen import NibpConfigScreen

    class DummyKtvCtrl:
        def __init__(self):
            self._automatic_frequency_minutes = 0
            self.set_calls = []

        def set_automatic_frequency(self, minutes: int):
            self._automatic_frequency_minutes = minutes
            self.set_calls.append(minutes)

        def get_automatic_frequency_minutes(self) -> int:
            return int(self._automatic_frequency_minutes)

    class DummyParent(QWidget):
        def __init__(self):
            super().__init__()
            self.current_values = {}
            self.ktv_controller = DummyKtvCtrl()
            self.show_options_screen = MagicMock()

    assert hasattr(KtvController, "get_automatic_frequency_minutes")

    parent = DummyParent()
    dev = NibpConfigScreen(parent=parent)
    assert dev.lbl_main_title.text() == "Configuración de dispositivos"
    assert hasattr(dev, "cmb_ktv_freq")
    assert [dev.cmb_ktv_freq.itemText(i) for i in range(dev.cmb_ktv_freq.count())] == [
        "15 minutos",
        "30 minutos",
        "Deshabilitado",
    ]

    dev.cmb_ktv_freq.setCurrentIndex(0)
    with patch("gui.therapy.nibp_config_screen.FloatingConfirmDialog") as MockConfirm, \
         patch.object(dev, "_save_config"), \
         patch.object(dev, "_save_devices_config") as mock_save_dev:
        MockConfirm.return_value.show_confirm.return_value = True
        settings_emitted = []
        dev.settings_applied.connect(lambda cfg: settings_emitted.append(cfg))
        dev.btn_apply_all.click()
        assert len(settings_emitted) == 1
        assert parent.ktv_controller.get_automatic_frequency_minutes() == 15
        mock_save_dev.assert_called_once_with(15)

    ktv = KTVScreen(parent=parent)
    assert not hasattr(ktv, "combo_freq")
    labels_text = [lbl.text() for lbl in ktv.findChildren(QLabel)]
    assert "Volumen calculado (L):" in labels_text
    assert "Volumen Heitmann (L):" not in labels_text

    parent.ktv_controller.set_automatic_frequency(0)
    ktv.refresh_frequency_display()
    assert ktv.lbl_freq_status.text() == "Deshabilitado"

    parent.ktv_controller.set_automatic_frequency(15)
    ktv.refresh_frequency_display()
    assert ktv.lbl_freq_status.text() == "Habilitado, cada 15 min"

    parent.ktv_controller.set_automatic_frequency(30)
    ktv.refresh_frequency_display()
    assert ktv.lbl_freq_status.text() == "Habilitado, cada 30 min"


def test_numpad_step_buttons_and_blood_flow_numpad(qapp):
    from gui.components.numpad_modal import NumpadDialog

    # Sin step: no agrega botones de paso
    plain = NumpadDialog(initial_value="100")
    assert not hasattr(plain, "btn_step_plus")
    assert not hasattr(plain, "btn_step_minus")

    # Con step=50: agrega +50 y −50, actualiza display sin cerrar ni bajar de 0
    dlg = NumpadDialog(initial_value="", step=50)
    assert dlg.btn_step_plus.text() == "+50"
    assert dlg.btn_step_minus.text() == "−50"
    assert dlg.btn_step_plus.size().width() == 90
    assert dlg.btn_step_plus.size().height() == 90

    dlg.btn_step_plus.click()
    assert dlg.display.text() == "50"
    dlg.btn_step_plus.click()
    assert dlg.display.text() == "100"
    dlg.btn_step_minus.click()
    assert dlg.display.text() == "50"
    dlg.btn_step_minus.click()
    dlg.btn_step_minus.click()
    assert dlg.display.text() == "0"
    assert dlg.get_value() == 0.0


def test_step_passed_to_expected_numpads_and_heparin_modal(qapp):
    from PySide6.QtWidgets import QStackedWidget
    from gui.therapy.dialysis_screenV2 import DialysisScreen
    from gui.therapy.heparin_config_screenV2 import HeparinConfigScreen
    from gui.therapy.therapy_config_screenV2 import TherapyConfigScreen

    class DummyParent(QWidget):
        def __init__(self):
            super().__init__()
            self.current_values = {}
            self.state = MagicMock()
            self.state.current_phase = TreatmentPhase.IDLE
            self.state.current_gemma_state = GemmaState.A1
            self.show_dialysis_screen = MagicMock()
            self.show_history_screen = MagicMock()
            self.show_ktv_screen = MagicMock()
            self.start_treatment = MagicMock()
            self.pause_treatment = MagicMock()
            self.start_priming = MagicMock()
            self.stop_priming = MagicMock()
            self._confirm_end_therapy = MagicMock()

    window = DummyParent()
    shell = MainShell(window)
    stack = QStackedWidget()
    p0 = QWidget()
    hep = HeparinConfigScreen(parent=window)
    p2 = QWidget()
    stack.addWidget(p0)
    stack.addWidget(hep)
    stack.addWidget(p2)
    window.screen_stack = stack
    window.heparin_config_screen = hep
    window.show_dialysis_screen = MagicMock()
    assert stack.indexOf(hep) == 1

    from PySide6.QtWidgets import QDialog

    assert not hasattr(hep, "btn_close")

    def fake_exec():
        # While open, heparin is removed from stack and placed in QDialog with header "Heparina" + "✕"
        assert stack.indexOf(hep) == -1
        host_dlg = hep.parentWidget()
        assert isinstance(host_dlg, QDialog)
        assert host_dlg.windowTitle() == "Heparina"
        close_btns = [b for b in host_dlg.findChildren(QPushButton) if b.text() == "✕"]
        assert len(close_btns) == 1
        close_btns[0].click()
        window.show_dialysis_screen.assert_not_called()
        return 1

    with patch.object(QDialog, "exec", side_effect=fake_exec):
        shell.show_heparin_config_screen()
        # Restored to exact same index
        assert stack.indexOf(hep) == 1

    # Verify TherapyConfigScreen has no temperature, conductivity, dialysate flow or profile buttons
    tc = TherapyConfigScreen(parent=window)
    assert not hasattr(tc, "input_temperature")
    assert not hasattr(tc, "input_conductivity")
    assert not hasattr(tc, "input_dialysate_flow")
    assert not hasattr(tc, "btn_conductivity_profile")
    assert not hasattr(tc, "btn_uf_profile")
    assert hasattr(tc, "btn_history")
    assert hasattr(tc, "btn_close")

    ds = DialysisScreen(parent=window)
    with patch("gui.therapy.dialysis_screenV2.NumpadDialog") as MockNumpad:
        MockNumpad.return_value.exec.return_value = 0
        ds._open_blood_flow_numpad()
        assert MockNumpad.call_args.kwargs["step"] == 50
        MockNumpad.reset_mock()
        ds._open_uf_goal_numpad()
        assert MockNumpad.call_args.kwargs["step"] == 0.1
        MockNumpad.reset_mock()
        ds._open_uf_rate_numpad()
        assert MockNumpad.call_args.kwargs["step"] == 0.1

    hep.input_heparin_flow.setText("2.0")
    with patch("gui.therapy.heparin_config_screenV2.NumpadDialog") as MockNumpad:
        MockNumpad.return_value.exec.return_value = 0
        hep.open_numpad("heparineTherapyFlow", hep.input_heparin_flow, "Flujo Heparina")
        assert MockNumpad.call_args.kwargs["step"] == 1
        assert MockNumpad.call_args.kwargs["initial_value"] == "2.0"


def test_dialysis_temperature_clickable_and_integer_only_numpad(qapp):
    from gui.components.numpad_modal import NumpadDialog
    from gui.therapy.dialysis_screenV2 import DialysisScreen

    parent = QWidget()
    ds = DialysisScreen(
        parent=parent,
        values_dict={"dialyTempIFProcessData": 36.8, "dialyTempControlSetPoint": 37.0},
    )
    ds.update_values({"dialyTempIFProcessData": 36.8, "dialyTempControlSetPoint": 37.0})
    assert ds.temp_value.text().strip() == "36.8"

    # Numpad con allow_decimal=False no permite punto decimal
    dlg = NumpadDialog(initial_value="35", title="Temperatura", step=1, allow_decimal=False)
    dlg._add_digit(".")
    dlg._add_digit("5")
    assert dlg.display.text() == "5"
    dlg._add_digit("6")
    assert dlg.display.text() == "56"

    sent = []
    ds.request_setpoint_change.connect(lambda tag, val: sent.append((tag, val)))

    with patch("gui.therapy.dialysis_screenV2.NumpadDialog") as MockNumpad:
        inst = MockNumpad.return_value
        inst.exec.return_value = 1
        inst.get_value.return_value = 38.0
        ds._open_temperature_numpad()

        assert MockNumpad.call_args.kwargs["title"] == "Temperatura"
        assert MockNumpad.call_args.kwargs["step"] == 1
        assert MockNumpad.call_args.kwargs["allow_decimal"] is False
        assert MockNumpad.call_args.kwargs["initial_value"] == "37"
        assert sent == [("dialyTempControlSetPoint", 38.0)]
        assert ds.current_values["dialyTempIFProcessData"] == 36.8


def test_dialysis_conductivity_dialysate_flow_profiles_and_ptm_gauge(qapp):
    from PySide6.QtWidgets import QDialog, QGridLayout, QStackedWidget
    from gui.shell.side_indicators import SideIndicators
    from gui.therapy.dialysis_screenV2 import DialysisScreen
    from logic.calculos import convertir_ciclos_a_flujo, convertir_flujo_a_ciclos

    class DummyParent(QWidget):
        def __init__(self):
            super().__init__()
            self.current_values = {
                "dialyCondVariableData": 14.17,
                "dialyCondControlSetPoint": 14.0,
                "balanceChamberSetTiming": 3.55,
                "CALC_PTM": 125.0,
            }
            self.cond_active = False
            self.uf_active = True
            self.can_configure_conductivity_profile = MagicMock(return_value=(True, ""))
            self.can_configure_uf_profile = MagicMock(return_value=(True, ""))
            self.show_warning_message = MagicMock()
            self.show_conductivity_profile_screen = MagicMock()
            self.show_uf_profile_screen = MagicMock()
            self.show_dialysis_screen = MagicMock()

        def is_conductivity_profile_active(self):
            return self.cond_active

        def is_uf_profile_active(self):
            return self.uf_active

    parent = DummyParent()
    ds = DialysisScreen(parent=parent, values_dict=parent.current_values)
    ds.update_values(parent.current_values)

    assert ds.cond_val.text() == "14.17 mS/cm"
    assert not hasattr(ds, "btn_conductivity_profile")
    assert not hasattr(ds, "btn_uf_profile")
    assert not hasattr(ds, "tmp_val")
    assert "REINFUNDIR" in ds.action_buttons
    assert not ds.action_buttons["REINFUNDIR"].isEnabled()
    assert hasattr(ds, "side_buttons_container")
    assert ds.side_buttons_container is not ds.buttons_container
    assert ds.action_buttons["HEPARINA"].parentWidget() is ds.side_buttons_container
    assert ds.action_buttons["INICIAR"].parentWidget() is ds.buttons_container
    assert "PERFILES" in ds.action_buttons
    assert "RESUMEN\nTERAPIA" in ds.action_buttons
    assert "INICIO DE\nCEBADO" in ds.action_buttons
    assert "SILENCIAR\nALARMA" in ds.action_buttons

    def fake_profiles_exec():
        dlg = ds._dlg_btn_conductivity_profile.parentWidget()
        assert ds._dlg_btn_conductivity_profile.text() == "Perfil Na+"
        assert ds._dlg_btn_uf_profile.text() == "Perfil UF ACTIVO"
        close_btns = [b for b in dlg.findChildren(QPushButton) if b.text() == "Cerrar"]
        assert len(close_btns) == 1
        close_btns[0].click()
        return 1

    with patch.object(QDialog, "exec", side_effect=fake_profiles_exec):
        ds._open_profiles_dialog()

    for lbl in (ds.cond_val, ds.dfr_val_label, ds.uf_rate_val, ds.uf_rem_val, ds.ktv_val):
        assert "font-size: 42px" in lbl.styleSheet()
        assert "font-weight: bold" in lbl.styleSheet()
    assert "font-size: 78px" in ds.temp_value.styleSheet()
    assert "font-size: 78px" in ds.uf_goal_val.styleSheet()
    assert "font-size: 110px" in ds.bfr_value.styleSheet()

    sent = []
    ds.request_setpoint_change.connect(lambda tag, val: sent.append((tag, val)))

    # Conductividad opens with setpoint 14.0 (not 14.17) and step=0.1
    with patch("gui.therapy.dialysis_screenV2.NumpadDialog") as MockNumpad:
        inst = MockNumpad.return_value
        inst.exec.return_value = 1
        inst.get_value.return_value = 14.2
        ds._open_conductivity_numpad()
        assert MockNumpad.call_args.kwargs["step"] == 0.1
        assert MockNumpad.call_args.kwargs["initial_value"] == "14"
        assert sent[-1] == ("dialyCondControlSetPoint", 14.2)

    # Flujo Dializante converts cycles -> mL/min for initial_value and mL/min -> cycles on accept
    expected_init = f"{convertir_ciclos_a_flujo(3.55):.0f}"
    with patch("gui.therapy.dialysis_screenV2.NumpadDialog") as MockNumpad:
        inst = MockNumpad.return_value
        inst.exec.return_value = 1
        inst.get_value.return_value = 600.0
        ds._open_dialysate_flow_numpad()
        assert MockNumpad.call_args.kwargs["title"] == "Flujo Dializante (mL/min)"
        assert MockNumpad.call_args.kwargs["step"] == 50
        assert MockNumpad.call_args.kwargs["initial_value"] == expected_init
        assert sent[-1] == ("balanceChamberSetTiming", convertir_flujo_a_ciclos(600.0))

    # Modal profile screens via MainShell restore stack index and check permissions
    shell = MainShell(parent)
    stack = QStackedWidget()
    p0 = QWidget()
    cond_scr = QWidget()
    uf_scr = QWidget()
    stack.addWidget(p0)
    stack.addWidget(cond_scr)
    stack.addWidget(uf_scr)
    parent.screen_stack = stack
    parent.conductivity_profile_screen = cond_scr
    parent.uf_profile_screen = uf_scr

    def fake_exec():
        assert stack.indexOf(cond_scr) == -1
        dlg = cond_scr.parentWidget()
        assert isinstance(dlg, QDialog)
        assert dlg.windowTitle() == "Perfil Na+"
        close_btns = [b for b in dlg.findChildren(QPushButton) if b.text() == "✕"]
        assert len(close_btns) == 1
        close_btns[0].click()
        return 1

    with patch.object(QDialog, "exec", side_effect=fake_exec):
        shell.show_conductivity_profile_screen()
    assert stack.indexOf(cond_scr) == 1
    parent.can_configure_conductivity_profile.assert_called_once()

    # Side indicator gauge is now PTM 0..400 mmHg fed by CALC_PTM
    parent.main_layout = QGridLayout()
    side = SideIndicators(parent)
    assert parent.dialysate_temp_gauge.titulo == "PTM"
    assert parent.dialysate_temp_gauge.min_val == 0
    assert parent.dialysate_temp_gauge.max_val == 400
    assert parent.dialysate_temp_gauge.unidad == "mmHg"
    parent.current_values["CALC_PTM"] = 125.0
    side._update_gauges()
    assert parent.dialysate_temp_gauge.val == 125.0


def test_therapy_summary_screen_fields_and_completion_banner(qapp):
    from gui.therapy.therapy_config_screenV2 import TherapyConfigScreen

    class DummyParent(QWidget):
        def __init__(self):
            super().__init__()
            self.current_values = {}
            self.state = MagicMock()
            self.state.current_phase = TreatmentPhase.IDLE
            self.state.current_gemma_state = GemmaState.A1
            self.treatment_controller = MagicMock()
            self.treatment_controller.therapy_finished_by_time = False
            self.treatment_controller.therapy_records_closed = False
            self.treatment_controller.get_elapsed_seconds.return_value = 0
            self.show_history_screen = MagicMock()
            self.show_dialysis_screen = MagicMock()

    parent = DummyParent()
    summary = TherapyConfigScreen(parent=parent, values_dict=parent.current_values)
    assert summary.lbl_title.text() == "Resumen de la terapia"
    assert summary.btn_history.text() == "HISTORIAL DE\nTERAPIAS"
    assert summary.btn_history.height() >= 80
    assert "font-size: 36px" in summary.styleSheet()
    assert "font-size: 32px" in summary._field_labels[0].styleSheet()
    assert "font-size: 44px" in summary._summary_value_labels["qb"].styleSheet()
    assert "font-weight: bold" in summary._summary_value_labels["qb"].styleSheet()
    assert not summary.lbl_completed_banner.isVisible()
    for lbl in summary._summary_value_labels.values():
        assert lbl.text() == "—"

    # Terapia concluida con datos reales
    parent.state.current_gemma_state = GemmaState.A4
    parent.treatment_controller.therapy_finished_by_time = True
    parent.treatment_controller.get_elapsed_seconds.return_value = 3600  # 60 min
    summary.update_values({
        "ultraFilterCycleCount": 100,
        "heparineTherapyHours": 3,
        "heparineTherapyMinutes": 0,
        "bloodFlowVariableData": 300.0,
        "balanceChamberSetTiming": 3.55,
        "dialyTempIFProcessData": 36.8,
        "dialyCondVariableData": 14.20,
        "ktv_acumulado": 1.15,
        "ktv_projectado": 1.45,
        "heparineTherapyDosage": 2.5,
    })
    assert not summary.lbl_completed_banner.isHidden()
    assert summary._summary_value_labels["effective_time"].text() == "01:00:00"
    assert summary._summary_value_labels["programmed_time"].text() == "03:00:00"
    assert summary._summary_value_labels["blood_treated"].text() == "18.00 L"
    assert summary._summary_value_labels["qb"].text() == "300 mL/min"
    assert summary._summary_value_labels["ktv"].text() == "1.15"
    assert summary._summary_value_labels["heparin_total"].text() == "2.50 mL"
    assert summary._summary_value_labels["sodium"].text() == "—"


def test_vitals_config_popup_and_nibp_config_without_spo2(qapp, tmp_path):
    from PySide6.QtWidgets import QCheckBox, QDialog, QRadioButton
    from gui.therapy.dialysis_screenV2 import DialysisScreen
    from gui.therapy.nibp_config_screen import INTERVAL_OPTIONS_MIN, NibpConfigScreen

    class DummyParent(QWidget):
        def __init__(self):
            super().__init__()
            self.current_values = {}
            self.state = MagicMock()
            self.state.current_phase = TreatmentPhase.IDLE
            self.state.current_gemma_state = GemmaState.A1

    parent = DummyParent()
    nibp_scr = NibpConfigScreen(parent=parent)
    assert not hasattr(nibp_scr, "chk_spo2")
    assert not hasattr(nibp_scr, "lbl_spo2_value")
    assert not hasattr(nibp_scr, "lbl_spo2_status")

    parent.nibp_screen = nibp_scr
    ds = DialysisScreen(parent=parent, values_dict=parent.current_values)
    parent.dialysis_screen = ds

    assert ds.btn_nibp_measure.text() == "MEDIR\nAHORA"
    assert ds.btn_nibp_measure.height() == 64
    assert ds.btn_nibp_config.text() == "CONFIG."
    assert ds.btn_nibp_config.height() == 64

    emitted_settings = []
    nibp_scr.settings_applied.connect(lambda cfg: emitted_settings.append(cfg))
    spo2_on = []
    nibp_scr.spo2_on_requested.connect(lambda: spo2_on.append(True))

    cfg_state = {
        "patient_mode": "adult",
        "method": 2,
        "start_pressure_mmhg": 160,
        "auto_during_therapy": False,
        "interval_min": 10,
        "spo2_enabled": False,
    }
    nibp_scr._load_config = MagicMock(side_effect=lambda: dict(cfg_state))
    nibp_scr._save_config = MagicMock(side_effect=lambda: cfg_state.update(nibp_scr._config))

    # Cancelar no guarda ni emite settings_applied
    with patch.object(QDialog, "exec", return_value=QDialog.Rejected):
        ds._open_nibp_program_dialog()
    assert emitted_settings == []
    assert cfg_state["interval_min"] == 10
    assert cfg_state["auto_during_therapy"] is False

    # Aceptar con nuevo intervalo y SpO2 toggled
    def fake_accept():
        dlgs = [d for d in parent.findChildren(QDialog) if d.windowTitle() == "Programar presión arterial"]
        assert len(dlgs) >= 1
        self_dlg = dlgs[-1]
        radios = self_dlg.findChildren(QRadioButton)
        assert [r.text() for r in radios] == [f"{m} minutos" for m in INTERVAL_OPTIONS_MIN]
        assert radios[1].isChecked()  # 10 min guardado
        radios[3].setChecked(True)    # 30 min
        chk = self_dlg.findChild(QCheckBox)
        assert chk is not None
        chk.setChecked(True)
        return QDialog.Accepted

    with patch.object(QDialog, "exec", side_effect=fake_accept):
        ds._open_nibp_program_dialog()

    assert spo2_on == [True]
    assert cfg_state["spo2_enabled"] is True
    assert cfg_state["interval_min"] == 30
    assert cfg_state["auto_during_therapy"] is True
    assert len(emitted_settings) == 1
    assert emitted_settings[0]["interval_min"] == 30
    assert emitted_settings[0]["auto_during_therapy"] is True


def test_treatment_mode_dialog_hides_hdf_and_preserves_codes(qapp):
    from PySide6.QtWidgets import QLabel
    from gui.components.treatment_mode_modal import TREATMENT_MODE_OPTIONS

    assert TREATMENT_MODE_OPTIONS == [
        ("Hemodiálisis (HD)", 1),
        ("Ultrafiltración (UF)", 2),
        ("Desinfección / Limpieza", 3),
    ]

    # Si el valor actual es 0, marca HD (1) solo en pantalla sin emitir nada al abrir
    dlg = TreatmentModeDialog(current_mode=0)
    sent = []
    dlg.request_setpoint_change.connect(lambda tag, val: sent.append((tag, val)))
    assert dlg.button_group.checkedId() == 1
    assert sent == []
    assert dlg.button_group.button(0) is None
    assert dlg.button_group.button(2).text() == "Ultrafiltración (UF)"

    # Al pulsar Aceptar con HD seleccionada emite 1.0
    dlg._on_accept()
    assert sent == [("treatmentModeSelection", 1.0)]

    # Al pulsar Aceptar con UF seleccionada emite 2.0
    sent.clear()
    dlg.button_group.button(2).setChecked(True)
    dlg._on_accept()
    assert sent == [("treatmentModeSelection", 2.0)]

    # MainShell.refresh_treatment_selected muestra 1 -> "HD"
    win = QWidget()
    win.current_values = {"treatmentModeSelection": 1}
    win.treatment_mode_selected = QLabel()
    shell = MainShell(win)
    shell.refresh_treatment_selected()
    assert win.treatment_mode_selected.text() == "HD"


def test_summary_freeze_disinfection_and_report_fields(qapp):
    from datetime import datetime
    from gui.therapy.therapy_config_screenV2 import TherapyConfigScreen
    from utilities.therapy_report_generator import TherapyReportGenerator

    class DummyParent(QWidget):
        def __init__(self):
            super().__init__()
            self.current_values = {
                "patient_name": "María López",
                "ultraFilterCycleCount": 120,
                "heparineTherapyHours": 3,
                "heparineTherapyMinutes": 0,
                "bloodFlowVariableData": 320.0,
                "balanceChamberSetTiming": 3.55,
                "dialyTempIFProcessData": 36.7,
                "dialyCondVariableData": 14.15,
                "ktv_acumulado": 1.24,
                "ktv_projectado": 1.55,
                "heparineTherapyDosage": 3.0,
                "dialySodiumSetPoint": 140.0,
            }
            self.state = MagicMock()
            self.state.current_phase = TreatmentPhase.RUNNING
            self.state.current_gemma_state = GemmaState.F1
            self.treatment_controller = MagicMock()
            self.treatment_controller.therapy_finished_by_time = False
            self.treatment_controller.therapy_records_closed = False
            self.treatment_controller.get_elapsed_seconds.return_value = 3600
            self.session_tracker = MagicMock()
            self.session_tracker.start_dt = datetime(2026, 12, 7, 9, 0, 0)
            self.session_tracker.end_dt = None
            self.show_history_screen = MagicMock()
            self.show_dialysis_screen = MagicMock()
            self.show_cleanning_config_screen = MagicMock()
            self._write_boolean_command = MagicMock()
            self._write_setpoint = MagicMock()

    parent = DummyParent()
    summary = TherapyConfigScreen(parent=parent, values_dict=parent.current_values)
    summary.update_values(parent.current_values)

    # Durante terapia: se ve paciente y hora de inicio, hora de fin en "—"
    assert summary._summary_value_labels["patient_name"].text() == "María López"
    assert summary._summary_value_labels["start_time"].text() == "09:00:00"
    assert summary._summary_value_labels["end_time"].text() == "—"
    assert not summary.btn_start_disinfection.isVisible()

    # Al concluir: congela los 14 valores y muestra Iniciar desinfección + aviso de retorno manual
    parent.session_tracker.end_dt = datetime(2026, 12, 7, 12, 0, 0)
    summary.freeze_summary(elapsed_seconds=3600)
    assert summary._summary_value_labels["end_time"].text() == "12:00:00"
    assert summary._summary_value_labels["ktv"].text() == "1.24"
    assert not summary.lbl_completed_banner.isHidden()
    assert not summary.btn_start_disinfection.isHidden()
    assert not summary.lbl_manual_return_note.isHidden()
    assert "manual" in summary.lbl_manual_return_note.text().lower()

    # Nuevos valores en vivo NO sobrescriben el resumen congelado
    summary.update_values({
        "patient_name": "Otro Paciente",
        "bloodFlowVariableData": 0.0,
        "ktv_acumulado": 0.0,
    })
    assert summary._summary_value_labels["patient_name"].text() == "María López"
    assert summary._summary_value_labels["qb"].text() == "320 mL/min"
    assert summary._summary_value_labels["ktv"].text() == "1.24"

    # Iniciar desinfección solo abre la pantalla y no manda comandos al controlador
    summary.btn_start_disinfection.click()
    parent.show_cleanning_config_screen.assert_called_once()
    parent._write_boolean_command.assert_not_called()
    parent._write_setpoint.assert_not_called()

    # Reporte: guarda sodio, mediciones al cierre y ktv_acumulado (no ktv_projectado ni 300/500/36.5/13.8)
    report = TherapyReportGenerator.build_session_report(
        current_values=parent.current_values,
        tracker=None,
        elapsed_seconds=3600,
        uf_removed_liters=1.2,
    )
    assert report["prescription"]["sodium"] == 140.0
    assert report["prescription"]["temp_measured"] == 36.7
    assert report["prescription"]["conductivity_measured"] == 14.15
    assert report["prescription"]["qb_measured"] == 320.0
    assert report["adequacy"]["ktv_accumulated"] == 1.24
    assert report["adequacy"]["ktv_final"] == 1.24

    # Sin datos no inventa 300, 500, 36.5 ni 13.8
    empty_report = TherapyReportGenerator.build_session_report(current_values={})
    assert empty_report["prescription"]["qb_setpoint"] == 0.0
    assert empty_report["prescription"]["qd_setpoint"] == 0.0
    assert empty_report["prescription"]["temp_setpoint"] == 0.0
    assert empty_report["prescription"]["conductivity_setpoint"] == 0.0
    assert empty_report["prescription"]["sodium"] == "—"


def test_art_gauge_scale_and_limits_and_waveform_legend(qapp):
    from PySide6.QtWidgets import QDialog, QGridLayout
    from gui.shell.side_indicators import SideIndicators
    from gui.therapy.dialysis_screenV2 import PressureWaveformWidget

    # Waveform pinta sin errores sin panel numérico derecho
    plot = PressureWaveformWidget()
    plot.resize(600, 300)
    plot.add_values(-50.0, 80.0)
    plot.add_values(-60.0, 90.0)
    plot.repaint()

    win = QWidget()
    win.main_layout = QGridLayout(win)
    win.show_warning_message = MagicMock()
    side = SideIndicators(win)

    art = win.arterial_pressure_gauge
    ven = win.venous_pressure_gauge
    assert art.min_val == -300
    assert art.max_val == 400
    assert art.allow_limits_touch is True
    assert art.limit_low is None
    assert art.limit_high is None
    assert ven.allow_limits_touch is False

    # Lectura 0 -> porcentajes deshabilitados; editar superior e inferior con numpad en la misma ventana
    from gui.components.ui_components import ClickableLineEdit

    art.setValue(0.0)

    def fake_zero_invalid_then_valid():
        dlgs = [d for d in win.findChildren(QDialog) if "Límites ART" in d.windowTitle()]
        dlg = dlgs[-1]
        pct_btns = [b for b in dlg.findChildren(QPushButton) if "%" in b.text()]
        assert len(pct_btns) == 3
        assert all(not b.isEnabled() for b in pct_btns)
        edits = dlg.findChildren(ClickableLineEdit)
        assert len(edits) == 2
        high_edit, low_edit = edits[0], edits[1]

        with patch("gui.components.numpad_modal.NumpadDialog") as MockNumpad:
            d1 = MagicMock()
            d1.exec.return_value = 1
            d1.get_value.return_value = -50
            d2 = MagicMock()
            d2.exec.return_value = 1
            d2.get_value.return_value = -50
            MockNumpad.side_effect = [d1, d2]
            high_edit.clicked.emit()
            low_edit.clicked.emit()

        btn_accept = [b for b in dlg.findChildren(QPushButton) if b.text() == "Aceptar"][0]
        btn_accept.click()
        # No cierra ni guarda cuando superior <= inferior
        win.show_warning_message.assert_called_once()
        assert art.limit_low is None
        assert art.limit_high is None

        # Ahora con superior > inferior: 40 y -260
        with patch("gui.components.numpad_modal.NumpadDialog") as MockNumpad:
            d1 = MagicMock()
            d1.exec.return_value = 1
            d1.get_value.return_value = 40
            d2 = MagicMock()
            d2.exec.return_value = 1
            d2.get_value.return_value = -260
            MockNumpad.side_effect = [d1, d2]
            high_edit.clicked.emit()
            low_edit.clicked.emit()

        btn_accept.click()
        return QDialog.Accepted

    with patch.object(QDialog, "exec", side_effect=fake_zero_invalid_then_valid):
        art._on_gauge_tapped()
    assert art.limit_high == 40.0
    assert art.limit_low == -260.0
    art.resize(180, 451)
    art.repaint()

    # Con lectura != 0, ±10% calcula dentro de la ventana sin cerrarla y Cancelar conserva lo previo
    art.setValue(-100.0)

    def fake_pct_cancel():
        dlgs = [d for d in win.findChildren(QDialog) if "Límites ART" in d.windowTitle()]
        dlg = dlgs[-1]
        edits = dlg.findChildren(ClickableLineEdit)
        high_edit, low_edit = edits[0], edits[1]
        btn10 = [b for b in dlg.findChildren(QPushButton) if b.text() == "±10 %"][0]
        btn10.click()
        assert high_edit.text() == "-90"
        assert low_edit.text() == "-110"
        minus_btns = [b for b in dlg.findChildren(QPushButton) if b.text() == "−"]
        plus_btns = [b for b in dlg.findChildren(QPushButton) if b.text() == "+"]
        assert len(minus_btns) == 2
        assert len(plus_btns) == 2
        plus_btns[0].click()   # superior: -90 + 10 = -80
        minus_btns[1].click()  # inferior: -110 - 10 = -120
        assert high_edit.text() == "-80"
        assert low_edit.text() == "-120"
        btn_cancel = [b for b in dlg.findChildren(QPushButton) if b.text() == "Cancelar"][0]
        btn_cancel.click()
        return QDialog.Rejected

    with patch.object(QDialog, "exec", side_effect=fake_pct_cancel):
        art._on_gauge_tapped()
    assert art.limit_high == 40.0
    assert art.limit_low == -260.0

    # Aceptar con ±10% guarda -110..-90 y no se recalcula al cambiar la presión
    def fake_pct_accept():
        dlgs = [d for d in win.findChildren(QDialog) if "Límites ART" in d.windowTitle()]
        dlg = dlgs[-1]
        btn10 = [b for b in dlg.findChildren(QPushButton) if b.text() == "±10 %"][0]
        btn10.click()
        btn_accept = [b for b in dlg.findChildren(QPushButton) if b.text() == "Aceptar"][0]
        btn_accept.click()
        return QDialog.Accepted

    with patch.object(QDialog, "exec", side_effect=fake_pct_accept):
        art._on_gauge_tapped()
    assert art.limit_low == -110.0
    assert art.limit_high == -90.0

    art.setValue(-200.0)
    assert art.limit_low == -110.0
    assert art.limit_high == -90.0


def test_art_gauge_syncs_with_alarm_config_manager_and_screen(qapp):
    from PySide6.QtWidgets import QDialog, QGridLayout, QLineEdit
    from gui.configuration.alarm_screen_config import AlarmScreenConfig
    from gui.shell.side_indicators import SideIndicators

    limits_store = {
        "bloodArteryPressureData": (-120.0, 60.0),
        "bloodVenousPressureData": (-20.0, 250.0),
        "CALC_PTM": (-50.0, 300.0),
        "dialyLineWaterPresData": (0.5, 2.5),
        "dialyConductivityAlarm": (13.0, 15.0),
    }

    cfg_mgr = MagicMock()
    cfg_mgr.get_limits.side_effect = lambda tag: limits_store[tag]
    cfg_mgr.set_limits.side_effect = lambda tag, lo, hi: limits_store.__setitem__(tag, (lo, hi))
    cfg_mgr.get_parameter_name.side_effect = lambda tag: tag
    cfg_mgr.get_severity.return_value = "Critica"
    cfg_mgr.get_default_severity_from_variables_map.return_value = "Critica"
    cfg_mgr.get_default_limits_from_variables_map.return_value = (-100.0, 80.0)

    win = QWidget()
    win.main_layout = QGridLayout(win)
    win.config_manager = cfg_mgr
    win._emit_pressure_alarm_limits = MagicMock()
    win.show_warning_message = MagicMock()

    # Al abrir, la barra ART dibuja los límites guardados de bloodArteryPressureData
    SideIndicators(win)
    art = win.arterial_pressure_gauge
    assert art.limit_low == -120.0
    assert art.limit_high == 60.0

    # Mock de alarm_config_limits_screen con fila bloodArteryPressureData
    alarm_scr = MagicMock(spec=AlarmScreenConfig)
    min_edit = QLineEdit("-120.0")
    max_edit = QLineEdit("60.0")
    alarm_scr.inputs = {"bloodArteryPressureData": {"min": min_edit, "max": max_edit}}
    win.alarm_config_limits_screen = alarm_scr

    # Al aceptar en la barra ART: guarda, emite _emit_pressure_alarm_limits y actualiza casillas
    art.setValue(-100.0)

    def fake_pct_accept():
        dlgs = [d for d in win.findChildren(QDialog) if "Límites ART" in d.windowTitle()]
        dlg = dlgs[-1]
        btn20 = [b for b in dlg.findChildren(QPushButton) if b.text() == "±20 %"][0]
        btn20.click()
        btn_accept = [b for b in dlg.findChildren(QPushButton) if b.text() == "Aceptar"][0]
        btn_accept.click()
        return QDialog.Accepted

    with patch.object(QDialog, "exec", side_effect=fake_pct_accept):
        art._on_gauge_tapped()

    cfg_mgr.set_limits.assert_called_with("bloodArteryPressureData", -120.0, -80.0)
    cfg_mgr.save_config.assert_called_once()
    win._emit_pressure_alarm_limits.assert_called_once_with(
        -120.0, -80.0, -20.0, 250.0, -50.0, 300.0, 0.5, 2.5, 13.0, 15.0
    )
    assert min_edit.text() == "-120.0"
    assert max_edit.text() == "-80.0"

    # Al guardar desde AlarmScreenConfig, la barra ART relee el tag y mueve sus rayas
    real_alarm_scr = AlarmScreenConfig(
        write_setpoint_callback=win._emit_pressure_alarm_limits,
        config_manager=cfg_mgr,
        parent=win,
    )
    limits_store["bloodArteryPressureData"] = (-200.0, 100.0)
    real_alarm_scr.inputs["bloodArteryPressureData"]["min"].setText("-200.0")
    real_alarm_scr.inputs["bloodArteryPressureData"]["max"].setText("100.0")
    real_alarm_scr.save_configuration()
    assert art.limit_low == -200.0
    assert art.limit_high == 100.0


def test_alarm_config_back_preserves_dialysis_origin(qapp):
    from PySide6.QtWidgets import QStackedWidget
    from gui.configuration.alarm_screen_config import AlarmScreenConfig

    win = QWidget()
    stack = QStackedWidget()
    dialysis = QWidget()
    main_scr = QWidget()
    cleaning = QWidget()
    alarms_scr = QWidget()

    cfg_mgr = MagicMock()
    cfg_mgr.get_limits.return_value = (-100.0, 200.0)
    cfg_mgr.get_severity.return_value = "Critica"
    cfg_mgr.get_parameter_name.side_effect = lambda tag: tag

    win.screen_stack = stack
    win.dialysis_screen = dialysis
    win._main_screen = main_scr
    win.cleaning_screen = cleaning
    win.alarms_screen = alarms_scr
    win.left_content = QWidget()
    win.right_content = QWidget()

    shell = MainShell(win)
    win.show_alarms_screen = shell.show_alarms_screen
    win.show_dialysis_screen = shell.show_dialysis_screen
    win.return_from_alarms_screen = shell.return_from_alarms_screen

    alarm_cfg = AlarmScreenConfig(
        write_setpoint_callback=MagicMock(),
        config_manager=cfg_mgr,
        parent=win,
    )
    win.alarm_config_limits_screen = alarm_cfg

    stack.addWidget(dialysis)
    stack.addWidget(alarms_scr)
    stack.addWidget(alarm_cfg)
    stack.setCurrentWidget(dialysis)

    # Diálisis -> Registro de alarmas -> Configuración de alarmas
    shell.show_alarms_screen()
    assert stack.currentWidget() is alarms_scr
    assert shell._alarms_origin_screen is dialysis

    shell.show_alarm_config_limits_screen()
    assert stack.currentWidget() is alarm_cfg

    # Regresar desde Configuración de alarmas vuelve al registro sin guardar
    assert alarm_cfg.btn_back.text() == "Regresar"
    assert alarm_cfg.btn_back.width() == 220
    assert alarm_cfg.btn_back.height() == 60
    alarm_cfg.btn_back.click()
    cfg_mgr.save_config.assert_not_called()
    assert stack.currentWidget() is alarms_scr
    assert shell._alarms_origin_screen is dialysis

    # Regresar del registro vuelve a diálisis
    shell.return_from_alarms_screen()
    assert stack.currentWidget() is dialysis
