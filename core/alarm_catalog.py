"""Catálogo clínico de alarmas de Yeztli (AL-01 a AL-22), homologado con Dialog+ y Nipro DIAMAX."""

from __future__ import annotations

from typing import Any, Dict, Optional

ALARM_CATALOG: Dict[str, Dict[str, Any]] = {
    "AL-01": {
        "id": "AL-01",
        "familia": "Circuito sanguíneo · aire",
        "nombre_clinico": "Aire en la línea de retorno",
        "condicion": "El detector señala aire o espuma en el trayecto por el que la sangre regresa al paciente.",
        "tags": ("airBubbleInBloodDetected",),
        "prioridad": "Alta",
        "severidad_ui": "rojo",
        "luz": "red",
        "sonido": "continuous",
        "referencia_dialog": "1058 SAD — Aire / 1958 SAD (supervisor)",
        "referencia_nipro": "0100 Burbuja detectada en la línea",
        "equivalencia": "Equivalente",
        "accion_personal": (
            "Detener el retorno. Revisar el nivel de la cámara venosa, las conexiones y el segmento "
            "dentro del detector. No reanudar mientras se vea aire en la línea de regreso."
        ),
        "no_decir": "No decir SAD: es el nombre del detector de Dialog.",
    },
    "AL-02": {
        "id": "AL-02",
        "familia": "Circuito sanguíneo · fuga",
        "nombre_clinico": "Sangre en el líquido de diálisis",
        "condicion": "El detector óptico del lado del dializado identifica sangre (posible ruptura de membrana).",
        "tags": ("bloodInDialyCircDetected",),
        "prioridad": "Alta",
        "severidad_ui": "rojo",
        "luz": "red",
        "sonido": "continuous",
        "referencia_dialog": "1955 Fuga de sangre hacia el dializado (supervisor)",
        "referencia_nipro": "0110 Fuga de sangre detectada",
        "equivalencia": "Equivalente",
        "accion_personal": (
            "Detener el tratamiento y no devolver ese dializado al paciente. Revisar el dializador "
            "y las líneas. Avisar a biomédica antes de volver a usar el equipo."
        ),
        "no_decir": "No decir BLD ni «fuga de sangre» sin decir dónde.",
    },
    "AL-03": {
        "id": "AL-03",
        "familia": "Circuito sanguíneo · presión",
        "nombre_clinico": "Presión arterial fuera de límite",
        "condicion": "La presión de la línea arterial queda por encima del límite superior o por debajo del inferior.",
        "tags": ("arterPresProcessData", "bloodArteryPressureData"),
        "prioridad": "Alta",
        "severidad_ui": "rojo",
        "luz": "red",
        "sonido": "continuous",
        "referencia_dialog": "1050 Límite superior / 1051 Límite inferior de presión arterial",
        "referencia_nipro": "0072 Límite superior / 0073 Límite inferior de presión arterial",
        "equivalencia": "Parcial",
        "accion_personal": (
            "Revisar el acceso, la posición de la aguja o catéter, que la línea no esté acodada "
            "y que el flujo de sangre sea el indicado. No forzar el flujo."
        ),
        "no_decir": "No decir solo «presión arterial»: puede confundirse con el manguito.",
    },
    "AL-04": {
        "id": "AL-04",
        "familia": "Circuito sanguíneo · presión",
        "nombre_clinico": "Línea arterial sin presión",
        "condicion": "La presión arterial cae a la condición de línea desconectada o sensor sin columna.",
        "tags": ("bloodArteryZeroPressAlarm",),
        "prioridad": "Alta",
        "severidad_ui": "rojo",
        "luz": "red",
        "sonido": "continuous",
        "referencia_dialog": "1051 Límite inferior / 1980 Comprobación de la línea arterial",
        "referencia_nipro": "0075 Mínima presión arterial",
        "equivalencia": "Afín",
        "accion_personal": (
            "Revisar de inmediato la conexión de la línea arterial al sensor y al acceso. "
            "No subir el flujo para intentar recuperar la presión."
        ),
        "no_decir": "No decir «cero» ni el nombre del tag.",
    },
    "AL-05": {
        "id": "AL-05",
        "familia": "Circuito sanguíneo · presión",
        "nombre_clinico": "Presión venosa fuera de límite",
        "condicion": "La presión de la línea de retorno queda por encima del límite superior o por debajo del inferior.",
        "tags": ("venouPresProcessData", "bloodVenousPressureData"),
        "prioridad": "Alta",
        "severidad_ui": "rojo",
        "luz": "red",
        "sonido": "continuous",
        "referencia_dialog": "1052 Límite superior / 1053 Límite inferior de presión venosa",
        "referencia_nipro": "0080 Límite superior / 0081 Límite inferior de presión venosa",
        "equivalencia": "Parcial",
        "accion_personal": (
            "Si está alta: revisar aguja/catéter de retorno, cámara venosa, acodamientos o coagulación. "
            "Si está baja: verificar que la aguja siga en el acceso y sin fuga en la línea de medición."
        ),
        "no_decir": "Decir si está alta o baja en cuanto el software lo sepa.",
    },
    "AL-06": {
        "id": "AL-06",
        "familia": "Circuito sanguíneo · presión",
        "nombre_clinico": "Línea venosa sin presión",
        "condicion": "La presión venosa cae a la condición de desconexión del retorno.",
        "tags": ("bloodVenousZeroPressAlarm",),
        "prioridad": "Alta",
        "severidad_ui": "rojo",
        "luz": "red",
        "sonido": "continuous",
        "referencia_dialog": "1053 Límite inferior de presión venosa — comprobación de acceso",
        "referencia_nipro": "0081 Límite inferior / 0083 Mínima presión venosa",
        "equivalencia": "Afín",
        "accion_personal": (
            "Comprobar que la aguja o lumen de retorno sigue en el acceso. Revisar conexiones de la "
            "línea de presión. No silenciar y seguir sin verificar el retorno."
        ),
        "no_decir": "No asegurar que la aguja se salió si el firmware solo vio pérdida de presión.",
    },
    "AL-07": {
        "id": "AL-07",
        "familia": "Dializado · conductividad",
        "nombre_clinico": "Conductividad del dializado fuera de límite",
        "condicion": "La conductividad del líquido de diálisis sale de la banda aceptada.",
        "tags": (
            "dialyConductivityAlarm",
            "dialyCondVariableData",
            "dialyConductIFProcessData",
            "dialyConductOFProcessData",
        ),
        "prioridad": "Alta",
        "severidad_ui": "rojo",
        "luz": "red",
        "sonido": "continuous",
        "referencia_dialog": "1029 / 1951 Límite de conductividad final",
        "referencia_nipro": "0040 a 0047 Alarmas de conductividad",
        "equivalencia": "Parcial",
        "accion_personal": (
            "Revisar contenedores de concentrado, posición de la sonda y concentrado prescrito. "
            "No continuar la diálisis con la conductividad fuera de la prescripción."
        ),
        "no_decir": "No llamarla proporción de mezcla si no se mide la mezcla.",
    },
    "AL-08": {
        "id": "AL-08",
        "familia": "Dializado · temperatura",
        "nombre_clinico": "Temperatura del dializado fuera de límite",
        "condicion": "La temperatura del líquido de diálisis queda fuera del límite vigilado.",
        "tags": ("dialyTempVariableData", "dialyTempIFProcessData", "dialyTempIOFProcessData"),
        "prioridad": "Media",
        "severidad_ui": "amarillo",
        "luz": "yellow",
        "sonido": "beep_short",
        "referencia_dialog": "1034 Temperatura demasiado alta / 1033 Temperatura demasiado baja",
        "referencia_nipro": "0030 Temperatura excedida / 0031-0032 Límites",
        "equivalencia": "Parcial",
        "accion_personal": (
            "No dializar fuera de la temperatura prescrita. Si se acerca a un valor que pueda "
            "lesionar la sangre, detener y avisar a biomédica."
        ),
        "no_decir": "No usar este texto para un sensor dañado.",
    },
    "AL-09": {
        "id": "AL-09",
        "familia": "Dializado · hidráulico",
        "nombre_clinico": "Sobrepresión en la bomba de dializado",
        "condicion": "El controlador reporta sobrepresión en la bomba que impulsa el dializado.",
        "tags": ("dialyDialyPumpOverPress",),
        "prioridad": "Alta",
        "severidad_ui": "rojo",
        "luz": "red",
        "sonido": "continuous",
        "referencia_dialog": "Sin código equivalente",
        "referencia_nipro": "Sin código equivalente",
        "equivalencia": "Sin equivalente",
        "accion_personal": "Detener la función de dializado y avisar a biomédica. No es un ajuste de prescripción.",
        "no_decir": "No llamarla presión transmembrana.",
    },
    "AL-10": {
        "id": "AL-10",
        "familia": "Dializado · hidráulico",
        "nombre_clinico": "Sobrepresión en la desgasificación",
        "condicion": "El controlador reporta sobrepresión en la bomba de la cámara de desgasificación.",
        "tags": ("dialyDeaerPumpOverPress",),
        "prioridad": "Alta",
        "severidad_ui": "rojo",
        "luz": "red",
        "sonido": "continuous",
        "referencia_dialog": "Sin código equivalente (1111 solo sistema afín)",
        "referencia_nipro": "Sin código equivalente",
        "equivalencia": "Sin equivalente",
        "accion_personal": "Avisar a biomédica. No intentar compensarlo cambiando el flujo de dializado.",
        "no_decir": "No decir que hay aire en la sangre.",
    },
    "AL-11": {
        "id": "AL-11",
        "familia": "Agua",
        "nombre_clinico": "Nivel alto del tanque de agua",
        "condicion": "El interruptor de nivel alto del tanque de calentamiento está activo.",
        "tags": ("dialyTankHiLevelSwitch",),
        "prioridad": "Media",
        "severidad_ui": "amarillo",
        "luz": "yellow",
        "sonido": "beep_short",
        "referencia_dialog": "Sin código equivalente",
        "referencia_nipro": "Sin código equivalente",
        "equivalencia": "Sin equivalente",
        "accion_personal": "No es una alarma del acceso del paciente. Avisar a biomédica si permanece en preparación o tratamiento.",
        "no_decir": "No decir «falta agua».",
    },
    "AL-12": {
        "id": "AL-12",
        "familia": "Agua",
        "nombre_clinico": "Nivel de la cámara de desgasificación",
        "condicion": "El interruptor de nivel de la cámara de desgasificación cambió al estado de alarma.",
        "tags": ("dialyDeaerChamLevSwitch",),
        "prioridad": "Media",
        "severidad_ui": "amarillo",
        "luz": "yellow",
        "sonido": "beep_short",
        "referencia_dialog": "1111 Desgasificación insuficiente (sistema afín)",
        "referencia_nipro": "0130 Falla del separador de aire (sistema afín)",
        "equivalencia": "Afín",
        "accion_personal": "Avisar a biomédica. No interpretarlo como aire en la línea de sangre.",
        "no_decir": "No usar el texto de aire en la línea de retorno.",
    },
    "AL-13": {
        "id": "AL-13",
        "familia": "Agua",
        "nombre_clinico": "Falta de agua de alimentación",
        "condicion": "Tanque sin condición de lleno o presión de suministro fuera de límite.",
        "tags": ("dialyWaterTankFull", "dialyLineWaterPresData"),
        "prioridad": "Alta",
        "severidad_ui": "rojo",
        "luz": "red",
        "sonido": "continuous",
        "referencia_dialog": "1022 Suministro de agua interrumpido",
        "referencia_nipro": "Falta de suministro de agua",
        "equivalencia": "Parcial",
        "accion_personal": (
            "Revisar que la llave y la línea de agua estén abiertas y sin acodamiento. "
            "No iniciar ni continuar la diálisis sin suministro."
        ),
        "no_decir": "No usar el mismo texto para una presión de 2 a 5 bar.",
    },
    "AL-14": {
        "id": "AL-14",
        "familia": "Dializado · presión",
        "nombre_clinico": "Presión de la línea de dializado fuera de límite",
        "condicion": "La presión medida en la línea de dializado sale del intervalo vigilado.",
        "tags": ("dialyLinePresProcessData",),
        "prioridad": "Media",
        "severidad_ui": "amarillo",
        "luz": "yellow",
        "sonido": "beep_short",
        "referencia_dialog": "Sin código equivalente",
        "referencia_nipro": "Sin código equivalente",
        "equivalencia": "Sin equivalente",
        "accion_personal": "Revisar acodamientos del circuito de dializado y avisar a biomédica si no vuelve al intervalo.",
        "no_decir": "No llamarla PBE.",
    },
    "AL-15": {
        "id": "AL-15",
        "familia": "Dializado · presión",
        "nombre_clinico": "Presión de ultrafiltración fuera de límite",
        "condicion": "La presión del circuito de ultrafiltración sale del intervalo vigilado.",
        "tags": ("dialyUFilPresProcessData",),
        "prioridad": "Media",
        "severidad_ui": "amarillo",
        "luz": "yellow",
        "sonido": "beep_short",
        "referencia_dialog": "Sin código equivalente",
        "referencia_nipro": "Sin código equivalente",
        "equivalencia": "Sin equivalente",
        "accion_personal": (
            "Revisar que el objetivo y la tasa de ultrafiltración sean los prescritos. "
            "Si sigue fuera del intervalo, detener ultrafiltración y avisar a biomédica."
        ),
        "no_decir": "No decir que faltó volumen.",
    },
    "AL-16": {
        "id": "AL-16",
        "familia": "Dializado · presión",
        "nombre_clinico": "Presión de la cámara de balance fuera de límite",
        "condicion": "La presión de la cámara de balance sale del intervalo vigilado.",
        "tags": ("dialyBChamPresProcessData",),
        "prioridad": "Media",
        "severidad_ui": "amarillo",
        "luz": "yellow",
        "sonido": "beep_short",
        "referencia_dialog": "1023 Falla de los sensores de balance (sistema afín)",
        "referencia_nipro": "Sin código equivalente",
        "equivalencia": "Afín",
        "accion_personal": "Avisar a biomédica. No es un ajuste del operador.",
        "no_decir": "No decir que fallaron los sensores si solo salió la presión.",
    },
    "AL-17": {
        "id": "AL-17",
        "familia": "Dializado · presión",
        "nombre_clinico": "Presión del dializado a la entrada o a la salida del dializador",
        "condicion": "La presión del dializado antes o después del dializador sale del intervalo vigilado.",
        "tags": ("dialyPresIFProcessData", "dialyPresOFProcessData"),
        "prioridad": "Media",
        "severidad_ui": "amarillo",
        "luz": "yellow",
        "sonido": "beep_short",
        "referencia_dialog": "Sin código equivalente (no usar 1048 ni 1049)",
        "referencia_nipro": "Sin código equivalente",
        "equivalencia": "Sin equivalente",
        "accion_personal": "Revisar líneas de dializado al dializador. Avisar a biomédica si permanece con el flujo prescrito.",
        "no_decir": "No usar las siglas EF, SF ni PBE.",
    },
    "AL-18": {
        "id": "AL-18",
        "familia": "Suministro eléctrico",
        "nombre_clinico": "Corte de energía",
        "condicion": "La interfaz detecta pérdida de la red por el estado del UPS o pasa a estado PZ.",
        "tags": ("POWER_OUTAGE_ALARM",),
        "prioridad": "Alta",
        "severidad_ui": "rojo",
        "luz": "red",
        "sonido": "continuous",
        "referencia_dialog": "1008 Alimentación ±12 V insuficiente (familia eléctrica)",
        "referencia_nipro": "Falla de unidad de energía / falta de energía",
        "equivalencia": "Afín",
        "accion_personal": (
            "Seguir el procedimiento de corte de energía del servicio. No reanudar hasta tener red "
            "estable y comprobar el circuito sanguíneo; la prioridad es el paciente."
        ),
        "no_decir": "No reutilizar el texto de falta de agua.",
    },
    "AL-19": {
        "id": "AL-19",
        "familia": "Presión arterial no invasiva",
        "nombre_clinico": "No se pudo medir la presión. Revisar el manguito.",
        "condicion": "El módulo NIBP informa fallo de la toma (códigos M06 a M15).",
        "tags": ("NIBP_MODULE_ERROR",),
        "prioridad": "Media",
        "severidad_ui": "amarillo",
        "luz": "yellow",
        "sonido": "beep_short",
        "referencia_dialog": "9300 Fuga / 9302 Inflado / 9303 Pulso / 9311 Señal baja",
        "referencia_nipro": "Sin código DIAMAX",
        "equivalencia": "Afín",
        "accion_personal": (
            "Revisar conexión, tamaño y colocación del manguito y repetir la toma. "
            "La diálisis no depende de esta toma."
        ),
        "no_decir": "No mostrar el código M como único texto. No decir bioLogic.",
    },
    "AL-20": {
        "id": "AL-20",
        "familia": "Presión arterial no invasiva",
        "nombre_clinico": "Presión del paciente fuera del límite",
        "condicion": "Sistólica o diastólica de una toma válida queda fuera del límite configurado.",
        "tags": ("NIBP_PATIENT_LIMIT",),
        "prioridad": "Media",
        "severidad_ui": "rojo",
        "luz": "red",
        "sonido": "continuous",
        "referencia_dialog": "9100-9104 / 9169-9170 Límites NIBP",
        "referencia_nipro": "Sin código DIAMAX",
        "equivalencia": "Parcial",
        "accion_personal": (
            "Valorar al paciente. No cambiar la ultrafiltración automáticamente por este aviso; "
            "ajustar el límite solo si estaba mal configurado."
        ),
        "no_decir": "No cambiar la ultrafiltración por este aviso.",
    },
    "AL-21": {
        "id": "AL-21",
        "familia": "Dosis de diálisis",
        "nombre_clinico": "El Kt/V previsto no alcanza el objetivo",
        "condicion": "Con la dialisancia medida y el tiempo restante, el Kt/V proyectado queda bajo el objetivo.",
        "tags": ("KTV_PROJECTED_LOW",),
        "prioridad": "Baja",
        "severidad_ui": "cian",
        "luz": "cyan",
        "sonido": "none",
        "referencia_dialog": "1550 Kt/V planificado menor que el objetivo",
        "referencia_nipro": "Sin código DIAMAX",
        "equivalencia": "Afín",
        "accion_personal": "Revisar tiempo restante, flujo de sangre y flujo de dializado con el médico. No sustituye el Kt/V de laboratorio.",
        "no_decir": "No llamarlo Adimea ni presentarlo como Kt/V de laboratorio.",
    },
    "AL-22": {
        "id": "AL-22",
        "familia": "Ultrafiltración",
        "nombre_clinico": "Tasa de ultrafiltración por encima del máximo",
        "condicion": "La tasa pedida supera el máximo permitido por la máquina.",
        "tags": ("ultraFilterPumpSpeed",),
        "prioridad": "Media",
        "severidad_ui": "amarillo",
        "luz": "yellow",
        "sonido": "beep_short",
        "referencia_dialog": "1953 Ultrafiltración horaria máxima excedida (supervisor)",
        "referencia_nipro": "0142 Límite superior de tasa de ultrafiltración",
        "equivalencia": "Parcial",
        "accion_personal": "Corregir la tasa a la prescripción sin rebasar el máximo permitido. La máquina no debe subir la tasa sola.",
        "no_decir": "No decir que la máquina va a completarlo alargando el tiempo.",
    },
}

