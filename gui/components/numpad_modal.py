# gui/components/numpad_modal.py
"""
Módulo que implementa un diálogo de teclado numérico modal y táctil.

Este módulo define la clase `NumpadDialog`, una ventana emergente diseñada
específicamente para dispositivos con pantalla táctil donde el uso de un
teclado físico no es posible o deseable. Permite al usuario ingresar valores
numéricos (enteros o decimales) de forma segura y controlada.

Características principales:
-----------------------------
- **Interfaz Táctil Optimizada**: Botones grandes, espaciados y de fácil
  pulsación para evitar errores de entrada.
- **Modalidad**: Se ejecuta como un diálogo modal (`QDialog.exec()`), bloqueando
  el resto de la interfaz hasta que el usuario acepte o cancele, asegurando
  el foco en la tarea de entrada de datos.
- **Sin Bordes del SO**: Utiliza `FramelessWindowHint` para integrarse
  visualmente con la estética de la aplicación HMI, eliminando barras de título
  del sistema operativo.
- **Soporte Decimal**: Permite la entrada de números decimales (punto flotante)
  con validación básica para evitar múltiples puntos.
- **Tipado Dinámico de Retorno**: El método `get_value()` devuelve inteligentemente
  un `int` o un `float` según lo que el usuario haya escrito, facilitando
  su uso con diferentes tipos de variables del sistema.
- **Estilo Visual**: Implementa un tema oscuro ("Dark Mode") consistente con
  el resto de la aplicación médica.

Clase principal:
----------------
- `NumpadDialog`: El widget del diálogo que contiene la lógica de entrada
  y la disposición visual.

Dependencias:
-------------
- `PySide6.QtWidgets`: Componentes básicos de UI.
- `PySide6.QtCore`: Flags de ventana y alineación.
- `PySide6.QtGui`: Fuentes.

Uso:
----
Generalmente se invoca desde un evento de clic en un campo editable:

    dialog = NumpadDialog(parent, initial_value="12.5", title="Flujo de Sangre")
    if dialog.exec():
        valor = dialog.get_value()
        # valor será int(12) o float(12.5) dependiendo de la entrada
"""


