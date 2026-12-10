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

_BATTERY_POWER_ON_LINE = 0x00000001
_BATTERY_DISCHARGING = 0x00000002
_BATTERY_UNKNOWN_CAPACITY = 0xFFFFFFFF

_DIGCF_PRESENT = 0x00000002
_DIGCF_DEVICEINTERFACE = 0x00000010

_GENERIC_READ = 0x80000000
_GENERIC_WRITE = 0x40000000
_FILE_SHARE_READ = 0x00000001
_FILE_SHARE_WRITE = 0x00000002
_OPEN_EXISTING = 3
_FILE_ATTRIBUTE_NORMAL = 0x00000080

_IOCTL_BATTERY_QUERY_TAG = 0x00294040
_IOCTL_BATTERY_QUERY_INFORMATION = 0x00294044
_IOCTL_BATTERY_QUERY_STATUS = 0x0029404C

_SPDRP_HARDWAREID = 1
_APC_HARDWARE_ID_TOKEN = "VID_051D"


@dataclass(frozen=True)
class PowerStatus:
    """Estado de alimentación eléctrica del equipo."""

    on_battery: Optional[bool]  # True = batería, False = red eléctrica, None = desconocido
    battery_percent: Optional[int]  # 0..100 o None si desconocido
    source: str
    power_state: Optional[int] = None


class _GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", ctypes.c_uint32),
        ("Data2", ctypes.c_uint16),
        ("Data3", ctypes.c_uint16),
        ("Data4", ctypes.c_ubyte * 8),
    ]


class _SP_DEVICE_INTERFACE_DATA(ctypes.Structure):
    _fields_ = [
        ("cbSize", ctypes.c_uint32),
        ("InterfaceClassGuid", _GUID),
        ("Flags", ctypes.c_uint32),
        ("Reserved", ctypes.c_size_t),
    ]


class _SP_DEVINFO_DATA(ctypes.Structure):
    _fields_ = [
        ("cbSize", ctypes.c_uint32),
        ("ClassGuid", _GUID),
        ("DevInst", ctypes.c_uint32),
        ("Reserved", ctypes.c_size_t),
    ]


class _BATTERY_QUERY_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("BatteryTag", ctypes.c_uint32),
        ("InformationLevel", ctypes.c_int32),
        ("AtRate", ctypes.c_int32),
    ]


class _BATTERY_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("Capabilities", ctypes.c_uint32),
        ("Technology", ctypes.c_ubyte),
        ("Reserved", ctypes.c_ubyte * 3),
        ("Chemistry", ctypes.c_ubyte * 4),
        ("DesignedCapacity", ctypes.c_uint32),
        ("FullChargedCapacity", ctypes.c_uint32),
        ("DefaultAlert1", ctypes.c_uint32),
        ("DefaultAlert2", ctypes.c_uint32),
        ("CriticalBias", ctypes.c_uint32),
        ("CycleCount", ctypes.c_uint32),
    ]


class _BATTERY_WAIT_STATUS(ctypes.Structure):
    _fields_ = [
        ("BatteryTag", ctypes.c_uint32),
        ("Timeout", ctypes.c_uint32),
        ("PowerState", ctypes.c_uint32),
        ("LowCapacity", ctypes.c_uint32),
        ("HighCapacity", ctypes.c_uint32),
    ]


class _BATTERY_STATUS(ctypes.Structure):
    _fields_ = [
        ("PowerState", ctypes.c_uint32),
        ("Capacity", ctypes.c_uint32),
        ("Voltage", ctypes.c_uint32),
        ("Rate", ctypes.c_int32),
    ]


