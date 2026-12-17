import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from types import SimpleNamespace
from unittest.mock import MagicMock

from PySide6.QtWidgets import QApplication, QPushButton, QStackedWidget, QWidget

from core.state_manager import TreatmentPhase
from gui.components.real_time_variables import RealTimeVariablesMonitor
from gui.shell.main_shell import MainShell
from gui.therapy.dialysis_screenV2 import DialysisScreen
from gui.therapy.nurse_settings_screen import NurseSettingsScreen


def _ensure_qapp():
    return QApplication.instance() or QApplication([])


def test_dialysis_screen_has_narrow_settings_card_always_enabled():
    _ensure_qapp()
    parent = QWidget()
    parent.current_values = {}
    parent.show_nurse_settings_screen = MagicMock()

    ds = DialysisScreen(parent=parent, values_dict=parent.current_values)
    assert hasattr(ds, "settings_card")
    assert hasattr(ds, "btn_nurse_settings")
    assert "Ajustes" in ds.btn_nurse_settings.text()
    assert ds.settings_card.width() == ds.side_buttons_container.width()
    assert ds.btn_nurse_settings.size() == ds.action_buttons["HEPARINA"].size()

    for phase in (
        TreatmentPhase.IDLE,
        TreatmentPhase.PREPARING,
        TreatmentPhase.READY,
        TreatmentPhase.RUNNING,
        TreatmentPhase.PAUSED,
        TreatmentPhase.CLEANING,
    ):
        ds.update_state(phase)
        assert ds.btn_nurse_settings.isEnabled()

    ds.btn_nurse_settings.click()
    parent.show_nurse_settings_screen.assert_called_once()


def test_nurse_settings_screen_has_only_variables_monitor_and_no_theme():
    _ensure_qapp()
    parent = QWidget()
    parent.show_real_time_var_screen = MagicMock()
    parent.show_dialysis_screen = MagicMock()

    screen = NurseSettingsScreen(parent=parent)
    buttons = [b.text() for b in screen.findChildren(QPushButton)]
    assert sorted(buttons) == ["Cerrar", "Monitor de variables"]
    assert not hasattr(screen, "theme_combo")

    screen.btn_variables_monitor.click()
    parent.show_real_time_var_screen.assert_called_once()

    screen.btn_close.click()
    parent.show_dialysis_screen.assert_called_once()


def test_real_time_var_returns_to_nurse_settings_when_opened_from_there():
    _ensure_qapp()
    win = QWidget()
    win.current_values = {}
    win.screen_stack = QStackedWidget()
    win.left_content = QWidget()
    win.right_content = QWidget()
    win.options_screen = QWidget()
    win.nurse_settings_screen = NurseSettingsScreen(parent=win)
    win.real_time_var = RealTimeVariablesMonitor(parent=win)
    win.screen_stack.addWidget(win.options_screen)
    win.screen_stack.addWidget(win.nurse_settings_screen)
    win.screen_stack.addWidget(win.real_time_var)

    shell = MainShell(win)
    shell.show_nurse_settings_screen()
    assert win.screen_stack.currentWidget() is win.nurse_settings_screen

    shell.show_real_time_var_screen()
    assert win.screen_stack.currentWidget() is win.real_time_var

    win.real_time_var.btn_close.click()
    assert win.screen_stack.currentWidget() is win.nurse_settings_screen

    # Desde options_screen regresa a options_screen
    win.screen_stack.setCurrentWidget(win.options_screen)
    shell.show_real_time_var_screen()
    win.real_time_var.btn_close.click()
    assert win.screen_stack.currentWidget() is win.options_screen
