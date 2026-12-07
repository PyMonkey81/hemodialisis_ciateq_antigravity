# SW-DD-03 · Diseño detallado: Temperatura, conductividad y flujo de dializante

| Campo | Valor |
| :--- | :--- |
| **Proyecto** | Máquina de hemodiálisis — interfaz de terapia (Yeztli) |
| **Documento** | `SW-DD-03` Diseño de unidad Clase C: Dializante |
| **Revisión** | 00 |
| **Fecha** | 03 de diciembre de 2026 |
| **Versión de software** | 2.30.4 |
| **Clasificación** | Clase C (IEC 62304 §5.4) |

## 1. Objeto y alcance

Describir el diseño de visualización y ajuste directo en diálisis para temperatura del dializante, conductividad (incluyendo perfil Na+) y flujo de dializante.

## 2. Documentos y módulos de código asociados

- **Conversión ciclos ↔ flujo:** `logic/calculos.py` (`convertir_ciclos_a_flujo`, `convertir_flujo_a_ciclos`)
- **Modelo de perfil de conductividad:** `logic/conductivity_profile.py` (`ConductivityProfile`)
- **Coordinador de perfiles:** `gui/therapy/profile_coordinator.py` (`set_conductivity_profile`, `disable_conductivity_profile`, `can_configure_conductivity_profile`)
- **Pantalla de diálisis:** `gui/therapy/dialysis_screenV2.py` (`_open_temperature_numpad`, `_open_dialysate_flow_numpad`, `_open_conductivity_numpad`)
- **Pantalla de perfil Na+ (modal):** `gui/therapy/conductivity_profile_screen.py` (`ConductivityProfileScreen`)
- **Barra lateral de conductividad:** `gui/shell/side_indicators.py` (`conductivity_bar`)
- **Pruebas asociadas:** `tests/test_treatment_mode_navigation.py`, `tests/test_gemma_state_machine.py`

## 3. Reglas de diseño y seguridad (Clase C / B)

1. **Ajuste directo en pantalla de diálisis (`RS-07`):**
   - **Temperatura:** el display muestra la lectura del sensor (`dialyTempIFProcessData`, 1 decimal). Al tocarlo abre `NumpadDialog` con `step=1` y `allow_decimal=False`, inicializado desde el setpoint `dialyTempControlSetPoint` redondeado a entero, y escribe un entero en `dialyTempControlSetPoint`.
   - **Flujo de dializado:** abre `NumpadDialog` en `mL/min` (`step=50`). Si `balanceChamberSetTiming` está en ciclos (`< 50`), convierte con `convertir_ciclos_a_flujo` como valor inicial y al aceptar convierte con `convertir_flujo_a_ciclos` antes de escribir `balanceChamberSetTiming`.
   - **Conductividad:** el display muestra la lectura `dialyCondVariableData` con 2 decimales. Al tocarlo abre `NumpadDialog` con `step=0.1` inicializado desde `dialyCondControlSetPoint` y escribe `dialyCondControlSetPoint`.
2. **Perfil Na+:**
   - Se abre como diálogo modal desde `DialysisScreen` previa validación de `can_configure_conductivity_profile()` y actualiza dinámicamente el setpoint durante la terapia.
3. **Bloqueo en estados de falla/limpieza (`RISK-006`):**
   - Todos los controles táctiles y botones de perfil se deshabilitan en `PZ`, `F3`, `D1`, `D2`, `A5`.

## 4. Interfaces de entrada/salida

- **Entradas:** `dialyTempIFProcessData`, `dialyTempControlSetPoint`, `dialyCondVariableData`, `dialyCondControlSetPoint`, `balanceChamberSetTiming`.
- **Salidas:** `dialyTempControlSetPoint`, `dialyCondControlSetPoint`, `balanceChamberSetTiming` (en ciclos/timing).
