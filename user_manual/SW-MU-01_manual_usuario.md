# SW-MU-01 · Manual de Usuario y Operación de la Interfaz (Yeztli)

| Campo | Valor |
| :--- | :--- |
| **Proyecto** | Máquina de hemodiálisis — interfaz de terapia (Yeztli) |
| **Documento** | `SW-MU-01` Manual de Usuario / Operación de la Interfaz |
| **Revisión** | 00 |
| **Fecha** | 08 de diciembre de 2026 |
| **Versión de software** | 2.40.0 |
| **Rama de referencia** | `refactor/ventana` |
| **Normativa asociada** | IEC 62304 / ISO 14971 / COFEPRIS |

---

## 1. Objeto y alcance

Este manual describe la operación real de la interfaz gráfica (**HMI Yeztli**, versión `2.40.0`) para el personal clínico (enfermería y nefrología) y personal técnico autorizado. Detalla las pantallas vigentes, los controles táctiles disponibles, las ventanas modales, el manejo de alarmas y los bloqueos de seguridad activos durante cada fase de la terapia.

> [!IMPORTANT]
> La interfaz funciona como sistema de monitoreo, configuración y envío de consignas hacia el controlador principal. Ninguna operación en pantalla sustituye la vigilancia clínica directa ni el retorno manual de sangre al finalizar la sesión.

---

## 2. Estructura general de la interfaz (Marco principal)

La ventana principal está organizada en cinco zonas permanentes alrededor del área central de pantallas:

1. **Encabezado superior:**
   - **Logo izquierdo (CIATEQ):** botón táctil que regresa a la pantalla de Inicio (`MainScreen`).
   - **Estado / Alarmas (`RECONECTANDO`, `ESTADO: OK`, `CONEXION ESTABLECIDA`, etc.):** botón táctil que abre la pantalla **Alarmas y Eventos del Sistema**.
   - **Proceso (`PROCESO: --` / `ESPERA` / `CEBADO` / `TERAPIA` / etc.):** indicador de solo lectura del estado actual de la máquina.
   - **Modalidad (`HD` / `UF` / `Desinfección`):** botón táctil que abre el diálogo **Selección de modo** (habilitado únicamente en espera o preparación sin cebado activo).
   - **Tiempo restante (`T. RESTANTE`):** botón táctil que abre la ventana **Información de Tiempos** (`Tiempo Restante`, `Tiempo Programado` editable y `Tiempo Efectivo`).
   - **Paciente (botón superior derecho):** muestra el nombre del paciente activo (hasta 2 líneas, o `Sin paciente`). Al tocarlo abre **Expediente y Configuración Clínica del Paciente**.
   - **Logo derecho (SECIHTI):** emblema institucional de solo lectura.
2. **Barra lateral izquierda (Presiones del circuito sanguíneo):**
   - **`Art` (`-300` a `400 mmHg`, rojo):** barra interactiva. Al tocarla abre la ventana **Límites ART** para ajustar los límites inferior y superior (líneas amarillas horizontales con valor numérico a la derecha de la barra).
   - **`Ven` (`-50` a `400 mmHg`, azul):** barra de solo lectura de la presión venosa.
3. **Barra lateral derecha (Presión transmembrana y conductividad):**
   - **`PTM` (`0` a `400 mmHg`, verde):** barra de solo lectura de la presión transmembrana calculada.
   - **`COND.` (`8.5` a `16.0 mS/cm`, segmentos de color):** barra de solo lectura de la conductividad real del dializante.
4. **Área central:** muestra la pantalla activa (Inicio, Diálisis, Alarmas, Paciente, Kt/V, Resumen o Servicio).
5. **Pie de página:** muestra avisos breves del sistema a la izquierda y la fecha y hora actuales (`dd/mm/aaaa hh:mm:ss`) a la derecha.

---

## 3. Pantalla de Inicio y acceso a Servicio

Al encender la aplicación se muestra la pantalla de bienvenida **SISTEMA DE HEMODIÁLISIS — Yeztli** con tres tarjetas informativas (`DESARROLLADO POR: CIATEQ A.C.`, `VERSIÓN DE SOFTWARE: v2.40.0`, `MODALIDADES CLÍNICAS: HD • HDF • UF`) y tres botones principales:

