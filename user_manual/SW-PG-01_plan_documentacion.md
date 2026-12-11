# PLAN DE DOCUMENTACIÓN DEL SOFTWARE
**Interfaz de terapia Yeztli · listo a mediados de febrero de 2027 (tope 13/02/2027)**

**Código:** `SW-PG-01` · **Revisión:** `01` · **Fecha:** `03 de diciembre de 2026` · **Rama:** `refactor/ventana`

Este documento es la estructura. No se vuelve a escribir lo que ya está. Cada avance se anota en la tabla de control y en la bitácora del final. Un documento termina cuando su estado pasa a `Listo` y tiene ruta, fecha real y evidencia.

## 1. Cómo se usa

- El expediente vive en la rama `refactor/ventana`. Ahí está hoy la carpeta `user_manual`. En `main` esa carpeta no existe.
- No se abren documentos paralelos. Si un tema ya tiene archivo, se actualiza ese archivo y aquí solo cambia el estado.
- Estados permitidos: `No iniciado`, `Borrador`, `En curso`, `Listo`, `No aplica`.
- Al avanzar, se llena **Fecha real** y se agrega una línea a la bitácora. No se borran filas.
- Los archivos `NIBP_*.md`, `KTV_*.md` y `HEPARIN_*.md` de la raíz son notas de desarrollo. Sirven de insumo. No se reescriben para el expediente.
- Las marcas `~$` dentro de `docs/` son temporales de Word. No forman parte del expediente y se pueden borrar.

## 2. Fechas

El contenido queda cerrado el `06 de febrero de 2027`. La segunda semana de febrero se reserva para la revisión de calidad y las firmas, con tope el `13 de febrero de 2027` para la revisión de COFEPRIS. Lo que a esa fecha no esté se registra como anomalía aceptada o como `No aplica`. No se recorre el cierre.

| Tramo | Del | Al | Qué queda cerrado |
| :--- | :--- | :--- | :--- |
| Apertura | 02/12/2026 | 19/12/2026 | Este plan, inventario, plan de ciclo de vida, línea base (`2.30.4` en `_version.py`) y SOUP con versiones |
| Requisitos y diseño | 21/12/2026 | 16/01/2027 | Requisitos clínicos cruzados con GEMMA y diseño de las unidades clase C (`SW-DD-01` a `SW-DD-05`) |
| Evidencia | 18/01/2027 | 06/02/2027 | Pruebas de la matriz, anomalías, manual de operación e informe de la versión |
| Cierre | 08/02/2027 | 13/02/2027 | Revisión de calidad, correcciones de esa revisión y firmas para COFEPRIS |

## 3. Lo que ya está en Antigravity

Revisado el `02/12/2026` en `refactor/ventana`. La carpeta no se llama manual de usuario. Se llama `user_manual` y tiene tres archivos. `docs/` guarda planos, contratos y manuales del fabricante.

| Archivo | Qué es | Estado al 02/12/2026 | Qué se hace con él |
| :--- | :--- | :--- | :--- |
| `user_manual/01_manual_metodologia_gemma.md` | Metodología GEMMA y reglas de estados | Borrador | Se conserva. Es la base del comportamiento de la máquina |
| `user_manual/02_arquitectura_aplicacion_gemma.md` | Arquitectura real: estados, alarmas, pantallas y pruebas | Borrador | Se actualiza cuando cambie la pantalla o un coordinador. No se reescribe |
| `user_manual/03_matriz_trazabilidad_iec62304_iso14971.md` | Diez riesgos, SOUP inicial y checklist COFEPRIS | Borrador | Es la matriz viva. Se le pegan resultados, no se abre otra matriz |
| `docs/Plan Técnico De Implementación.docx` | Plan técnico ya redactado | Existe, sin clasificar | En diciembre se dice si entra al expediente o queda como antecedente |
| `docs/grafcet_ktv.docx` | GRAFCET del Kt/V | Existe | Insumo del diseño de Kt/V |
| `docs/Determinación de KtV por conductividad electrica.docx` | Método de Kt/V | Existe | Insumo del diseño de Kt/V |
| `docs/contrato_tags_app_firmware_heparina.md` | Contrato de tags de heparina | Existe | Insumo del diseño de heparina |
| `docs/development_workflow.md` | Flujo de trabajo de desarrollo | Nota técnica | Se cita desde el plan. No se convierte en procedimiento de calidad |
| `docs/linux_deployment.md` | Despliegue en Linux | Nota técnica | Insumo del cambio de entorno |
| `docs/rollback_release.md` | Regreso a una versión anterior | Nota técnica | Insumo del informe de liberación |
| `docs/` manuales NIBP, SpO2, PWA y PhysioPort | Documentos del fabricante | Referencia externa | No se reescriben. Se citan en el diseño del baumanómetro |

