# SW-DD-04 · Diseño detallado: Cálculo de Kt/V iónico

| Campo | Valor |
| :--- | :--- |
| **Proyecto** | Máquina de hemodiálisis — interfaz de terapia (Yeztli) |
| **Documento** | `SW-DD-04` Diseño de unidad Clase C: Kt/V iónico |
| **Revisión** | 00 |
| **Fecha** | 03 de diciembre de 2026 |
| **Versión de software** | 2.30.4 |
| **Clasificación** | Clase C (IEC 62304 §5.4) |

## 1. Objeto y alcance

Describir la lógica de cálculo de dialisancia iónica, Kt/V acumulado y proyectado, el flujo GRAFCET de medición y la configuración de frecuencia automática.

## 2. Documentos y módulos de código asociados

- **Documentos de referencia:** `docs/grafcet_ktv.docx`, `docs/Determinación de KtV por conductividad electrica.docx`
- **Cálculo clínico:** `logic/ktv_calculator.py`, `logic/heitmann.py`
- **Controlador y máquina de estados Kt/V:** `core/ktv/ktv_controller.py` (`set_automatic_frequency`, `get_automatic_frequency_minutes`), `core/ktv/ktv_grafcet.py`
- **Pantalla Kt/V:** `gui/therapy/ktv_screen.py`
- **Configuración de frecuencia automática:** `gui/therapy/nibp_config_screen.py` (card `Kt/V`, persistido en `config/devices_config.json`)
- **Pruebas asociadas:** `tests/test_ktv_calculator_ionic.py`, `tests/test_ktv_corrections.py`, `tests/test_ktv_connection_message_once.py`

## 3. Reglas de diseño y seguridad (Clase C)

1. **Kt/V proyectado vs. acumulado (`RS-05`):**
   - Durante la sesión en curso, la interfaz muestra `ktv_projectado` en `DialysisScreen`.
   - El valor persistido al finalizar o detener la sesión es el **Kt/V acumulado**, sumando cada dialisancia válida por su intervalo real. La primera dialisancia válida no cubre retroactivamente el tiempo ya transcurrido.
2. **Operación por estados GEMMA (`RISK-005`):**
   - `ktv_controller.py` opera únicamente en `F1` y `D3`, pausa en `A3` y finaliza/aborta al transicionar a `A1`, `A4`, `A6` o `F3`.
3. **Frecuencia automática:**
   - Configurable en `15 minutos`, `30 minutos` o `Deshabilitado` (`0`) desde *Configuración de dispositivos*; `ktv_screen.py` muestra la frecuencia en etiqueta de solo lectura y conserva el botón `Iniciar Cálculo Kt/V Manual`.

## 4. Interfaces de entrada/salida

- **Entradas:** datos de conductividad/sensor de dialisancia, datos antropométricos del paciente (`Heitmann`), estado GEMMA y tiempo de terapia.
- **Salidas:** `ktv_projectado`, `ktv_acumulado`, registro histórico de sesión.
