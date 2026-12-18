# tests/test_operator_messages.py
"""
Tests para el catálogo de avisos de operador (core/operator_messages.py)
"""

import json
import logging
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

from core.operator_messages import modo_de, resolver
from core.state_manager import TreatmentPhase

logger = logging.getLogger(__name__)


class TestModoDeConversion:
    """Tests para la función modo_de()"""
    
    def test_idle_es_espera(self):
        """IDLE mapea a ESPERA"""
        assert modo_de(TreatmentPhase.IDLE) == "ESPERA"
    
    def test_preparing_es_terapia(self):
        """PREPARING mapea a TERAPIA"""
        assert modo_de(TreatmentPhase.PREPARING) == "TERAPIA"
    
    def test_ready_es_terapia(self):
        """READY mapea a TERAPIA"""
        assert modo_de(TreatmentPhase.READY) == "TERAPIA"
    
    def test_running_es_terapia(self):
        """RUNNING mapea a TERAPIA"""
        assert modo_de(TreatmentPhase.RUNNING) == "TERAPIA"
    
    def test_paused_es_terapia(self):
        """PAUSED mapea a TERAPIA"""
        assert modo_de(TreatmentPhase.PAUSED) == "TERAPIA"
    
    def test_finishing_es_terapia(self):
        """FINISHING mapea a TERAPIA"""
        assert modo_de(TreatmentPhase.FINISHING) == "TERAPIA"
    
    def test_cleaning_es_limpieza(self):
        """CLEANING mapea a LIMPIEZA"""
        assert modo_de(TreatmentPhase.CLEANING) == "LIMPIEZA"
    
    def test_error_es_fallo(self):
        """ERROR mapea a FALLO"""
        assert modo_de(TreatmentPhase.ERROR) == "FALLO"


class TestResolverAvisosConLog:
    """Tests para resolver() con escritura a archivo temporal"""
    
    def test_hep_tiempo_limitado_en_running_arma_texto(self, tmp_path, monkeypatch):
        """HEP_TIEMPO_LIMITADO en RUNNING arma el texto correctamente"""
        # Redirigir logs al directorio temporal
        monkeypatch.chdir(tmp_path)
        (tmp_path / "logs").mkdir(exist_ok=True)
        
        resultado = resolver(
            "HEP_TIEMPO_LIMITADO",
            TreatmentPhase.RUNNING,
            horas=2,
            minutos=30
        )
        
        assert resultado is not None
        assert resultado["clave"] == "HEP_TIEMPO_LIMITADO"
        assert "2:30" in resultado["texto"] or "02:30" in resultado["texto"]
        assert resultado["nivel"] == "warning"
        assert resultado["modo"] == "TERAPIA"
        assert resultado["duracion"] == "hasta_aceptar"
    
    def test_hep_tiempo_limitado_en_cleaning_regresa_none(self, tmp_path, monkeypatch):
        """HEP_TIEMPO_LIMITADO en CLEANING regresa None y no escribe log"""
        monkeypatch.chdir(tmp_path)
        (tmp_path / "logs").mkdir(exist_ok=True)
        
        resultado = resolver(
            "HEP_TIEMPO_LIMITADO",
            TreatmentPhase.CLEANING,
            horas=2,
            minutos=30
        )
        
        assert resultado is None
        # Verificar que no se escribió en el archivo de log
        log_file = tmp_path / "logs" / "mensajes_sesion.jsonl"
        assert not log_file.exists()
    
    def test_hep_paro_auto_en_cleaning_es_none(self, tmp_path, monkeypatch):
        """HEP_PARO_AUTO en CLEANING es None"""
        monkeypatch.chdir(tmp_path)
        (tmp_path / "logs").mkdir(exist_ok=True)
        
        resultado = resolver(
            "HEP_PARO_AUTO",
            TreatmentPhase.CLEANING
        )
        
        assert resultado is None
    
    def test_hep_paro_auto_en_running_regresa_texto(self, tmp_path, monkeypatch):
        """HEP_PARO_AUTO en RUNNING regresa texto"""
        monkeypatch.chdir(tmp_path)
        (tmp_path / "logs").mkdir(exist_ok=True)
        
        resultado = resolver(
            "HEP_PARO_AUTO",
            TreatmentPhase.RUNNING
        )
        
        assert resultado is not None
        assert resultado["clave"] == "HEP_PARO_AUTO"
        assert "temporizador" in resultado["texto"]
        assert resultado["nivel"] == "warning"
        assert resultado["modo"] == "TERAPIA"
    
    def test_cierre_abrupto_limpieza_en_cleaning_regresa_texto(self, tmp_path, monkeypatch):
        """CIERRE_ABRUPTO_LIMPIEZA en CLEANING regresa texto"""
        monkeypatch.chdir(tmp_path)
        (tmp_path / "logs").mkdir(exist_ok=True)
        
        resultado = resolver(
            "CIERRE_ABRUPTO_LIMPIEZA",
            TreatmentPhase.CLEANING
        )
        
        assert resultado is not None
        assert resultado["clave"] == "CIERRE_ABRUPTO_LIMPIEZA"
        assert "Limpieza detenida" in resultado["texto"]
        assert resultado["nivel"] == "warning"
        assert resultado["modo"] == "LIMPIEZA"
    
    def test_cierre_abrupto_limpieza_en_running_es_none(self, tmp_path, monkeypatch):
        """CIERRE_ABRUPTO_LIMPIEZA en RUNNING es None"""
        monkeypatch.chdir(tmp_path)
        (tmp_path / "logs").mkdir(exist_ok=True)
        
        resultado = resolver(
            "CIERRE_ABRUPTO_LIMPIEZA",
            TreatmentPhase.RUNNING
        )
        
        assert resultado is None
    
    def test_clave_inventada_es_none(self, tmp_path, monkeypatch):
        """Clave inventada regresa None"""
        monkeypatch.chdir(tmp_path)
        (tmp_path / "logs").mkdir(exist_ok=True)
        
        resultado = resolver(
            "CLAVE_INEXISTENTE",
            TreatmentPhase.RUNNING
        )
        
        assert resultado is None


