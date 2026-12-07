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

    def mousePressEvent(self, event):
        if self.allow_limits_touch and event.button() == Qt.LeftButton:
            self._on_gauge_tapped()
            return
        super().mousePressEvent(event)

    def _on_gauge_tapped(self):
        current = float(self.val or 0.0)
        if current == 0.0:
            self._prompt_manual_limits()
            return

        tokens = ThemeManager.get_tokens()
        is_mono = bool(tokens.get("monochrome", False))
        dialog_bg = tokens.get("bg_card", tokens.get("bg_main", "#ebebeb"))
        dialog_border = tokens.get("border_strong", tokens.get("border_card", "#9ca3af"))
        text_primary = tokens.get("text_primary", "#1e293b")
        btn_bg = tokens.get("bg_card_alt", "#D9E0E8") if is_mono else tokens.get("nav_btn_bg", "#0f172a")
        btn_fg = text_primary if is_mono else "#ffffff"

        dialog = QDialog(self.window())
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
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        lbl = QLabel(f"Límites {self.titulo.upper()} (actual: {current:.0f} {self.unidad})")
        lbl.setAlignment(Qt.AlignCenter)
        lbl.setStyleSheet(
            f"color: {text_primary}; font-size: 20px; font-weight: bold; background: transparent; border: none;"
        )
        layout.addWidget(lbl)

        btn_style = (
            f"QPushButton {{ background-color: {btn_bg}; color: {btn_fg}; "
            "font-size: 20px; font-weight: bold; border-radius: 10px; border: none; min-height: 58px; }}"
        )

        chosen_action = {"mode": None, "pct": 0.0}
        for pct, label_txt in ((0.10, "±10 %"), (0.20, "±20 %"), (0.30, "±30 %")):
            btn = QPushButton(label_txt)
            btn.setStyleSheet(btn_style)
            btn.clicked.connect(lambda _=False, p=pct: (chosen_action.update({"mode": "pct", "pct": p}), dialog.accept()))
            layout.addWidget(btn)

        btn_manual = QPushButton("Escribir mmHg")
        btn_manual.setStyleSheet(btn_style)
        btn_manual.clicked.connect(lambda: (chosen_action.update({"mode": "manual"}), dialog.accept()))
        layout.addWidget(btn_manual)

        btn_cancel = QPushButton("Cancelar")
        btn_cancel.setStyleSheet(btn_style)
        btn_cancel.clicked.connect(dialog.reject)
        layout.addWidget(btn_cancel)

        dialog.resize(380, 420)
        if dialog.exec() != QDialog.Accepted:
            return

        if chosen_action["mode"] == "pct":
            delta = abs(current) * chosen_action["pct"]
            low = round(current - delta)
            high = round(current + delta)
            if high <= low:
                high = low + 1
            self.set_pressure_limits(low, high)
        elif chosen_action["mode"] == "manual":
            self._prompt_manual_limits()

    def _prompt_manual_limits(self):
        from gui.components.numpad_modal import NumpadDialog
        from gui.components.floating_message import FloatingMessage

        win = self.window()
        init_high = f"{int(round(self.limit_high))}" if self.limit_high is not None else ""
        dlg_high = NumpadDialog(
            win,
            initial_value=init_high,
            title=f"Límite superior {self.titulo.upper()} ({self.unidad})",
            allow_negative=True,
            allow_decimal=False,
        )
        if not dlg_high.exec():
            return
        high_val = float(dlg_high.get_value())

        init_low = f"{int(round(self.limit_low))}" if self.limit_low is not None else ""
        dlg_low = NumpadDialog(
            win,
            initial_value=init_low,
            title=f"Límite inferior {self.titulo.upper()} ({self.unidad})",
            allow_negative=True,
            allow_decimal=False,
        )
        if not dlg_low.exec():
            return
        low_val = float(dlg_low.get_value())

        if high_val <= low_val:
            msg = "El límite superior debe ser mayor que el inferior."
            if win is not None and hasattr(win, "show_warning_message"):
                win.show_warning_message(msg, 4000)
            else:
                FloatingMessage(win or self).show_warning_message(msg, 4000)
            return

        self.set_pressure_limits(low_val, high_val)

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
        margin_x = 42
        margin_top = 48
        margin_bottom = 86
        tank_x = float(margin_x)
        tank_y = float(margin_top)
        tank_w = float(w - (margin_x * 2))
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
            painter.setFont(QFont("Consolas", 10, QFont.Bold))
            for lim_val in (self.limit_high, self.limit_low):
                lim_clamped = max(self.min_val, min(self.max_val, lim_val))
                lim_pct = (lim_clamped - self.min_val) / rango
                y_lim = int((tank_y + tank_h) - (tank_h * lim_pct))
                painter.setPen(QPen(limit_color, 2.5))
                painter.drawLine(int(tank_x - 4), y_lim, int(tank_x + tank_w + 4), y_lim)
                painter.setPen(QColor(tokens["text_primary"]))
                painter.drawText(
                    QRectF(tank_x + tank_w + 5.0, float(y_lim - 10), float(w - (tank_x + tank_w + 10)), 20.0),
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
