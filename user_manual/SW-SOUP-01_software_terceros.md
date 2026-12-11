# SW-SOUP-01 · Software de terceros

| Campo | Valor |
| :--- | :--- |
| **Proyecto** | Máquina de hemodiálisis — interfaz de terapia |
| **Documento** | `SW-SOUP-01` Lista de SOUP de la línea base 2.30.4 |
| **Revisión** | 00 |
| **Fecha** | 02 de diciembre de 2026 |
| **Versión de software** | 2.30.4 |

## 1. Objeto

Identificar el software de terceros que la interfaz usa y del cual no se tiene el expediente de desarrollo. En IEC 62304 este software se llama SOUP. La versión anotada es la de `requirements.txt` de la línea base `2.30.4`. Una versión distinta no pertenece a esta línea base.

## 2. Lista

| Software | Versión | Uso en esta interfaz | Si falla |
| :--- | :--- | :--- | :--- |
| Python | 3.12.10 (anotar en cada liberación) | Ejecuta la interfaz | La aplicación no arranca o se detiene durante la terapia |
| PySide6 | 6.10.1 | Pantallas, diálogos y eventos | Un valor de terapia puede no mostrarse o no enviarse |
| PySide6 Addons y Essentials | 6.10.1 | Módulos de la interfaz | La pantalla correspondiente no abre |
| shiboken6 | 6.10.1 | Enlace de PySide6 con Python | La interfaz no inicia |
| pyqtgraph | 0.14.0 | Gráficas de presión, Kt/V y perfiles | Se pierde la gráfica. No debe alterar el valor enviado a la máquina |
| pyserial | 3.5 | Puerto serial hacia el controlador y el baumanómetro | No hay comunicación, o una trama se interpreta mal |
| crcmod | 1.7 | CRC de la comunicación con el controlador | Se acepta o se rechaza una trama de forma incorrecta |
| numpy | 2.4.1 | Cálculos y series de las gráficas | Un cálculo mostrado puede ser erróneo |
| pandas | 3.0.0 | Registros y tablas | Se pierde o se altera un registro. No debe cambiar el control de la terapia |
| pyinstaller | 6.17.0 | Generación del ejecutable | El ejecutable entregado no corresponde a la versión declarada |
| python-dateutil | 2.9.0.post0 | Fechas de los registros | Una marca de tiempo queda mal |
| tzdata | 2025.3 | Zona horaria | La hora del registro se desplaza |

Las librerías de empaquetado que solo se usan en Windows (`pefile`, `pywin32-ctypes`, `altgraph`, `colorama`, `packaging`, `setuptools`, `six`) no participan en la decisión clínica. Se congelan en `requirements.txt` para poder reconstruir el ejecutable.

## 3. Entorno

El desarrollo actual es Windows. El entorno previsto de la máquina es Linux. El cambio de sistema operativo es un cambio de software: se verifica la misma versión de la interfaz sobre ese entorno antes de considerarlo parte de la línea base. `PySide6` y `pyserial` son los elementos sensibles a ese cambio.

## 4. Reglas de uso

- No se actualiza una librería de esta lista sin cambiar la versión del software y anotar el motivo.
- No se sustituye un número de versión por un rango o por la palabra última.
- En cada liberación se guarda el `requirements.txt` usado y la versión de Python del entorno de build.
- Si el proveedor retira el soporte de una librería durante la vida útil, el cambio se trata en el plan `SW-PL-01`, sección de mantenimiento.

## 5. Requisitos que se le piden a este software

- `PySide6` debe mostrar y conservar el valor que el operador aceptó en el teclado, hasta que el controlador lo confirme o la interfaz lo corrija por una regla de este expediente.
- `pyserial` debe entregar y recibir la trama completa en el puerto configurado, a la velocidad prevista por cada dispositivo.
- `crcmod` debe calcular el mismo CRC que el controlador, de modo que una trama alterada no se acepte como válida.
- `numpy` no debe cambiar el redondeo con el que la interfaz decide un límite clínico. El límite se comprueba en la prueba del requisito, no en la librería.

## Firmas

| Rol | Nombre | Firma | Fecha |
| :--- | :--- | :--- | :--- |
| Elaboró | Miguel Espinoza | | 02/12/2026 |
| Revisó | | | |
| Aprobó | | | |