class TestLogDeAvisos:
    """Tests para la escritura de logs de avisos"""
    
    def test_aviso_permitido_agrega_linea_a_archivo_temporal(self, tmp_path, monkeypatch):
        """Un aviso permitido agrega una línea a un archivo temporal"""
        monkeypatch.chdir(tmp_path)
        (tmp_path / "logs").mkdir(exist_ok=True)
        
        resolver(
            "HEP_PARO_AUTO",
            TreatmentPhase.RUNNING
        )
        
        log_file = tmp_path / "logs" / "mensajes_sesion.jsonl"
        assert log_file.exists()
        
        # Leer y verificar contenido
        with open(log_file, "r", encoding="utf-8") as f:
            lines = f.readlines()
        
        assert len(lines) > 0
        # Parsear como JSON
        mensaje = json.loads(lines[0])
        assert mensaje["clave"] == "HEP_PARO_AUTO"
        assert mensaje["nivel"] == "warning"
        assert mensaje["modo"] == "TERAPIA"
        assert "timestamp" in mensaje
    
    def test_no_escribe_si_resultado_es_none(self, tmp_path, monkeypatch):
        """No escribe si resolver retorna None"""
        monkeypatch.chdir(tmp_path)
        (tmp_path / "logs").mkdir(exist_ok=True)
        
        # Intentar resolver un aviso no permitido
        resolver(
            "HEP_TIEMPO_LIMITADO",
            TreatmentPhase.CLEANING
        )
        
        log_file = tmp_path / "logs" / "mensajes_sesion.jsonl"
        # El archivo no debe existir o estar vacío
        if log_file.exists():
            with open(log_file, "r", encoding="utf-8") as f:
                content = f.read()
            assert content.strip() == ""
    
    def test_no_usa_alarm_history(self, tmp_path, monkeypatch):
        """El log de avisos no va a alarm_history.json"""
        monkeypatch.chdir(tmp_path)
        config_dir = tmp_path / "config"
        config_dir.mkdir(exist_ok=True)
        logs_dir = tmp_path / "logs"
        logs_dir.mkdir(exist_ok=True)
        
        # Crear un archivo alarm_history.json para verificar que no se toca
        alarm_history_path = config_dir / "alarm_history.json"
        alarm_history_path.write_text("[]")
        
        resolver(
            "HEP_PARO_AUTO",
            TreatmentPhase.RUNNING
        )
        
        # Verificar que alarm_history.json no fue modificado
        with open(alarm_history_path, "r") as f:
            content = f.read()
        assert content == "[]"


