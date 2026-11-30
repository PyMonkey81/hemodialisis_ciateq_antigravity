# Plantilla Inicial: Matriz de Trazabilidad (ISO 14971 ↔ IEC 62304 ↔ GEMMA)

> [!NOTE]
> Este documento sirve como base técnica para alinear el diseño **GEMMA** de la aplicación **Yeztli** con los entregables de **IEC 62304** (Clase C) e **ISO 14971** ante revisión regulatoria (COFEPRIS / Tercero Autorizado). Los campos marcados como *Pendiente* deben completarse con los resultados de análisis de riesgos clínicos y pruebas del firmware/hardware.

---

## 1. Principio de Segregación de Seguridad (IEC 62304 §5.3.5)

- **Canal de Control / HMI (Python + PySide6):** gobierna los modos operativos mediante `AppStateManager` (`GemmaState`), bloquea acciones inválidas en interfaz, registra trazabilidad (`state_history`, `CsvLogger`, `TherapySessionTracker`) y refleja estados de falla.
- **Canal de Protección / Firmware (Controlador + Supervisor):** ejecuta de forma autónoma las acciones críticas de seguridad (`D1`: paro de bomba de sangre, cierre de clamp venoso, corte de UF y calentamiento) sin depender de la PC/HMI.

---

## 2. Matriz de Trazabilidad (Riesgo ↔ Requisito ↔ GEMMA ↔ Código ↔ Prueba)

| ID Riesgo (ISO 14971) | Peligro / Situación peligrosa | ID Requisito (IEC 62304 §5.2) | Regla / Transición GEMMA | Implementación verificada en código | Evidencia / Caso de Prueba (§5.5–5.7) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `RISK-001` | Inicio de terapia sin preparación/cebado ni verificación de parámetros | `SRS-GEMMA-001` | Prohibir salto directo `A1 → F1`; exigir paso por `F2` (`READY`) | `core/state_manager.py` (`GEMMA_ALLOWED_TRANSITIONS`), `logic/start_checklist.py` (`missing_start_items`) | `tests/test_gemma_state_machine.py::test_illegal_transitions_are_blocked`, `test_normal_therapy_cycle` |
| `RISK-002` | Alarma crítica activa (aire en línea, presión crítica, conductividad fuera de banda) sin contención ni bloqueo | `SRS-GEMMA-002` | Alarma crítica fuerza `(*) → D1 → D2` y bloquea `start_treatment()` | `gui/session/active_alarms.py` (`_sync_gemma_with_alarms`), `core/treatment_controller.py` (`start_treatment`) | `tests/test_gemma_state_machine.py::test_critical_alarm_drives_d1_d2_and_clear_moves_to_a5`, `test_start_treatment_blocked_during_active_fault` |
| `RISK-003` | Reanudación directa tras fallo sin diagnóstico ni confirmación de operador | `SRS-GEMMA-003` | Prohibir `D1/D2 → A1` y `D1/D2 → F1`; exigir `D1 → D2 → A5 → (A3 \| A6 → A1)` | `core/state_manager.py` (`recover_from_fault`, `reset_to_idle`), `gui/therapy/alarms_screen.py` (`acknowledge_all_alarms`) | `tests/test_gemma_state_machine.py::test_recover_from_fault_to_pause_and_to_idle`, `test_fault_recovery_via_reset_to_idle` |
| `RISK-004` | Pérdida de enlace serial con el controlador durante operación o reposo | `SRS-GEMMA-004` | Transición a `PZ` al desconectar y retorno `PZ → A1` al reconectar; bloqueo de controles en UI | `gui/session/connection_presence.py` (`_set_ui_connected_state`), `gui/shell/main_shell.py` (`_handle_disconnected_state`) | `tests/test_gemma_state_machine.py::test_pz_disconnect_and_reconnect` |
| `RISK-005` | Desviación recuperable de dializado (*Bypass* `9` o *UF Off* `12`) confundida con cebado | `SRS-GEMMA-005` | Mapear estados `9` y `12` a `D3` (modo degradado) con retorno controlado a `F1` | `core/hardware_state_mapper.py` (`STATUS_TO_GEMMA`), `core/ktv/ktv_controller.py`, `gui/therapy/nibp_coordinator.py` | `tests/test_gemma_state_machine.py::test_degraded_mode_d3_bypass_and_uf_off`, `test_hardware_codes_map_to_expected_gemma_states` |
| `RISK-006` | Edición de parámetros clínicos o limpieza accidental durante falla o desinfección | `SRS-GEMMA-006` | Bloqueo de controles clínicos y botones en `PZ`, `F3`, `D1`, `D2`, `A5` | `gui/screen_state_manager.py` (`update_all_screens`), métodos `update_gemma_state()` en las 8 pantallas | `tests/test_gemma_state_machine.py::test_screen_state_manager_propagates_gemma_state`, `tests/test_ui_paint_smoke.py` |
| `RISK-007` | Sobrepasar el tiempo de terapia programado sin detener intercambio ni cerrar registros | `SRS-GEMMA-007` | Al llegar `remaining <= 0` en `F1` (`14`), pausar en bypass una sola vez y cerrar registros (`therapy_records_closed`) | `core/treatment_controller.py` (`update_therapy_times`, `pause_treatment`, `close_therapy_records_on_timeout`), `connection/telemetry_inlet.py` | `tests/test_therapy_time_ui_sync.py` *(Pendiente: agregar test unitario específico de timeout bypass)* |
| `RISK-008` | Modificar duración de terapia en `RUNNING`/`PAUSED` a un valor menor al transcurrido o incompatible con heparina | `SRS-GEMMA-008` | Validar `new_total > elapsed` y regla de últimos 30 min antes de mutar estado o persistir | `gui/therapy/heparin_coordinator.py` (`_validate_heparin_on_therapy_time_change`, `write_local_setpoint`) | `tests/test_heparin_time.py` *(Pendiente: agregar test específico de rechazo en `RUNNING`/`PAUSED`)* |
| `RISK-009` | Recorte o paro automático de heparina cuando la infusión está deshabilitada | `SRS-GEMMA-009` | Si `heparineInfusionEnabled == 0`, omitir validación/recorte y mantener `_heparin_auto_stop_latched = False` | `gui/therapy/heparin_coordinator.py` (`_validate_and_clamp_heparin_auto_stop_time`, `_apply_heparin_auto_trim_on_running`, `_update_heparin_auto_stop_timer`) | *(Pendiente: agregar caso unitario con `heparineInfusionEnabled = 0`)* |
| `RISK-010` | Acceso no autorizado de operador a funciones de servicio técnico durante terapia | `SRS-GEMMA-010` | Acceso a `F4` bloqueado en `F1`/`D3`/`A3`; requiere secuencia de 5 toques + código (`config/service_access.json`) | `gui/therapy/main_screen.py` (`_on_brand_tapped`), `gui/shell/main_shell.py` (`show_options_screen`) | *(Pendiente: agregar test unitario de 5 toques, timeout 2 s y validación de código)* |

