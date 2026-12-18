# core/operator_messages.py
"""
Catálogo de avisos de sesión (session messages).

Cada aviso tiene clave, texto, nivel, modos permitidos y duración.
Los avisos "hasta_aceptar" no tienen timeout.

Modos basados en TreatmentPhase:
  - ESPERA: IDLE
  - TERAPIA: PREPARING, READY, RUNNING, PAUSED, FINISHING
  - LIMPIEZA: CLEANING
  - FALLO: ERROR
"""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any

from core.state_manager import GemmaState, TreatmentPhase

logger = logging.getLogger(__name__)


# Catálogo de avisos: clave -> {texto, nivel, modos, duración, presentación, luz, sonido, timeout_ms}
CATALOG = {
    "HEP_TIEMPO_LIMITADO": {
        "text_template": (
            "Tiempo de heparina limitado a {horas:02d}:{minutos:02d}. "
            "No se infunde durante los últimos 30 minutos de la terapia."
        ),
        "level": "warning",
        "allowed_modes": ["ESPERA", "TERAPIA"],
        "duration": "hasta_aceptar",
        "presentation": "ack_button",
        "light": "yellow",
        "sound": "beep_short",
        "timeout_ms": 0,
    },
    "HEP_PARO_AUTO": {
        "text_template": "Paro automático de bomba de heparina por temporizador",
        "level": "warning",
        "allowed_modes": ["TERAPIA"],
        "duration": "hasta_aceptar",
        "presentation": "ack_button",
        "light": "yellow",
        "sound": "beep_short",
        "timeout_ms": 0,
    },
    "FILTRO_COLOCAR": {
        "text_template": "Coloque el filtro. Cuando esté colocado, presione Aceptar.",
        "level": "info",
        "allowed_modes": ["ESPERA", "TERAPIA"],
        "duration": "hasta_aceptar",
        "presentation": "ack_button",
        "light": "none",
        "sound": "none",
        "timeout_ms": 0,
    },
    "FILTRO_CONFIRMAR": {
        "text_template": "¿Confirma que el filtro ya está colocado?",
        "level": "info",
        "allowed_modes": ["ESPERA", "TERAPIA"],
        "duration": "hasta_aceptar",
        "presentation": "ack_button",
        "light": "none",
        "sound": "none",
        "timeout_ms": 0,
    },
    "CIERRE_ABRUPTO_TERAPIA": {
        "text_template": "Cierre abrupto detectado. Tratamiento detenido por seguridad.",
        "level": "warning",
        "allowed_modes": ["TERAPIA"],
        "duration": "hasta_aceptar",
        "presentation": "ack_button",
        "light": "yellow",
        "sound": "beep_short",
        "timeout_ms": 0,
    },
    "CIERRE_ABRUPTO_LIMPIEZA": {
        "text_template": "Cierre abrupto detectado. Limpieza detenida por seguridad.",
        "level": "warning",
        "allowed_modes": ["LIMPIEZA"],
        "duration": "hasta_aceptar",
        "presentation": "ack_button",
        "light": "yellow",
        "sound": "beep_short",
        "timeout_ms": 0,
    },
    "CORTE_ENERGIA": {
        "text_template": "Corte de energía. Bombas y calentamiento detenidos. La sesión queda interrumpida.",
        "level": "error",
        "allowed_modes": ["ESPERA", "TERAPIA", "LIMPIEZA", "FALLO"],
        "duration": "hasta_aceptar",
        "presentation": "ack_button",
        "light": "red",
        "sound": "continuous",
        "timeout_ms": 0,
    },
    "TERAPIA_SIN_ALIMENTACION": {
        "text_template": "No se puede iniciar terapia sin alimentación",
        "level": "error",
        "allowed_modes": ["ESPERA", "FALLO"],
        "duration": "temporal",
        "presentation": "toast",
        "light": "none",
        "sound": "none",
        "timeout_ms": 5000,
    },
    "TERAPIA_FALLA_ACTIVA": {
        "text_template": "No se puede iniciar terapia con falla activa",
        "level": "error",
        "allowed_modes": ["ESPERA", "TERAPIA", "FALLO"],
        "duration": "temporal",
        "presentation": "toast",
        "light": "none",
        "sound": "none",
        "timeout_ms": 5000,
    },
    "TERAPIA_INICIADA": {
        "text_template": "Terapia iniciada correctamente",
        "level": "info",
        "allowed_modes": ["ESPERA", "TERAPIA"],
        "duration": "temporal",
        "presentation": "toast",
        "light": "none",
        "sound": "none",
        "timeout_ms": 3800,
    },
    "TERAPIA_ERROR_INICIO": {
        "text_template": "Error al iniciar tratamiento",
        "level": "error",
        "allowed_modes": ["ESPERA", "TERAPIA", "FALLO"],
        "duration": "temporal",
        "presentation": "toast",
        "light": "none",
        "sound": "none",
        "timeout_ms": 5000,
    },
    "TERAPIA_PAUSADA": {
        "text_template": "Terapia en pausa",
        "level": "info",
        "allowed_modes": ["TERAPIA"],
        "duration": "temporal",
        "presentation": "toast",
        "light": "none",
        "sound": "none",
        "timeout_ms": 3800,
    },
    "TERAPIA_DETENIDA": {
        "text_template": "Terapia detenida...",
        "level": "info",
        "allowed_modes": ["ESPERA", "TERAPIA"],
        "duration": "temporal",
        "presentation": "toast",
        "light": "none",
        "sound": "none",
        "timeout_ms": 3800,
    },
    "TERAPIA_ERROR_DETENER": {
        "text_template": "Error al detener tratamiento",
        "level": "error",
        "allowed_modes": ["ESPERA", "TERAPIA", "FALLO"],
        "duration": "temporal",
        "presentation": "toast",
        "light": "none",
        "sound": "none",
        "timeout_ms": 5000,
    },
    "TERAPIA_FINALIZADA": {
        "text_template": "Terapia finalizada",
        "level": "info",
        "allowed_modes": ["ESPERA", "TERAPIA"],
        "duration": "temporal",
        "presentation": "toast",
        "light": "none",
        "sound": "none",
        "timeout_ms": 3800,
    },
    "TERAPIA_ERROR_FINALIZAR": {
        "text_template": "Error al finalizar terapia",
        "level": "error",
        "allowed_modes": ["ESPERA", "TERAPIA", "FALLO"],
        "duration": "temporal",
        "presentation": "toast",
        "light": "none",
        "sound": "none",
        "timeout_ms": 5000,
    },
    "UF_SIN_TIEMPO": {
        "text_template": "No queda tiempo de terapia para recalcular la UF.",
        "level": "warning",
        "allowed_modes": ["ESPERA", "TERAPIA"],
        "duration": "hasta_aceptar",
        "presentation": "ack_button",
        "light": "yellow",
        "sound": "beep_short",
        "timeout_ms": 0,
    },
    "UF_FUERA_RANGO": {
        "text_template": "Flujo UF fuera de rango (máximo {max_rate} L/h)",
        "level": "warning",
        "allowed_modes": ["ESPERA", "TERAPIA"],
        "duration": "hasta_aceptar",
        "presentation": "ack_button",
        "light": "yellow",
        "sound": "beep_short",
        "timeout_ms": 0,
    },
    "UF_OBJETIVO_INVALIDO": {
        "text_template": "El objetivo de UF no es válido.",
        "level": "warning",
        "allowed_modes": ["ESPERA", "TERAPIA"],
        "duration": "hasta_aceptar",
        "presentation": "ack_button",
        "light": "yellow",
        "sound": "beep_short",
        "timeout_ms": 0,
    },
    "UF_PERFIL_DESACTIVADO": {
        "text_template": "Perfil de UF desactivado",
        "level": "info",
        "allowed_modes": ["ESPERA", "TERAPIA"],
        "duration": "temporal",
        "presentation": "toast",
        "light": "none",
        "sound": "none",
        "timeout_ms": 3500,
    },
    "UF_PERFIL_ERROR_DESACTIVAR": {
        "text_template": "No se pudo desactivar el perfil de UF",
        "level": "warning",
        "allowed_modes": ["ESPERA", "TERAPIA"],
        "duration": "hasta_aceptar",
        "presentation": "ack_button",
        "light": "yellow",
        "sound": "beep_short",
        "timeout_ms": 0,
    },
    "KTV_REQUIERE_TERAPIA": {
        "text_template": "El tratamiento debe estar en curso para iniciar una medición Kt/V.",
        "level": "warning",
        "allowed_modes": ["ESPERA", "TERAPIA", "LIMPIEZA", "FALLO"],
        "duration": "temporal",
        "presentation": "toast",
        "light": "none",
        "sound": "none",
        "timeout_ms": 3000,
    },
    "KTV_EN_CURSO": {
        "text_template": "Ya hay una medición de Kt/V en curso.",
        "level": "warning",
        "allowed_modes": ["TERAPIA"],
        "duration": "temporal",
        "presentation": "toast",
        "light": "none",
        "sound": "none",
        "timeout_ms": 3000,
    },
    "KTV_BIOZ_NO_DISPONIBLE": {
        "text_template": "Controlador de Bioimpedancia/Urea no disponible o deshabilitado.",
        "level": "error",
        "allowed_modes": ["ESPERA", "TERAPIA"],
        "duration": "temporal",
        "presentation": "toast",
        "light": "none",
        "sound": "none",
        "timeout_ms": 5000,
    },
    "ART_LIMITES_ORDEN": {
        "text_template": "El límite superior debe ser mayor que el inferior.",
        "level": "warning",
        "allowed_modes": ["ESPERA", "TERAPIA", "LIMPIEZA", "FALLO"],
        "duration": "temporal",
        "presentation": "toast",
        "light": "none",
        "sound": "none",
        "timeout_ms": 4000,
    },
    "ART_LIMITES_ERROR_GUARDAR": {
        "text_template": "No se pudieron guardar los límites de ART",
        "level": "warning",
        "allowed_modes": ["ESPERA", "TERAPIA", "LIMPIEZA", "FALLO"],
        "duration": "temporal",
        "presentation": "toast",
        "light": "none",
        "sound": "none",
        "timeout_ms": 4000,
    },
    "DISPOSITIVOS_SIN_CONEXION": {
        "text_template": "Dispositivos habilitados sin conexión: {dispositivos}",
        "level": "warning",
        "allowed_modes": ["ESPERA", "TERAPIA", "LIMPIEZA", "FALLO"],
        "duration": "temporal",
        "presentation": "toast",
        "light": "none",
        "sound": "none",
        "timeout_ms": 5000,
    },
}