from PySide6.QtWidgets import (
    QDialog, QGridLayout, QPushButton, QLineEdit,
    QVBoxLayout, QHBoxLayout,QLabel
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from gui.components.floating_message import FloatingMessage
from gui.theme_manager import ThemeManager
# from pyqtgraph import colors


class NumpadDialog(QDialog):
    """
    Diálogo modal con teclado numérico virtual.

    Proporciona una interfaz limpia para la entrada de números. Incluye un
    título descriptivo, una pantalla de visualización del valor actual,
    una cuadrícula de botones numéricos (0-9, punto, retroceso) y botones
    de acción (Aceptar/Cancelar).

    Args:
        parent (QWidget, optional): Widget padre del diálogo.
        initial_value (str, optional): Valor inicial a mostrar en la pantalla
                                       al abrir el diálogo. Por defecto "".
        title (str, optional): Título descriptivo que aparece en la cabecera
                               (ej. "Configurar Temperatura"). Por defecto "Ingrese Valor".

    Métodos:
        get_value() -> Union[int, float]: Retorna el valor ingresado convertido
                                          al tipo numérico apropiado. Retorna 0
                                          si la entrada está vacía o es inválida.
    """

    # ══════════════════════════════════════════════════════════════════════
    # DEFINICIÓN DE TEMAS
    # ══════════════════════════════════════════════════════════════════════
    THEMES = {
        "light": {
            "dialog_bg": "#ebebeb",
            "dialog_border": "#9ca3af",
            "title_bg": "#ebebeb",
            "title_color": "#1e293b",
            "display_bg": "#ffffff",
            "display_color": "#1e293b",
            "display_border": "#9ca3af",
            "button_bg": "#f3f4f6",
            "button_color": "#1e293b",
            "button_border": "#d1d5db",
            "button_hover": "#e5e7eb",
            "backspace_bg": "#fca5a5",
            "backspace_color": "#7f1d1d",
            "backspace_hover": "#f87171",
            "backspace_pressed": "#ef4444", 
        },
        "dark": {
            "dialog_bg": "#1e293b",
            "dialog_border": "#334155",
            "title_bg": "#0f172a",
            "title_color": "#ffffff",
            "display_bg": "#0f172a",
            "display_color": "#22d3ee",
            "display_border": "#475569",
            "button_bg": "#334155",
            "button_color": "#ffffff",
            "button_border": "#1e293b",
            "button_hover": "#475569",
            "backspace_bg": "#ef4444",
            "backspace_color": "#ffffff",
            "backspace_hover": "#dc2626",
            "backspace_pressed": "#b91c1c",  
        }
    }


    @classmethod
    def _colors_from_theme_manager(cls) -> dict:
        t = ThemeManager.get_tokens()
        is_mono = bool(t.get("monochrome", False))
        return {
            "dialog_bg": t.get("bg_card", t.get("bg_main", "#ebebeb")),
            "dialog_border": t.get("border_strong", t.get("border_card", "#9ca3af")),
            "title_bg": t.get("bg_header", t.get("bg_card", "#ebebeb")),
            "title_color": t.get("text_primary", "#1e293b"),
            "display_bg": t.get("bg_card_alt", t.get("bg_card", "#ffffff")),
            "display_color": t.get("text_primary", "#1e293b"),
            "display_border": t.get("border_input", t.get("border_card", "#9ca3af")),
            "button_bg": t.get("bg_card_alt", t.get("bg_card", "#f3f4f6")),
            "button_color": t.get("text_primary", "#1e293b"),
            "button_border": t.get("border_input", t.get("border_card", "#d1d5db")),
            "button_hover": t.get("table_sel_bg", t.get("primary_hover", "#e5e7eb")),
            "button_pressed": t.get("primary", "#22d3ee"),
            "backspace_bg": t.get("bg_card_alt", "#D9E0E8") if is_mono else t.get("danger", "#ef4444"),
            "backspace_color": t.get("text_primary", "#374151") if is_mono else "#ffffff",
            "backspace_hover": t.get("primary_hover", "#dc2626"),
            "backspace_pressed": t.get("primary_pressed", "#b91c1c"),
            "cancel_bg": t.get("nav_btn_disabled", "#64748b"),
            "cancel_color": t.get("text_primary", "#ffffff") if is_mono else "#ffffff",
            "accept_bg": t.get("primary", "#22c55e") if is_mono else t.get("success", "#22c55e"),
            "accept_color": t.get("text_primary", "#ffffff") if is_mono else "#ffffff",
        }

    def __init__(self, parent=None, initial_value: str = "", title: str = "Ingrese Valor", theme: str | None = None, allow_negative: bool = False, step=None, allow_decimal: bool = True):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.theme = theme
        self.allow_negative = bool(allow_negative)
        self.allow_decimal = bool(allow_decimal)
        self.step = float(step) if step is not None else None
        colors = self._colors_from_theme_manager() if theme is None else {
            **self._colors_from_theme_manager(),
            **self.THEMES.get(theme, {}),
        }
        self._colors = colors
        self._replace_on_first_input = bool(str(initial_value).strip())


        # Frameless + modal for full touch experience
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog)
        self.setModal(True)

    
        self.setStyleSheet(f"""
            QDialog {{
                background-color: {colors['dialog_bg']};
                border: 2px solid {colors['dialog_border']};
                border-radius: 12px;
            }}
                QLabel {{ color: {colors['title_color']}; }}
        """)


        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(15)

        # ── Título personalizado ──────────────────────────────────────────────────
        title_label = QLabel(title)  # Usa el parámetro title que pasas al __init__
        title_label.setAlignment(Qt.AlignCenter)
 
        title_label.setStyleSheet(f"""
            QLabel {{
                color: {colors['title_color']};
                font-size: 24px;
                font-weight: bold;
                background-color: {colors['title_bg']};
                padding: 12px;
                border: 2px solid {colors['dialog_border']};
            }}
        """)

        main_layout.addWidget(title_label)

        # ── Display (read-only value preview) ────────────────────────────────────
        self.display = QLineEdit(initial_value)
        self.display.setFixedHeight(70)
        self.display.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.display.setReadOnly(True)
        self.display.setFont(QFont("Arial", 36, QFont.Bold))
        self._update_display_style()

        main_layout.addWidget(self.display)

        # ── Keypad Grid ──────────────────────────────────────────────────────────
        keypad_layout = QGridLayout()
        keypad_layout.setSpacing(12)

        if self.allow_negative:
            keys = [
                ('1', 0, 0), ('2', 0, 1), ('3', 0, 2),
                ('4', 1, 0), ('5', 1, 1), ('6', 1, 2),
                ('7', 2, 0), ('8', 2, 1), ('9', 2, 2),
                ('+/−', 3, 0), ('.', 3, 1), ('0', 3, 2), ('⌫', 3, 3)
            ]
        else:
            keys = [
                ('1', 0, 0), ('2', 0, 1), ('3', 0, 2),
                ('4', 1, 0), ('5', 1, 1), ('6', 1, 2),
                ('7', 2, 0), ('8', 2, 1), ('9', 2, 2),
                ('.', 3, 0), ('0', 3, 1), ('⌫', 3, 2)
            ]

        button_font = QFont("Arial", 32, QFont.Bold)

        for key, row, col in keys:
            btn = QPushButton(key)
            btn.setFixedSize(90, 90)
            btn.setFont(button_font)

            if key == '⌫':
                btn.setStyleSheet(f"""
                    QPushButton {{
                        background-color: {colors['backspace_bg']};
                        color: {colors['backspace_color']};
                        border-radius: 12px;
                        border: none;
                    }}
                    QPushButton:hover {{ background-color: {colors['backspace_hover']}; }}
                    QPushButton:pressed {{ background-color: {colors['backspace_pressed']}; }}
                """)
                btn.clicked.connect(self._backspace)  # ← AGREGAR

            else:
                
                btn.setStyleSheet(f"""
                    QPushButton {{
                        font-size: 32px;
                        font-family: "Arial";
                        font-weight: bold;                                  
                        background-color: {colors['button_bg']};
                        color: {colors['button_color']};
                        border-radius: 12px;
                        border: 2px solid {colors['button_border']};
                    }}
                    QPushButton:hover {{ background-color: {colors['button_hover']}; }}
                    QPushButton:pressed {{ background-color: {colors['button_pressed']}; border-color: {colors['button_pressed']}; }}
                """)
                if key == '+/−':
                    btn.clicked.connect(self._toggle_sign)
                else:
                    if key == '.' and not self.allow_decimal:
                        btn.setEnabled(False)
                    btn.clicked.connect(lambda _, k=key: self._add_digit(k))


            keypad_layout.addWidget(btn, row, col)

        if self.step is not None:
            step_label = f"{int(self.step)}" if self.step.is_integer() else f"{self.step:g}"
            step_col = 4 if self.allow_negative else 3
            step_btn_style = f"""
                QPushButton {{
                    font-size: 26px;
                    font-family: "Arial";
                    font-weight: bold;
                    background-color: {colors['button_bg']};
                    color: {colors['button_color']};
                    border-radius: 12px;
                    border: 2px solid {colors['button_border']};
                }}
                QPushButton:hover {{ background-color: {colors['button_hover']}; }}
                QPushButton:pressed {{ background-color: {colors['button_pressed']}; border-color: {colors['button_pressed']}; }}
            """
            self.btn_step_plus = QPushButton(f"+{step_label}")
            self.btn_step_plus.setFixedSize(90, 90)
            self.btn_step_plus.setFont(button_font)
            self.btn_step_plus.setStyleSheet(step_btn_style)
            self.btn_step_plus.clicked.connect(lambda: self._apply_step(self.step))

            self.btn_step_minus = QPushButton(f"−{step_label}")
            self.btn_step_minus.setFixedSize(90, 90)
            self.btn_step_minus.setFont(button_font)
            self.btn_step_minus.setStyleSheet(step_btn_style)
            self.btn_step_minus.clicked.connect(lambda: self._apply_step(-self.step))

            keypad_layout.addWidget(self.btn_step_plus, 0, step_col)
            keypad_layout.addWidget(self.btn_step_minus, 1, step_col)

        main_layout.addLayout(keypad_layout)

        # ── Action Buttons (Cancel / Accept) ─────────────────────────────────────
        action_layout = QHBoxLayout()
        action_layout.setSpacing(20)

        cancel_btn = QPushButton("Cancelar")
        cancel_btn.setFixedHeight(70)
        cancel_btn.setFont(QFont("Arial", 24, QFont.Bold))
        cancel_btn.setStyleSheet(f"""
            QPushButton {{
                font-size: 24px;
                font-family: "Arial";
                font-weight: bold;
                background-color: {colors['cancel_bg']};
                color: {colors['cancel_color']};
                border-radius: 12px;
                border: none;
            }}
            QPushButton:hover {{ background-color: {colors['button_hover']}; }}
            QPushButton:pressed {{ background-color: {colors['button_pressed']}; }}
        """)
        cancel_btn.clicked.connect(self.reject)
        action_layout.addWidget(cancel_btn)

        accept_btn = QPushButton("ACEPTAR")
        accept_btn.setFixedHeight(70)
        accept_btn.setFont(QFont("Arial", 24, QFont.Bold))
        accept_btn.setStyleSheet(f"""
            QPushButton {{
                font-size: 24px;
                font-family: "Arial";
                font-weight: bold;
                background-color: {colors['accept_bg']};
                color: {colors['accept_color']};
                border-radius: 12px;
                border: none;
            }}
            QPushButton:hover {{ background-color: {colors['button_hover']}; }}
            QPushButton:pressed {{ background-color: {colors['button_pressed']}; }}
        """)
        accept_btn.clicked.connect(self.accept)
        action_layout.addWidget(accept_btn)

        main_layout.addLayout(action_layout)

    def _update_display_style(self):
        colors = self._colors
        bg = "#bfdbfe" if self._replace_on_first_input else colors["display_bg"]
        fg = "#0f172a" if self._replace_on_first_input else colors["display_color"]
        self.display.setStyleSheet(f"""
            QLineEdit {{
                font-size: 36px;
                font-family: "Arial";
                font-weight: bold;
                background-color: {bg};
                color: {fg};
                border: 2px solid {colors['display_border']};
                border-radius: 10px;
                padding: 0 15px;
            }}
        """)

    def _clear_replace_mode(self):
        if self._replace_on_first_input:
            self._replace_on_first_input = False
            self._update_display_style()

    def _toggle_sign(self):
        """Alterna el signo cuando allow_negative es verdadero."""
        if not self.allow_negative:
            return
        self._clear_replace_mode()
        current_text = self.display.text()
        if current_text.startswith("-"):
            self.display.setText(current_text[1:])
        else:
            self.display.setText("-" + current_text)

    def _apply_step(self, delta: float):
        self._clear_replace_mode()
        raw = self.display.text().strip()
        if not raw or raw in ("-", "+"):
            current = 0.0
        else:
            try:
                current = float(raw)
            except ValueError:
                current = 0.0
        result = current + float(delta)
        if not self.allow_negative:
            result = max(0.0, result)
        if float(result).is_integer():
            self.display.setText(str(int(round(result))))
        else:
            self.display.setText(f"{result:g}")

    def _add_digit(self, digit: str):
        """Append digit or decimal point to display."""
        if digit in ("+/−", "+/-", "-"):
            self._toggle_sign()
            return

        if digit == '.' and not self.allow_decimal:
            return

        if self._replace_on_first_input:
            self._clear_replace_mode()
            self.display.setText("0." if digit == "." else digit)
            return

        current_text = self.display.text()

        # Prevent decimal point when already present
        if digit == '.' and '.' in current_text:
            return

        # Replace leading zero with new digit (unless it's a decimal)
        if current_text == "0" and digit != ".":
            current_text = ""
        elif current_text == "-0" and digit != ".":
            current_text = "-"

        self.display.setText(current_text + digit)

    def _backspace(self):
        """Remove last character from display, or clear all when marked for replace."""
        if self._replace_on_first_input:
            self._clear_replace_mode()
            self.display.setText("")
            return
        current_text = self.display.text()
        self.display.setText(current_text[:-1] if current_text else "")

    def get_value(self): # Ya no necesita tipo hint float
        """
        Return the entered value as float or int, depending on if it contains a decimal point.
        Returns 0 if empty or invalid.
        """
        text = self.display.text().strip()
        if not text or text in (".", "-", "-."):
            return 0 # Default to int 0 if empty/invalid

        try:
            # Si el texto contiene un punto, es un float
            if '.' in text:
                return float(text)
            # Si no contiene un punto, es un entero
            else:
                return int(text)
        except ValueError:
            return 0 # Default to int 0 if conversion fails