def _read_windows_power_status() -> PowerStatus:
    """Lee el estado de batería HID/UPS vía SetupDi + IOCTL_BATTERY_QUERY_TAG/STATUS."""
    try:
        setupapi = ctypes.windll.setupapi
        kernel32 = ctypes.windll.kernel32
    except Exception as exc:
        logger.debug("No se pudo cargar setupapi/kernel32: %s", exc)
        return PowerStatus(None, None, "windows")

    setupapi.SetupDiGetClassDevsW.restype = ctypes.c_void_p
    setupapi.SetupDiGetClassDevsW.argtypes = [
        ctypes.POINTER(_GUID),
        ctypes.c_wchar_p,
        ctypes.c_void_p,
        ctypes.c_uint32,
    ]
    setupapi.SetupDiDestroyDeviceInfoList.argtypes = [ctypes.c_void_p]
    setupapi.SetupDiEnumDeviceInterfaces.argtypes = [
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.POINTER(_GUID),
        ctypes.c_uint32,
        ctypes.POINTER(_SP_DEVICE_INTERFACE_DATA),
    ]
    setupapi.SetupDiGetDeviceInterfaceDetailW.argtypes = [
        ctypes.c_void_p,
        ctypes.POINTER(_SP_DEVICE_INTERFACE_DATA),
        ctypes.c_void_p,
        ctypes.c_uint32,
        ctypes.POINTER(ctypes.c_uint32),
        ctypes.c_void_p,
    ]
    setupapi.SetupDiGetDeviceRegistryPropertyW.argtypes = [
        ctypes.c_void_p,
        ctypes.POINTER(_SP_DEVINFO_DATA),
        ctypes.c_uint32,
        ctypes.POINTER(ctypes.c_uint32),
        ctypes.c_void_p,
        ctypes.c_uint32,
        ctypes.POINTER(ctypes.c_uint32),
    ]
    kernel32.CreateFileW.restype = ctypes.c_void_p
    kernel32.CreateFileW.argtypes = [
        ctypes.c_wchar_p,
        ctypes.c_uint32,
        ctypes.c_uint32,
        ctypes.c_void_p,
        ctypes.c_uint32,
        ctypes.c_uint32,
        ctypes.c_void_p,
    ]
    kernel32.DeviceIoControl.argtypes = [
        ctypes.c_void_p,
        ctypes.c_uint32,
        ctypes.c_void_p,
        ctypes.c_uint32,
        ctypes.c_void_p,
        ctypes.c_uint32,
        ctypes.POINTER(ctypes.c_uint32),
        ctypes.c_void_p,
    ]
    kernel32.CloseHandle.argtypes = [ctypes.c_void_p]

    # GUID_DEVINTERFACE_BATTERY: {72631e54-78a4-11d0-bcf7-00aa00b7b32a}
    batt_guid = _GUID(
        0x72631E54,
        0x78A4,
        0x11D0,
        (ctypes.c_ubyte * 8)(0xBC, 0xF7, 0x00, 0xAA, 0x00, 0xB7, 0xB3, 0x2A),
    )

    invalid_handle = ctypes.c_void_p(-1).value
    hdev = setupapi.SetupDiGetClassDevsW(
        ctypes.byref(batt_guid),
        None,
        None,
        _DIGCF_PRESENT | _DIGCF_DEVICEINTERFACE,
    )
    if not hdev or hdev == invalid_handle:
        return PowerStatus(None, None, "windows")

    detail_cb_size = 8 if ctypes.sizeof(ctypes.c_void_p) == 8 else 6
    try:
        index = 0
        while True:
            if_data = _SP_DEVICE_INTERFACE_DATA()
            if_data.cbSize = ctypes.sizeof(_SP_DEVICE_INTERFACE_DATA)
            ok = setupapi.SetupDiEnumDeviceInterfaces(
                hdev, None, ctypes.byref(batt_guid), index, ctypes.byref(if_data)
            )
            if not ok:
                break
            index += 1

            req_size = ctypes.c_uint32(0)
            setupapi.SetupDiGetDeviceInterfaceDetailW(
                hdev, ctypes.byref(if_data), None, 0, ctypes.byref(req_size), None
            )
            if req_size.value <= 4:
                continue

            buf = ctypes.create_string_buffer(req_size.value)
            ctypes.cast(buf, ctypes.POINTER(ctypes.c_uint32))[0] = detail_cb_size
            dev_info = _SP_DEVINFO_DATA()
            dev_info.cbSize = ctypes.sizeof(_SP_DEVINFO_DATA)
            if not setupapi.SetupDiGetDeviceInterfaceDetailW(
                hdev,
                ctypes.byref(if_data),
                buf,
                req_size.value,
                ctypes.byref(req_size),
                ctypes.byref(dev_info),
            ):
                continue

            dev_path = ctypes.wstring_at(ctypes.addressof(buf) + 4)
            hw_buf = ctypes.create_unicode_buffer(512)
            hw_req = ctypes.c_uint32(0)
            hw_id = ""
            if setupapi.SetupDiGetDeviceRegistryPropertyW(
                hdev,
                ctypes.byref(dev_info),
                _SPDRP_HARDWAREID,
                None,
                hw_buf,
                ctypes.sizeof(hw_buf),
                ctypes.byref(hw_req),
            ):
                hw_id = hw_buf.value

            if _APC_HARDWARE_ID_TOKEN not in hw_id.upper() and _APC_HARDWARE_ID_TOKEN not in dev_path.upper():
                continue
            handle = kernel32.CreateFileW(
                dev_path,
                _GENERIC_READ | _GENERIC_WRITE,
                _FILE_SHARE_READ | _FILE_SHARE_WRITE,
                None,
                _OPEN_EXISTING,
                _FILE_ATTRIBUTE_NORMAL,
                None,
            )
            if not handle or handle == invalid_handle:
                continue

            try:
                wait_zero = ctypes.c_uint32(0)
                battery_tag = ctypes.c_uint32(0)
                bytes_ret = ctypes.c_uint32(0)
                if not kernel32.DeviceIoControl(
                    handle,
                    _IOCTL_BATTERY_QUERY_TAG,
                    ctypes.byref(wait_zero),
                    ctypes.sizeof(wait_zero),
                    ctypes.byref(battery_tag),
                    ctypes.sizeof(battery_tag),
                    ctypes.byref(bytes_ret),
                    None,
                ) or battery_tag.value == 0:
                    continue

                bqi = _BATTERY_QUERY_INFORMATION(BatteryTag=battery_tag.value, InformationLevel=0, AtRate=0)
                binfo = _BATTERY_INFORMATION()
                designed_cap = 0
                if kernel32.DeviceIoControl(
                    handle,
                    _IOCTL_BATTERY_QUERY_INFORMATION,
                    ctypes.byref(bqi),
                    ctypes.sizeof(bqi),
                    ctypes.byref(binfo),
                    ctypes.sizeof(binfo),
                    ctypes.byref(bytes_ret),
                    None,
                ):
                    designed_cap = int(binfo.DesignedCapacity or binfo.FullChargedCapacity or 0)

                bws = _BATTERY_WAIT_STATUS(BatteryTag=battery_tag.value)
                bstat = _BATTERY_STATUS()
                if not kernel32.DeviceIoControl(
                    handle,
                    _IOCTL_BATTERY_QUERY_STATUS,
                    ctypes.byref(bws),
                    ctypes.sizeof(bws),
                    ctypes.byref(bstat),
                    ctypes.sizeof(bstat),
                    ctypes.byref(bytes_ret),
                    None,
                ):
                    continue

                pstate = int(bstat.PowerState)
                on_battery = bool(pstate & _BATTERY_DISCHARGING) or not bool(pstate & _BATTERY_POWER_ON_LINE)

                pct: Optional[int] = None
                if designed_cap > 0 and bstat.Capacity != _BATTERY_UNKNOWN_CAPACITY:
                    pct = max(0, min(100, int(round((bstat.Capacity / designed_cap) * 100.0))))

                return PowerStatus(
                    on_battery=on_battery,
                    battery_percent=pct,
                    source="windows",
                    power_state=pstate,
                )
            finally:
                kernel32.CloseHandle(handle)
    finally:
        setupapi.SetupDiDestroyDeviceInfoList(hdev)

    return PowerStatus(None, None, "windows")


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
        self._last_known_on_battery: Optional[bool] = None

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

        if status.on_battery != self._last_known_on_battery:
            self._last_known_on_battery = status.on_battery
            self._unknown_logged = False
            label = "batería" if status.on_battery else "red"
            pstate_hex = f"0x{status.power_state:X}" if status.power_state is not None else "N/A"
            logger.info(
                "[POWER] %s (PowerState=%s, batería=%s%%)",
                label,
                pstate_hex,
                status.battery_percent,
            )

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