def modo_de_gemma(estado: GemmaState) -> str:
    """Convierte GemmaState a modo de operación ("ESPERA", "TERAPIA", "LIMPIEZA", "FALLO")."""
    if estado in (GemmaState.PZ, GemmaState.A1, GemmaState.A4, GemmaState.A6, GemmaState.F4):
        return "ESPERA"
    if estado in (GemmaState.F1, GemmaState.F2, GemmaState.A2, GemmaState.A3, GemmaState.D3):
        return "TERAPIA"
    if estado == GemmaState.F3:
        return "LIMPIEZA"
    return "FALLO"


def modo_de(fase) -> str:
    """
    Convierte TreatmentPhase o GemmaState a modo de operación.
    
    Args:
        fase: TreatmentPhase o GemmaState enum
        
    Returns:
        str: "ESPERA", "TERAPIA", "LIMPIEZA" o "FALLO"
    """
    if isinstance(fase, GemmaState):
        return modo_de_gemma(fase)
    if fase == TreatmentPhase.IDLE:
        return "ESPERA"
    elif fase in (
        TreatmentPhase.PREPARING,
        TreatmentPhase.READY,
        TreatmentPhase.RUNNING,
        TreatmentPhase.PAUSED,
        TreatmentPhase.FINISHING,
    ):
        return "TERAPIA"
    elif fase == TreatmentPhase.CLEANING:
        return "LIMPIEZA"
    elif fase == TreatmentPhase.ERROR:
        return "FALLO"
    else:
        return "FALLO"