_TAG_INDEX: Dict[str, Dict[str, Any]] = {}
for _entry in ALARM_CATALOG.values():
    for _tag in _entry.get("tags", ()):
        _TAG_INDEX[_tag] = _entry


def get_alarm_entry(alarm_id: str) -> Optional[Dict[str, Any]]:
    """Obtiene una entrada del catálogo por ID (ej. 'AL-01')."""
    return ALARM_CATALOG.get(str(alarm_id or "").strip().upper())


def find_alarm_by_tag(tag: str) -> Optional[Dict[str, Any]]:
    """Busca la entrada homologada correspondiente a un tag de software."""
    return _TAG_INDEX.get(str(tag or "").strip())


def find_alarm_by_name(name: str) -> Optional[Dict[str, Any]]:
    """Busca por nombre clínico (coincidencia exacta o insensible a mayúsculas)."""
    target = str(name or "").strip().lower()
    if not target:
        return None
    for entry in ALARM_CATALOG.values():
        if entry["nombre_clinico"].strip().lower() == target:
            return entry
    return None


def get_clinical_name_for_tag(tag: str, default: str = "") -> str:
    """Devuelve el nombre clínico homologado para un tag o `default` si no está catalogado."""
    entry = find_alarm_by_tag(tag)
    return entry["nombre_clinico"] if entry else default


def get_action_for_alarm(identifier: str) -> str:
    """Devuelve la acción recomendada para el personal por ID, tag o nombre clínico."""
    entry = get_alarm_entry(identifier) or find_alarm_by_tag(identifier) or find_alarm_by_name(identifier)
    return entry["accion_personal"] if entry else ""
