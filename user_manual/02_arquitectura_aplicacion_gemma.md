# Arquitectura de la Aplicación Yeztli bajo la Metodología GEMMA

> [!NOTE]
> Este documento describe cómo está estructurada actualmente la aplicación de hemodiálisis **Yeztli** bajo **GEMMA**. Debe mantenerse actualizado conforme se agreguen módulos, pantallas o reglas clínicas para servir como base del manual de usuario final.

---

## 1. Núcleo de Estados (`core/state_manager.py`)

El gestor centralizado `AppStateManager` mantiene `current_gemma_state: GemmaState` como fuente de verdad, junto con `current_substate: str` y la propiedad derivada `current_phase: TreatmentPhase` (capa de compatibilidad para componentes y pruebas heredadas).

### Estados GEMMA implementados (`GemmaState`)
| Código | Familia | Significado en la aplicación | Fase derivada (`TreatmentPhase`) |
| :---: | :---: | :--- | :--- |
| `PZ` | `PZ` | Sin alimentación / enlace serial desconectado | `IDLE` |
| `A1` | `A` | Parada en estado inicial (`ESPERA`) | `IDLE` |
| `A2` | `A` | Parada solicitada a fin de terapia | `FINISHING` |
| `A3` | `A` | Parada en estado determinado (`PAUSA`) | `PAUSED` |
| `A4` | `A` | Parada obtenida (`TRATAMIENTO DETENIDO` / `Cerrado`) | `IDLE` |
| `A5` | `A` | Preparación para reanudación tras defecto | `ERROR` |
| `A6` | `A` | Puesta en estado inicial (reset controlado) | `IDLE` |
| `F1` | `F` | Producción normal (Terapia en curso, estado `14`) | `RUNNING` |
| `F2` | `F` | Marcha de preparación (Cebado `2..8` y `13: LISTO`) | `PREPARING` / `READY` |
| `F3` | `F` | Marcha de cierre (Limpieza y desinfección, `mode == 3`) | `CLEANING` |
| `F4` | `F` | Marcha de verificación / Servicio técnico | `IDLE` |
| `D1` | `D` | Parada de emergencia / alarma crítica activa | `ERROR` |
| `D2` | `D` | Diagnóstico y tratamiento de fallos | `ERROR` |
| `D3` | `D` | Producción en modo degradado (`9: Bypass`, `12: Ultrafilt. Off`) | `RUNNING` |

### Reglas clave de transición (`GEMMA_ALLOWED_TRANSITIONS`)
- **Terapia normal:** `A1 → F2 → F1 → A3 ↔ F1 → A2 → A4 → A1`.
- **Modo degradado:** `F1 ↔ D3` (y desde `D3` hacia `A3`, `A4`, `D1` o `PZ`).
- **Limpieza:** `A1 → F3 → A4 → A1`.
- **Servicio / Verificación:** `A1 ↔ F4`.
- **Falla y recuperación:** `(*) → D1 → D2 → A5 → (A3 | A6 → A1)` mediante `AppStateManager.recover_from_fault(...)` y `reset_to_idle(...)`.
- **Desconexión serial:** `(*) → PZ → A1`.

---

## 2. Mapeo de Hardware y Telemetría

- **`core/hardware_state_mapper.py`:** `HardwareStateMapper.get_gemma_state(status_code, treatment_mode)` traduce:
  - `1` → `A1` (`ESPERA`)
  - `2..8` → `F2` (`PREPARING`)
  - `9` (`Bypass`) y `12` (`Ultrafilt. Off`) → `D3`
  - `10` (`Cerrado`) y `16` (`TRATAMIENTO DETENIDO`) → `A4`
  - `13` (`LISTO PARA INICIAR`) → `F2` (`READY`)
  - `14` (`TERAPIA EN CURSO`) → `F1` (`RUNNING`)
  - `15` (`PAUSA`) → `A3` (`PAUSED`)
  - `treatment_mode == 3` (`2..6`) → `F3` (`CLEANING` / `PREPARING`)
- **`connection/telemetry_inlet.py`:** sincroniza `treatmentModeSelection` y `primingProcessStatus` con `set_gemma_state(...)`. En estado `14` limpia `therapy_finished_by_time` y `bypass_pause_sent`; en estado `15` muestra `"TERAPIA\nFINALIZADA"` si terminó por tiempo.
- **`gui/session/hardware_state_sync.py`:** sincronización inicial al conectar usando `get_gemma_state` / `set_gemma_state`.
- **`gui/session/connection_presence.py`:** transiciona a `GemmaState.PZ` al perder enlace serial y `PZ → A1` al reconectar.
- **`gui/session/cleaning_session.py`:** gestiona la limpieza con `F3 → A4 → A1`.