El propio archivo `03` deja cuatro huecos: versiones exactas de SOUP, confirmación de que el paro de emergencia lo hace el firmware sin la interfaz, cuatro pruebas pendientes (`RISK-007` a `RISK-010`) y el acta de riesgos firmada. Esos huecos ya están en el calendario de abajo.

`requirements.txt` de la línea base ya trae versiones fijas: `PySide6 6.10.1`, `pyqtgraph 0.14.0`, `pyserial 3.5`, `crcmod 1.7`, `numpy 2.4.1`, `pandas 3.0.0`. La nota del archivo `03` que pide congelar versiones está resuelta en código. Falta copiarlas al documento.

## 4. Estructura que se va a llenar

Todo el expediente de software se guarda unificado dentro de `user_manual/`, en la rama `refactor/ventana`. Los tres documentos base (`01`, `02`, `03`) permanecen en `user_manual/` y se actualizan en sitio.

| Código | Documento | Se apoya en | Responsable |
| :--- | :--- | :--- | :--- |
| `SW-PG-01` | Este plan | `user_manual` y `docs/` | Software |
| `SW-PL-01` | Plan de ciclo de vida | `development_workflow.md` y `rollback_release.md` | Software |
| `SW-LB-01` | Línea base de la versión | Versión de `_version.py` | Software |
| `SW-SOUP-01` | Software de terceros con versión | `requirements.txt` y sección 3 del archivo 03 | Software |
| `SW-RS-01` | Requisitos clínicos | Sección 2 del archivo 03, más heparina, UF, Kt/V, presión y pantalla | Software |
| `SW-DD-01` | Diseño de heparina | `contrato_tags_app_firmware_heparina.md` | Software |
| `SW-DD-02` | Diseño de ultrafiltración | Pantalla y límite de 2 L/h | Software |
| `SW-DD-03` | Diseño de temperatura, conductividad y flujo | Pantalla de diálisis | Software |
| `SW-DD-04` | Diseño de Kt/V | `grafcet_ktv.docx` y `Determinación de KtV` | Software |
| `SW-DD-05` | Diseño de comunicación y baumanómetro | Manuales del fabricante en `docs/` | Software |
| `SW-TR-01` | Resultados de la matriz | `user_manual/03`, sin abrir otra matriz | Software |
| `SW-AN-01` | Anomalías | Se abre vacío en diciembre | Software |
| `SW-LIB-01` | Informe de liberación de la versión de marzo | `rollback_release.md` | Software |
| `SW-MU-01` | Manual de operación | El archivo 02 es la base técnica, no el manual del operador | Software |
| — | Protocolo de pruebas de la interfaz | El formato que ya trabaja calidad | Calidad, con ejecución de software |
| — | Acta de riesgos ISO 14971 | `RISK-001` a `RISK-010` del archivo 03 | Calidad |
| — | Confirmación del paro de emergencia en firmware | Checklist del archivo 03 | Firmware |

## 5. Tabla de control

Esta es la tabla que se va llenando. Fecha real y evidencia se escriben al cerrar la fila. El estado de hoy ya está puesto.

| Código | Compromiso | Estado 02/12/2026 | Fecha real | Evidencia |
| :--- | :--- | :--- | :--- | :--- |
| `SW-PG-01` Plan | 19/12/2026 | Borrador | | Este archivo |
| Inventario de lo existente | 19/12/2026 | Borrador | | Sección 3 de este plan |
| `SW-PL-01` Ciclo de vida | 19/12/2026 | No iniciado | | |
| `SW-LB-01` Línea base | 19/12/2026 | No iniciado | | |
| `SW-SOUP-01` Versiones | 19/12/2026 | En curso | | `requirements.txt` ya está congelado |
| Archivo 01 GEMMA | 19/12/2026 | Borrador | | `user_manual/01` |
| Archivo 02 Arquitectura | 30/01/2027 | Borrador | | `user_manual/02`. Actualizar si la pantalla cambió |
| Archivo 03 Matriz | 27/02/2027 | Borrador | | `user_manual/03` |
| `SW-RS-01` Requisitos | 30/01/2027 | No iniciado | | |
| `SW-DD-01` Heparina | 30/01/2027 | No iniciado | | |
| `SW-DD-02` Ultrafiltración | 30/01/2027 | No iniciado | | |
| `SW-DD-03` Dializante | 30/01/2027 | No iniciado | | |
| `SW-DD-04` Kt/V | 30/01/2027 | No iniciado | | |
| `SW-DD-05` Comunicación y NIBP | 30/01/2027 | No iniciado | | |
| Pruebas `RISK-007` a `RISK-010` | 27/02/2027 | No iniciado | | El archivo 03 las marca pendientes |
| `SW-TR-01` Resultados | 27/02/2027 | No iniciado | | |
| `SW-AN-01` Anomalías | 19/12/2026 | No iniciado | | Se abre el registro aunque esté vacío |
| `SW-MU-01` Manual de operación | 27/02/2027 | Borrador | 08/12/2026 | `user_manual/SW-MU-01_manual_usuario.md` (v2.40.0) |
| `SW-LIB-01` Informe de liberación | 27/02/2027 | No iniciado | | |
| Protocolo de interfaz | 27/02/2027 | En curso | | Formato de calidad, fuera de este repo |
| Acta ISO 14971 | 20/03/2027 | No iniciado | | La firma calidad |
| Paro de emergencia en firmware | 27/02/2027 | No iniciado | | Lo confirma firmware |
| Revisión y firmas | 31/03/2027 | No iniciado | | |

