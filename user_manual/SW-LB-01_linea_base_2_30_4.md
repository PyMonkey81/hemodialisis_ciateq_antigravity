# SW-LB-01 · Línea base 2.30.4

| Campo | Valor |
| :--- | :--- |
| **Proyecto** | Máquina de hemodiálisis — interfaz de terapia |
| **Documento** | `SW-LB-01` Línea base de software existente |
| **Revisión** | 00 |
| **Fecha** | 02 de diciembre de 2026 |
| **Versión de software** | 2.30.4 |

## 1. Objeto

Registrar la versión `2.30.4` como línea base del software existente y dejar explícitos los huecos frente a IEC 62304, cláusula 4.4. No se rehace el historial de desarrollo anterior a esta fecha.

## 2. Identificación

| Campo | Valor |
| :--- | :--- |
| Nombre | Interfaz de terapia de hemodiálisis |
| Versión | 2.30.4, tomada de `_version.py` |
| Fecha de la línea base | 02 de diciembre de 2026 |
| Control de configuración | Repositorio Git del proyecto |
| Clasificación | C |

## 3. Qué contiene esta versión

La interfaz permite preparar y seguir una terapia de hemodiálisis. En la versión `2.30.4` el operador configura, desde la pantalla de diálisis o desde sus diálogos, el flujo sanguíneo, la temperatura, el flujo de dializante, la conductividad, la ultrafiltración y sus perfiles, la heparina y la presión arterial no invasiva. El Kt/V iónico se muestra proyectado durante la sesión y el valor que se conserva al cierre es el acumulado. La comunicación con el controlador y con el baumanómetro es serial.

## 4. Condición de software existente

Esta versión se desarrolló antes de abrir el plan `SW-PL-01`. Por la cláusula 4.4 de IEC 62304 se evalúa como software existente. La evaluación no exige reconstruir actas de los cambios pasados. Exige conocer el hueco, valorar el riesgo y ejecutar las actividades que faltan de forma proporcional a la clase C.

## 5. Lo que ya se tiene

- Código identificado por versión.
- Repositorio Git como historia técnica de los cambios.
- Pruebas automatizadas de heparina, Kt/V, protocolo del baumanómetro, perfiles y arranque, en la carpeta `tests/`.
- Reglas clínicas ya implementadas, que este paquete numera en `SW-RS-01`.

## 6. Huecos respecto del ciclo de vida

| Hueco | Documento que lo cierra | Cuándo |
| :--- | :--- | :--- |
| Plan de ciclo de vida | `SW-PL-01` | Esta apertura |
| Requisitos numerados | `SW-RS-01` | Esta apertura. Se amplían si aparece una regla nueva |
| Lista de software de terceros | `SW-SOUP-01` | Esta apertura |
| Trazabilidad requisito–prueba | `SW-TR-01` | Abierta. Cada prueba se ejecuta sobre `2.30.4` |
| Diseño detallado de unidades clase C | `SW-DD-01` a `SW-DD-05` en `user_manual/` | A más tardar el 13 de febrero de 2027 |
| Evaluación de fallo del software de terceros | `SW-SOUP-01`, columna de fallo | Esta apertura, a nivel de uso |
| Registro de anomalías | `SW-AN-01` | A partir de esta fecha |
| Informe de liberación reconstruible | Por cada versión posterior | En cada liberación |

## 7. Decisión

No se reescribe el software para documentarlo. Los huecos de la tabla anterior se cierran hacia adelante. Mientras el diseño detallado de las unidades de clase C no esté cerrado y las pruebas de `SW-TR-01` no se hayan ejecutado sobre esta versión, `2.30.4` permanece como versión de ingeniería. No se libera para uso en paciente.

## 8. Control de cambios de la línea base

Cualquier modificación posterior incrementa la versión, deja el requisito o la anomalía que la originó, y actualiza la matriz. La versión `2.30.4` no se altera de forma silenciosa.

## Firmas

| Rol | Nombre | Firma | Fecha |
| :--- | :--- | :--- | :--- |
| Elaboró | Miguel Espinoza | | 02/12/2026 |
| Revisó | | | |
| Aprobó | | | |
