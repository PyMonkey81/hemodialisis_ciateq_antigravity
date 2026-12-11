import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from PySide6.QtWidgets import QApplication, QWidget

from core.state_manager import AppStateManager, GemmaState, TreatmentPhase
from core.variables_map import VARIABLES
from gui.therapy.dialysis_screenV2 import DialysisScreen


def _ensure_qapp():
    return QApplication.instance() or QApplication([])


def _make_dialysis_screen(status=14, air=0):
    _ensure_qapp()
    parent = QWidget()
    parent.state = AppStateManager()
    parent.state.set_gemma_state(GemmaState.F2, "Preparar")
    if status == 14:
        parent.state.set_gemma_state(GemmaState.F1, "Terapia")
    elif status == 15:
        parent.state.set_gemma_state(GemmaState.A3, "Pausa")
    parent.current_values = {
        "primingProcessStatus": status,
        "treatmentModeSelection": 0,
        "airBubbleInBloodDetected": air,
        "bloodFlowVariableData": 120.0,
    }
    parent.show_error_message = MagicMock()
    parent.show_warning_message = MagicMock()
    parent.end_therapy = MagicMock()
    parent.treatment_controller = SimpleNamespace(end_therapy=MagicMock())
    parent._is_conductivity_profile_active = lambda: False
    parent._is_uf_profile_active = lambda: False

    ds = DialysisScreen(parent=parent, values_dict=parent.current_values)
    booleans = []
    setpoints = []
    ds.request_boolean_change.connect(lambda tag, val: booleans.append((tag, val)))
    ds.request_setpoint_change.connect(lambda tag, val: setpoints.append((tag, val)))
    ds.update_values(parent.current_values)
    return ds, parent, booleans, setpoints


def test_variables_map_has_blood_return_manual_at_42():
    entry = VARIABLES[0x01][42]
    assert entry["tag"] == "bloodReturnManual"


def test_manual_return_button_enabled_only_in_14_and_15():
    ds, parent, _, _ = _make_dialysis_screen(status=1)
    btn = ds.action_buttons["REINFUNDIR"]
    assert btn.text() == "Reinfusión"
    assert not btn.isEnabled()

    for disabled_status in (1, 2, 7, 10, 11, 13, 16):
        parent.current_values["primingProcessStatus"] = disabled_status
        ds.update_values(parent.current_values)
        assert not btn.isEnabled(), f"Expected disabled at status {disabled_status}"

    for enabled_status in (14, 15):
        parent.current_values["primingProcessStatus"] = enabled_status
        ds.update_values(parent.current_values)
        assert btn.isEnabled(), f"Expected enabled at status {enabled_status}"


def test_manual_return_accept_and_stop_writes_only_blood_return_manual():
    ds, parent, booleans, setpoints = _make_dialysis_screen(status=15)
    btn = ds.action_buttons["REINFUNDIR"]

    with patch("gui.therapy.dialysis_screenV2.FloatingConfirmDialog") as MockDlg:
        MockDlg.return_value.show_confirm.return_value = True
        ds._on_manual_return_clicked()

        confirm_text = MockDlg.return_value.show_confirm.call_args.kwargs["text"]
        assert (
            confirm_text
            == "Conecte el salino a la línea arterial y vigile la línea venosa. "
            "La bomba irá hacia adelante, despacio. Usted la detiene."
        )

    assert booleans == [("bloodReturnManual", True)]
    assert setpoints == []
    assert btn.text() == "Parar bomba"
    assert not ds.manual_return_notice_label.isHidden()
    assert ds.manual_return_notice_label.text() == "Reinfusión manual. Vigile la línea venosa."
    assert ds.bfr_value.text() == "120"

    # Parar bomba escribe false y no cierra terapia
    ds._on_manual_return_clicked()
    assert booleans == [("bloodReturnManual", True), ("bloodReturnManual", False)]
    assert setpoints == []
    assert btn.text() == "Reinfusión"
    assert ds.manual_return_notice_label.isHidden()
    parent.end_therapy.assert_not_called()
    parent.treatment_controller.end_therapy.assert_not_called()


def test_manual_return_blocked_and_stopped_by_air_bubble_alarm():
    ds, parent, booleans, _ = _make_dialysis_screen(status=15, air=1)
    btn = ds.action_buttons["REINFUNDIR"]
    assert not btn.isEnabled()

    with patch("gui.therapy.dialysis_screenV2.FloatingConfirmDialog") as MockDlg:
        MockDlg.return_value.show_confirm.return_value = True
        ds._on_manual_return_clicked()

    assert booleans == []
    assert btn.text() == "Reinfusión"
    parent.show_error_message.assert_called_once()
    parent.treatment_controller.end_therapy.assert_not_called()

    # Al desaparecer el aire, vuelve a habilitarse y puede iniciar
    parent.current_values["airBubbleInBloodDetected"] = 0
    ds.update_values(parent.current_values)
    assert btn.isEnabled()

    with patch("gui.therapy.dialysis_screenV2.FloatingConfirmDialog") as MockDlg:
        MockDlg.return_value.show_confirm.return_value = True
        ds._on_manual_return_clicked()

    assert booleans == [("bloodReturnManual", True)]
    assert btn.text() == "Parar bomba"

    # Si aparece aire durante la reinfusión, fuerza parada y muestra alarma sin cerrar terapia
    parent.show_error_message.reset_mock()
    parent.current_values["airBubbleInBloodDetected"] = 1
    ds.update_values(parent.current_values)
    assert booleans == [("bloodReturnManual", True), ("bloodReturnManual", False)]
    assert btn.text() == "Reinfusión"
    assert not btn.isEnabled()
    assert ds.manual_return_notice_label.isHidden()
    parent.show_error_message.assert_called_once()
    parent.treatment_controller.end_therapy.assert_not_called()
