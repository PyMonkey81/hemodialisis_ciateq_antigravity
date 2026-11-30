# Manual de la Metodología GEMMA

## 1. ¿Qué es GEMMA?
**GEMMA** (*Guide d'Étude des Modes de Marches et d'Arrêts*, o **Guía de Estudio de los Modos de Marcha y Paro**) es una metodología gráfica estándar creada en Francia por ADEPA para especificar, diseñar y estructurar de forma determinista todos los estados posibles de un sistema automatizado y las transiciones permitidas entre ellos.

Su propósito principal es evitar omisiones en situaciones críticas que no forman parte de la operación normal: arranque, preparación, limpieza, mantenimiento, pausas, paros de emergencia, diagnóstico y recuperación tras fallas.

---

## 2. Estructura de la Plantilla GEMMA

GEMMA divide el comportamiento del sistema en **1 zona sin energía** y **3 familias de procedimientos**:

### Zona PZ — Parte Operativa sin alimentación
- **`PZ`:** El equipo o sus actuadores no cuentan con alimentación de potencia o el enlace de control está inactivo. Es un estado pasivo y seguro.

### Familia A — Procedimientos de Parada
| Estado | Nombre estándar | Propósito |
| :--- | :--- | :--- |
| **`A1`** | Parada en estado inicial | Estado de reposo seguro, listo para iniciar preparación, limpieza o verificación. |
| **`A2`** | Parada solicitada a fin de ciclo | El sistema completa las maniobras finales del ciclo en curso antes de detenerse. |
| **`A3`** | Parada en estado determinado | Pausa controlada en un punto conocido; conserva el contexto para reanudar o abortar. |
| **`A4`** | Parada obtenida | Confirmación de que todos los actuadores están detenidos en posición segura. |
| **`A5`** | Preparación para puesta en marcha tras defecto | Verificación obligatoria después de un fallo antes de permitir reanudar o reiniciar. |
| **`A6`** | Puesta en estado inicial | Retorno controlado de actuadores y variables a sus condiciones iniciales (`A1`). |
| **`A7`** | Puesta en estado determinado | Posicionamiento manual o semiautomático a un estado intermedio específico. |

### Familia F — Procedimientos de Funcionamiento
| Estado | Nombre estándar | Propósito |
| :--- | :--- | :--- |
| **`F1`** | Producción normal | Ejecución del proceso principal para el cual fue diseñada la máquina. |
| **`F2`** | Marcha de preparación | Maniobras previas necesarias antes de `F1` (llenado, purga, calentamiento, checklist). |
| **`F3`** | Marcha de cierre | Operaciones posteriores al ciclo (lavado, desinfección, drenaje o vaciado). |
| **`F4`** | Marcha de verificación sin orden | Pruebas o movimientos libres para mantenimiento/calibración. |
| **`F5`** | Marcha de verificación en orden | Ejecución paso a paso de la secuencia para inspección técnica. |
| **`F6`** | Marcha de prueba | Calibración o ensayo de sensores/actuadores fuera de producción normal. |

### Familia D — Procedimientos en Defecto (Fallas)
| Estado | Nombre estándar | Propósito |
| :--- | :--- | :--- |
| **`D1`** | Parada de emergencia | Contención inmediata ante una condición de riesgo crítico (seguridad física o clínica). |
| **`D2`** | Diagnóstico y/o tratamiento de fallos | Estado de inspección, registro y reconocimiento de alarmas activas. |
| **`D3`** | Producción a pesar del defecto | Modo degradado controlado donde el sistema continúa operando parcialmente de forma segura. |

---

## 3. Reglas Fundamentales de Diseño

1. **Separar modo de operación y subfase:** El modo GEMMA (`F1`, `F2`, `D1`, etc.) gobierna qué acciones y pantallas están permitidas; los pasos internos (por ejemplo, llenado de cámara o calentamiento) son *subestados* dentro de `F2`.
2. **Prohibir saltos directos inseguros:**
   - No se pasa de `A1` a `F1` sin pasar por `F2` (preparación y verificación).
   - No se sale de `D1` o `D2` directo a `F1` ni a `A1`; siempre se exige pasar por `A5` (validación post-defecto).
3. **Toda transición requiere receptividad:** Cada cambio de estado debe responder a un evento explícito (comando del operador, confirmación de hardware o condición de alarma) y quedar registrado para trazabilidad.
4. **Prioridad de seguridad:** La entrada a `D1` (emergencia) o `PZ` (pérdida de enlace/energía) tiene prioridad sobre cualquier estado operativo.

---

## 4. Guía Rápida para Extender el Sistema bajo GEMMA

Cuando se agregue una nueva pantalla, botón o parámetro clínico/técnico:
1. **Ubicar en qué estados GEMMA puede usarse:** definir explícitamente si aplica en `A1`, `F2`, `F1`, `D3`, `A3`, `F3`, `F4`, o si debe bloquearse en `PZ`, `D1`, `D2`, `A5`.
2. **No crear banderas sueltas para reemplazar estados:** usar `AppStateManager.current_gemma_state` y `current_substate` como fuente de verdad.
3. **Implementar `update_gemma_state(gemma_state)` en pantallas nuevas:** así `ScreenStateManager` sincroniza automáticamente los bloqueos visuales.
4. **Agregar pruebas de transición:** validar tanto las rutas permitidas como el rechazo de transiciones prohibidas.
