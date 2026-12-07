# gui/components/tank_gauge.py
"""
Módulo para el widget de indicador visual tipo tanque modernizado y compatible con temas.
"""

from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget
from PySide6.QtCore import Qt, QSize, QRectF
from PySide6.QtGui import QPainter, QColor, QFont, QPen, QBrush, QLinearGradient, QPainterPath
import logging
from gui.theme_manager import ThemeManager

logger = logging.getLogger(__name__)


class TankGauge(QWidget):
    """
    Widget que visualiza un valor numérico como el nivel de un tanque moderno
    con escala lateral, gradiente de llenado y badge digital inferior.
    """

    def __init__(
        self,
        titulo,
        min_val,
        max_val,
        unidad,
        color_liquido="#1640f9",
        parent=None,
        allow_limits_touch: bool = False,
    ):
        super().__init__(parent)
        self.titulo = titulo
        self.min_val = min_val
        self.max_val = max_val
        self.unidad = unidad
        self.color_liquido = QColor(color_liquido)
        self.val = min_val
        self.allow_limits_touch = bool(allow_limits_touch)
        self.limit_low = None
        self.limit_high = None
        if self.allow_limits_touch:
            self.setCursor(Qt.PointingHandCursor)
        self.setMinimumSize(100, 200)

        tm = ThemeManager.instance()
        tm.theme_changed.connect(lambda _t: self.update())

    def set_pressure_limits(self, low, high):
        """Guarda los límites inferior y superior en memoria de la sesión."""
        self.limit_low = float(low) if low is not None else None
        self.limit_high = float(high) if high is not None else None
        self.update()

    def _find_config_host(self):
        """Busca el ancestro o ventana principal que contiene config_manager."""
        from PySide6.QtWidgets import QApplication

        candidates = []
        node = self
        while node is not None:
            candidates.append(node)
            node = node.parent() if hasattr(node, "parent") else None
        win = self.window()
        if win is not None and win not in candidates:
            candidates.append(win)
        app = QApplication.instance()
        if app is not None:
            for w in app.topLevelWidgets():
                if w not in candidates:
                    candidates.append(w)

        for obj in candidates:
            if getattr(obj, "config_manager", None) is not None:
                return obj
        return None

    def _sync_art_limits_to_system(self, low_val: float, high_val: float) -> bool:
        """Persiste bloodArteryPressureData, actualiza casillas y reenvía límites."""
        if not self.allow_limits_touch:
            return False
        host = self._find_config_host()
        cfg_mgr = getattr(host, "config_manager", None) if host is not None else None
        if cfg_mgr is None:
            return False

        cfg_mgr.set_limits("bloodArteryPressureData", low_val, high_val)
        cfg_mgr.save_config()

        alarm_scr = getattr(host, "alarm_config_limits_screen", None)
        if alarm_scr is not None and hasattr(alarm_scr, "inputs"):
            row = alarm_scr.inputs.get("bloodArteryPressureData")
            if isinstance(row, dict):
                if "min" in row and row["min"] is not None:
                    row["min"].setText(f"{low_val:.1f}")
                if "max" in row and row["max"] is not None:
                    row["max"].setText(f"{high_val:.1f}")

        if hasattr(host, "_emit_pressure_alarm_limits"):
            ven_min, ven_max = cfg_mgr.get_limits("bloodVenousPressureData")
            ptm_min, ptm_max = cfg_mgr.get_limits("CALC_PTM")
            water_min, water_max = cfg_mgr.get_limits("dialyLineWaterPresData")
            cond_min, cond_max = cfg_mgr.get_limits("dialyConductivityAlarm")
            host._emit_pressure_alarm_limits(
                low_val,
                high_val,
                ven_min,
                ven_max,
                ptm_min,
                ptm_max,
                water_min,
                water_max,
                cond_min,
                cond_max,
            )

        return True

    def mousePressEvent(self, event):
        if self.allow_limits_touch and event.button() == Qt.LeftButton:
            self._on_gauge_tapped()
            return
        super().mousePressEvent(event)

    def _on_gauge_tapped(self):
        from gui.components.floating_message import FloatingMessage
        from gui.components.numpad_modal import NumpadDialog
        from gui.components.ui_components import ClickableLineEdit

        current = float(self.val or 0.0)
        win = self.window()

        tokens = ThemeManager.get_tokens()
        is_mono = bool(tokens.get("monochrome", False))
        dialog_bg = tokens.get("bg_card", tokens.get("bg_main", "#ebebeb"))
        dialog_border = tokens.get("border_strong", tokens.get("border_card", "#9ca3af"))
        text_primary = tokens.get("text_primary", "#1e293b")
        bg_input = tokens.get("bg_input", "#ffffff")
        btn_bg = tokens.get("bg_card_alt", "#D9E0E8") if is_mono else tokens.get("nav_btn_bg", "#0f172a")
        btn_fg = text_primary if is_mono else "#ffffff"
        accept_bg = btn_bg if is_mono else tokens.get("success", "#16a34a")
        cancel_bg = tokens.get("nav_btn_disabled", "#64748b")

        dialog = QDialog(win)
        dialog.setWindowTitle(f"Límites {self.titulo.upper()}")
        dialog.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog)
        dialog.setModal(True)
        dialog.setStyleSheet(f"""
            QDialog {{
                background-color: {dialog_bg};
                border: 2px solid {dialog_border};
                border-radius: 12px;
            }}
        """)

        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(22, 22, 22, 22)
        layout.setSpacing(14)

        lbl_title = QLabel(f"Límites {self.titulo.upper()}")
        lbl_title.setAlignment(Qt.AlignCenter)
        lbl_title.setStyleSheet(
            f"color: {text_primary}; font-size: 22px; font-weight: bold; background: transparent; border: none;"
        )
        layout.addWidget(lbl_title)

        lbl_current = QLabel(f"Lectura actual: {current:.1f} {self.unidad}")
        lbl_current.setAlignment(Qt.AlignCenter)
        lbl_current.setStyleSheet(
            f"color: {text_primary}; font-size: 18px; font-weight: 600; background: transparent; border: none;"
        )
        layout.addWidget(lbl_current)

        input_style = f"""
            ClickableLineEdit {{
                background-color: {bg_input};
                color: {text_primary};
                border: 2px solid {dialog_border};
                border-radius: 8px;
                font-size: 22px;
                font-weight: bold;
                padding: 6px 10px;
            }}
        """

        step_btn_style = (
            f"QPushButton {{ background-color: {btn_bg}; color: {btn_fg}; "
            "font-size: 24px; font-weight: bold; border-radius: 8px; border: none; }"
        )

        def _step_field(field: ClickableLineEdit, delta: int):
            txt = field.text().strip()
            try:
                base = int(round(float(txt))) if txt else 0
            except ValueError:
                base = 0
            field.setText(str(base + delta))

        def _make_limit_row(label_text: str, initial_val):
            row = QHBoxLayout()
            row.setSpacing(8)
            lbl = QLabel(label_text)
            lbl.setStyleSheet(
                f"color: {text_primary}; font-size: 18px; font-weight: 600; background: transparent; border: none;"
            )
            btn_minus = QPushButton("−")
            btn_minus.setFixedSize(54, 54)
            btn_minus.setStyleSheet(step_btn_style)

            edit = ClickableLineEdit(f"{int(round(initial_val))}" if initial_val is not None else "")
            edit.setReadOnly(True)
            edit.setAlignment(Qt.AlignCenter)
            edit.setFixedSize(120, 54)
            edit.setStyleSheet(input_style)

            btn_plus = QPushButton("+")
            btn_plus.setFixedSize(54, 54)
            btn_plus.setStyleSheet(step_btn_style)

            btn_minus.clicked.connect(lambda: _step_field(edit, -10))
            btn_plus.clicked.connect(lambda: _step_field(edit, 10))

            row.addWidget(lbl)
            row.addStretch()
            row.addWidget(btn_minus)
            row.addWidget(edit)
            row.addWidget(btn_plus)
            layout.addLayout(row)
            return edit

        input_high = _make_limit_row(f"Límite superior ({self.unidad}):", self.limit_high)
        input_low = _make_limit_row(f"Límite inferior ({self.unidad}):", self.limit_low)

        def _edit_field(field: ClickableLineEdit, field_title: str):
            dlg_num = NumpadDialog(
                dialog,
                initial_value=field.text().strip(),
                title=field_title,
                allow_negative=True,
                allow_decimal=False,
            )
            if dlg_num.exec():
                field.setText(f"{int(round(float(dlg_num.get_value())))}")

        input_high.clicked.connect(
            lambda: _edit_field(input_high, f"Límite superior {self.titulo.upper()} ({self.unidad})")
        )
        input_low.clicked.connect(
            lambda: _edit_field(input_low, f"Límite inferior {self.titulo.upper()} ({self.unidad})")
        )

        pct_row = QHBoxLayout()
        pct_row.setSpacing(10)
        pct_btn_style = (
            f"QPushButton {{ background-color: {btn_bg}; color: {btn_fg}; "
            "font-size: 18px; font-weight: bold; border-radius: 10px; border: none; min-height: 52px; }"
            "QPushButton:disabled { background-color: #9ca3af; color: #e5e7eb; }"
        )

        def _apply_pct(pct: float):
            if current == 0.0:
                return
            delta = abs(current) * pct
            low = int(round(current - delta))
            high = int(round(current + delta))
            if high <= low:
                high = low + 1
            input_low.setText(str(low))
            input_high.setText(str(high))

        for pct, label_txt in ((0.10, "±10 %"), (0.20, "±20 %"), (0.30, "±30 %")):
            btn_pct = QPushButton(label_txt)
            btn_pct.setStyleSheet(pct_btn_style)
            btn_pct.setEnabled(current != 0.0)
            btn_pct.clicked.connect(lambda _=False, p=pct: _apply_pct(p))
            pct_row.addWidget(btn_pct, 1)
        layout.addLayout(pct_row)

        actions_row = QHBoxLayout()
        actions_row.setSpacing(12)

        btn_cancel = QPushButton("Cancelar")
        btn_cancel.setFixedHeight(58)
        btn_cancel.setStyleSheet(
            f"QPushButton {{ background-color: {cancel_bg}; color: {btn_fg}; font-size: 20px; font-weight: bold; border-radius: 10px; border: none; }}"
        )
        btn_cancel.clicked.connect(dialog.reject)

        btn_accept = QPushButton("Aceptar")
        btn_accept.setFixedHeight(58)
        btn_accept.setStyleSheet(
            f"QPushButton {{ background-color: {accept_bg}; color: {btn_fg}; font-size: 20px; font-weight: bold; border-radius: 10px; border: none; }}"
        )

        def _on_accept():
            try:
                high_txt = input_high.text().strip()
                low_txt = input_low.text().strip()
                if not high_txt or not low_txt:
                    raise ValueError("missing")
                high_val = float(high_txt)
                low_val = float(low_txt)
            except ValueError:
                msg = "Ingresa ambos límites antes de aceptar."
                if win is not None and hasattr(win, "show_warning_message"):
                    win.show_warning_message(msg, 4000)
                else:
                    FloatingMessage(dialog).show_warning_message(msg, 4000)
                return

            if high_val <= low_val:
                msg = "El límite superior debe ser mayor que el inferior."
                if win is not None and hasattr(win, "show_warning_message"):
                    win.show_warning_message(msg, 4000)
                else:
                    FloatingMessage(dialog).show_warning_message(msg, 4000)
                return

            if not self._sync_art_limits_to_system(low_val, high_val):
                msg = "No se pudieron guardar los límites de ART"
                if win is not None and hasattr(win, "show_warning_message"):
                    win.show_warning_message(msg, 4000)
                else:
                    FloatingMessage(dialog).show_warning_message(msg, 4000)
                return

            self.set_pressure_limits(low_val, high_val)
            dialog.accept()

        btn_accept.clicked.connect(_on_accept)

        actions_row.addWidget(btn_cancel, 1)
        actions_row.addWidget(btn_accept, 1)
        layout.addLayout(actions_row)

        dialog.resize(520, 400)
        dialog.exec()

    def setValue(self, valor):
        try:
            self.val = float(valor) if valor is not None else self.min_val
        except (TypeError, ValueError):
            self.val = self.min_val
        self.update()

    def paintEvent(self, event):
        w = self.width()
        h = self.height()
        if w <= 0 or h <= 150:
            return

        tokens = ThemeManager.get_tokens()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        # 1. Tarjeta contenedora exterior con margen sutil
        card_rect = QRectF(6.0, 4.0, float(w - 12), float(h - 8))
        painter.setPen(QPen(QColor(tokens["border_card"]), 2))
        painter.setBrush(QColor(tokens["bg_card"]))
        painter.drawRoundedRect(card_rect, 14.0, 14.0)

        # 2. Título superior
        painter.setPen(QColor(tokens["text_primary"]))
        painter.setFont(QFont("Segoe UI", 18, QFont.Bold))
        painter.drawText(QRectF(0, 10, w, 34), Qt.AlignCenter, self.titulo.upper())

        # 3. Geometría del tanque
        margin_top = 48
        margin_bottom = 86
        if self.allow_limits_touch:
            tank_x = 20.0
            tank_w = float(max(36, w - 98))
        else:
            margin_x = 42
            tank_x = float(margin_x)
            tank_w = float(w - (margin_x * 2))
        tank_y = float(margin_top)
        tank_h = float(h - margin_top - margin_bottom)

        if tank_h <= 10 or tank_w <= 10:
            painter.end()
            return

        tank_rect = QRectF(tank_x, tank_y, tank_w, tank_h)

        # 4. Fondo del tanque (vacío)
        painter.setPen(QPen(QColor(tokens["gauge_tank_border"]), 3))
        painter.setBrush(QColor(tokens["gauge_tank_bg"]))
        painter.drawRoundedRect(tank_rect, 12.0, 12.0)

        # 5. Marcas de graduación (ticks) en el borde izquierdo
        painter.setPen(QPen(QColor(tokens["text_muted"]), 1.5))
        painter.setFont(QFont("Consolas", 9, QFont.Bold))
        num_ticks = 5
        for i in range(num_ticks + 1):
            frac = i / num_ticks
            ty = tank_y + tank_h - (frac * tank_h)
            tick_len = 8 if i % 2 == 0 else 5
            painter.drawLine(int(tank_x - tick_len - 3), int(ty), int(tank_x - 3), int(ty))

        # 6. Nivel de líquido con gradiente y recorte redondeado
        rango = self.max_val - self.min_val
        if rango == 0:
            rango = 1.0
        val_safe = max(self.min_val, min(self.max_val, self.val))
        pct = (val_safe - self.min_val) / rango
        fill_h = tank_h * pct

        if fill_h > 2.0:
            clip_path = QPainterPath()
            clip_path.addRoundedRect(tank_rect.adjusted(2, 2, -2, -2), 10.0, 10.0)
            painter.save()
            painter.setClipPath(clip_path)

            y_pos = (tank_y + tank_h) - fill_h
            fill_rect = QRectF(tank_x, y_pos, tank_w, fill_h)

            is_mono = bool(tokens.get("monochrome", False))
            if is_mono:
                grad = QLinearGradient(tank_x, y_pos, tank_x, y_pos + fill_h)
                grad.setColorAt(0.0, QColor("#9CA3AF"))
                grad.setColorAt(1.0, QColor("#4B5563"))
                meniscus_color = QColor("#D1D5DB")
            else:
                grad = QLinearGradient(tank_x, y_pos, tank_x + tank_w, y_pos + fill_h)
                grad.setColorAt(0.0, self.color_liquido.lighter(125))
                grad.setColorAt(0.5, self.color_liquido)
                grad.setColorAt(1.0, self.color_liquido.darker(125))
                meniscus_color = self.color_liquido.lighter(160)

            painter.setPen(Qt.NoPen)
            painter.setBrush(QBrush(grad))
            painter.drawRect(fill_rect)

            # Línea brillante de menisco superior
            painter.setPen(QPen(meniscus_color, 2.5))
            painter.drawLine(int(tank_x), int(y_pos), int(tank_x + tank_w), int(y_pos))
            painter.restore()

        # 6b. Rayas y números de límites (solo si fueron elegidos)
        if self.limit_low is not None and self.limit_high is not None:
            limit_color = QColor("#f59e0b")
            limit_font = QFont("Consolas")
            limit_font.setPixelSize(18)
            limit_font.setBold(True)
            painter.setFont(limit_font)
            for lim_val in (self.limit_high, self.limit_low):
                lim_clamped = max(self.min_val, min(self.max_val, lim_val))
                lim_pct = (lim_clamped - self.min_val) / rango
                y_lim = int((tank_y + tank_h) - (tank_h * lim_pct))
                painter.setPen(QPen(limit_color, 2.5))
                painter.drawLine(int(tank_x - 4), y_lim, int(tank_x + tank_w + 4), y_lim)
                painter.setPen(QColor(tokens["text_primary"]))
                painter.drawText(
                    QRectF(tank_x + tank_w + 6.0, float(y_lim - 12), float(w - (tank_x + tank_w + 10)), 24.0),
                    Qt.AlignLeft | Qt.AlignVCenter,
                    f"{int(round(lim_val))}",
                )

        # 7. Badge digital inferior para el valor y unidad
        badge_rect = QRectF(12.0, float(h - 78), float(w - 24), 66.0)
        painter.setPen(QPen(QColor(tokens["border_card"]), 1.5))
        painter.setBrush(QColor(tokens["bg_card_alt"]))
        painter.drawRoundedRect(badge_rect, 10.0, 10.0)

        painter.setPen(QColor(tokens["text_primary"]))
        painter.setFont(QFont("Consolas", 21, QFont.Bold))
        painter.drawText(QRectF(12.0, float(h - 76), float(w - 24), 38.0), Qt.AlignCenter, f"{self.val:.1f}")

        painter.setPen(QColor(tokens["text_muted"]))
        painter.setFont(QFont("Segoe UI", 13, QFont.Bold))
        painter.drawText(QRectF(12.0, float(h - 40), float(w - 24), 24.0), Qt.AlignCenter, self.unidad)

        painter.end()

    def sizeHint(self):
        return QSize(192, 451)