class TestFormacionDeTextos:
    """Tests para la formación correcta de textos"""
    
    def test_hep_tiempo_limitado_formatea_horas_minutos(self, tmp_path, monkeypatch):
        """HEP_TIEMPO_LIMITADO formatea correctamente horas y minutos"""
        monkeypatch.chdir(tmp_path)
        (tmp_path / "logs").mkdir(exist_ok=True)
        
        resultado = resolver(
            "HEP_TIEMPO_LIMITADO",
            TreatmentPhase.IDLE,
            horas=1,
            minutos=15
        )
        
        assert resultado is not None
        # Debe tener el formato 01:15 o 1:15
        assert ("1:15" in resultado["texto"]) or ("01:15" in resultado["texto"])
        assert "No se infunde durante los últimos 30 minutos" in resultado["texto"]
    
    def test_cierre_abrupto_terapia_tiene_texto_completo(self, tmp_path, monkeypatch):
        """CIERRE_ABRUPTO_TERAPIA tiene texto completo"""
        monkeypatch.chdir(tmp_path)
        (tmp_path / "logs").mkdir(exist_ok=True)
        
        resultado = resolver(
            "CIERRE_ABRUPTO_TERAPIA",
            TreatmentPhase.RUNNING
        )
        
        assert resultado is not None
        assert "Cierre abrupto detectado" in resultado["texto"]
        assert "Tratamiento detenido por seguridad" in resultado["texto"]


def test_operator_alerts_solid_yellow_priority_and_ack_dialog():
    from unittest.mock import MagicMock, patch
    from PySide6.QtWidgets import QApplication, QWidget
    from gui.session.operator_alerts import OperatorAlerts

    app = QApplication.instance() or QApplication([])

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
    win._pause_yellow_active = False
    win._operator_alert_active = False
    win._operator_alert_cmd = None
    alerts = OperatorAlerts(win)
    win.update_led_bar_state = alerts.update_led_bar_state

    # 1. Alarma roja tiene prioridad sobre pausa y aviso
    win.active_alarms = [("a1", "Crit", "rojo")]
    win._pause_yellow_active = True
    win._operator_alert_active = True
    alerts.update_led_bar_state()
    assert win.led_bar.sent[-1] == (b"r", False)

    # 2. Pausa tiene prioridad sobre aviso abierto (amarillo fijo, sin parpadeo)
    win.active_alarms = []
    alerts.update_led_bar_state()
    assert win.led_bar.sent[-1] == (b"y", True)

    # 3. Aviso abierto sin pausa usa amarillo fijo CMD_YELLOW_SOLID
    win._pause_yellow_active = False
    win._operator_alert_active = False
    win.led_bar.sent.clear()
    with patch("gui.session.operator_alerts.QTimer.singleShot") as mock_timer, \
         patch("gui.session.operator_alerts.FloatingConfirmDialog") as MockDlg:
        MockDlg.return_value.show_confirm.return_value = True
        alerts.show_ack_alert("Faltan datos")
        # Pitido inicial con CMD_YELLOW_SOLID y silence_buzzer=False
        assert win.led_bar.sent[0] == (b"y", False)
        # Timer de silencio a 400 ms
        assert mock_timer.call_args.args[0] == 400
        # Al aceptar, regresa a verde (sin pausa ni alarmas)
        assert win.led_bar.sent[-1] == (b"g", False)
        assert win._operator_alert_active is False