| Botón | Acción | Cuándo está habilitado |
| :--- | :--- | :--- |
| **`Terapia`** | Abre la pantalla principal de Diálisis. | En espera (`A1`), preparación (`F2`), terapia pausada/por finalizar (`A2`, `A3`), detenida (`A4`), recuperación (`A5`), reinicio (`A6`), desconexión (`PZ`) o servicio (`F4`). |
| **`Servicio`** | Solicita el **Código de Servicio** mediante teclado numérico (`config/service_access.json`, por defecto `2300`) para abrir **Ajustes y Configuración de Servicio**. | Solo fuera de terapia activa: espera (`A1`), tratamiento detenido (`A4`), reinicio (`A6`), desconexión (`PZ`) o servicio (`F4`). Bloqueado durante terapia en curso o pausada. |
| **`Apagar`** | Solicita confirmación para cerrar la aplicación. | Solo fuera de terapia activa (`A1`, `A4`, `A6`, `PZ`, `F4`). |

---

## 4. Pantalla principal de Diálisis

La pantalla de diálisis concentra el monitoreo en tiempo real y los controles operativos en cuatro tarjetas superiores, una gráfica de presiones y dos bloques de botones inferiores.

### 4.1 Tarjetas de parámetros clínicos

| Tarjeta | Parámetro / Control | Unidad / Formato | Interacción táctil |
| :--- | :--- | :--- | :--- |
| **CIRCUITO DE SANGRE** | `FLUJO DE SANGRE (Qb)` | `mL/min` | Tocar el número abre teclado numérico (paso `50`); botones **`−`** y **`+`** ajustan de `50` en `50 mL/min`. |
| **CIRCUITO DE SANGRE** | `Bomba de sangre` | `Encender` / `Detener` | Enciende o detiene la bomba de sangre según el estado de la máquina. |
| **CIRCUITO DE SANGRE** | Indicador de aire | `DETECTOR DE AIRE: OK` / `¡BURBUJA DE AIRE!` | Indicador visual de solo lectura. |
| **CIRCUITO DIALIZADOR** | `TEMPERATURA DIALIZADO` | `°C` | Tocar el número abre teclado numérico entero (paso `1 °C`, sin decimales). |
| **CIRCUITO DIALIZADOR** | `Flujo Dializado:` | `mL/min` | Tocar el número abre teclado numérico (paso `50 mL/min`). |
| **CIRCUITO DIALIZADOR** | `Conductividad:` | `mS/cm` | Tocar el número abre teclado numérico (paso `0.1 mS/cm`). El valor mostrado refleja la lectura medida con 2 decimales. |
| **ULTRAFILTRACIÓN (UF)** | `OBJETIVO TOTAL UF` | `L` | Tocar el número abre teclado numérico (paso `0.1 L`). Si hay tiempo de terapia programado, recalcula automáticamente la tasa de UF. |
| **ULTRAFILTRACIÓN (UF)** | `Tasa de UF:` | `L/hora` | Tocar el número abre teclado numérico (paso `0.1 L/h`). **Límite máximo permitido: `2.00 L/h`**. Si se supera, muestra aviso de fuera de rango y no aplica el cambio. |
| **ULTRAFILTRACIÓN (UF)** | `UF Removida:` | `L` | Solo lectura. |
| **ULTRAFILTRACIÓN (UF)** | `Kt/V Acumulado:` | Adimensional | Solo lectura. |
| **SIGNOS VITALES** | `P.A.`, `FC`, `SpO2` | `mmHg`, `lpm`, `%` | Lecturas del módulo NIBP/SpO2. |
| **SIGNOS VITALES** | `MEDIR AHORA` | Botón | Inicia una toma manual de presión arterial. |
| **SIGNOS VITALES** | `CONFIG.` | Botón | Abre la configuración del baumanómetro / intervalo automático. |
| **SIGNOS VITALES** | `HISTORIAL` | Botón | Abre **Tomas de Presión Arterial** (tabla y gráfica). |
| **SIGNOS VITALES** | `LÍMITES` | Botón | Abre **Límites de Presión Arterial**. |

### 4.2 Gráfica de presiones en tiempo real

Muestra las curvas continuas de presión **Arterial** (`● Arterial`, rojo) y **Venosa** (`● Venosa`, azul) en todo el ancho del recuadro sobre una cuadrícula de `-300` a `300 mmHg` (líneas guía cada `100 mmHg` de `-200` a `200 mmHg`).

### 4.3 Botonera de control de terapia

**Bloque principal (3 × 3):**

