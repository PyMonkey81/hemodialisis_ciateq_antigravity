# SW-DD-02 · Diseño detallado: Ultrafiltración y perfil UF

| Campo | Valor |
| :--- | :--- |
| **Proyecto** | Máquina de hemodiálisis — interfaz de terapia (Yeztli) |
| **Documento** | `SW-DD-02` Diseño de unidad Clase C: Ultrafiltración |
| **Revisión** | 00 |
| **Fecha** | 03 de diciembre de 2026 |
| **Versión de software** | 2.30.4 |
| **Clasificación** | Clase C (IEC 62304 §5.4) |

## 1. Objeto y alcance

Describir el diseño de control, límites clínicos, conversiones de unidades y perfiles de ultrafiltración (UF) de la interfaz de terapia.

## 2. Documentos y módulos de código asociados

- **Cálculos y conversiones:** `logic/calculos.py` (`convertir_litros_h_a_ml_min`, `convertir_ml_min_a_litros_h`, `calcular_tasa_uf_desde_objetivo`, `calculo_ptm`)
- **Volumen removido:** `logic/uf_volume.py` (`litros_removidos`)
- **Modelo de perfil UF:** `logic/uf_profile.py` (`UFProfile`)
- **Coordinador de perfiles:** `gui/therapy/profile_coordinator.py` (`set_uf_profile`, `disable_uf_profile`, `can_configure_uf_profile`)
- **Pantalla de diálisis:** `gui/therapy/dialysis_screenV2.py` (`_open_uf_goal_numpad`, `_open_uf_rate_numpad`)
- **Pantalla de perfil UF (modal):** `gui/therapy/uf_profile_screen.py` (`UFProfileScreen`)
- **Pruebas asociadas:** `tests/test_uf_profile_fix.py`, `tests/test_uf_removed_is_pulse_count.py`, `tests/test_treatment_mode_navigation.py`

## 3. Reglas de diseño y seguridad (Clase C)

1. **Límite máximo de tasa UF (`RS-04`):**
   - La tasa de ultrafiltración programable por el operador no excede `4.00 L/h`. Valores superiores se rechazan sin escribirse al tag `ultraFilterPumpSpeed`. El editor de la forma del perfil conserva su límite de `2.00 L/h`.
2. **Conversión clínica:**
   - La interfaz opera en `L/h` (`step=0.1` en `NumpadDialog`) y convierte a `mL/min` mediante `convertir_litros_h_a_ml_min` antes de emitir `ultraFilterPumpSpeed`.
   - Al editar `Objetivo Total UF (L)` (`step=0.1`), `calcular_tasa_uf_desde_objetivo` recalcula la tasa necesaria según el tiempo de terapia restante/programado.
3. **Volumen removido y PTM:**
   - `litros_removidos(ultraFilterCycleCount)` calcula la UF removida acumulada.
   - `calculo_ptm(...)` alimenta `CALC_PTM`, mostrado en la barra lateral derecha (`gui/shell/side_indicators.py`, escala `0..400 mmHg`).
4. **Perfil de UF:**
   - Soporta modos `NONE`, `LINEAR`, `STEP` y `EXP` sobre 6 segmentos. Se abre en diálogo modal desde `DialysisScreen` previa validación de `can_configure_uf_profile()`.
   - La forma comienza al activarse y se escala para retirar el objetivo menos el volumen por pulsos durante el tiempo restante. El escalado no modifica el objetivo.
   - Al cambiar el objetivo se recalcula la escala sin reiniciar la forma. Se rechazan perfiles u objetivos que requieran superar `4.00 L/h`.
   - Al introducir una tasa manual se desactiva el perfil y se calcula el objetivo a partir del volumen removido y el tiempo restante.
   - Cuando los pulsos alcanzan el objetivo o se agota el tiempo restante, el perfil solicita una tasa de `0.00 L/h`.
   - Con menos de 60 minutos restantes no se permiten cambios del perfil ni del objetivo.

## 4. Interfaces de entrada/salida

- **Entradas:** `ultraFilterPumpSpeed`, `ultraFilterCycleCount`, `heparineTherapyHours`, `heparineTherapyMinutes`, presiones arterial/venosa/dializado.
- **Salidas:** `ultraFilterPumpSpeed` (en `mL/min`), estado activo de perfil en `DialysisScreen` (`Perfil UF` / `Perfil UF ACTIVO`).