def resolver(clave: str, fase: TreatmentPhase, **campos) -> Optional[Dict[str, Any]]:
    """
    Resuelve un aviso de sesión si la clave existe y el modo es permitido.
    
    Retorna un diccionario con:
      {
          "clave": str,
          "texto": str (formado),
          "nivel": str,
          "modo": str,
          "fase": str,
          "duracion": str,
          "timestamp": str (ISO 8601)
      }
    
    Si la clave no existe o el modo no la permite, retorna None sin lanzar excepción.
    Si retorna un aviso permitido, anexa una línea a logs/mensajes_sesion.jsonl.
    
    Args:
        clave: Clave del aviso (ej: "HEP_TIEMPO_LIMITADO")
        fase: TreatmentPhase actual
        **campos: Campos para formatear el texto (ej: horas=2, minutos=30)
        
    Returns:
        Dict con aviso formado, o None si no se puede resolver
    """
    if clave not in CATALOG:
        return None
    
    aviso_def = CATALOG[clave]
    modo = modo_de(fase)
    
    if modo not in aviso_def["allowed_modes"]:
        return None
    
    # Formar el texto
    try:
        texto = aviso_def["text_template"].format(**campos)
    except KeyError:
        # Algunos campos no fueron proporcionados
        texto = aviso_def["text_template"]
    
    resultado = {
        "clave": clave,
        "texto": texto,
        "nivel": aviso_def["level"],
        "modo": modo,
        "fase": fase.name,
        "duracion": aviso_def["duration"],
        "presentacion": aviso_def.get("presentation", "ack_button"),
        "luz": aviso_def.get("light", "yellow"),
        "sonido": aviso_def.get("sound", "beep_short"),
        "timeout_ms": int(aviso_def.get("timeout_ms", 0)),
        "timestamp": datetime.now().isoformat(),
    }
    
    # Anexar línea a logs/mensajes_sesion.jsonl
    _append_message_log(resultado)
    
    return resultado


def _append_message_log(mensaje: Dict[str, Any]) -> None:
    """
    Anexa una línea JSON a logs/mensajes_sesion.jsonl
    
    Args:
        mensaje: Diccionario del mensaje a registrar
    """
    try:
        # Crear directorio si no existe
        logs_dir = Path("logs")
        logs_dir.mkdir(exist_ok=True)
        
        log_file = logs_dir / "mensajes_sesion.jsonl"
        
        # Escribir línea JSON
        with open(log_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(mensaje, ensure_ascii=False) + "\n")
        
        logger.debug(f"Mensaje registrado: {mensaje['clave']}")
    except Exception as e:
        logger.error(f"Error escribiendo log de mensajes de sesión: {e}", exc_info=True)