- **`INICIAR`**: inicia el tratamiento cuando el sistema está listo o reanuda desde pausa.
- **`PAUSAR`**: pasa el tratamiento a pausa.
- **`REINFUNDIR`**: actualmente deshabilitado (pendiente de soporte en firmware).
- **`INICIO DE CEBADO`**: inicia el proceso de cebado en estado de espera (`A1` / `IDLE`).
- **`DETENER CEBADO`**: detiene el cebado en curso o en estado listo (`PREPARING` / `READY`).
- **`FINALIZAR TERAPIA`**: solicita doble confirmación para terminar la terapia activa o en pausa.
- **`PERFILES`**: abre el diálogo modal **Perfiles** con acceso a **`Perfil Na+`** y **`Perfil UF`** (muestran `ACTIVO` cuando hay un perfil aplicado).
- **`Kt/V`**: abre la pantalla de monitoreo y cálculo de **Kt/V**.
- **`RESUMEN TERAPIA`**: abre la pantalla **Resumen de la terapia**.

**Bloque lateral derecho:**

- **`HEPARINA`**: abre la pantalla modal de configuración de heparina y bolo.
- **`APLICAR BOLO`**: dispara un bolo de heparina según el volumen configurado.
- **`SILENCIAR ALARMA`**: silencia temporalmente la señal acústica de alarma activa.

---

## 5. Ajuste rápido de límites de Presión Arterial (`ART`)

Al tocar la barra **`Art`** en la columna lateral izquierda se abre la ventana **Límites ART**:

1. Muestra la **Lectura actual (`mmHg`)**, el **Límite superior (`mmHg`)** y el **Límite inferior (`mmHg`)**.
2. Cada límite cuenta con botones **`−`** (izquierda) y **`+`** (derecha) que restan o suman **`10 mmHg`** sin cerrar la ventana.
3. Tocar directamente la casilla numérica de cualquiera de los dos límites abre el teclado numérico (admite valores negativos, sin decimales) y regresa a la misma ventana con el nuevo valor.
4. Los botones **`±10 %`**, **`±20 %`** y **`±30 %`** calculan ambos límites alrededor de la lectura actual dentro de la misma ventana. Si la lectura actual es **`0.0 mmHg`**, estos tres botones permanecen deshabilitados para obligar a capturar valores manualmente.
5. **Validación y guardado:**
   - Al pulsar **`Aceptar`**, el límite superior debe ser estrictamente mayor que el inferior; de lo contrario, muestra aviso y no guarda.
   - Al guardar, actualiza las líneas amarillas en la barra `ART`, persiste los valores en la configuración de alarmas (`bloodArteryPressureData`), envía las consignas al controlador (manteniendo sin cambio venosa, PTM, agua y conductividad) y actualiza las casillas correspondientes si la pantalla de **Configuración de Alarmas** está abierta.
   - Si no se localiza el gestor de configuración, muestra `"No se pudieron guardar los límites de ART"` y no cierra la ventana.
   - Pulsar **`Cancelar`** descarta los cambios no confirmados.

---

## 6. Pantallas y modales clínicos complementarios

### 6.1 Modales del encabezado

- **Selección de modo** (al tocar `HD` / `UF`): permite elegir entre **`Hemodiálisis (HD)`**, **`Ultrafiltración (UF)`** y **`Desinfección / Limpieza`**, con botones **`Cancelar`** y **`Aceptar`**. Si hay una limpieza activa y se cambia de modo, solicita confirmación antes de detenerla.
- **Información de Tiempos** (al tocar `T. RESTANTE`): muestra `Tiempo Restante` (solo lectura), `Tiempo Programado` (botón táctil que abre teclado horario `hh:mm` para ajustar la duración de la terapia) y `Tiempo Efectivo` (solo lectura). Se cierra con **`✕`**.

### 6.2 Expediente y Configuración Clínica del Paciente

Accesible desde el botón de paciente del encabezado:

- Lista de pacientes registrados (`ID - Nombre (Acceso)`), botón **`Nuevo Paciente`** (solicita ID con teclado en pantalla) y **`Eliminar Paciente`** (con confirmación).
- Campos editables mediante teclado táctil o selector: `ID`, `N.S.S.`, `Género`, `Edad` (`18–100`), `Nombre`, `Altura (cm)` (`100–250`), `Peso seco (kg)` (`30–150`), `Peso pre (kg)` (`30–200`), `Acceso` (`Fístula AV (FAV)`, `Catéter Perm-Cath`, `Catéter Temporal (Mahurkar)`, `Injerto Vascular (PTFE)`), `Grupo`, `Filtro`, `Diagnóstico`, `Médico` y `Alergias`.
- **`Guardar y Seleccionar`**: guarda en `patients.json`, calcula automáticamente el objetivo de UF (`Peso pre - Peso seco`) y actualiza el encabezado. **`Cerrar`** vuelve a Diálisis.

