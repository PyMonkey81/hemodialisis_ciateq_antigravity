# gui/therapy/nibp_config_screen.py

"""
Pantalla clínica de configuración y lectura del baumanómetro PAR NIBP2020 UP.


"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QFrame, QLabel,
    QComboBox, QCheckBox, QPushButton, QSizePolicy, QSpacerItem
)
from PySide6.QtCore import Qt, Signal, QTimer
import json
import logging

from gui.components.floating_confirm import FloatingConfirmDialog
from gui.theme_manager import ThemeManager
from utilities.platform_runtime import get_runtime_config_path, safe_json_load

logger = logging.getLogger(__name__)

NIBP_CONFIG_FILE = get_runtime_config_path("nibp_config.json")
DEVICES_CONFIG_FILE = get_runtime_config_path("devices_config.json")
NIBP_DEFAULT_CONFIG = {
    "enabled": False,
    "port": "Auto",
    "baudrate": 19200,
    "patient_mode": "adult",
    "method": 2,
    "start_pressure_mmhg": 160,
    "auto_during_therapy": False,
    "interval_min": 15,
    "spo2_enabled": False,
    "sys_min": 70,
    "sys_max": 200,
    "dia_min": 40,
    "dia_max": 130,
    "hr_min": 50,
    "hr_max": 140,
}

METHOD_LABELS = {
    1: "1 - Deflación",
    2: "2 - IMT (inflado)",
    3: "3 - Deflación adaptativa",
}
START_PRESSURE_OPTIONS_MMHG = [80, 100, 120, 140, 160, 180, 200, 220, 240, 280]
INTERVAL_OPTIONS_MIN = [5, 10, 15, 30, 60]
_CARD_FIXED_WIDTH = 507
_CARD_ROW0_MIN_HEIGHT = 200
_CARD_ROW1_MIN_HEIGHT = 260
_SPO2_STATUS_TEXTS = ("Sensor desconectado", "Sin dedo", "Sin pulso", "Buscando…", "Señal débil", "OK", "-----")
_SPO2_STATUS_WIDTH = max(len(text) for text in _SPO2_STATUS_TEXTS)


class NibpConfigScreen(QWidget):
    """Pantalla de configuración clínica del NIBP2020 UP (sin manejo de puerto/enable)."""

    settings_applied = Signal(dict)
    measure_now_requested = Signal()
    reset_requested = Signal()
    history_requested = Signal()
    limits_requested = Signal()
    spo2_on_requested = Signal()
    spo2_off_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.parent_window = parent
        self._config = self._load_config()

        self.setObjectName("NibpConfigScreen")
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        self.setup_ui()
        self._apply_config_to_ui()
        self._load_devices_config_and_sync()
        try:
            ThemeManager.instance().theme_changed.connect(self._on_theme_changed)
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Persistencia
    # ------------------------------------------------------------------
    def _load_config(self) -> dict:
        loaded = safe_json_load(NIBP_CONFIG_FILE, {})
        if not isinstance(loaded, dict):
            loaded = {}
        return {**NIBP_DEFAULT_CONFIG, **loaded}

    def _save_config(self):
        NIBP_CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
        try:
            current_on_disk = safe_json_load(NIBP_CONFIG_FILE, {})
            if not isinstance(current_on_disk, dict):
                current_on_disk = {}
            merged = {**NIBP_DEFAULT_CONFIG, **current_on_disk, **self._config}
            for k in ("sys_min", "sys_max", "dia_min", "dia_max", "hr_min", "hr_max", "limits"):
                if k in current_on_disk:
                    merged[k] = current_on_disk[k]
            self._config = merged
            with NIBP_CONFIG_FILE.open("w", encoding="utf-8") as f:
                json.dump(self._config, f, indent=4, ensure_ascii=False)
            logger.info(f"[NIBP] Configuración clínica guardada en {NIBP_CONFIG_FILE}")
        except Exception as e:
            logger.error(f"[NIBP] Error guardando configuración clínica: {e}")

    # ------------------------------------------------------------------
    # UI
    # ------------------------------------------------------------------
    def setup_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(7, 7, 7, 7)
        main_layout.setSpacing(10)

        header_layout = QHBoxLayout()
        self.lbl_main_title = QLabel("Configuración de dispositivos")
        header_layout.addWidget(self.lbl_main_title)
        header_layout.addStretch()

        self.btn_apply_all = QPushButton("Aplicar cambios")
        self.btn_apply_all.clicked.connect(self._on_apply_clicked)
        header_layout.addWidget(self.btn_apply_all)

        self.btn_close = QPushButton("Cerrar")
        self.btn_close.clicked.connect(self._on_close_clicked)
        header_layout.addWidget(self.btn_close)
        main_layout.addLayout(header_layout)

        grid = QGridLayout()
        grid.setSpacing(14)
        grid.setContentsMargins(7, 7, 7, 7)

        self._card_titles = []
        self._value_labels = []
        self._hint_labels = []

        # ─── CELDA (0,0): BAUMANÓMETRO (1/4 de pantalla) ──────────────────
        nibp_card, nibp_layout = self._make_card("Baumanómetro", 220, fixed_width=False)

        top_combos_row = QHBoxLayout()
        top_combos_row.setSpacing(12)

        method_col = QVBoxLayout()
        method_col.setSpacing(4)
        self.lbl_method = QLabel("Método:")
        self.cmb_method = QComboBox()
        for code, label in METHOD_LABELS.items():
            self.cmb_method.addItem(label, code)
        method_col.addWidget(self.lbl_method)
        method_col.addWidget(self.cmb_method)

        pressure_col = QVBoxLayout()
        pressure_col.setSpacing(4)
        self.lbl_start_pressure = QLabel("Presión de arranque:")
        self.cmb_start_pressure = QComboBox()
        for pressure in START_PRESSURE_OPTIONS_MMHG:
            self.cmb_start_pressure.addItem(f"{pressure} mmHg", pressure)
        pressure_col.addWidget(self.lbl_start_pressure)
        pressure_col.addWidget(self.cmb_start_pressure)

        top_combos_row.addLayout(method_col, 1)
        top_combos_row.addLayout(pressure_col, 1)
        nibp_layout.addLayout(top_combos_row)

        self.chk_auto = QCheckBox("Medición automática durante la terapia")
        nibp_layout.addWidget(self.chk_auto)

        interval_row = QHBoxLayout()
        interval_row.setSpacing(10)
        self.lbl_interval = QLabel("Intervalo:")
        self.cmb_interval = QComboBox()
        for minutes in INTERVAL_OPTIONS_MIN:
            self.cmb_interval.addItem(f"{minutes} min", minutes)
        interval_row.addWidget(self.lbl_interval)
        interval_row.addWidget(self.cmb_interval)
        interval_row.addStretch()
        nibp_layout.addLayout(interval_row)

        auto_hint = QLabel("Se activará cuando la terapia esté en RUNNING.")
        auto_hint.setWordWrap(True)
        self._hint_labels.append(auto_hint)
        nibp_layout.addWidget(auto_hint)

        spo2_row = QHBoxLayout()
        spo2_row.setSpacing(12)
        self.chk_spo2 = QCheckBox("SpO2")
        self.chk_spo2.toggled.connect(self._on_chk_spo2_toggled)
        self.lbl_spo2_value = self._make_value_label("SpO2", "----")
        self.lbl_spo2_status = self._make_value_label("Estado SpO2", "-----".ljust(_SPO2_STATUS_WIDTH))
        spo2_row.addWidget(self.chk_spo2)
        spo2_row.addWidget(self.lbl_spo2_value)
        spo2_row.addWidget(self.lbl_spo2_status, 1)
        nibp_layout.addLayout(spo2_row)

        buttons_row = QHBoxLayout()
        buttons_row.setSpacing(12)
        self.btn_reset = QPushButton("Reset módulo")
        self.btn_reset.clicked.connect(self._on_reset_clicked)
        buttons_row.addWidget(self.btn_reset)
        nibp_layout.addLayout(buttons_row)

        grid.addWidget(nibp_card, 0, 0, 1, 1)

        # ─── CELDA (0,1): Kt/V (1/4 de pantalla) ──────────────────────────
        ktv_card, ktv_layout = self._make_card("Kt/V", 220, fixed_width=False)

        self.lbl_ktv_freq = QLabel("Frecuencia cálculo automático:")
        ktv_layout.addWidget(self.lbl_ktv_freq)

        self.cmb_ktv_freq = QComboBox()
        self.cmb_ktv_freq.addItems(["15 minutos", "30 minutos", "Deshabilitado"])
        ktv_layout.addWidget(self.cmb_ktv_freq)
        ktv_layout.addStretch()

        grid.addWidget(ktv_card, 0, 1, 1, 1)

        # ─── CELDAS (1,0) y (1,1): VACÍAS SIN FONDO PARA CUADRÍCULA 2×2 ───
        grid.addItem(QSpacerItem(0, 0, QSizePolicy.Expanding, QSizePolicy.Expanding), 1, 0)
        grid.addItem(QSpacerItem(0, 0, QSizePolicy.Expanding, QSizePolicy.Expanding), 1, 1)

        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        grid.setRowStretch(0, 1)
        grid.setRowStretch(1, 1)

        main_layout.addLayout(grid, stretch=1)

        self._sync_ktv_frequency_combo()
        self._apply_theme_styles()

    def showEvent(self, event):
        super().showEvent(event)
        self._sync_ktv_frequency_combo()

    def _sync_ktv_frequency_combo(self):
        cmb = getattr(self, "cmb_ktv_freq", None)
        if cmb is None:
            return
        ktv_ctrl = getattr(self.parent_window, "ktv_controller", None)
        freq = ktv_ctrl.get_automatic_frequency_minutes() if ktv_ctrl and hasattr(ktv_ctrl, "get_automatic_frequency_minutes") else 0
        idx = 0 if freq == 15 else (1 if freq == 30 else 2)
        cmb.blockSignals(True)
        cmb.setCurrentIndex(idx)
        cmb.blockSignals(False)

    def _on_ktv_frequency_changed(self, _index: int):
        text = self.cmb_ktv_freq.currentText()
        freq_map = {"15 minutos": 15, "30 minutos": 30, "Deshabilitado": 0}
        freq_min = freq_map.get(text, 0)
        ktv_ctrl = getattr(self.parent_window, "ktv_controller", None)
        if ktv_ctrl and hasattr(ktv_ctrl, "set_automatic_frequency"):
            ktv_ctrl.set_automatic_frequency(freq_min)

    def _on_theme_changed(self, _theme_name: str):
        self._apply_theme_styles()

    def _apply_theme_styles(self):
        t = ThemeManager.get_tokens()
        bg_primary = t.get("bg_primary", "#FCFCFC")
        bg_card = t.get("bg_card", "#ffffff")
        bg_input = t.get("bg_input", "#ffffff")
        text_primary = t.get("text_primary", "#0f172a")
        text_secondary = t.get("text_secondary", "#475569")
        text_muted = t.get("text_muted", "#64748b")
        border = t.get("border", "#cbd5e1")
        border_strong = t.get("border_strong", "#94a3b8")
        accent = t.get("accent", "#2563eb")
        btn_bg = t.get("btn_primary_bg", "#06298a")
        btn_hover = t.get("btn_primary_hover", "#1e293b")

        self.setStyleSheet(f"""
            QWidget#NibpConfigScreen {{ background-color: {bg_primary}; }}
            QFrame#card {{
                background-color: {bg_card};
                border: 1px solid {border};
                border-radius: 14px;
            }}
        """)
        self.lbl_main_title.setStyleSheet(
            f"font-size: 28px; font-weight: bold; color: {text_primary}; background: transparent;"
        )
        self.btn_apply_all.setStyleSheet(f"""
            QPushButton {{
                background-color: {btn_bg};
                color: #ffffff;
                font-size: 20px;
                font-weight: bold;
                padding: 10px 20px;
                border-radius: 8px;
                border: 1px solid {border};
            }}
            QPushButton:hover {{ background-color: {btn_hover}; }}
        """)
        self.btn_close.setStyleSheet(f"""
            QPushButton {{
                background-color: {t.get('btn_secondary_bg', '#64748b')};
                color: {t.get('btn_secondary_text', '#ffffff')};
                font-size: 20px;
                font-weight: bold;
                padding: 10px 20px;
                border-radius: 8px;
                border: 1px solid {border};
            }}
            QPushButton:hover {{ background-color: {accent}; color: #ffffff; }}
        """)

        combo_style = f"""
            QComboBox {{
                font-size: 22px;
                min-width: 200px;
                color: {text_primary};
                background-color: {bg_input};
                border: 1px solid {border};
                border-radius: 6px;
                padding: 6px 10px;
            }}
            QComboBox QAbstractItemView {{
                background-color: {bg_card};
                color: {text_primary};
                selection-background-color: {accent};
                selection-color: #ffffff;
                border: 1px solid {border};
            }}
        """
        for cmb in (self.cmb_method, self.cmb_start_pressure, self.cmb_interval, self.cmb_ktv_freq):
            cmb.setStyleSheet(combo_style)

        chk_style = f"""
            QCheckBox {{ color: {text_primary}; font-size: 20px; background: transparent; }}
            QCheckBox::indicator {{ width: 28px; height: 28px; border: 2px solid {border_strong}; border-radius: 4px; background: {bg_input}; }}
            QCheckBox::indicator:checked {{ background-color: {accent}; border-color: {accent}; }}
        """
        for chk in (self.chk_auto, self.chk_spo2):
            chk.setStyleSheet(chk_style)

        btn_style = f"""
            QPushButton {{
                background-color: {btn_bg};
                color: #ffffff;
                font-size: 22px;
                font-weight: bold;
                padding: 12px 28px;
                border-radius: 10px;
                min-height: 70px;
            }}
            QPushButton:hover {{ background-color: {btn_hover}; }}
            QPushButton:pressed {{ background-color: {accent}; }}
            QPushButton:disabled {{ background-color: {border}; color: {text_muted}; }}
        """
        self.btn_reset.setStyleSheet(btn_style)

        for title_lbl in self._card_titles:
            title_lbl.setStyleSheet(
                f"font-size: 20px; font-weight: bold; color: {text_primary}; background: transparent;"
                f"padding-bottom: 6px; border: none; border-bottom: 1px solid {border};"
            )
        for val_lbl in self._value_labels:
            val_lbl.setStyleSheet(f"font-size: 26px; font-weight: bold; color: {text_primary};")
        for h_lbl in self._hint_labels:
            h_lbl.setStyleSheet(f"font-size: 16px; color: {text_muted};")
        for cap_lbl in (self.lbl_method, self.lbl_start_pressure, self.lbl_interval, self.lbl_ktv_freq):
            cap_lbl.setStyleSheet(f"font-size: 20px; color: {text_primary};")

    def _make_card(self, title_text: str, min_height: int, fixed_width: bool = True):
        """Card con patrón uniforme: título (con raya via QSS) + widgets añadidos directo al layout del card."""
        card = QFrame()
        card.setObjectName("card")
        card.setMinimumHeight(min_height)
        if fixed_width:
            card.setMinimumWidth(_CARD_FIXED_WIDTH)
            card.setMaximumWidth(_CARD_FIXED_WIDTH)

        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(10, 10, 10, 10)
        card_layout.setSpacing(7)

        title = QLabel(title_text)
        title.setObjectName("card_title")
        title.setMinimumHeight(28)
        self._card_titles.append(title)
        card_layout.addWidget(title)

        return card, card_layout

    def _make_value_label(self, name: str, value: str) -> QLabel:
        label = QLabel(f"{name}: {value}")
        self._value_labels.append(label)
        return label

    # ------------------------------------------------------------------
    # Config <-> UI
    # ------------------------------------------------------------------
    def _apply_config_to_ui(self):
        method = self._config.get("method", 2)
        index = self.cmb_method.findData(method)
        self.cmb_method.setCurrentIndex(index if index >= 0 else 1)

        start_pressure = self._config.get("start_pressure_mmhg", 160)
        index = self.cmb_start_pressure.findData(start_pressure)
        self.cmb_start_pressure.setCurrentIndex(index if index >= 0 else 0)

        self.chk_auto.setChecked(bool(self._config.get("auto_during_therapy", False)))

        interval = self._config.get("interval_min", 15)
        index = self.cmb_interval.findData(interval)
        self.cmb_interval.setCurrentIndex(index if index >= 0 else 0)

        self.chk_spo2.setChecked(bool(self._config.get("spo2_enabled", False)))

    def _selected_ktv_frequency_minutes(self) -> int:
        text = self.cmb_ktv_freq.currentText() if hasattr(self, "cmb_ktv_freq") else "Deshabilitado"
        return {"15 minutos": 15, "30 minutos": 30, "Deshabilitado": 0}.get(text, 0)

    def _load_devices_config_and_sync(self):
        loaded = safe_json_load(DEVICES_CONFIG_FILE, {})
        if isinstance(loaded, dict) and "ktv_automatic_frequency_minutes" in loaded:
            try:
                freq = int(loaded["ktv_automatic_frequency_minutes"])
            except (TypeError, ValueError):
                freq = 0
            ktv_ctrl = getattr(self.parent_window, "ktv_controller", None)
            if ktv_ctrl and hasattr(ktv_ctrl, "set_automatic_frequency"):
                ktv_ctrl.set_automatic_frequency(freq)
        self._sync_ktv_frequency_combo()

    def _save_devices_config(self, ktv_freq_min: int):
        DEVICES_CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "nibp": {
                "method": self._config.get("method", 2),
                "start_pressure_mmhg": self._config.get("start_pressure_mmhg", 160),
                "auto_during_therapy": bool(self._config.get("auto_during_therapy", False)),
                "interval_min": self._config.get("interval_min", 15),
                "spo2_enabled": bool(self._config.get("spo2_enabled", False)),
            },
            "ktv_automatic_frequency_minutes": int(ktv_freq_min),
        }
        try:
            with DEVICES_CONFIG_FILE.open("w", encoding="utf-8") as f:
                json.dump(payload, f, indent=4, ensure_ascii=False)
            logger.info(f"[DEVICES] Configuración de dispositivos guardada en {DEVICES_CONFIG_FILE}")
        except Exception as e:
            logger.error(f"[DEVICES] Error guardando configuración de dispositivos: {e}")

    def _on_apply_clicked(self):
        # NO cambia enabled/port: eso solo lo edita CommPortScreen.
        # patient_mode siempre es "adult" (forzado internamente)
        
        # Mostrar diálogo de confirmación
        dialog = FloatingConfirmDialog(self.parent_window if self.parent_window else self)
        message = (
            "Se aplicará la configuración de dispositivos (Baumanómetro y Kt/V)\n"
            "y se enviarán los parámetros al módulo.\n"
            "¿Desea continuar?"
        )
        result = dialog.show_confirm(message, accept_text="Aplicar", cancel_text="Cancelar")
        
        if not result:
            # Usuario canceló: no guardar configuración ni emitir señal
            logger.info("[DEVICES] Aplicación de configuración cancelada por usuario")
            return
        
        # Usuario confirmó: guardar y emitir NIBP + aplicar Kt/V + guardar devices_config.json
        self._config["patient_mode"] = "adult"
        self._config["method"] = self.cmb_method.currentData()
        self._config["start_pressure_mmhg"] = self.cmb_start_pressure.currentData()
        self._config["auto_during_therapy"] = self.chk_auto.isChecked()
        self._config["interval_min"] = self.cmb_interval.currentData()
        self._config["spo2_enabled"] = self.chk_spo2.isChecked()

        self._save_config()
        self.settings_applied.emit(dict(self._config))

        ktv_freq_min = self._selected_ktv_frequency_minutes()
        ktv_ctrl = getattr(self.parent_window, "ktv_controller", None)
        if ktv_ctrl and hasattr(ktv_ctrl, "set_automatic_frequency"):
            ktv_ctrl.set_automatic_frequency(ktv_freq_min)
        self._save_devices_config(ktv_freq_min)

    def _on_reset_clicked(self):
        # Mostrar diálogo de confirmación antes de resetear el módulo
        dialog = FloatingConfirmDialog(self.parent_window if self.parent_window else self)
        title = "Reiniciar módulo de presión"
        message = (
            "Se reiniciará el baumanómetro. Si hay una medición\n"
            "en curso se cancelará. ¿Continúa?"
        )
        result = dialog.show_confirm(message, accept_text="Reiniciar", cancel_text="Cancelar")
        
        if result:
            # Usuario confirmó reset
            logger.info("[NIBP] Reset del módulo solicitado por usuario")
            
            # Deshabilitar "Medir ahora" en diálisis durante el reset
            dialysis_screen = getattr(self.parent_window, "dialysis_screen", None)
            if dialysis_screen is not None and hasattr(dialysis_screen, "set_nibp_measure_enabled"):
                dialysis_screen.set_nibp_measure_enabled(False)
            
            # Emitir señal de reset
            self.reset_requested.emit()
            
            # Habilitar botón a los 3s (después de que el módulo complete el reset)
            QTimer.singleShot(3000, self.clear_error)
        else:
            # Usuario canceló
            logger.info("[NIBP] Reset del módulo cancelado por usuario")

    def _on_chk_spo2_toggled(self, checked: bool):
        self._config["spo2_enabled"] = checked
        self._save_config()
        if checked:
            self.spo2_on_requested.emit()
        else:
            self.spo2_off_requested.emit()

        if hasattr(self, "parent_window") and hasattr(self.parent_window, "dialysis_screen"):
            dialysis_screen = self.parent_window.dialysis_screen
            if dialysis_screen is not None and hasattr(dialysis_screen, "on_spo2_checkbox_changed"):
                dialysis_screen.on_spo2_checkbox_changed()

    def _on_close_clicked(self):
        if self.parent_window and hasattr(self.parent_window, "show_options_screen"):
            self.parent_window.show_options_screen()

    # ------------------------------------------------------------------
    # Slots públicos (conectados por el composition root a NibpParCommunication)
    # ------------------------------------------------------------------
    def update_connection(self, connected: bool, port: str):
        pass

    def update_error(self, error_code: str, error_text: str):
        dialysis_screen = getattr(self.parent_window, "dialysis_screen", None)
        if dialysis_screen is not None and hasattr(dialysis_screen, "update_nibp_error"):
            dialysis_screen.update_nibp_error(error_code, error_text)

    def clear_error(self):
        dialysis_screen = getattr(self.parent_window, "dialysis_screen", None)
        if dialysis_screen is not None and hasattr(dialysis_screen, "clear_nibp_error"):
            dialysis_screen.clear_nibp_error()

    def update_measurement(self, sys_mmhg: int, dia_mmhg: int, map_mmhg: int, hr_bpm: int):
        pass

    def update_cuff(self, mmhg: int, caution: int, status: int):
        pass

    def update_spo2(self, data):
        if not data:
            self.lbl_spo2_value.setText("SpO2: ----")
            self.lbl_spo2_status.setText(f"Estado SpO2: {'-----'.ljust(_SPO2_STATUS_WIDTH)}")
            return

        value = data.get("spo2")
        self.lbl_spo2_value.setText(f"SpO2: {value} %" if value is not None else "SpO2: ----")

        if data.get("sensor_off"):
            status_text = "Sensor desconectado"
        elif data.get("no_finger"):
            status_text = "Sin dedo"
        elif data.get("no_pulse"):
            status_text = "Sin pulso"
        elif data.get("searching"):
            status_text = "Buscando…"
        elif data.get("signal_weak"):
            status_text = "Señal débil"
        elif value is None:
            status_text = "-----"
        else:
            status_text = "OK"
        self.lbl_spo2_status.setText(f"Estado SpO2: {status_text.ljust(_SPO2_STATUS_WIDTH)}")
