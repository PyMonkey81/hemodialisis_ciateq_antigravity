"""Monitor de energía eléctrica (red vs. batería/UPS) sin librerías externas."""

from __future__ import annotations

import ctypes
import logging
import platform
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

from PySide6.QtCore import QObject, QTimer, Signal

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class PowerStatus:
    """Estado de alimentación eléctrica del equipo."""

    on_battery: Optional[bool]  # True = batería, False = red eléctrica, None = desconocido
    battery_percent: Optional[int]  # 0..100 o None si desconocido
    source: str


class _SystemPowerStatus(ctypes.Structure):
    _fields_ = [
        ("ACLineStatus", ctypes.c_ubyte),
        ("BatteryFlag", ctypes.c_ubyte),
        ("BatteryLifePercent", ctypes.c_ubyte),
        ("SystemStatusFlag", ctypes.c_ubyte),
        ("BatteryLifeTime", ctypes.c_ulong),
        ("BatteryFullLifeTime", ctypes.c_ulong),
    ]


def _read_windows_power_status() -> PowerStatus:
    status = _SystemPowerStatus()
    try:
        ok = ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(status))
    except Exception as exc:
        logger.debug("GetSystemPowerStatus falló: %s", exc)
        return PowerStatus(None, None, "windows")

    if not ok:
        return PowerStatus(None, None, "windows")

    if status.ACLineStatus == 0:
        on_battery: Optional[bool] = True
    elif status.ACLineStatus == 1:
        on_battery = False
    else:
        on_battery = None

    pct: Optional[int] = (
        int(status.BatteryLifePercent) if 0 <= status.BatteryLifePercent <= 100 else None
    )
    return PowerStatus(on_battery=on_battery, battery_percent=pct, source="windows")


def _read_sysfs_text(path: Path) -> Optional[str]:
    try:
        return path.read_text(encoding="utf-8").strip()
    except OSError:
        return None


def _read_linux_power_status(power_supply_dir: Path = Path("/sys/class/power_supply")) -> PowerStatus:
    if not power_supply_dir.exists() or not power_supply_dir.is_dir():
        return PowerStatus(None, None, "linux")

    on_battery: Optional[bool] = None
    pct: Optional[int] = None

    try:
        entries = sorted(power_supply_dir.iterdir())
    except OSError:
        return PowerStatus(None, None, "linux")

    for entry in entries:
        if not entry.is_dir():
            continue
        supply_type = (_read_sysfs_text(entry / "type") or "").lower()
        online_raw = _read_sysfs_text(entry / "online")
        capacity_raw = _read_sysfs_text(entry / "capacity")
        status_raw = (_read_sysfs_text(entry / "status") or "").lower()

        if online_raw in ("0", "1") and supply_type != "battery":
            on_battery = online_raw == "0"
        elif on_battery is None and supply_type in ("battery", "ups") and status_raw:
            if status_raw == "discharging":
                on_battery = True
            elif status_raw in ("charging", "full", "not charging"):
                on_battery = False

        if pct is None and capacity_raw is not None:
            try:
                cap = int(capacity_raw)
                if 0 <= cap <= 100:
                    pct = cap
            except ValueError:
                pass

    return PowerStatus(on_battery=on_battery, battery_percent=pct, source="linux")


def read_power_status(power_supply_dir: Optional[Path] = None) -> PowerStatus:
    """Lee el estado de energía según el sistema operativo."""
    system = platform.system()
    if system == "Windows":
        return _read_windows_power_status()
    if system == "Linux":
        return _read_linux_power_status(power_supply_dir or Path("/sys/class/power_supply"))
    return PowerStatus(None, None, system.lower())