def test_pause_confirmation_only_in_running_and_no_heparin_duplicate_toast():
    from unittest.mock import MagicMock, patch
    from PySide6.QtWidgets import QApplication, QWidget
    from gui.therapy.treatment_start import TreatmentStart
    from gui.therapy.heparin_config_screenV2 import HeparinConfigScreen

    QApplication.instance() or QApplication([])

    win = MagicMock()
    win.state.current_phase = TreatmentPhase.RUNNING
    win.treatment_controller.pause_treatment.return_value = True
    ts = TreatmentStart(win)

    with patch("gui.therapy.treatment_start.FloatingConfirmDialog") as MockDlg:
        MockDlg.return_value.show_confirm.return_value = False
        ts.pause_treatment()
        MockDlg.return_value.show_confirm.assert_called_once()
        win.treatment_controller.pause_treatment.assert_not_called()

        MockDlg.return_value.show_confirm.return_value = True
        ts.pause_treatment()
        win.treatment_controller.pause_treatment.assert_called_once()

    # HeparinConfigScreen._coerce_heparin_auto_stop_time no emite show_warning_message duplicado
    parent = QWidget()
    parent.show_warning_message = MagicMock()
    parent.current_values = {"heparineTherapyHours": 3.0, "heparineTherapyMinutes": 0.0}
    hep = HeparinConfigScreen(parent=parent, values_dict=parent.current_values)
    h, m = hep._coerce_heparin_auto_stop_time(3, 0)
    assert (h, m) == (2, 30)
    parent.show_warning_message.assert_not_called()


def test_hep_tiempo_limitado_ack_button_parent_and_release_loop():
    from types import SimpleNamespace
    from unittest.mock import patch
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication, QWidget
    from core.operator_messages import CATALOG
    from gui.components.floating_confirm import FloatingConfirmDialog
    from gui.session.operator_alerts import OperatorAlerts

    app = QApplication.instance() or QApplication([])

    entry = CATALOG["HEP_TIEMPO_LIMITADO"]
    assert entry["duration"] == "hasta_aceptar"
    assert entry["presentation"] == "ack_button"
    assert entry["light"] == "yellow"
    assert entry["sound"] == "beep_short"
    assert entry["timeout_ms"] == 0

    main_win = QWidget()
    main_win.state = SimpleNamespace(current_phase=TreatmentPhase.RUNNING)
    main_win.active_alarms = []
    main_win.led_bar = None
    main_win._operator_alert_active = False
    main_win._operator_alert_cmd = None
    main_win._ack_dialog_open = False
    main_win.update_led_bar_state = lambda: None

    alerts = OperatorAlerts(main_win)
    created = []
    orig_init = FloatingConfirmDialog.__init__

    def _spy_init(self_dlg, parent=None):
        orig_init(self_dlg, parent)
        created.append(self_dlg)
        QTimer.singleShot(10, self_dlg.btn_accept.click)

    with patch.object(FloatingConfirmDialog, "__init__", _spy_init):
        alerts.show_catalog_message("HEP_TIEMPO_LIMITADO", horas=2, minutos=30)
        for _ in range(20):
            app.processEvents()
            if created and not main_win._ack_dialog_open:
                break

    assert len(created) == 1
    dlg = created[0]
    assert dlg.parent() is main_win
    assert not dlg.isVisible()
    assert main_win._ack_dialog_open is False
    assert main_win._operator_alert_active is False


