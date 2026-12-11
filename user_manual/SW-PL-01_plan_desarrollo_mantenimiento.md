# SW-PL-01 · Plan de desarrollo y mantenimiento

| Campo | Valor |
| :--- | :--- |
| **Proyecto** | Máquina de hemodiálisis — interfaz de terapia |
| **Documento** | `SW-PL-01` Plan de desarrollo y mantenimiento del software |
| **Revisión** | 00 |
| **Fecha** | 02 de diciembre de 2026 |
| **Versión de software** | 2.30.4 |

> **Paquete:** Ciclo de vida del software (IEC 62304:2006/AMD1:2015, ISO 14971, ISO 13485, NOM-241-SSA1-2021).

## 1. Objeto

Definir cómo se desarrolla, verifica, libera y mantiene el software de la interfaz de terapia, a partir de la línea base 2.30.4 y hasta el retiro del equipo.

## 2. Alcance

Aplica al software de la interfaz de operación de la máquina de hemodiálisis, escrito en Python, que configura la terapia, muestra las variables clínicas y se comunica con el controlador. No sustituye el expediente del firmware del controlador. La interfaz de tags entre ambos sí queda dentro del alcance.

## 3. Clasificación de seguridad

Clase C, según IEC 62304, cláusula 4.3. Un fallo de este software puede contribuir a un daño grave: ultrafiltración incorrecta, temperatura de dializante fuera de rango, conductividad incorrecta, infusión de heparina fuera de la ventana permitida, o una medición de presión arterial presentada como válida cuando hubo error.

La clasificación la confirma la función de calidad al aprobar este plan. Mientras no se demuestre lo contrario, ninguna función que escriba un parámetro de terapia se trata como clase A.

## 4. Vida útil

La vida útil propuesta del software es de 10 años, la misma que se declare para la máquina. Durante ese periodo el software se mantiene. Al retirar el equipo se retira también esta interfaz. La cifra de 10 años queda sujeta a la vida útil que el fabricante asiente en el expediente del dispositivo.

## 5. Control de configuración

- El repositorio Git es el control de configuración.
- La rama principal conserva únicamente versiones integradas. El trabajo se hace en rama y se integra después de la revisión.
- Cada liberación se identifica con la versión de `_version.py`. La línea base de este plan es `2.30.4`.
- No se usan dependencias flotantes. Las librerías quedan fijas en `requirements.txt` y en `SW-SOUP-01`.
- Un cambio de versión de una librería es un cambio de software y se evalúa antes de integrarlo.

## 6. Ciclo de un cambio

Todo cambio posterior a esta línea base sigue el mismo camino:

1. Se parte de un requisito (`SW-RS-01`) o de una anomalía (`SW-AN-01`).
2. Se anota el efecto sobre el riesgo.
3. Se modifica el código en rama.
4. Se prueba el requisito afectado. La prueba debe poder señalarse desde `SW-TR-01`.
5. Se integra, se sube la versión y se registra la liberación: qué cambió, qué se probó y qué anomalías quedan abiertas.

## 7. Verificación

La verificación de unidad y de integración se hace con la suite automatizada del repositorio, sobre la versión que se pretende liberar. La verificación de sistema se hace con el protocolo de pruebas de la interfaz, sobre esa misma versión. Un resultado de una versión anterior no se usa como evidencia de la versión nueva.

## 8. Liberación

Una versión se libera cuando se cumplen las actividades de este plan aplicables al cambio, las pruebas previstas fueron ejecutadas, las anomalías residuales están en `SW-AN-01` con su evaluación, y la versión quedó identificada. El informe de liberación indica cómo reconstruir ese ejecutable: commit, versión de Python y `requirements.txt`.

## 9. Mantenimiento

El mantenimiento cubre correcciones, cambios pedidos por el uso clínico y la obsolescencia del entorno. Python, PySide6, el sistema operativo de la máquina y las demás librerías de `SW-SOUP-01` se revisan cuando el proveedor les retire el soporte. Si una librería se vuelve obsoleta, se sustituye con un cambio controlado o se documenta la medida compensatoria. El software no se deja sin responsable mientras la máquina esté en vida útil.

## 10. Resolución de problemas

Cualquier defecto observado en pruebas o en la máquina se anota en `SW-AN-01` con identificador, versión, descripción, efecto posible y estado. No se cierra un defecto sin dejar la versión en la que se corrigió. Un defecto que pueda afectar la seguridad no se deja abierto en una liberación de uso clínico sin evaluación de riesgo.

## 11. Trabajo pendiente de esta línea base

El software `2.30.4` ya está construido. El diseño detallado de las unidades de clase C no forma parte de los documentos históricos. Se cierra en la siguiente iteración, sin reescribir el funcionamiento actual, y queda comprometido a más tardar el 13 de febrero de 2027 (revisión COFEPRIS). Las unidades son:

- Infusión de heparina.
- Ultrafiltración y su perfil.
- Temperatura, conductividad y flujo de dializante.
- Cálculo de Kt/V iónico.
- Comunicación serial con el controlador y con el baumanómetro.

Hasta cerrar esos puntos, la versión `2.30.4` se usa para desarrollo y pruebas de ingeniería. La liberación para uso en paciente queda condicionada al cierre de los huecos descritos en `SW-LB-01`.

## 12. Responsabilidades

| Actividad | Responsable |
| :--- | :--- |
| Elaborar y mantener estos documentos | Responsable del software |
| Revisar la clasificación, los riesgos y aprobar liberaciones | Calidad / responsable del dispositivo |
| Ejecutar las pruebas de la versión | Responsable del software, con el protocolo vigente |
| Aceptar anomalías residuales de una liberación | Calidad, con el registro de `SW-AN-01` |

## Firmas

| Rol | Nombre | Firma | Fecha |
| :--- | :--- | :--- | :--- |
| Elaboró | Miguel Espinoza | | 02/12/2026 |
| Revisó | | | |
| Aprobó | | | |
