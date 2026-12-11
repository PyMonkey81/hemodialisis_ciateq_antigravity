# Manual de la Metodología GEMMA

## 1. ¿Qué es GEMMA? (Concepto general)

**GEMMA** (*Guide d'Étude des Modes de Marches et d'Arrêts*, o **Guía de Estudio de los Modos de Marcha y Paro**) es una metodología gráfica estándar creada en Francia por **ADEPA** (*Agence Nationale pour le Développement de la Productique Appliquée à l'Industrie*) para especificar, diseñar y estructurar de forma determinista todos los estados posibles de un sistema automatizado y las transiciones permitidas entre ellos.

Su propósito general en automatización industrial y médica es evitar omisiones en situaciones críticas que no forman parte del ciclo normal de trabajo: puesta en tensión, preparación, limpieza, mantenimiento, pausas, paros de emergencia, diagnóstico y recuperación tras fallas.

---

## 2. Estructura general de la plantilla GEMMA

La plantilla gráfica GEMMA se divide en **dos grandes zonas** según la alimentación del sistema de control (**Parte de Mando**):

1. **Parte de Mando sin alimentación (`PZ`):** la unidad de control o la etapa de potencia no cuenta con alimentación o enlace activo. Es el estado pasivo de partida y de desconexión segura.
2. **Parte de Mando en servicio (con alimentación):** agrupa los **rectángulos-estado** organizados en **3 familias**:
   - **Familia `A` — Procedimientos de Parada:** estados en los que el sistema está detenido, en proceso de detenerse o preparándose para volver a operar tras una parada o defecto.
   - **Familia `F` — Procedimientos de Funcionamiento:** estados de producción normal, preparación previa, cierre de ciclo, verificación y prueba.
   - **Familia `D` — Procedimientos en Defecto (Fallas):** estados destinados a contener riesgos, diagnosticar anomalías o mantener una operación degradada controlada.

Dentro de la zona con alimentación existe un **recuadro interior ("En producción")** que intersecta los estados donde el proceso principal está activo o manipulando el producto/terapia (`F1`, `F2`, `F3` y `D3`), diferenciándolos de los estados donde la máquina está parada, en verificación técnica o en paro de emergencia.

### Zona `PZ` — Parte Operativa / Mando sin alimentación
- **`PZ`:** El equipo o sus actuadores no cuentan con alimentación de potencia o el enlace de control está inactivo. Es un estado pasivo y seguro.

### Familia `A` — Procedimientos de Parada
| Estado | Nombre estándar | Propósito general en automatización |
| :--- | :--- | :--- |
| **`A1`** | Parada en estado inicial | Estado normal de reposo (se representa con doble rectángulo); punto de partida antes de iniciar un ciclo, limpieza o verificación. |
| **`A2`** | Parada solicitada a fin de ciclo | El sistema completa las maniobras finales del ciclo en curso antes de detenerse ordenadamente. |
| **`A3`** | Parada en estado determinado | Pausa controlada en un punto conocido; conserva el contexto para reanudar o abortar. |
| **`A4`** | Parada obtenida | Confirmación de que todos los actuadores están detenidos en posición segura tras una parada solicitada. |
| **`A5`** | Preparación para puesta en marcha tras defecto | Verificación obligatoria después de un fallo antes de permitir reanudar (`A3`/`F1`) o reiniciar (`A6` → `A1`). |
| **`A6`** | Puesta en estado inicial | Retorno controlado de actuadores y variables a sus condiciones iniciales (`A1`). |
| **`A7`** | Puesta en estado determinado | Posicionamiento manual o semiautomático a un estado intermedio específico distinto del inicial. |

### Familia `F` — Procedimientos de Funcionamiento
| Estado | Nombre estándar | Propósito general en automatización |
| :--- | :--- | :--- |
| **`F1`** | Producción normal | Ejecución del proceso principal para el cual fue diseñada la máquina (automático o semiautomático); aquí opera el *GRAFCET de base*. |
| **`F2`** | Marcha de preparación | Maniobras previas necesarias antes de `F1` (llenado, purga, calentamiento, verificación de condiciones iniciales). |
| **`F3`** | Marcha de cierre | Operaciones posteriores al ciclo (lavado, desinfección, drenaje o vaciado). |
| **`F4`** | Marcha de verificación sin orden | Pruebas o movimientos libres para mantenimiento/calibración sin seguir la secuencia normal. |
| **`F5`** | Marcha de verificación en orden | Ejecución paso a paso de la secuencia para inspección técnica o puesta en marcha. |
| **`F6`** | Marcha de prueba | Calibración o ensayo de sensores y actuadores fuera de producción normal. |

### Familia `D` — Procedimientos en Defecto (Fallas)
| Estado | Nombre estándar | Propósito general en automatización |
| :--- | :--- | :--- |
| **`D1`** | Parada de emergencia | Contención inmediata y prioritaria ante una condición de riesgo crítico (seguridad física, eléctrica o clínica). |
| **`D2`** | Diagnóstico y/o tratamiento de fallos | Estado de inspección, registro y reconocimiento de alarmas o averías activas. |
| **`D3`** | Producción a pesar del defecto | Modo degradado controlado donde el sistema continúa operando con limitaciones seguras a pesar de una anomalía menor. |

---

## 3. Método general de aplicación y relación con GRAFCET

De acuerdo con la metodología estándar (ADEPA / CITCEA-UPC), diseñar un sistema con GEMMA sigue cuatro pasos generales:

1. **Seleccionar los rectángulos-estado aplicables:** de los 16 estados de la plantilla (`A1..A7`, `F1..F6`, `D1..D3` más `PZ`), se marcan únicamente los modos de marcha y paro que realmente necesita la máquina o sistema.
2. **Definir las transiciones y condiciones de evolución:** trazar las flechas permitidas entre estados seleccionados y especificar qué evento (orden del operador, fin de ciclo, sensor o alarma) dispara cada transición.
3. **Definir el panel de mando y señalización:** a partir de las transiciones diseñadas, se determinan los botones, selectores, confirmaciones e indicadores necesarios en la interfaz hombre-máquina (HMI).
4. **Vincular GEMMA con GRAFCET:**
   - **GEMMA** actúa como capa de **supervisión y coordinación global** (qué modo está activo y qué está permitido).
   - **GRAFCET** describe la **secuencia paso a paso** dentro de cada modo (por ejemplo, el *GRAFCET de base* o producción en `F1`, el GRAFCET de preparación en `F2`, el GRAFCET de limpieza en `F3` o las rutinas de seguridad en `D1`).

---

## 4. Aplicación a la interfaz Yeztli: Reglas Fundamentales de Diseño

1. **Separar modo de operación y subfase:** El modo GEMMA (`F1`, `F2`, `D1`, etc.) gobierna qué acciones y pantallas están permitidas; los pasos internos (por ejemplo, llenado de cámara o calentamiento) son *subestados* dentro de `F2`.
2. **Prohibir saltos directos inseguros:**
   - No se pasa de `A1` a `F1` sin pasar por `F2` (preparación y verificación).
   - No se sale de `D1` o `D2` directo a `F1` ni a `A1`; siempre se exige pasar por `A5` (validación post-defecto).
3. **Toda transición requiere receptividad:** Cada cambio de estado debe responder a un evento explícito (comando del operador, confirmación de hardware o condición de alarma) y quedar registrado para trazabilidad.
4. **Prioridad de seguridad:** La entrada a `D1` (emergencia) o `PZ` (pérdida de enlace/energía) tiene prioridad sobre cualquier estado operativo.

---

## 5. Guía Rápida para Extender la Interfaz bajo GEMMA

Cuando se agregue una nueva pantalla, botón o parámetro clínico/técnico en Yeztli:
1. **Ubicar en qué estados GEMMA puede usarse:** definir explícitamente si aplica en `A1`, `F2`, `F1`, `D3`, `A3`, `F3`, `F4`, o si debe bloquearse en `PZ`, `D1`, `D2`, `A5`.
2. **No crear banderas sueltas para reemplazar estados:** usar `AppStateManager.current_gemma_state` y `current_substate` como fuente de verdad.
3. **Implementar `update_gemma_state(gemma_state)` en pantallas nuevas:** así `ScreenStateManager` sincroniza automáticamente los bloqueos visuales.
4. **Agregar pruebas de transición:** validar tanto las rutas permitidas como el rechazo de transiciones prohibidas.

---

## 6. Referencia
- CITCEA-UPC (Universitat Politècnica de Catalunya), *Descripción de la guía GEMMA*: `https://recursos.citcea.upc.edu/grafcet/gemma/descrip.html`
