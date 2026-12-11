# SW-TR-01 · Matriz de trazabilidad

| Campo | Valor |
| :--- | :--- |
| **Proyecto** | Máquina de hemodiálisis — interfaz de terapia |
| **Documento** | `SW-TR-01` Trazabilidad de la línea base 2.30.4 |
| **Revisión** | 00 |
| **Fecha** | 02 de diciembre de 2026 |
| **Versión de software** | 2.30.4 |

## 1. Objeto

Relacionar cada requisito de `SW-RS-01` con el riesgo si no se cumple y con la prueba que lo demuestra, enlazado con la matriz viva de riesgos GEMMA en [03_matriz_trazabilidad_iec62304_iso14971.md](03_matriz_trazabilidad_iec62304_iso14971.md). Una casilla en pendiente no es un cumplimiento. Es trabajo abierto. No se llena con una prueba que no se haya vuelto a ejecutar sobre la versión `2.30.4`.

## 2. Matriz

| Requisito | Riesgo si falla | Prueba prevista | Estado en 2.30.4 |
| :--- | :--- | :--- | :--- |
| `RS-01` | Infusión de heparina dentro de la última media hora | `tests/test_heparin_time.py` | Cumple en `2.30.4` (`03/12/2026`, `pytest`) |
| `RS-02` | El operador cambia el tiempo ya iniciada la terapia | `tests/test_cofepris_requirements.py::test_rs02_heparin_time_locked_during_running_and_paused` | Cumple en `2.30.4` (`03/12/2026`, `pytest`) |
| `RS-03` | La dosis enviada no corresponde al tiempo y al flujo | `tests/test_cofepris_requirements.py::test_rs03_heparin_dosage_calculation_uses_hours_times_flow` | Cumple en `2.30.4` (`03/12/2026`, `pytest`) |
| `RS-04` | Ultrafiltración por encima de 2.00 L/h | `tests/test_cofepris_requirements.py::test_rs04_uf_rate_limit_blocks_above_2_00_lh` | Cumple en `2.30.4` (`03/12/2026`, `pytest`) |
| `RS-05` | Se guarda o se muestra un Kt/V que no es el de la sesión | `tests/test_ktv_calculator_ionic.py` | Cumple en `2.30.4` (`03/12/2026`, `pytest`) |
| `RS-06` | Una toma fallida aparece como presión del paciente | `tests/test_nibp_handle_frame.py` | Cumple en `2.30.4` (`03/12/2026`, `pytest`) |
| `RS-07` | El operador no alcanza el parámetro durante la terapia | `tests/test_treatment_mode_navigation.py` | Cumple en `2.30.4` (`03/12/2026`, `pytest`) |
| `RS-08` | La versión del equipo no se puede identificar | `tests/test_cofepris_requirements.py::test_rs08_version_matches_baseline` | Cumple en `_version.py`: `2.30.4`. Falta lectura visual en pantalla |

## 3. Cómo se cierra una fila

- Se ejecuta la prueba sobre el commit de la versión.
- Se guarda el resultado con la fecha y la versión.
- El estado pasa a cumple, o se abre una anomalía en `SW-AN-01`.

Las pruebas ya existentes en el repositorio sirven como método. No sirven como evidencia de esta línea base hasta que se corran otra vez y se anote el resultado en esta matriz.

## 4. Relación con el riesgo del dispositivo

Cada fila de clase C de `SW-RS-01` debe tener su entrada en el expediente de gestión de riesgos del dispositivo, conforme a ISO 14971. Esta matriz no sustituye ese expediente. Le da al software el identificador con el que el riesgo se puede seguir.

## Firmas

| Rol | Nombre | Firma | Fecha |
| :--- | :--- | :--- | :--- |
| Elaboró | Miguel Espinoza | | 02/12/2026 |
| Revisó | | | |
| Aprobó | | | |
