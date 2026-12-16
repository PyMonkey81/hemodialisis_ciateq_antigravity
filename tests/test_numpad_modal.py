import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from gui.components.numpad_modal import NumpadDialog


def _ensure_qapp():
    return QApplication.instance() or QApplication([])


def test_numpad_replaces_initial_value_on_first_digit():
    _ensure_qapp()
    dlg = NumpadDialog(initial_value="300", title="Flujo")
    assert dlg._replace_on_first_input is True
    assert "#bfdbfe" in dlg.display.styleSheet()

    dlg._add_digit("2")
    assert dlg.display.text() == "2"
    assert dlg._replace_on_first_input is False
    assert "#bfdbfe" not in dlg.display.styleSheet()

    dlg._add_digit("5")
    assert dlg.display.text() == "25"
    assert dlg.get_value() == 25


def test_numpad_backspace_when_marked_clears_entire_field():
    _ensure_qapp()
    dlg = NumpadDialog(initial_value="300", title="Flujo")
    assert dlg._replace_on_first_input is True

    dlg._backspace()
    assert dlg.display.text() == ""
    assert dlg._replace_on_first_input is False
    assert "#bfdbfe" not in dlg.display.styleSheet()

    dlg._add_digit("7")
    dlg._add_digit("8")
    dlg._backspace()
    assert dlg.display.text() == "7"


def test_numpad_decimal_on_first_input_and_empty_initial():
    _ensure_qapp()
    dlg_empty = NumpadDialog(initial_value="", title="Vacío")
    assert dlg_empty._replace_on_first_input is False
    assert "#bfdbfe" not in dlg_empty.display.styleSheet()

    dlg = NumpadDialog(initial_value="300", title="Decimal")
    dlg._add_digit(".")
    assert dlg.display.text() == "0."
    assert dlg._replace_on_first_input is False
    dlg._add_digit(".")
    assert dlg.display.text() == "0."
    dlg._add_digit("5")
    assert dlg.display.text() == "0.5"
    assert dlg.get_value() == 0.5


def test_numpad_step_clears_replace_flag_and_accept_without_touch_keeps_value():
    _ensure_qapp()
    dlg_untouched = NumpadDialog(initial_value="300", title="Sin tocar")
    dlg_untouched.accept()
    assert dlg_untouched.get_value() == 300

    dlg_step = NumpadDialog(initial_value="300", title="Con paso", step=50)
    assert dlg_step._replace_on_first_input is True
    dlg_step.btn_step_plus.click()
    assert dlg_step.display.text() == "350"
    assert dlg_step._replace_on_first_input is False
    dlg_step._add_digit("1")
    assert dlg_step.display.text() == "3501"