---

## 3. Alarmas y Seguridad Clínica

- **`core/alarms.py` y `core/alarm_config_manager.py`:** monitorean alarmas digitales/analógicas excluyendo tags de límites (`CALC_COND_BAND`, `CALC_WATER_PRESS_LIMITS`, `dialyConductHiLimitBand`, `dialyConductLoLimitBand`, `dialyLineWaterPresHiLimit`, `dialyLineWaterPresLoLimit`).
- **`gui/session/active_alarms.py`:** al activarse una alarma crítica (`CRITICA`, `CRITICAL`, `ALTA`, `HIGH`), transiciona `(*) → D1 → D2`. Al normalizarse todas las alarmas, avanza `D2 → A5`.
- **`gui/therapy/alarms_screen.py`:** `acknowledge_all_alarms()` reconoce/silencia alarmas y, si la máquina está en `A5`, ejecuta `recover_from_fault(...)`.

---

## 4. Controladores y Coordinadores

- **`core/treatment_controller.py`:**
  - Bloquea `start_treatment()` en `D1`/`D2` y en `PAUSED` cuando `therapy_records_closed` está activa.
  - Al llegar el reloj a `0` en `RUNNING` (`status_code == 14`), marca `bypass_pause_sent` y `therapy_finished_by_time`, pausa en bypass (`pause_treatment()`) y cierra registros una sola vez (`close_therapy_records_on_timeout()`).
  - Mantiene `current_substate` sincronizado (`"TERAPIA_FINALIZADA_BYPASS"`, `"PAUSA"`, `"LISTO"`, `"DETENIDO"`).
- **`core/ktv/ktv_controller.py` y `connection/bioz_urea_controller.py`:** operan en `F1` y `D3`, pausan en `A3` y finalizan/abortan al salir a `A1`/`A4`/`A6`/`F3`.
- **`gui/therapy/nibp_coordinator.py`:** habilita streaming SpO₂ en `F1`/`D3`/`A3` y mediciones automáticas en `F1`/`D3`.
- **`gui/therapy/heparin_coordinator.py`:**
  - Si `heparineInfusionEnabled == 0`, omite validación, recorte y paro automático.
  - En `RUNNING`/`PAUSED` valida cambios de duración antes de guardar (`_validate_heparin_on_therapy_time_change`) y recalcula la tasa de UF (`recalculate_and_write_uf_rate()`).

---

## 5. Interfaz Gráfica (`gui/`)

- **Shell principal (`gui/shell/main_shell.py`):**
  - **Encabezado:** estado de alarmas, proceso actual, modo de tratamiento (clic abre `TreatmentModeDialog` en `A1` o `F2` sin cebado activo), tiempo restante (clic abre `TherapyTimeInfoDialog` con edición de `Tiempo Programado`), y botón de paciente (`date_time_label` con recorte a 2 líneas que abre `PatientConfigScreen`).
  - **Barra de navegación:** habilita botones según fase y reglas GEMMA (`D1/D2`, `A5`, `D3`, `F4`). El botón `Finalizar\nTerapia` (`#DD2911`) solicita doble confirmación para `end_therapy()`. No existe botón visible de `Servicio`.
  - **Pie de página:** avisos cortos a la izquierda y reloj (`%d/%m/%Y %H:%M:%S`) a la derecha.
- **Acceso a Modo Servicio (`gui/therapy/main_screen.py`):**
  - 5 toques seguidos (< 2 s entre toques) sobre `"Yeztli"` abren `NumpadDialog`; bloqueado en `F1`, `D3`, `A3` (`RUNNING`/`PAUSED`).
  - Lee `config/service_access.json` (`"code"`, por defecto `"2300"`). Con código correcto emite `service_access_granted` → `show_options_screen()` (`A1 → F4`).
