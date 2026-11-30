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

    window.navigation_buttons = {
        "Inicio": QPushButton("Inicio"),
        "Resumen\nTerapia": QPushButton("Resumen\nTerapia"),
        "Iniciar\nTratamiento": QPushButton("Iniciar\nTratamiento"),
        "Finalizar\nTerapia": QPushButton("Finalizar\nTerapia"),
        "Historial": QPushButton("Historial"),
    }

    shell = MainShell(window)
    window._get_current_screen_nav_text = shell._get_current_screen_nav_text
    window._highlight_active_nav_button = shell._highlight_active_nav_button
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


def test_cleaning_nav_bar_and_screen_mapping(qapp):
    window, shell = _make_shell()
    window.state.current_phase = TreatmentPhase.CLEANING
    window.screen_stack.currentWidget.return_value = window.cleaning_screen

    assert shell._get_current_screen_nav_text() == ""
    assert "Limpieza" not in window.navigation_buttons

    shell._refresh_navigation_bar()
    assert window.navigation_buttons["Historial"].isEnabled() is True
    assert window.navigation_buttons["Resumen\nTerapia"].isEnabled() is False

    with patch.object(window, "_highlight_active_nav_button") as mock_hl:
        shell.show_cleaning_screen()
        mock_hl.assert_not_called()


def test_status_label_visible_on_home_and_alarms_return_navigation(qapp):
    window, shell = _make_shell()
    window.status_label = QPushButton("RECONECTANDO")
    window.current_process_status = QPushButton("PROCESO: --")
    window.status_label.show()
    window.current_process_status.show()
    window.screen_stack.currentWidget.return_value = window._main_screen

    shell._apply_home_chrome()
    assert window.status_label.isHidden() is False
    assert window.current_process_status.isHidden() is True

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