---

## 3. Inventario Inicial de SOUP (IEC 62304 §5.3.3 / §8.1.2)

| Componente SOUP | Rol en la aplicación | Riesgo ante fallo del SOUP | Control / Mitigación |
| :--- | :--- | :--- | :--- |
| **Python 3.12** | Intérprete de la HMI y lógica de sesión | Bloqueo o cierre inesperado de la HMI | Canal supervisor en firmware ejecuta `D1` de forma autónoma; `faulthandler` en `var/log/hemodialisis_fault.log` |
| **PySide6 (Qt 6)** | Interfaz gráfica, señales y temporizadores UI | Congelamiento visual o fallo de renderizado | Pruebas `test_ui_paint_smoke.py`; comandos críticos protegidos en firmware |
| **pyserial** | Comunicación serial con controlador principal | Pérdida o corrupción de tramas | CRC-16 Modbus en `connection/serial_communication.py`; transición a `PZ` en desconexión |
| **crcmod** | Verificación de integridad de tramas seriales | Falsa aceptación de trama corrupta | Validación de tamaño de trama (`EXPECTED_BOOLEAN_RESPONSE_SIZE`, `EXPECTED_ANALOG_RESPONSE_SIZE`) |
| **pyqtgraph / numpy** | Gráficas de presión y perfiles | Error visual en gráfica | Cálculo clínico desacoplado en `logic/` |

*(Nota: fijar las versiones exactas de cada SOUP en un archivo `requirements.txt` congelado antes de someter el expediente).*

---

## 4. Checklist de Evidencias Faltantes para Expediente COFEPRIS
- [ ] Exportar `pip freeze` a `requirements.txt` con versiones exactas de todos los SOUP.
- [ ] Documentar el protocolo de seguridad del **firmware** (confirmando que `D1` actúa independientemente de la HMI Python).
- [ ] Completar los 3 casos de prueba unitarios marcados como *Pendiente* en la Sección 2 (`RISK-007`, `RISK-008`, `RISK-010` y `RISK-009`).
- [ ] Generar acta de revisión de riesgos clínicos (ISO 14971) firmada por ingeniería biomédica y responsable sanitario.