## 6. Qué se hace en cada tramo

### Diciembre 2026
- Dejar este plan en `docs/expediente/` de la rama `refactor/ventana`.
- Pasar a esa carpeta el plan de ciclo de vida, la línea base y la lista de software de terceros, usando las versiones de `requirements.txt`.
- Abrir el registro de anomalías vacío.
- Decidir, en una línea de la bitácora, si el *Plan Técnico de Implementación* entra al expediente o se queda como antecedente.

### Enero 2027
- Numerar los requisitos clínicos y cruzarlos con `SRS-GEMMA-001` a `SRS-GEMMA-010`. No duplicar el riesgo si ya está en el archivo 03.
- Escribir los cinco diseños. Cada uno señala el archivo que ya existe y el módulo de código. No se copia el código al documento.
- Revisar el archivo 02 contra la pantalla de diálisis actual y anotar la fecha en su registro de actualizaciones.

### Febrero 2027
- Ejecutar sobre una sola versión las pruebas que el archivo 03 ya nombra, incluidas las cuatro que están pendientes.
- Escribir el resultado en esa matriz: cumple, o número de anomalía.
- Redactar el manual de operación con las pantallas reales: qué se toca, qué queda bloqueado y qué no debe hacerse en terapia.
- Cerrar el informe de la versión que se entrega: commit, versión, `requirements.txt` y anomalías abiertas.

### Marzo 2027
- Calidad revisa contra este plan. Solo se corrige lo que salga de esa revisión.
- Se firman el acta de riesgos y este plan.
- El 31 de marzo el estado de cada fila es `Listo`, `No aplica` o, si quedó abierto, tiene una anomalía. No se deja una fila en blanco.

## 7. Listo significa

- Cada fila de la tabla de control tiene estado `Listo` o `No aplica`, fecha real y ruta.
- La matriz 03 no tiene la palabra `Pendiente` sin un resultado o una anomalía al lado.
- Las versiones de `SW-SOUP-01` coinciden con `requirements.txt` de la versión liberada.
- El manual de operación corresponde a las pantallas de esa versión, no a una pantalla anterior.
- Hay un informe que permite reconstruir el ejecutable.
- Calidad firmó el acta de riesgos o dejó escrito por qué no.

## 8. Bitácora de avances

Se agrega una fila cada vez que cambia un estado. La primera queda puesta.

| Fecha | Qué avanzó | Estado que quedó | Quién |
| :--- | :--- | :--- | :--- |
| 02/12/2026 | Se revisó `refactor/ventana`. Se abrió este plan con el inventario de `user_manual` y `docs`. | `SW-PG-01` en borrador | Miguel Espinoza |
| 03/12/2026 | Se ajustó `_version.py` a `2.30.4`, se adelantó el cierre al `13/02/2027` (COFEPRIS), se unificó el expediente en `user_manual/`, se actualizó `02_arquitectura_aplicacion_gemma.md`, se redactaron `SW-DD-01..05` y se ejecutaron 91 pruebas automatizadas (`RS-01..08` y `RISK-007..010`). | `SW-DD-01..05` en borrador; `SW-TR-01` actualizado | Miguel Espinoza |
| 08/12/2026 | Se redactó `user_manual/SW-MU-01_manual_usuario.md` reflejando la interfaz real vigente (`v2.40.0` en `refactor/ventana`). | `SW-MU-01` en borrador | Miguel Espinoza |
| | | | |

## 9. Firmas

| Rol | Nombre | Firma | Fecha |
| :--- | :--- | :--- | :--- |
| Elaboró | Miguel Espinoza | | 02/12/2026 |
| Revisó | | | |
| Aprobó | | | |
