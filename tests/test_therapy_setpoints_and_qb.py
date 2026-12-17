import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from unittest.mock import MagicMock, patch

from PySide6.QtWidgets import QApplication, QWidget

from gui.therapy.dialysis_screenV2 import DialysisScreen


def _ensure_qapp():
    return QApplication.instance() or QApplication([])


def _make_screen(initial=None):
    _ensure_qapp()
    parent = QWidget()
    parent.current_values = dict(initial or {})
    parent.show_warning_message = MagicMock()
    ds = DialysisScreen(parent=parent, values_dict=parent.current_values)
    setpoints = []
    booleans = []
    ds.request_setpoint_change.connect(lambda tag, val: setpoints.append((tag, val)))
    ds.request_boolean_change.connect(lambda tag, val: booleans.append((tag, val)))
    ds.update_values(parent.current_values)
    return ds, parent, setpoints, booleans


def test_qb_displays_setpoint_separate_from_actual_flow():
    ds, parent, _, booleans = _make_screen(
        {"bloodFlowControlSetPoint": 250.0, "bloodFlowVariableData": 180.0}
    )
    assert ds.bfr_value.text() == "180"
    assert "250 mL/min" in ds.bfr_actual_label.text()
    assert booleans == []

    # Con bomba apagada (flujo medido 0), el grande es 0 y el configurado se conserva
    parent.current_values["bloodFlowVariableData"] = 0.0
    ds.update_values(parent.current_values)
    assert ds.bfr_value.text() == "0"
    assert "250 mL/min" in ds.bfr_actual_label.text()


def test_qb_step_bounds_and_single_stop_on_zero_transition():
    ds, parent, setpoints, booleans = _make_screen({"bloodFlowControlSetPoint": 50.0})

    # 50 -> 0 via -50 sends setpoint 0 and boolean stop once
    ds._step_blood_flow(-50.0)
    assert parent.current_values["bloodFlowControlSetPoint"] == 0.0
    assert "0 mL/min" in ds.bfr_actual_label.text()
    assert setpoints == [("bloodFlowControlSetPoint", 0.0)]
    assert booleans == [("bloodPumpStartButton", False), ("bloodPumpStopButton", True)]

    # Another -50 at 0 does nothing
    setpoints.clear()
    booleans.clear()
    ds._step_blood_flow(-50.0)
    assert setpoints == []
    assert booleans == []

    # 0 -> 50 does NOT send bloodPumpStartButton=True or bloodPumpStopButton=False
    ds._step_blood_flow(50.0)
    assert setpoints == [("bloodFlowControlSetPoint", 50.0)]
    assert booleans == []

    # Clamp at 600
    parent.current_values["bloodFlowControlSetPoint"] = 580.0
    setpoints.clear()
    ds._step_blood_flow(50.0)
    assert setpoints == [("bloodFlowControlSetPoint", 600.0)]
    setpoints.clear()
    ds._step_blood_flow(50.0)
    assert setpoints == []


def test_qb_toggle_button_writes_start_and_stop():
    ds, _, _, booleans = _make_screen(
        {"bloodPumpStartButton": 0, "bloodPumpStopButton": 1}
    )
    ds._on_blood_pump_toggle_clicked()
    assert booleans == [
        ("bloodPumpStartButton", True),
        ("bloodPumpStopButton", False),
    ]

    booleans.clear()
    ds.update_values({"bloodPumpStartButton": 1, "bloodPumpStopButton": 0})
    ds._on_blood_pump_toggle_clicked()
    assert booleans == [
        ("bloodPumpStopButton", True),
        ("bloodPumpStartButton", False),
    ]


def test_qb_numpad_rejects_out_of_range():
    ds, parent, setpoints, booleans = _make_screen({"bloodFlowControlSetPoint": 200.0})

    for bad_val in (-10.0, 650.0):
        parent.show_warning_message.reset_mock()
        with patch("gui.therapy.dialysis_screenV2.NumpadDialog") as MockNumpad:
            MockNumpad.return_value.exec.return_value = True
            MockNumpad.return_value.get_value.return_value = bad_val
            ds._open_blood_flow_numpad()
        assert setpoints == []
        assert booleans == []
        assert parent.current_values["bloodFlowControlSetPoint"] == 200.0
        parent.show_warning_message.assert_called_once()


def test_other_therapy_setpoint_ranges_enforced():
    ds, parent, setpoints, _ = _make_screen(
        {
            "dialyTempControlSetPoint": 37.0,
            "dialyCondControlSetPoint": 14.0,
            "balanceChamberSetTiming": 3.55,
            "ultraFilterPumpSpeed": 1.0,
            "heparineTherapyHours": 3.0,
            "heparineTherapyMinutes": 0.0,
        }
    )

    # Temperature: 35..39
    for bad in (34, 40):
        parent.show_warning_message.reset_mock()
        with patch("gui.therapy.dialysis_screenV2.NumpadDialog") as MockNumpad:
            MockNumpad.return_value.exec.return_value = True
            MockNumpad.return_value.get_value.return_value = bad
            ds._open_temperature_numpad()
        assert setpoints == []
        parent.show_warning_message.assert_called_once()

    # Conductivity: 12..16
    for bad in (11.9, 16.1):
        parent.show_warning_message.reset_mock()
        with patch("gui.therapy.dialysis_screenV2.NumpadDialog") as MockNumpad:
            MockNumpad.return_value.exec.return_value = True
            MockNumpad.return_value.get_value.return_value = bad
            ds._open_conductivity_numpad()
        assert setpoints == []
        parent.show_warning_message.assert_called_once()

    # Dialysate flow: 200..800
    for bad in (150.0, 850.0):
        parent.show_warning_message.reset_mock()
        with patch("gui.therapy.dialysis_screenV2.NumpadDialog") as MockNumpad:
            MockNumpad.return_value.exec.return_value = True
            MockNumpad.return_value.get_value.return_value = bad
            ds._open_dialysate_flow_numpad()
        assert setpoints == []
        parent.show_warning_message.assert_called_once()

    # UF rate: 0..2.00
    for bad in (-0.1, 2.1):
        parent.show_warning_message.reset_mock()
        with patch("gui.therapy.dialysis_screenV2.NumpadDialog") as MockNumpad:
            MockNumpad.return_value.exec.return_value = True
            MockNumpad.return_value.get_value.return_value = bad
            ds._open_uf_rate_numpad()
        assert setpoints == []
        parent.show_warning_message.assert_called_once()
