import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from types import SimpleNamespace

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QFrame, QHBoxLayout, QLabel, QSizePolicy, QWidget

from gui.shell.main_shell import MainShell


def _ensure_qapp():
    return QApplication.instance() or QApplication([])


def _make_shell():
    _ensure_qapp()
    win = QWidget()
    win.serial_comm = SimpleNamespace(is_connected=True)
    win._last_priming_status = 1
    win.active_alarms = []
    win.buzzer_silenced_by_user = False
    win._alarm_flash_toggle = False
    win.status_label = QLabel()
    win.footer_bar = QFrame()
    win.footer_bar.setFixedHeight(38)
    footer_layout = QHBoxLayout(win.footer_bar)
    win.footer_notice_label = QLabel("")
    win.footer_notice_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
    win.footer_datetime_label = QLabel("17/12/2026 11:00:00")
    win.footer_datetime_label.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
    footer_layout.addWidget(win.footer_notice_label, 1)
    footer_layout.addWidget(win.footer_datetime_label, 0)
    shell = MainShell(win)
    return win, shell


def test_header_stays_alarma_and_blinks_while_footer_shows_catalog_text():
    win, shell = _make_shell()
    win.active_alarms = [("Falla suministro agua", 0.0, "rojo")]

    shell.refresh_alarms_label()
    assert win.status_label.text() == "ALARMA"
    assert win._alarm_flash_toggle is True
    assert win.footer_notice_label.text() == "AL-13 · Falta de agua de alimentación"

    shell.refresh_alarms_label()
    assert win.status_label.text() == "ALARMA"
    assert win._alarm_flash_toggle is False
    assert win.footer_notice_label.text() == "AL-13 · Falta de agua de alimentación"


def test_multiple_alarms_priority_tie_picks_most_recent_and_count():
    win, shell = _make_shell()
    win.active_alarms = [
        ("Setpoint conductividad", 0.0, "amarillo"),
        ("Falla suministro agua", 0.0, "rojo"),
        ("Detector Burbuja Aire en Sangre", 1.0, "rojo"),
    ]

    shell.refresh_alarms_label()
    # Empate en rojo: gana la más reciente (AL-01) y muestra (+2)
    assert win.footer_notice_label.text() == "AL-01 · Aire en la línea de retorno (+2)"


def test_silence_stops_header_blink_keeps_footer_and_clear_resets_footer():
    win, shell = _make_shell()
    win.active_alarms = [("Falla suministro agua", 0.0, "rojo")]
    win.buzzer_silenced_by_user = True

    shell.refresh_alarms_label()
    assert win.status_label.text() == "ALARMA"
    assert win._alarm_flash_toggle is False
    assert win.footer_notice_label.text() == "AL-13 · Falta de agua de alimentación"

    shell.refresh_alarms_label()
    assert win._alarm_flash_toggle is False

    # Al despejarse todas, vuelve solo fecha y hora
    win.active_alarms = []
    win.buzzer_silenced_by_user = False
    shell.refresh_alarms_label()
    assert win.status_label.text() == "ESTADO: OK"
    assert win.footer_notice_label.text() == ""
    assert win.footer_datetime_label.text() == "17/12/2026 11:00:00"
