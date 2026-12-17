import logging
from PySide6.QtCore import QDateTime, QTimer
from PySide6.QtWidgets import QApplication

from gui.components.floating_confirm import FloatingConfirmDialog
from gui.components.floating_message import FloatingMessage

logger = logging.getLogger(__name__)


class OperatorAlerts:
    def __init__(self, window):
        self.window = window

    def _has_red_alarm(self) -> bool:
        if any(alarm_level == "rojo" for _, _, alarm_level in getattr(self.window, "active_alarms", [])):
            return True
        nibp_grafcet = getattr(self.window, "nibp_limits_grafcet", None)
        return bool(getattr(nibp_grafcet, "alarm_active", False))

    def _trigger_short_yellow_beep(self):
        """Pitido corto de 400 ms con luz amarilla fija (sin parpadeo)."""
        if self._has_red_alarm():
            return
        led_bar = getattr(self.window, "led_bar", None)
        if led_bar is None:
            return
        cmd = led_bar.CMD_YELLOW_SOLID
        led_bar.send_state(cmd, silence_buzzer=False)

        def _silence_after_beep():
            bar = getattr(self.window, "led_bar", None)
            if bar is None or self._has_red_alarm():
                return
            if getattr(self.window, "_pause_yellow_active", False) or getattr(self.window, "_operator_alert_active", False):
                bar.send_state(cmd, silence_buzzer=True)

        QTimer.singleShot(400, _silence_after_beep)

    def begin_operator_alert(self, level: str = "warning"):
        if self._has_red_alarm():
            logger.info("Aviso de operador omitido: hay una alarma roja activa")
            return

        if getattr(self.window, "_operator_alert_active", False):
            logger.info("Aviso de operador ya activo")
            return

        cmd = self.window.led_bar.CMD_YELLOW_SOLID if hasattr(self.window, "led_bar") and self.window.led_bar else None
        self.window._operator_alert_active = True
        self.window._operator_alert_cmd = cmd
        self._trigger_short_yellow_beep()
        logger.info("Aviso de operador iniciado: %s", level)

    def end_operator_alert(self):
        if not getattr(self.window, "_operator_alert_active", False):
            return

        self.window._operator_alert_active = False
        self.window._operator_alert_cmd = None
        logger.info("Aviso de operador finalizado")
        self.window.update_led_bar_state()

    def update_led_bar_state(self):
        """Actualiza el estado de la barra LED según prioridad: roja > pausa > aviso > resto."""
        if not hasattr(self.window, 'led_bar') or self.window.led_bar is None:
            return  # Evita error si aún no se ha creado o ya se cerró

        if self._has_red_alarm():
            has_critical_red = any(
                level == "rojo" for _, _, level in getattr(self.window, "active_alarms", [])
            )
            nibp_grafcet = getattr(self.window, "nibp_limits_grafcet", None)
            nibp_red = bool(getattr(nibp_grafcet, "alarm_active", False))
            if has_critical_red and nibp_red:
                silence = bool(
                    getattr(self.window, "buzzer_silenced_by_user", False)
                    and getattr(nibp_grafcet, "buzzer_silenced", False)
                )
            elif has_critical_red:
                silence = bool(getattr(self.window, "buzzer_silenced_by_user", False))
            else:
                silence = bool(getattr(nibp_grafcet, "buzzer_silenced", False))
            self.window.led_bar.send_state(
                self.window.led_bar.CMD_RED_SOLID,
                silence_buzzer=silence,
            )
            return

        if getattr(self.window, "_pause_yellow_active", False):
            self.window.led_bar.send_state(self.window.led_bar.CMD_YELLOW_SOLID, silence_buzzer=True)
            return

        if getattr(self.window, "_operator_alert_active", False):
            cmd = getattr(self.window, "_operator_alert_cmd", None) or self.window.led_bar.CMD_YELLOW_SOLID
            self.window.led_bar.send_state(cmd, silence_buzzer=True)
            return

        if not self.window.serial_comm or not self.window.serial_comm.is_connected:
            self.window.led_bar.send_state(self.window.led_bar.CMD_CYAN_SOLID, silence_buzzer=False)
            return

        if self.window.active_alarms:
            priority_map = {"rojo": 4, "naranja": 3, "amarillo": 2, "cian": 1}
            top_alarm = max(self.window.active_alarms, key=lambda x: priority_map.get(x[2], 0))
            level = top_alarm[2]

            if level == "rojo":
                cmd = self.window.led_bar.CMD_RED_SOLID
            elif level == "naranja":
                cmd = self.window.led_bar.CMD_YELLOW_FLASH
            elif level == "amarillo":
                cmd = self.window.led_bar.CMD_YELLOW_SOLID
            else:  # cian o default
                cmd = self.window.led_bar.CMD_CYAN_SOLID

            silence = self.window.buzzer_silenced_by_user
            self.window.led_bar.send_state(cmd, silence_buzzer=silence)
        else:
            self.window.led_bar.send_state(self.window.led_bar.CMD_GREEN_SOLID, silence_buzzer=False)

    def show_operator_message(self, text: str, level: str = "info", timeout_ms: int = 4000):
        """
        Muestra un mensaje al operador con:
        - Mensaje flotante
        - LED + Buzzer temporal
        - Restauración automática del estado de alarma (si existe)
        """
        if not self._can_show_operator_toast(text, level):
            return

        # Guardar estado actual de alarmas antes de modificar
        had_active_alarms = len(self.window.active_alarms) > 0
        previous_cmd = None

        if had_active_alarms:
            # Guardamos el comando actual de alarma para restaurarlo después
            priority_map = {"rojo": 4, "naranja": 3, "amarillo": 2, "cian": 1}
            top_alarm = max(self.window.active_alarms, key=lambda x: priority_map.get(x[2], 0))
            level_alarm = top_alarm[2]

            if level_alarm == "rojo":
                previous_cmd = self.window.led_bar.CMD_RED_SOLID
            elif level_alarm == "naranja":
                previous_cmd = self.window.led_bar.CMD_YELLOW_FLASH
            elif level_alarm == "amarillo":
                previous_cmd = self.window.led_bar.CMD_YELLOW_SOLID
            else:
                previous_cmd = self.window.led_bar.CMD_CYAN_SOLID

        # Determinar comando y estilo según el nivel del mensaje
        if level == "success":
            self._get_or_create_floating_msg().show_success_message(text, timeout_ms)
            cmd = getattr(self.window.led_bar, 'CMD_GREEN_SOLID', None)
        elif level == "warning":
            self._get_or_create_floating_msg().show_warning_message(text, timeout_ms)
            cmd = getattr(self.window.led_bar, 'CMD_YELLOW_FLASH', None)
        elif level == "error":
            self._get_or_create_floating_msg().show_error_message(text, timeout_ms)
            cmd = getattr(self.window.led_bar, 'CMD_RED_SOLID', None)
        else:  # info
            self._get_or_create_floating_msg().show_info_message(text, timeout_ms)
            cmd = getattr(self.window.led_bar, 'CMD_CYAN_SOLID', None)

        # Enviar comando al LED Bar + Buzzer activo
        if hasattr(self.window, 'led_bar') and self.window.led_bar and cmd:
            self.window.led_bar.send_state(cmd, silence_buzzer=False)

        # Restaurar estado de alarma después del timeout
        def restore_alarm_state():
            if hasattr(self.window, 'led_bar') and self.window.led_bar:
                if had_active_alarms and previous_cmd:
                    self.window.led_bar.send_state(previous_cmd, 
                                          silence_buzzer=self.window.buzzer_silenced_by_user)
                else:
                    # No había alarma → volver a verde o estado normal
                    self.window.led_bar.send_state(self.window.led_bar.CMD_GREEN_SOLID, 
                                          silence_buzzer=False)
            self.window.update_led_bar_state()  # Forzar sincronización con sistema de alarmas

        QTimer.singleShot(timeout_ms, restore_alarm_state)

    def _can_show_operator_toast(self, text: str, level: str) -> bool:
        now_ms = QDateTime.currentMSecsSinceEpoch()
        dedupe_key = f"{level}:{text}"
        if (
            getattr(self.window, "_last_operator_message_key", None) == dedupe_key
            and now_ms - getattr(self.window, "_last_operator_message_ts", 0) < 4000
        ):
            logger.debug("Toast de operador suprimido por reentrancia: %s", dedupe_key)
            return False
        self.window._last_operator_message_key = dedupe_key
        self.window._last_operator_message_ts = now_ms
        return True

    def _get_or_create_floating_msg(self) -> FloatingMessage:
        """Helper para evitar la duplicación de instanciación del widget de mensajes"""
        if not hasattr(self.window, '_floating_msg') or self.window._floating_msg is None:
            self.window._floating_msg = FloatingMessage(self.window)
        return self.window._floating_msg

    def show_floating_message(self, text: str, timeout_ms: int = 3800):
        self._get_or_create_floating_msg().show_floating_message(text, timeout_ms)

    def show_success_message(self, text: str, timeout_ms: int = 4000):
        if self._can_show_operator_toast(text, "success"):
            self._get_or_create_floating_msg().show_success_message(text, timeout_ms)

    def show_info_message(self, text: str, timeout_ms: int = 3800):
        if self._can_show_operator_toast(text, "info"):
            self._get_or_create_floating_msg().show_info_message(text, timeout_ms)

    def show_warning_message(self, text: str, timeout_ms: int = 4500):
        if self._can_show_operator_toast(text, "warning"):
            self._get_or_create_floating_msg().show_warning_message(text, timeout_ms)
    
    def show_error_message(self, text: str, timeout_ms: int = 5000):
        if self._can_show_operator_toast(text, "error"):
            self._get_or_create_floating_msg().show_error_message(text, timeout_ms)

    def show_catalog_message(self, clave: str, **campos):
        """
        Muestra un aviso del catálogo aplicando presentación (toast/botón), luz y sonido.
        """
        from core.operator_messages import resolver

        aviso = resolver(clave, self.window.state.current_phase, **campos)
        if aviso is None:
            return

        texto = aviso["texto"]
        nivel = aviso.get("nivel", "info")
        presentacion = aviso.get("presentacion", "ack_button")
        luz = aviso.get("luz", "yellow")
        sonido = aviso.get("sonido", "beep_short")
        timeout_ms = int(aviso.get("timeout_ms", 4000) or 4000)

        if presentacion == "toast":
            if luz != "none" or sonido != "none":
                QTimer.singleShot(0, lambda: self.show_operator_message(texto, level=nivel, timeout_ms=timeout_ms))
            elif nivel == "error":
                QTimer.singleShot(0, lambda: self.show_error_message(texto, timeout_ms))
            elif nivel == "warning":
                QTimer.singleShot(0, lambda: self.show_warning_message(texto, timeout_ms))
            elif nivel == "success":
                QTimer.singleShot(0, lambda: self.show_success_message(texto, timeout_ms))
            else:
                QTimer.singleShot(0, lambda: self.show_info_message(texto, timeout_ms))
            return

        QTimer.singleShot(
            0,
            lambda: self._show_catalog_dialog(texto, light=luz, sound=sonido),
        )

    def show_nibp_limit_alarm(self, texto: str):
        """Muestra alerta roja fija con buzzer para límite NIBP; Aceptar silencia con CMD_SILENCE."""
        if hasattr(self.window, "update_led_bar_state"):
            self.window.update_led_bar_state()

        if getattr(self.window, "_ack_dialog_open", False):
            logger.info("Aviso modal NIBP omitido: ya hay otro diálogo abierto")
            return

        self.window._ack_dialog_open = True
        try:
            dialog = FloatingConfirmDialog(self.window)
            dialog.btn_cancel.hide()
            dialog.btn_accept.setText("Aceptar")
            dialog.show_confirm(texto, accept_text="Aceptar", cancel_text="")
        finally:
            self.window._ack_dialog_open = False
            nibp_grafcet = getattr(self.window, "nibp_limits_grafcet", None)
            if nibp_grafcet is not None and hasattr(nibp_grafcet, "silence_buzzer"):
                nibp_grafcet.silence_buzzer()
            if hasattr(self.window, "update_led_bar_state"):
                self.window.update_led_bar_state()

    def show_ack_alert(self, texto: str):
        """Muestra un aviso modal de un solo botón (Aceptar) con pitido corto y amarillo fijo."""
        self._show_catalog_dialog(texto)

    def _show_catalog_dialog(self, texto: str, light: str = "yellow", sound: str = "beep_short"):
        """Abre el diálogo modal de aviso con Aceptar, luz y sonido configurables."""
        if QApplication.activeModalWidget() is not None:
            QTimer.singleShot(
                50,
                lambda: self._show_catalog_dialog(texto, light=light, sound=sound),
            )
            return

        if getattr(self.window, "_ack_dialog_open", False):
            logger.info("Aviso modal omitido: ya hay otro diálogo abierto")
            return

        self.window._ack_dialog_open = True
        use_led_feedback = (light != "none" or sound != "none")
        if use_led_feedback:
            if sound == "continuous" and hasattr(self.window, "led_bar") and self.window.led_bar:
                cmd = self.window.led_bar.CMD_RED_SOLID if light == "red" else self.window.led_bar.CMD_YELLOW_SOLID
                self.window._operator_alert_active = True
                self.window._operator_alert_cmd = cmd
                if not self._has_red_alarm():
                    self.window.led_bar.send_state(cmd, silence_buzzer=False)
            elif sound == "beep_short":
                self.begin_operator_alert("warning")
            elif light != "none" and hasattr(self.window, "led_bar") and self.window.led_bar:
                cmd = self.window.led_bar.CMD_RED_SOLID if light == "red" else self.window.led_bar.CMD_YELLOW_SOLID
                self.window._operator_alert_active = True
                self.window._operator_alert_cmd = cmd
                if not self._has_red_alarm():
                    self.window.led_bar.send_state(cmd, silence_buzzer=True)
        dialog = None
        try:
            dialog = FloatingConfirmDialog(self.window)
            dialog.btn_cancel.hide()
            dialog.btn_accept.setText("Aceptar")
            dialog.show_confirm(texto, accept_text="Aceptar", cancel_text="")
        finally:
            if dialog is not None:
                try:
                    anim = getattr(dialog, "_animation", None)
                    if anim is not None:
                        anim.stop()
                    dialog.hide()
                    dialog.close()
                    dialog.deleteLater()
                except RuntimeError:
                    pass
            self.window._ack_dialog_open = False
            if use_led_feedback:
                self.end_operator_alert()
