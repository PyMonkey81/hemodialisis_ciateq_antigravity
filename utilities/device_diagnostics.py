"""Diagnóstico, autotest y soporte de reconexión USB por VID/PID para dispositivos seriales."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Iterable, Optional

import serial.tools.list_ports

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class DeviceCheckResult:
    """Resultado de estado de un dispositivo de comunicación."""

    key: str
    label: str
    enabled: bool
    connected: bool
    port: str
    status_text: str


def get_port_usb_identity(port_name: str) -> Optional[tuple[Optional[int], Optional[int], Optional[str]]]:
    """Devuelve (vid, pid, serial_number) de un puerto COM/tty si está enumerado."""
    if not port_name:
        return None
    try:
        for info in serial.tools.list_ports.comports():
            if info.device == port_name and (info.vid is not None or info.pid is not None):
                return (info.vid, info.pid, getattr(info, "serial_number", None))
    except Exception as exc:
        logger.debug("No se pudo consultar identidad USB de %s: %s", port_name, exc)
    return None


def find_matching_port(
    preferred_port: Optional[str] = None,
    usb_identity: Optional[tuple[Optional[int], Optional[int], Optional[str]]] = None,
    keywords: Optional[Iterable[str]] = None,
) -> Optional[str]:
    """Busca el puerto actual por nombre, por (vid, pid, serial) o por palabras clave."""
    try:
        ports = list(serial.tools.list_ports.comports())
    except Exception as exc:
        logger.debug("Error listando puertos seriales: %s", exc)
        return None

    if preferred_port:
        for info in ports:
            if info.device == preferred_port:
                return info.device

    if usb_identity is not None:
        vid, pid, serial_num = usb_identity
        for info in ports:
            if info.vid == vid and info.pid == pid:
                if serial_num and getattr(info, "serial_number", None) == serial_num:
                    return info.device
        for info in ports:
            if info.vid == vid and info.pid == pid:
                return info.device

    if keywords:
        kw_upper = [str(k).upper() for k in keywords]
        for info in ports:
            full_info = f"{info.description or ''} {info.manufacturer or ''}".upper()
            if any(kw in full_info for kw in kw_upper):
                return info.device

    return None


def _inspect_serial_attr(driver: Any) -> tuple[bool, bool, str]:
    """Extrae (enabled, connected, port) de cualquiera de los drivers en connection/."""
    if driver is None:
        return False, False, ""

    enabled = bool(
        driver.is_enabled()
        if callable(getattr(driver, "is_enabled", None))
        else getattr(driver, "_is_enabled", getattr(driver, "enabled", True))
    )
    if not enabled:
        return False, False, ""

    if getattr(driver, "mode", None) == "simulation":
        return True, True, "Simulación"

    port_obj = getattr(driver, "serial_port", None) or getattr(driver, "ser", None)
    port_open = bool(port_obj is not None and getattr(port_obj, "is_open", False))

    connected_attr = getattr(driver, "is_connected", None)
    if callable(connected_attr):
        connected = bool(connected_attr())
    elif connected_attr is not None:
        connected = bool(connected_attr) or port_open
    else:
        connected = port_open

    port_name = ""
    if port_obj is not None and getattr(port_obj, "port", None):
        port_name = str(port_obj.port)
    elif getattr(driver, "port", None):
        port_name = str(driver.port)
    elif getattr(driver, "_user_selected_port", None):
        port_name = str(driver._user_selected_port)

    return enabled, connected, port_name


def check_all_devices(window: Any) -> list[DeviceCheckResult]:
    """Evalúa el estado real de los 6 dispositivos configurables de la máquina."""
    specs = [
        ("main", "Control Principal", getattr(window, "serial_comm", None)),
        ("cond", "Sensor Conductividad (HDM)", getattr(window, "pattern_sensor", None)),
        ("mega", "Sensor Conductividad (Mega)", getattr(window, "mega_cond_sensor", None)),
        ("bioz", "Sensor Bioimpedancia / Urea", getattr(window, "bioz_urea_controller", None)),
        ("led", "Barra LED / Buzzer", getattr(window, "led_bar", None)),
        ("nibp", "Baumanómetro PAR NIBP2020 UP", getattr(window, "nibp", None)),
    ]
    results: list[DeviceCheckResult] = []
    for key, label, driver in specs:
        enabled, connected, port = _inspect_serial_attr(driver)
        if not enabled:
            status_text = "Deshabilitado"
        elif connected:
            status_text = f"Conectado ({port})" if port else "Conectado"
        else:
            status_text = f"Sin respuesta ({port})" if port and port != "Auto" else "Sin respuesta"
        results.append(
            DeviceCheckResult(
                key=key,
                label=label,
                enabled=enabled,
                connected=connected,
                port=port,
                status_text=status_text,
            )
        )
    return results


def run_startup_self_test(window: Any) -> list[DeviceCheckResult]:
    """Ejecuta el autotest de dispositivos habilitados al arranque sin bloquear la terapia."""
    results = check_all_devices(window)
    missing = [r.label for r in results if r.enabled and not r.connected]
    summary = "; ".join(f"{r.label}={r.status_text}" for r in results)
    logger.info("[SELF-TEST] Resultado arranque: %s", summary)
    if missing:
        if hasattr(window, "show_catalog_message"):
            window.show_catalog_message("DISPOSITIVOS_SIN_CONEXION", dispositivos=", ".join(missing))
        elif hasattr(window, "show_warning_message"):
            window.show_warning_message(
                "Dispositivos habilitados sin conexión: " + ", ".join(missing),
                5000,
            )
    return results