### 6.3 Configuración de Heparina (modal)

Accesible desde **`HEPARINA`**:

- **PARÁMETROS DE BOLO:** campo `Vol. Bolo Heparina (ml)` y botón **`APLICAR BOLO`** (valida que la infusión esté habilitada, sin bolo pendiente, valor `> 0` y menor o igual al volumen restante en jeringa; solicita confirmación `"¿Aplica un bolo de X ml?"`).
- **CONTROLES BOMBA HEPARINA:** botón momentáneo **`HOME`** para llevar la bomba a posición inicial.
- **PARÁMETROS DE HEPARINA:**
  - Casilla **`Habilitar infusión de heparina`** (desmarcarla solicita confirmación; si está deshabilitada, se bloquean el bolo y los parámetros de infusión, pero **`HOME`** sigue operando).
  - `Flujo Heparina (ml/h)` (`0.1` a `10.0 ml/h`).
  - `Tamaño de Jeringa`: fijo en `20 ml`.
  - `Vol. Heparina en Jeringa (ml)` (`0` a `20 ml`).
  - `Tiempo Heparina (hh:mm)`: aplica automáticamente la regla clínica de paro al menos **30 minutos antes** del fin de la terapia. **Este campo queda bloqueado mientras la terapia está en curso o en pausa.**
- Se cierra con el botón **`✕`** del marco modal.

### 6.4 Perfiles de Sodio (`Perfil Na+`) y Ultrafiltración (`Perfil UF`) (modales)

Accesibles desde **`PERFILES`**:

- Muestran el tiempo de terapia configurado (`HH:MM`) y 6 barras verticales ajustables (`1` a `6`):
  - **Perfil Na+:** rango `12.0` a `16.0 mS/cm`, botones **`+`** / **`−`** de `0.1 mS/cm`.
  - **Perfil UF:** rango `0.00` a `2.00 L/h`, botones **`+`** / **`−`** de `0.05 L/h`.
- Modos predefinidos: **`Sin perfil`**, **`Lineal`**, **`Exp`**, **`Escalón`** y botón **`Ajuste`** para recalcular las barras intermedias entre los extremos.
- **`Aceptar`** guarda y activa el perfil; **`Cancelar`** revierte los cambios. Ambos se bloquean en limpieza, error o desconexión.

### 6.5 Monitoreo de Kt/V

Accesible desde **`Kt/V`**:

- Muestra datos del paciente (`Nombre`, `Edad`, `Altura`, `Peso`), lectura de **Bioimpedancia (`Z`, Ω)**, **Volumen calculado (`L`)**, configuración de **Frecuencia cálculo automático** y próxima medición, listado de resultados y gráfica de `Kt/V` y volumen Heitmann contra tiempo (`min`).
- Botón **`Iniciar Cálculo Kt/V Manual`**: habilitado únicamente durante terapia activa (`RUNNING` o modo degradado `D3`). **`Cerrar`** regresa a Diálisis.

### 6.6 Baumanómetro y Signos Vitales (NIBP)

- **Tomas de Presión Arterial (`HISTORIAL`):** tabla con `Tiempo (HH:MM)`, `Sistólica`, `Diastólica`, `MAP`, `Frecuencia` y `SpO2` (resalta en rojo valores fuera de límite). Botón **`Gráfica`** cambia a **Gráfica de Presión Arterial** (curvas de P.A. y F.C.), y **`Tomas`** regresa a la tabla. **`Cerrar`** vuelve a Diálisis.
- **Límites de Presión Arterial (`LÍMITES`):** permite ajustar límites inferior y superior de `Sistólica, mmHg` (`50–200` / `70–245`), `Diastólica, mmHg` (`40–130` / `40–220`) y `Ritmo, 1/min` (`40–140` / `50–200`). El botón **`Adaptación valor límite individual`** propone una ventana alrededor de la última toma válida y requiere pulsar **`Aceptar`** o **`Cancelar`**. **`Cerrar`** descarta adaptaciones pendientes y regresa a Diálisis.

