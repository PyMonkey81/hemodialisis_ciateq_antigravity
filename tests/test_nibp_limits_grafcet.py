"""Pruebas sin hardware para NibpLimitsGrafcet e integración con barra LED y avisos."""

from unittest.mock import MagicMock, patch
from PySide6.QtWidgets import QApplication, QWidget

from core.nibp.nibp_limits_grafcet import NibpLimitsGrafcet, NibpLimitsStep
from core.state_manager import AppStateManager, GemmaState
from gui.session.operator_alerts import OperatorAlerts
from gui.therapy.dialysis_screenV2 import DialysisScreen


DEFAULT_LIMITS = {
    "sys_min": 70,
    "sys_max": 200,
    "dia_min": 40,
    "dia_max": 130,
    "hr_min": 50,
    "hr_max": 140,
}


def test_nibp_limits_grafcet_transitions_and_alarm_flow():
    triggered = []
    cleared = []
    grafcet = NibpLimitsGrafcet(
        on_alarm_triggered=lambda txt: triggered.append(txt),
        on_alarm_cleared=lambda: cleared.append(True),
        limits_loader=lambda: dict(DEFAULT_LIMITS),
    )

    assert grafcet.step == NibpLimitsStep.S0_REPOSO
    assert grafcet.alarm_active is False

    # Al entrar a F1 sin toma previa -> S1_ARMADO
    grafcet.on_gemma_state_changed(GemmaState.F1)
    assert grafcet.step == NibpLimitsStep.S1_ARMADO

    # 118/56/60 con límites de arranque -> S2_EN_RANGO, sin alarma
    grafcet.on_measurement(118, 56, 80, 60)
    assert grafcet.step == NibpLimitsStep.S2_EN_RANGO
    assert grafcet.alarm_active is False
    assert triggered == []

    # Sistólica 210 -> entra a S3_ALARMA y texto dice Sistólica
    grafcet.on_measurement(210, 80, 120, 75)
    assert grafcet.step == NibpLimitsStep.S3_ALARMA
    assert grafcet.alarm_active is True
    assert len(triggered) == 1
    assert "Sistólica 210 mmHg fuera de 70–200." in triggered[0]
    assert "Diastólica" not in triggered[0]
    assert "Ritmo" not in triggered[0]

    # Error del módulo o toma negativa no cambia paso ni apaga alarma
    grafcet.on_module_error()
    grafcet.on_measurement(-1, -1, -1, -1)
    assert grafcet.step == NibpLimitsStep.S3_ALARMA
    assert grafcet.alarm_active is True

    # Misma falla repetida (solo sys) no reabre aviso
    grafcet.on_measurement(215, 80, 120, 75)
    assert len(triggered) == 1

    # Si cambia qué parámetro falló (sys + hr), vuelve a mostrar aviso
    grafcet.on_measurement(210, 80, 120, 45)
    assert len(triggered) == 2
    assert triggered[1] == "Sistólica 210 mmHg fuera de 70–200. Ritmo 45 lpm fuera de 50–140."

    # Siguiente toma dentro de límites -> S2_EN_RANGO y apaga alarma
    grafcet.on_measurement(120, 75, 90, 70)
    assert grafcet.step == NibpLimitsStep.S2_EN_RANGO
    assert grafcet.alarm_active is False
    assert len(cleared) == 1


