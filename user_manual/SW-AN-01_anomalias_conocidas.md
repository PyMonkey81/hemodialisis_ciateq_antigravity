# SW-AN-01 · Anomalías conocidas

| Campo | Valor |
| :--- | :--- |
| **Proyecto** | Máquina de hemodiálisis — interfaz de terapia |
| **Documento** | `SW-AN-01` Registro de anomalías del software |
| **Revisión** | 00 |
| **Fecha** | 02 de diciembre de 2026 |
| **Versión de software** | 2.30.4 |

## 1. Objeto

Registrar los defectos del software a partir de la línea base `2.30.4`. Los problemas anteriores a esta fecha no se copian aquí de memoria. Si uno de ellos sigue presente, se abre como anomalía nueva, con la versión en la que se observa.

## 2. Estado de apertura

Al abrir este registro, el `02 de diciembre de 2026`, no se traslada ninguna anomalía histórica. El registro empieza vacío a propósito. A partir de esta fecha todo defecto de prueba o de uso se anota en la tabla siguiente.

## 3. Registro

| ID | Versión | Descripción | Efecto posible | Estado |
| :--- | :--- | :--- | :--- | :--- |
| — | 2.30.4 | Sin anomalías registradas en la apertura de la línea base. | — | Abierto el registro |

## 4. Cómo se agrega una anomalía

- El identificador es `AN-001`, `AN-002`, y así en adelante.
- Se anota la versión en la que se vio, no la versión en la que se supone que nació.
- Se describe lo que hizo el operador y lo que hizo la interfaz.
- El efecto posible dice si puede alterar heparina, ultrafiltración, temperatura, conductividad, Kt/V, presión arterial o solo la presentación.
- El estado es `abierta`, `aceptada para esta versión`, o `cerrada`. Si se cierra, se escribe la versión que la corrigió.
- Una anomalía aceptada para una versión de ingeniería no queda aceptada, por ese solo hecho, para una liberación de uso en paciente. Esa aceptación la firma calidad en el informe de la liberación.

## 5. Relación con el plan

Este registro es la actividad de resolución de problemas del plan `SW-PL-01`. Una corrección no entra al código sin su identificador aquí, o sin un requisito nuevo en `SW-RS-01`.

## Firmas

| Rol | Nombre | Firma | Fecha |
| :--- | :--- | :--- | :--- |
| Elaboró | Miguel Espinoza | | 02/12/2026 |
| Revisó | | | |
| Aprobó | | | |