### 6.7 Resumen de la terapia e Historial Clínico

Accesible desde **`RESUMEN TERAPIA`**:

- Pantalla de solo lectura con: `Paciente`, `Hora de inicio`, `Hora de fin`, `Ultrafiltración final (mL)`, `Tiempo efectivo`, `Tiempo programado`, `Sangre tratada (L)`, `Flujo de sangre (Qb)`, `Flujo de diálisis (Qd)`, `Sodio`, `Temperatura del dializador`, `Conductividad`, `Kt/V alcanzado` y `Total de heparina (mL)`.
- Al concluir la terapia muestra el aviso **`Terapia concluida correctamente`** junto con la nota **`El retorno de la sangre sigue siendo manual.`** y habilita el botón **`Iniciar desinfección`**.
- **`HISTORIAL DE TERAPIAS`** abre **Historial Clínico de Terapias y Reportes Nefrológicos**, con filtro `Vista:` (`Tratamientos` / `Limpieza`), **`Actualizar`**, **`Reporte Sesión Actual`**, **`Ver Reporte Clínico`**, **`Exportar PDF`**, **`Exportar CSV`** y **`Eliminar Historial`** (con confirmación).

---

## 7. Sistema de alarmas y configuración de límites

### 7.1 Alarmas y Eventos del Sistema (`AlarmsScreen`)

Accesible tocando el indicador de estado/alarma en el encabezado:

- Muestra las secciones **`ALARMAS ACTIVAS`** e **`HISTORIAL DE EVENTOS`**.
- Botones inferiores:
  - **`Regresar`**: vuelve a la pantalla desde la que se abrió (por ejemplo, Diálisis).
  - **`RESET`**: restablece alarmas de sobrepresión de bombas (`dialyDialyPumpOverPress` y `dialyDeaerPumpOverPress`) previa confirmación.
  - **`RECONOCER (SILENCIAR)`**: reconoce las alarmas activas no reconocidas y silencia el zumbador previa confirmación (habilitado solo cuando existen alarmas pendientes de reconocer). Si la máquina estaba lista para recuperación tras falla (`A5`), ejecuta la recuperación.
  - **`Configuración`**: abre **Configuración de Alarmas**.

### 7.2 Configuración de Alarmas (`AlarmScreenConfig`)

- Tabla editable con `Parámetro`, `Límite Inferior`, `Límite Superior` (teclado numérico; `—` en alarmas digitales) y `Nivel de Alarma` (`cian`, `naranja`, `amarillo`, `rojo`).
- **`Guardar Cambios`** valida que `Límite Inferior < Límite Superior`, persiste en `alarm_limits.json`, envía las consignas al controlador y actualiza inmediatamente las líneas de límite en la barra lateral **`ART`**.
- **`Restaurar Todo`** restablece los valores predeterminados previa confirmación y actualiza la barra **`ART`**.
- **`Regresar`** vuelve a **Alarmas y Eventos del Sistema** sin guardar cambios pendientes.

---

## 8. Limpieza y Desinfección (`CleaningScreen`)

Accesible al seleccionar la modalidad **`Desinfección / Limpieza`** o desde **`Iniciar desinfección`** al concluir terapia:

- Selección de modo: **`Desinfección Química Corta`** o **`Desinfección Química Larga`**.
- Muestra barra de progreso, fase actual, `Tiempo configurado`, `Temperatura configurada (°C)` y `Flujo configurado (ml/min)`.
- Botones **`Iniciar`** y **`Detener`**. Durante la secuencia puede solicitar confirmación intermedia: *"Cambie la línea y presione 'Continuar' para reanudar."*

---

## 9. Modo de Servicio Técnico (`OptionsScreen`)

Accesible desde Inicio → **`Servicio`** → Código de servicio (por defecto `2300`). Incluye selector de **`Tema Visual`** en la parte superior, botón **`Cerrar`** (vuelve a Diálisis) y acceso a las 11 herramientas técnicas:

