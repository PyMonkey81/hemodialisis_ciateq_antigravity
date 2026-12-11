# SW-DD-01 · Diseño detallado: Infusión de heparina

| Campo | Valor |
| :--- | :--- |
| **Proyecto** | Máquina de hemodiálisis — interfaz de terapia (Yeztli) |
| **Documento** | `SW-DD-01` Diseño de unidad Clase C: Heparina |
| **Revisión** | 00 |
| **Fecha** | 03 de diciembre de 2026 |
| **Versión de software** | 2.30.4 |
| **Clasificación** | Clase C (IEC 62304 §5.4) |

## 1. Objeto y alcance

Describir la arquitectura, responsabilidades, validaciones de seguridad e interfaz de tags de la unidad de infusión de heparina, sin duplicar código fuente.

## 2. Documentos y módulos de código asociados

- **Contrato de tags:** `docs/contrato_tags_app_firmware_heparina.md`
- **Lógica de tiempo máximo:** `logic/heparin_time.py`
- **Coordinador clínico:** `gui/therapy/heparin_coordinator.py` (`HeparinCoordinator`)
- **Pantalla de configuración (modal):** `gui/therapy/heparin_config_screenV2.py` (`HeparinConfigScreen`)
- **Pruebas asociadas:** `tests/test_heparin_time.py`, `tests/test_treatment_mode_navigation.py`

## 3. Reglas de diseño y seguridad (Clase C)

1. **Regla de los últimos 30 minutos (`RS-01`, `RISK-008`):**
   - `logic/heparin_time.py` calcula el tiempo máximo permitido de infusión como `max(0, tiempo_referencia_min - 30)`.
   - `HeparinCoordinator` valida y recorta el tiempo automático en configuración y durante terapia (`_validate_and_clamp_heparin_auto_stop_time`, `_apply_heparin_auto_trim_on_running`, `_update_heparin_auto_stop_timer`).
2. **Bloqueo en terapia en curso (`RS-02`):**
   - En `RUNNING` / `PAUSED` (`F1`, `D3`, `A3`), el campo de tiempo de heparina queda bloqueado en `HeparinConfigScreen`.
3. **Cálculo de dosis y jeringa (`RS-03`):**
   - Jeringa fija de `20 mL`. La dosis enviada al controlador se calcula como `tiempo_infusion_h * flujo_heparina_ml_h`.
4. **Infusión deshabilitada (`RISK-009`):**
   - Cuando `heparineInfusionEnabled == 0`, se omite validación/recorte y se mantiene `_heparin_auto_stop_latched = False`.
5. **Presentación modal:**
   - Se abre desde `MainShell.show_heparin_config_screen()` mediante `_open_stack_widget_modal` sobre la pantalla de diálisis.

## 4. Interfaces de entrada/salida

- **Entradas:** `heparineTherapyHours`, `heparineTherapyMinutes`, `heparineTherapyFlow`, `heparineInfusionEnabled`, `remainingSeconds`.
- **Salidas (hacia controlador):** tags de flujo, dosis, tiempo de infusión, bolo y comandos de bomba/HOME definidos en `docs/contrato_tags_app_firmware_heparina.md`.