def test_therapy_time_dialog_closes_on_save_and_defers_while_modal_active():
    from types import SimpleNamespace
    from unittest.mock import MagicMock, patch
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication, QWidget
    from gui.components.floating_confirm import FloatingConfirmDialog
    from gui.components.therapy_time_modal import TherapyTimeInfoDialog
    from gui.session.operator_alerts import OperatorAlerts

    app = QApplication.instance() or QApplication([])

    # 1. TherapyTimeInfoDialog.accept() se llama al confirmar nueva duración
    values = {"heparineTherapyHours": 3.0, "heparineTherapyMinutes": 0.0}
    dlg = TherapyTimeInfoDialog(
        parent=None,
        current_values=values,
        remaining_str="03:00:00",
        elapsed_str="00:00:00",
        allow_edit_programmed=True,
    )
    sent = []
    dlg.request_setpoint_change.connect(lambda t, v: sent.append((t, v)))
    dlg.accept = MagicMock(wraps=dlg.accept)

    with patch("gui.components.therapy_time_modal.TimeNumpadDialog") as MockTimePad:
        MockTimePad.return_value.exec.return_value = True
        MockTimePad.return_value.get_hours_minutes.return_value = (0, 40)
        dlg._edit_programmed_time()

    assert sent == [("heparineTherapyHours", 0.0), ("heparineTherapyMinutes", 40.0)]
    dlg.accept.assert_called_once()

    # 2. _show_catalog_dialog no abre FloatingConfirmDialog mientras activeModalWidget() != None
    main_win = QWidget()
    main_win.state = SimpleNamespace(current_phase=TreatmentPhase.RUNNING)
    main_win.active_alarms = []
    main_win.led_bar = None
    main_win._operator_alert_active = False
    main_win._operator_alert_cmd = None
    main_win._ack_dialog_open = False
    main_win.update_led_bar_state = lambda: None
    alerts = OperatorAlerts(main_win)

    modal_stub = [QWidget()]
    created = []
    orig_init = FloatingConfirmDialog.__init__

    def _spy_init(self_dlg, parent=None):
        orig_init(self_dlg, parent)
        created.append(self_dlg)
        QTimer.singleShot(10, self_dlg.btn_accept.click)

    with patch("gui.session.operator_alerts.QApplication.activeModalWidget", side_effect=lambda: modal_stub[0]), \
         patch.object(FloatingConfirmDialog, "__init__", _spy_init):
        alerts._show_catalog_dialog("Tiempo de heparina limitado a 00:10.")
        assert created == []
        modal_stub[0] = None
        import time
        for _ in range(30):
            app.processEvents()
            if created and not main_win._ack_dialog_open:
                break
            time.sleep(0.01)

    assert len(created) == 1
    assert created[0].parent() is main_win
    assert main_win._ack_dialog_open is False


def test_floating_confirm_bind_to_active_modal_and_filter_catalog():
    from unittest.mock import patch
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication, QDialog, QWidget
    from core.operator_messages import CATALOG, resolver
    from gui.components.floating_confirm import FloatingConfirmDialog

    QApplication.instance() or QApplication([])

    main_win = QWidget()
    modal_dlg = QDialog(main_win)
    notice = FloatingConfirmDialog(main_win)

    with patch("gui.components.floating_confirm.QApplication.activeModalWidget", return_value=modal_dlg):
        notice._bind_to_active_modal()

    assert notice.parent() is modal_dlg
    assert notice.windowModality() == Qt.ApplicationModal
    assert (notice.windowFlags() & Qt.WindowType_Mask) == Qt.Dialog
    assert bool(notice.windowFlags() & Qt.WindowStaysOnTopHint)

    # Catálogo de filtro
    for key, expected_text in (
        ("FILTRO_COLOCAR", "Coloque el filtro. Cuando esté colocado, presione Aceptar."),
        ("FILTRO_CONFIRMAR", "¿Confirma que el filtro ya está colocado?"),
    ):
        entry = CATALOG[key]
        assert entry["level"] == "info"
        assert entry["allowed_modes"] == ["ESPERA", "TERAPIA"]
        assert entry["duration"] == "hasta_aceptar"
        assert entry["presentation"] == "ack_button"
        assert entry["light"] == "none"
        assert entry["sound"] == "none"
        assert entry["timeout_ms"] == 0
        assert resolver(key, TreatmentPhase.PREPARING)["texto"] == expected_text


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