| Opción en Servicio | Función principal |
| :--- | :--- |
| **`Panel de Pruebas`** | Lectura de sensores (`PT-1..PT-10`, `PTM`, temperaturas, conductividades), gráficas de temperatura/conductividad, 5 LEDs de estado y consignas de prueba (`Flujo CB`, `Qb`, `UF`, `Cond.`, `Temp. Dial.`). Enlace directo a `Controlador` y `Op. Manual`. |
| **`Modo Manual`** | Accionamiento individual de bombas (`B. S.`, `B. Hep.`, `C. Balance`, `B. Dial.`, `B. Purga`, `B. UF`, `B. Na+`, `B. A. Citrico`), 8 electroválvulas (`SV_24`..`SV_50`), `Parámetros de prueba` (sincronización) y 12 indicadores LED. |
| **`Calibración`** | Ajuste de lazos PID (`kp`, `ki`, `kd`, `FFWD`, `Lead FFWD`), habilitación y gráficas de **Flujo de Sangre**, **Conductividad** y **Temperatura**. |
| **`Configuración Red`** | Pantalla reservada para parámetros de red (`Cerrar` regresa a Servicio). |
| **`Monitor de Variables`** | Inspección en tiempo real de variables del sistema. |
| **`Configuración Puertos COM`** | Habilitación, modo simulación y selección de puertos seriales para Control Principal, Conductividad (HDM y Mega), Bioimpedancia/Urea, Barra LED/Buzzer y Baumanómetro PAR NIBP2020 UP (`19200 8N1`). |
| **`Mantenimiento Preventivo`** | Contadores de horas (`Encendida`, `Operación en Tratamiento`, `Limpieza`), referencia de mínimo `350 horas` y botones de reseteo con confirmación. |
| **`Alarmas Servicio Técnico`** | Habilitación/deshabilitación individual de variables analógicas y digitales (`[DIGITAL]`) en el catálogo de alarmas. |
| **`Modos de Desinfección`** | Configuración predeterminada de `Tiempo de desinfección (hh:mm)`, `Temperatura (°C)` y `Flujo de Cámara (ml/min)` para desinfección corta o larga (`cleaning_config.json`). |
| **`Temas y Apariencia Visual`** | Selección de tema visual y `Tipografía Clínica del Sistema` (`Segoe UI`, `Arial`, `Tahoma`, `Verdana`, `Calibri`). |
| **`Configuración de dispositivos`** | Parámetros del **Baumanómetro** (`Método`, `Presión de arranque`, `Medición automática durante la terapia`, `Intervalo`, `Reset módulo`) y frecuencia automática de **Kt/V** (`15 minutos`, `30 minutos`, `Deshabilitado`). |

---

## 10. Qué queda bloqueado y qué no debe hacerse en terapia

| Situación / Estado | Controles bloqueados automáticamente | Qué NO debe hacerse en terapia |
| :--- | :--- | :--- |
| **Terapia en curso (`F1`) o en pausa (`A3`)** | Botón **`Servicio`** y **`Apagar`** en Inicio; edición de **`Tiempo Heparina (hh:mm)`**; cambio de modalidad si hay cebado/terapia activa. | No intentar ingresar a Servicio ni apagar la interfaz durante la sesión. No desconectar puertos seriales ni modificar configuración de hardware mientras el paciente esté conectado. |
| **Modo degradado (`D3`: Bypass / UF Off)** | **`INICIAR`** y botones de cebado deshabilitados; **`PAUSAR`** y **`FINALIZAR TERAPIA`** habilitados. | No reanudar flujo sin verificar antes el motivo del bypass o alarma que activó el modo degradado. |
| **Alarma crítica / Falla (`D1`, `D2`, `A5`)** | Controles de cebado, flujo sanguíneo, UF y perfiles quedan bloqueados en `D1`/`D2`/`A5`. En `A5` se habilita **`FINALIZAR TERAPIA`**. | No silenciar ni reconocer alarmas sin corregir primero la condición clínica o hidráulica en el circuito. |
| **Limpieza / Desinfección (`F3`)** | Controles de flujo sanguíneo, UF, cebado, inicio de terapia, perfiles y bolo de heparina bloqueados. | Nunca iniciar ni mantener una desinfección con un paciente conectado al circuito extracorpóreo. |
| **Desconexión serial (`PZ`)** | Todos los comandos de cebado, terapia, bomba de sangre, UF y perfiles quedan bloqueados hasta restablecer la comunicación. | No operar la terapia sin enlace activo con el controlador principal; esperar a que el encabezado muestre la reconexión antes de continuar. |
| **Fin de terapia por tiempo** | La máquina pausa en bypass y cierra registros de sesión; **`REINFUNDIR`** permanece deshabilitado. | No asumir retorno automático: realizar el **retorno manual de la sangre** antes de desconectar al paciente o iniciar desinfección. |