def test_nibp_limits_grafcet_a3_retains_step_and_a1_a2_clear_without_set_gemma_state():
    cleared = []
    grafcet = NibpLimitsGrafcet(
        on_alarm_cleared=lambda: cleared.append(True),
        limits_loader=lambda: dict(DEFAULT_LIMITS),
    )

    with patch.object(AppStateManager, "set_gemma_state") as mock_set_gemma:
        grafcet.on_gemma_state_changed(GemmaState.D3)
        assert grafcet.step == NibpLimitsStep.S1_ARMADO

        grafcet.on_measurement(210, 80, 120, 75)
        assert grafcet.step == NibpLimitsStep.S3_ALARMA
        assert grafcet.alarm_active is True

        # A3 retiene el paso anterior (S3) y no evalúa en S4
        grafcet.on_gemma_state_changed(GemmaState.A3)
        assert grafcet.step == NibpLimitsStep.S4_RETENIDO
        grafcet.on_measurement(118, 56, 80, 60)
        assert grafcet.step == NibpLimitsStep.S4_RETENIDO
        assert grafcet.alarm_active is True

        # Al volver a F1 recupera S3 sin reevaluar toma vieja
        grafcet.on_gemma_state_changed(GemmaState.F1)
        assert grafcet.step == NibpLimitsStep.S3_ALARMA
        assert grafcet.alarm_active is True

        # A1 o A2 regresan a S0 y quitan alarma
        grafcet.on_gemma_state_changed(GemmaState.A2)
        assert grafcet.step == NibpLimitsStep.S0_REPOSO
        assert grafcet.alarm_active is False
        assert len(cleared) == 1

        grafcet.on_gemma_state_changed(GemmaState.F1)
        grafcet.on_measurement(210, 80, 120, 75)
        grafcet.on_gemma_state_changed(GemmaState.A1)
        assert grafcet.step == NibpLimitsStep.S0_REPOSO
        assert grafcet.alarm_active is False

        mock_set_gemma.assert_not_called()


def test_nibp_red_alarm_led_priority_and_silence_keeps_red_light():
    QApplication.instance() or QApplication([])

    class DummyLedBar:
        CMD_RED_SOLID = b"r"
        CMD_YELLOW_SOLID = b"y"
        CMD_YELLOW_FLASH = b"e"
        CMD_GREEN_SOLID = b"g"
        CMD_CYAN_SOLID = b"c"

        def __init__(self):
            self.sent = []

        def send_state(self, cmd, silence_buzzer=False):
            self.sent.append((cmd, silence_buzzer))

    win = QWidget()
    win.led_bar = DummyLedBar()
    win.active_alarms = []
    win.buzzer_silenced_by_user = False
    win.serial_comm = MagicMock()
    win.serial_comm.is_connected = True
    win._pause_yellow_active = True
    win._operator_alert_active = False

    alerts = OperatorAlerts(win)
    win.update_led_bar_state = alerts.update_led_bar_state

    grafcet = NibpLimitsGrafcet(
        on_alarm_triggered=alerts.show_nibp_limit_alarm,
        on_alarm_cleared=alerts.update_led_bar_state,
        limits_loader=lambda: dict(DEFAULT_LIMITS),
    )
    win.nibp_limits_grafcet = grafcet

    grafcet.on_gemma_state_changed(GemmaState.F1)
    with patch("gui.session.operator_alerts.FloatingConfirmDialog") as MockDlg:
        MockDlg.return_value.show_confirm.return_value = True
        grafcet.on_measurement(210, 80, 120, 75)

    # Al abrir S3: luz roja fija con buzzer activo (silence_buzzer=False), ganando sobre pausa amarilla
    assert win.led_bar.sent[0] == (b"r", False)
    # Al pulsar Aceptar: luz roja sigue fija con silence_buzzer=True (CMD_SILENCE), no quita S3
    assert win.led_bar.sent[-1] == (b"r", True)
    assert grafcet.step == NibpLimitsStep.S3_ALARMA
    assert grafcet.alarm_active is True

    # Botón SILENCIAR ALARMA de DialysisScreen también silencia sin quitar la alarma
    grafcet.buzzer_silenced = False
    ds = DialysisScreen(parent=win)
    ds.silence_alarms()
    assert grafcet.buzzer_silenced is True
    assert grafcet.alarm_active is True
    assert win.led_bar.sent[-1] == (b"r", True)

    # Al entrar toma válida (S2), apaga alarma roja y vuelve a amarillo de pausa (si sigue en pausa)
    grafcet.on_measurement(118, 56, 80, 60)
    assert grafcet.alarm_active is False
    assert win.led_bar.sent[-1] == (b"y", True)
