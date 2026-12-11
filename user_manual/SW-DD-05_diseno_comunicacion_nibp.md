# SW-DD-05 · Diseño detallado: Comunicación serial y baumanómetro (NIBP / SpO₂)

| Campo | Valor |
| :--- | :--- |
| **Proyecto** | Máquina de hemodiálisis — interfaz de terapia (Yeztli) |
| **Documento** | `SW-DD-05` Diseño de unidad Clase C: Comunicación serial y NIBP |
| **Revisión** | 00 |
| **Fecha** | 03 de diciembre de 2026 |
| **Versión de software** | 2.30.4 |
| **Clasificación** | Clase C (IEC 62304 §5.4) |

## 1. Objeto y alcance

Describir la comunicación serial con el controlador principal (tramas booleanas y analógicas con CRC-16) y con el módulo de presión arterial no invasiva y oximetría (NIBP / SpO₂).

## 2. Documentos y módulos de código asociados

- **Manuales del fabricante:** `docs/NIBP module-Tech.Descr. Doc.-Rev. 2.14.pdf`, `docs/Appendix TD NIBP2020 UP SpO2 Var_3 Rev. A.pdf`, `docs/NIBP_2020_UP_Combi-board_-_Broschuere_EN_-_Dok.-Rev._C.pdf`, `docs/PWA_module_-_Technical_Description_Doc.-Rev._E.pdf`, `docs/SPA_PhysioPortWin_Dok.-Rev._D.pdf`
- **Enlace serial con controlador:** `connection/serial_communication.py`, `connection/firmware_gateway.py`, `connection/telemetry_inlet.py`
- **Protocolo y enlace NIBP:** `connection/nibp_protocol.py`, `connection/nibp_par_communication.py`
- **Coordinador y configuración NIBP:** `gui/therapy/nibp_coordinator.py`, `gui/therapy/nibp_config_screen.py`
- **Presencia de conexión:** `gui/session/connection_presence.py`
- **Pruebas asociadas:** `tests/test_nibp_handle_frame.py`, `tests/test_nibp_protocol.py`, `tests/test_nibp.py`, `tests/test_serial_communication_mode.py`, `tests/test_gemma_state_machine.py`

## 3. Reglas de diseño y seguridad (Clase C)

1. **Integridad de tramas con el controlador (`RISK-004`):**
   - `connection/serial_communication.py` valida CRC-16 Modbus (`crcmod`) y longitud esperada (`EXPECTED_BOOLEAN_RESPONSE_SIZE`, `EXPECTED_ANALOG_RESPONSE_SIZE`).
   - Ante desconexión serial, `connection_presence.py` transiciona a `GemmaState.PZ` y bloquea controles clínicos en UI.
2. **Segregación de seguridad:**
   - Las paradas críticas (`D1`) son ejecutadas de forma autónoma por el firmware del controlador sin depender de la HMI Python.
3. **Validación de tramas NIBP con error (`RS-06`):**
   - Si el módulo baumanómetro responde con código de error en la trama, `nibp_par_communication.py` / `nibp_protocol.py` descartan la actualización clínica y no muestran valores residuales de sistólica, diastólica, media o frecuencia como medición válida.
4. **Operación por estados GEMMA (`RISK-005`):**
   - `nibp_coordinator.py` habilita streaming SpO₂ en `F1`, `D3`, `A3` y mediciones automáticas NIBP en `F1` y `D3`. La configuración del módulo y de Kt/V se persiste en `config/devices_config.json`.

## 4. Interfaces de entrada/salida

- **Entradas:** tramas seriales del controlador (PLC/MCU) y tramas NIBP/SpO₂ (`pyserial`).
- **Salidas:** comandos/setpoints con CRC al controlador, comandos de configuración/medición/reset al baumanómetro y actualización de signos vitales en `DialysisScreen`.