- **Pantallas con `update_gemma_state(gemma_state)` (`gui/screen_state_manager.py`):**
  - `dialysis_screenV2.py`:
    - *Circuito de Sangre:* flujo sanguíneo táctil (`bfr_value`, `step=50`), botones `"−"`/`"+"` de 50 mL/min y botón `Encender`/`Detener` bomba de sangre.
    - *Circuito Dializador:* temperatura táctil (`temp_value`, `step=1`, `allow_decimal=False` sobre `dialyTempControlSetPoint`), flujo dializado táctil (`dfr_val_label`, `step=50`, conversión ciclos ↔ mL/min sobre `balanceChamberSetTiming`), conductividad táctil (`cond_val`, `step=0.1` sobre `dialyCondControlSetPoint` manteniendo lectura `dialyCondVariableData` con 2 decimales) y botón `Perfil Na+` / `Perfil Na+ ACTIVO`.
    - *Ultrafiltración (UF):* objetivo (`uf_goal_val`, `step=0.1`), tasa (`uf_rate_val`, `step=0.1`), botón `Perfil UF` / `Perfil UF ACTIVO`, UF removida (`uf_rem_val`) y Kt/V acumulado (`ktv_val`).
    - *Signos Vitales:* P.A., FC, SpO₂, botón `MEDIR AHORA` arriba y `HISTORIAL` / `LÍMITES` abajo.
    - Controles bloqueados en `PZ`, `F3`, `D1`, `D2`, `A5`.
  - `gui/shell/side_indicators.py`: barra izquierda (`ART`, `VEN`) y barra derecha (`PTM` `0..400 mmHg` alimentado por `CALC_PTM` y `COND.` alimentado por `dialyCondVariableData`).
  - `gui/shell/main_shell.py` (`_open_stack_widget_modal`): `heparin_config_screenV2.py` (`Heparina`), `conductivity_profile_screen.py` (`Perfil Na+`) y `uf_profile_screen.py` (`Perfil UF`) se abren como `QDialog` modales sin marco centrados sobre Diálisis y regresan a su índice original en `screen_stack` al cerrar.
  - `therapy_config_screenV2.py` (llenado de filtro, `Historial` y `Cerrar`), `nibp_config_screen.py` (*Configuración de dispositivos*: Baumanómetro + frecuencia automática `Kt/V` + guardado en `config/devices_config.json`), `ktv_screen.py`, `cleaning_screen.py`, `maintenance_screen.py`.
- **Modales tematizados (`gui/components/`):** `numpad_modal.py` (con argumento opcional `step` para botones `+step`/`−step` y `allow_decimal`), `keyboard_modal.py`, `treatment_mode_modal.py`, `therapy_time_modal.py` usan `ThemeManager.get_tokens()`.

---

## 6. Pruebas Automatizadas
- `tests/test_gemma_state_machine.py` valida transiciones GEMMA, mapeo de hardware, alarmas (`D1 → D2 → A5`), recuperación (`recover_from_fault`), limpieza (`F3 → A4 → A1`), desconexión (`PZ ↔ A1`), `ScreenStateManager` y `modo_de_gemma`.

---

## 7. Registro de Actualizaciones
| Fecha | Cambio | Archivos principales |
| :--- | :--- | :--- |
| 2026-11-19 | Núcleo GEMMA, mapeador de hardware, alarmas y pruebas base | `core/state_manager.py`, `core/hardware_state_mapper.py`, `gui/session/active_alarms.py`, `tests/test_gemma_state_machine.py` |
| 2026-11-19 | Paridad clínica: pausa en bypass por tiempo, heparina apagada, silenciar alarma, conductividad real y validación de duración | `core/treatment_controller.py`, `connection/telemetry_inlet.py`, `gui/therapy/heparin_coordinator.py`, `gui/therapy/alarms_screen.py` |
| 2026-11-19 | Migración completa de sesiones, coordinadores, zona `PZ` y 8 pantallas a `GemmaState` | `gui/session/*.py`, `gui/shell/main_shell.py`, `gui/screen_state_manager.py`, `gui/therapy/*.py` |
| 2026-11-19 | Flujo de sangre y UF táctiles en diálisis; modo de terapia y tiempos en popups del encabezado; paciente en encabezado y pie con reloj | `gui/therapy/dialysis_screenV2.py`, `gui/components/treatment_mode_modal.py`, `gui/components/therapy_time_modal.py`, `logic/calculos.py` |
| 2026-11-20 | Acceso oculto a Servicio por 5 toques en `"Yeztli"` con código en `config/service_access.json` y log de `faulthandler` separado | `gui/therapy/main_screen.py`, `gui/shell/main_shell.py`, `main.py` |
| 2026-12-03 | Diálisis directa (temp/Qd/cond/UF), perfiles Na+/UF y heparina modales, configuración de dispositivos (`devices_config.json`) y barra lateral PTM | `gui/therapy/dialysis_screenV2.py`, `gui/therapy/therapy_config_screenV2.py`, `gui/therapy/nibp_config_screen.py`, `gui/shell/main_shell.py`, `gui/shell/side_indicators.py` |