class PowerMonitor(QObject):
    """Supervisa cortes de red eléctrica y coordina detención de terapia y apagado de PC."""

    power_outage_confirmed = Signal()
    pc_shutdown_requested = Signal()
    pc_shutdown_cancelled = Signal()

    def __init__(
        self,
        parent: Optional[QObject] = None,
        poll_interval_ms: int = 1000,
        confirm_seconds: float = 5.0,
        shutdown_seconds: float = 60.0,
        low_battery_percent: int = 25,
        status_reader: Optional[Callable[[], PowerStatus]] = None,
    ):
        super().__init__(parent)
        self.confirm_seconds = float(confirm_seconds)
        self.shutdown_seconds = float(shutdown_seconds)
        self.low_battery_percent = int(low_battery_percent)
        self._status_reader = status_reader or read_power_status

        self._timer = QTimer(self)
        self._timer.setInterval(int(poll_interval_ms))
        self._timer.timeout.connect(self.poll_once)

        self._battery_since: Optional[float] = None
        self._outage_confirmed = False
        self._shutdown_triggered = False
        self._unknown_logged = False

    def start(self) -> None:
        """Inicia el monitoreo periódico de energía."""
        if not self._timer.isActive():
            self._timer.start()
            logger.info("[POWER] Monitor de energía iniciado.")

    def stop(self) -> None:
        """Detiene el monitoreo periódico de energía."""
        if self._timer.isActive():
            self._timer.stop()
            logger.info("[POWER] Monitor de energía detenido.")

    def poll_once(self, now_mono: Optional[float] = None) -> PowerStatus:
        """Evalúa una lectura actual de energía y dispara transiciones si corresponde."""
        now = time.monotonic() if now_mono is None else float(now_mono)
        status = self._status_reader()

        if status.on_battery is None:
            if not self._unknown_logged:
                self._unknown_logged = True
                logger.info(
                    "[POWER] Estado de alimentación desconocido (%s); sin alarma ni bloqueo.",
                    status.source,
                )
            self._battery_since = None
            return status

        if status.on_battery:
            if self._battery_since is None:
                self._battery_since = now
            elapsed = now - self._battery_since

            if not self._outage_confirmed and elapsed >= self.confirm_seconds:
                self._outage_confirmed = True
                logger.warning(
                    "[POWER] Corte de energía confirmado (%.1fs en batería, batería=%s%%).",
                    elapsed,
                    status.battery_percent,
                )
                self.power_outage_confirmed.emit()

            if self._outage_confirmed and not self._shutdown_triggered:
                low_batt = (
                    status.battery_percent is not None
                    and status.battery_percent < self.low_battery_percent
                )
                if elapsed >= self.shutdown_seconds or low_batt:
                    self._shutdown_triggered = True
                    logger.critical(
                        "[POWER] Solicitando apagado de PC (elapsed=%.1fs, batería=%s%%).",
                        elapsed,
                        status.battery_percent,
                    )
                    self.pc_shutdown_requested.emit()
            return status

        # Red eléctrica presente
        self._battery_since = None
        if self._shutdown_triggered:
            self._shutdown_triggered = False
            self._outage_confirmed = False
            logger.info("[POWER] Red eléctrica restablecida; cancelando apagado del sistema.")
            self.cancel_os_shutdown()
            self.pc_shutdown_cancelled.emit()
        elif self._outage_confirmed:
            self._outage_confirmed = False
            logger.info("[POWER] Red eléctrica restablecida antes del apagado de PC; sesión sigue interrumpida.")
        return status

    @staticmethod
    def trigger_os_shutdown() -> None:
        """Ejecuta el comando de apagado del sistema operativo."""
        system = platform.system()
        try:
            if system == "Windows":
                subprocess.Popen(["shutdown", "/s", "/t", "30"])
            elif system == "Linux":
                subprocess.Popen(["systemctl", "poweroff"])
            else:
                logger.warning("[POWER] Apagado de sistema no soportado en %s", system)
        except Exception as exc:
            logger.error("[POWER] Error al ejecutar apagado del sistema: %s", exc)

    @staticmethod
    def cancel_os_shutdown() -> None:
        """Cancela un apagado programado en Windows si la red eléctrica regresa."""
        if platform.system() == "Windows":
            try:
                subprocess.Popen(["shutdown", "/a"])
            except Exception as exc:
                logger.error("[POWER] Error al cancelar apagado del sistema: %s", exc)
