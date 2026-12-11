# SW-RS-01 · Requisitos de software

| Campo | Valor |
| :--- | :--- |
| **Proyecto** | Máquina de hemodiálisis — interfaz de terapia |
| **Documento** | `SW-RS-01` Requisitos de software de la línea base 2.30.4 |
| **Revisión** | 00 |
| **Fecha** | 02 de diciembre de 2026 |
| **Versión de software** | 2.30.4 |

## 1. Objeto

Numerar las reglas que la interfaz ya debe cumplir. Este documento abre el conjunto. Una regla nueva se agrega aquí antes de programarla. El texto de una pantalla no es el requisito. El requisito es el comportamiento.

## 2. Requisitos

### RS-01 · Límite de heparina
- **Clase de seguridad del requisito:** C.
- La interfaz no permite una infusión de heparina durante los últimos 30 minutos de la terapia. El tiempo máximo de infusión es el tiempo de referencia menos 30 minutos, y nunca es negativo.
- **Criterio de aceptación:** Con una terapia de 3:00, el tiempo de heparina no queda por encima de 2:30. Con 1:00 de terapia, no queda por encima de 0:30. Si el tiempo restante es de 0:47, no se aceptan más de 0:17.

### RS-02 · Tiempo de heparina en curso
- **Clase de seguridad del requisito:** C.
- Con la terapia iniciada, el operador no puede modificar el tiempo de infusión de heparina.
- **Criterio de aceptación:** En terapia en curso el campo queda bloqueado y se distingue visualmente. El valor no cambia al tocarlo.

### RS-03 · Dosis de heparina
- **Clase de seguridad del requisito:** C.
- La cantidad enviada al controlador en el tag de dosis es el tiempo de infusión, en horas, multiplicado por el flujo configurado. La jeringa considerada es de 20 mL.
- **Criterio de aceptación:** Una infusión de 2.5 h a 1 mL/h envía 2.5. No existe un campo independiente para que el operador escriba otra dosis.

### RS-04 · Límite de ultrafiltración
- **Clase de seguridad del requisito:** C.
- La tasa de ultrafiltración que el operador puede programar no pasa de 2.00 L/h.
- **Criterio de aceptación:** Un valor mayor de 2.00 no se escribe al controlador y la interfaz lo indica.

### RS-05 · Kt/V
- **Clase de seguridad del requisito:** C.
- Durante la terapia la interfaz muestra el Kt/V proyectado. El valor que se guarda al terminar o detener la terapia es el Kt/V acumulado, obtenido sumando cada dialisancia por su intervalo real. La primera dialisancia válida no cubre el tiempo ya transcurrido.
- **Criterio de aceptación:** El proyectado y el acumulado no se sustituyen entre sí. Al cerrar, el registro conserva el acumulado.

### RS-06 · Presión arterial con error
- **Clase de seguridad del requisito:** C.
- Si el baumanómetro responde con código de error, la interfaz no presenta los valores de esa trama como una medición válida.
- **Criterio de aceptación:** Con error, la sistólica, la diastólica, la media y la frecuencia no se actualizan con los valores residuales de la trama.

### RS-07 · Ajuste sin submenú
- **Clase de seguridad del requisito:** B.
- La temperatura del dializante, el flujo de dializante, la conductividad y la tasa de ultrafiltración se modifican desde la pantalla de diálisis, sin entrar a otra pantalla.
- **Criterio de aceptación:** Cada valor abre su teclado, aplica la conversión que ya usa el controlador y escribe el tag correspondiente.

### RS-08 · Identificación de la versión
- **Clase de seguridad del requisito:** A.
- La versión que muestra la interfaz es la misma de `_version.py`.
- **Criterio de aceptación:** En esta línea base la versión es `2.30.4`.

## 3. Regla para los siguientes

Heparina, ultrafiltración, temperatura, conductividad, Kt/V y la comunicación que los envía se consideran clase C aunque el requisito particular aún no esté en esta lista. Si en el uso aparece una regla que no está aquí, se numera antes de cambiar el código.

## Firmas

| Rol | Nombre | Firma | Fecha |
| :--- | :--- | :--- | :--- |
| Elaboró | Miguel Espinoza | | 02/12/2026 |
| Revisó | | | |
| Aprobó | | | |
