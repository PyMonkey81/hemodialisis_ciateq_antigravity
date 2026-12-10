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
_APC_PRODUCT_ID_TOKEN = "PID_0002"
_APC_USAGE_PAGE_TOKEN = "UP:0084"
_HIDP_STATUS_SUCCESS = 0x00110000
_HIDP_INPUT = 0
_HIDP_FEATURE = 2
_hid_missing_usages_logged = False
_hid_errors_logged: set[str] = set()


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


class _HIDP_CAPS(ctypes.Structure):
    _fields_ = [
        ("Usage", ctypes.c_uint16),
        ("UsagePage", ctypes.c_uint16),
        ("InputReportByteLength", ctypes.c_uint16),
        ("OutputReportByteLength", ctypes.c_uint16),
        ("FeatureReportByteLength", ctypes.c_uint16),
        ("Reserved", ctypes.c_uint16 * 17),
        ("NumberLinkCollectionNodes", ctypes.c_uint16),
        ("NumberInputButtonCaps", ctypes.c_uint16),
        ("NumberInputValueCaps", ctypes.c_uint16),
        ("NumberInputDataIndices", ctypes.c_uint16),
        ("NumberOutputButtonCaps", ctypes.c_uint16),
        ("NumberOutputValueCaps", ctypes.c_uint16),
        ("NumberOutputDataIndices", ctypes.c_uint16),
        ("NumberFeatureButtonCaps", ctypes.c_uint16),
        ("NumberFeatureValueCaps", ctypes.c_uint16),
        ("NumberFeatureDataIndices", ctypes.c_uint16),
    ]


class _HIDP_VALUE_CAPS(ctypes.Structure):
    _fields_ = [
        ("UsagePage", ctypes.c_uint16),
        ("ReportID", ctypes.c_ubyte),
        ("IsAlias", ctypes.c_ubyte),
        ("BitField", ctypes.c_uint16),
        ("LinkCollection", ctypes.c_uint16),
        ("LinkUsage", ctypes.c_uint16),
        ("LinkUsagePage", ctypes.c_uint16),
        ("IsRange", ctypes.c_ubyte),
        ("IsStringRange", ctypes.c_ubyte),
        ("IsDesignatorRange", ctypes.c_ubyte),
        ("IsAbsolute", ctypes.c_ubyte),
        ("HasNull", ctypes.c_ubyte),
        ("Reserved", ctypes.c_ubyte),
        ("BitSize", ctypes.c_uint16),
        ("ReportCount", ctypes.c_uint16),
        ("Reserved2", ctypes.c_uint16 * 5),
        ("UnitsExp", ctypes.c_uint32),
        ("Units", ctypes.c_uint32),
        ("LogicalMin", ctypes.c_int32),
        ("LogicalMax", ctypes.c_int32),
        ("PhysicalMin", ctypes.c_int32),
        ("PhysicalMax", ctypes.c_int32),
        ("UsageMin", ctypes.c_uint16),
        ("UsageMax", ctypes.c_uint16),
        ("Other", ctypes.c_uint16 * 6),
    ]


class _HIDP_BUTTON_CAPS(ctypes.Structure):
    _fields_ = [
        ("UsagePage", ctypes.c_uint16),
        ("ReportID", ctypes.c_ubyte),
        ("IsAlias", ctypes.c_ubyte),
        ("BitField", ctypes.c_uint16),
        ("LinkCollection", ctypes.c_uint16),
        ("LinkUsage", ctypes.c_uint16),
        ("LinkUsagePage", ctypes.c_uint16),
        ("IsRange", ctypes.c_ubyte),
        ("IsStringRange", ctypes.c_ubyte),
        ("IsDesignatorRange", ctypes.c_ubyte),
        ("IsAbsolute", ctypes.c_ubyte),
        ("ReportCount", ctypes.c_uint16),
        ("Reserved2", ctypes.c_uint16),
        ("Reserved", ctypes.c_uint32 * 9),
        ("UsageMin", ctypes.c_uint16),
        ("UsageMax", ctypes.c_uint16),
        ("Other", ctypes.c_uint16 * 6),
    ]


def _hid_error(message: str) -> None:
    if message not in _hid_errors_logged:
        logger.warning("[POWER] %s", message)
        _hid_errors_logged.add(message)


def _read_hid_power_status(handle: int) -> Optional[PowerStatus]:
    global _hid_missing_usages_logged
    try:
        hid = ctypes.windll.hid
    except OSError as exc:
        _hid_error(f"No se pudo cargar hid.dll: {exc}")
        return PowerStatus(None, None, "windows")
    hid.HidD_GetPreparsedData.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
    hid.HidD_GetPreparsedData.restype = ctypes.c_ubyte
    hid.HidD_FreePreparsedData.argtypes = [ctypes.c_void_p]
    hid.HidD_FreePreparsedData.restype = ctypes.c_ubyte
    hid.HidD_GetFeature.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint32]
    hid.HidD_GetFeature.restype = ctypes.c_ubyte
    hid.HidD_GetInputReport.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint32]
    hid.HidD_GetInputReport.restype = ctypes.c_ubyte
    hid.HidP_GetCaps.argtypes = [ctypes.c_void_p, ctypes.POINTER(_HIDP_CAPS)]
    hid.HidP_GetCaps.restype = ctypes.c_uint32
    hid.HidP_GetValueCaps.argtypes = [
        ctypes.c_int, ctypes.POINTER(_HIDP_VALUE_CAPS), ctypes.POINTER(ctypes.c_uint16), ctypes.c_void_p
    ]
    hid.HidP_GetValueCaps.restype = ctypes.c_uint32
    hid.HidP_GetButtonCaps.argtypes = [
        ctypes.c_int, ctypes.POINTER(_HIDP_BUTTON_CAPS), ctypes.POINTER(ctypes.c_uint16), ctypes.c_void_p
    ]
    hid.HidP_GetButtonCaps.restype = ctypes.c_uint32
    hid.HidP_GetUsageValue.argtypes = [
        ctypes.c_int, ctypes.c_uint16, ctypes.c_uint16, ctypes.c_uint16,
        ctypes.POINTER(ctypes.c_uint32), ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint32,
    ]
    hid.HidP_GetUsageValue.restype = ctypes.c_uint32
    hid.HidP_GetUsages.argtypes = [
        ctypes.c_int, ctypes.c_uint16, ctypes.c_uint16, ctypes.POINTER(ctypes.c_uint16),
        ctypes.POINTER(ctypes.c_uint32), ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint32,
    ]
    hid.HidP_GetUsages.restype = ctypes.c_uint32
    hid.HidP_MaxUsageListLength.argtypes = [ctypes.c_int, ctypes.c_uint16, ctypes.c_void_p]
    hid.HidP_MaxUsageListLength.restype = ctypes.c_uint32

    unknown = PowerStatus(None, None, "windows")
    preparsed = ctypes.c_void_p()
    if not hid.HidD_GetPreparsedData(handle, ctypes.byref(preparsed)):
        _hid_error("No se pudieron leer los datos HID del UPS.")
        return unknown
    try:
        caps = _HIDP_CAPS()
        if hid.HidP_GetCaps(preparsed, ctypes.byref(caps)) != _HIDP_STATUS_SUCCESS:
            _hid_error("No se pudieron leer las capacidades de reportes HID del UPS.")
            return unknown
        if (caps.UsagePage, caps.Usage) != (0x84, 0x04):
            return None

        def read_reports(report_type, report_length, value_total, button_total, targets):
            reports = {}
            values = {}
            all_caps = []
            if not report_length:
                return values, all_caps, reports
            value_count = ctypes.c_uint16(value_total)
            button_count = ctypes.c_uint16(button_total)
            value_caps = (_HIDP_VALUE_CAPS * value_count.value)()
            button_caps = (_HIDP_BUTTON_CAPS * button_count.value)()
            if (value_count.value and hid.HidP_GetValueCaps(
                report_type, value_caps, ctypes.byref(value_count), preparsed
            ) != _HIDP_STATUS_SUCCESS) or (button_count.value and hid.HidP_GetButtonCaps(
                report_type, button_caps, ctypes.byref(button_count), preparsed
            ) != _HIDP_STATUS_SUCCESS):
                _hid_error(f"No se pudieron leer los usages HID del UPS (tipo {report_type}).")
                return values, all_caps, reports

            all_caps = [(cap, False) for cap in value_caps[:value_count.value]]
            all_caps += [(cap, True) for cap in button_caps[:button_count.value]]
            button_values = set()
            for cap, is_button in all_caps:
                for page, usage in targets:
                    if cap.UsagePage != page or not (
                        cap.UsageMin <= usage <= cap.UsageMax if cap.IsRange else cap.UsageMin == usage
                    ):
                        continue
                    if cap.ReportID not in reports:
                        report = (ctypes.c_ubyte * report_length)()
                        report[0] = cap.ReportID
                        get_report = hid.HidD_GetFeature if report_type == _HIDP_FEATURE else hid.HidD_GetInputReport
                        if not get_report(handle, report, len(report)):
                            _hid_error(f"No se pudo leer el reporte HID {report_type}:0x{cap.ReportID:02X} del UPS.")
                            reports[cap.ReportID] = None
                        else:
                            reports[cap.ReportID] = report
                    report = reports[cap.ReportID]
                    if report is None:
                        continue
                    if is_button:
                        length = ctypes.c_uint32(hid.HidP_MaxUsageListLength(report_type, page, preparsed))
                        usages = (ctypes.c_uint16 * length.value)()
                        result = hid.HidP_GetUsages(
                            report_type, page, cap.LinkCollection, usages, ctypes.byref(length),
                            preparsed, report, len(report),
                        )
                        if result != _HIDP_STATUS_SUCCESS:
                            _hid_error(
                                f"No se pudo interpretar el usage HID {page:02X}/{usage:02X} "
                                f"(tipo {report_type}, estado 0x{result:08X})."
                            )
                        elif (page, usage) not in button_values:
                            values[(page, usage)] = int(usage in usages[:length.value])
                            button_values.add((page, usage))
                    else:
                        value = ctypes.c_uint32()
                        result = hid.HidP_GetUsageValue(
                            report_type, page, cap.LinkCollection, usage, ctypes.byref(value),
                            preparsed, report, len(report),
                        )
                        if result != _HIDP_STATUS_SUCCESS:
                            _hid_error(
                                f"No se pudo interpretar el usage HID {page:02X}/{usage:02X} "
                                f"(tipo {report_type}, estado 0x{result:08X})."
                            )
                        elif (page, usage) not in values:
                            values[(page, usage)] = value.value
            return values, all_caps, reports

        targets = {(page, usage) for page in (0x84, 0x85) for usage in (0xD0, 0x45)}
        targets.add((0x85, 0x66))
        values, all_caps, reports = read_reports(
            _HIDP_FEATURE, caps.FeatureReportByteLength,
            caps.NumberFeatureValueCaps, caps.NumberFeatureButtonCaps, targets,
        )
        missing = {(0x84, usage) for usage in (0xD0, 0x45) if values.get((0x84, usage)) not in (0, 1)}
        input_reports = {}
        if missing:
            input_values, _, input_reports = read_reports(
                _HIDP_INPUT, caps.InputReportByteLength,
                caps.NumberInputValueCaps, caps.NumberInputButtonCaps, missing,
            )
            values.update(input_values)

        on_battery = None
        for page in (0x84, 0x85):
            ac = values.get((page, 0xD0))
            discharging = values.get((page, 0x45))
            if ac == 0 or discharging == 1:
                on_battery = True
                break
            if ac == 1 and discharging == 0:
                on_battery = False
                break

        if on_battery is None and not _hid_missing_usages_logged:
            report_ids = ({cap.ReportID for cap, _ in all_caps} or {0}) if caps.FeatureReportByteLength else set()
            for report_id in sorted(report_ids):
                if report_id not in reports:
                    report = (ctypes.c_ubyte * caps.FeatureReportByteLength)()
                    report[0] = report_id
                    if hid.HidD_GetFeature(handle, report, len(report)):
                        reports[report_id] = report
            raw = " ".join(
                bytes(report).hex().upper()
                for report in list(reports.values()) + list(input_reports.values()) if report is not None
            )
            logger.warning("[POWER] Usages de estado HID no disponibles; reportes hex: %s", raw or "(sin reporte)")
            _hid_missing_usages_logged = True
        percent = values.get((0x85, 0x66))
        return PowerStatus(on_battery, percent if percent is not None and 0 <= percent <= 100 else None, "windows")
    finally:
        hid.HidD_FreePreparsedData(preparsed)


def _read_windows_hid_power_status(setupapi, kernel32) -> PowerStatus:
    hid_guid = _GUID(
        0x4D1E55B2, 0xF16F, 0x11CF,
        (ctypes.c_ubyte * 8)(0x88, 0xCB, 0x00, 0x11, 0x11, 0x00, 0x00, 0x30),
    )
    invalid_handle = ctypes.c_void_p(-1).value
    hdev = setupapi.SetupDiGetClassDevsW(
        ctypes.byref(hid_guid), None, None, _DIGCF_PRESENT | _DIGCF_DEVICEINTERFACE
    )
    if not hdev or hdev == invalid_handle:
        _hid_error("No se pudieron enumerar las interfaces HID.")
        return PowerStatus(None, None, "windows")

    try:
        index = 0
        while True:
            if_data = _SP_DEVICE_INTERFACE_DATA()
            if_data.cbSize = ctypes.sizeof(if_data)
            if not setupapi.SetupDiEnumDeviceInterfaces(
                hdev, None, ctypes.byref(hid_guid), index, ctypes.byref(if_data)
            ):
                break
            index += 1
            req_size = ctypes.c_uint32()
            setupapi.SetupDiGetDeviceInterfaceDetailW(
                hdev, ctypes.byref(if_data), None, 0, ctypes.byref(req_size), None
            )
            if req_size.value <= 4:
                continue
            buf = ctypes.create_string_buffer(req_size.value)
            ctypes.cast(buf, ctypes.POINTER(ctypes.c_uint32))[0] = 8 if ctypes.sizeof(ctypes.c_void_p) == 8 else 6
            dev_info = _SP_DEVINFO_DATA()
            dev_info.cbSize = ctypes.sizeof(dev_info)
            if not setupapi.SetupDiGetDeviceInterfaceDetailW(
                hdev, ctypes.byref(if_data), buf, req_size.value, ctypes.byref(req_size), ctypes.byref(dev_info)
            ):
                continue
            hw_buf = ctypes.create_unicode_buffer(512)
            hw_req = ctypes.c_uint32()
            if not setupapi.SetupDiGetDeviceRegistryPropertyW(
                hdev, ctypes.byref(dev_info), _SPDRP_HARDWAREID, None,
                hw_buf, ctypes.sizeof(hw_buf), ctypes.byref(hw_req),
            ):
                continue
            hw_ids = ctypes.wstring_at(
                ctypes.addressof(hw_buf), min(hw_req.value // ctypes.sizeof(ctypes.c_wchar), len(hw_buf))
            ).upper().split("\0")
            if not any(
                _APC_HARDWARE_ID_TOKEN in hw_id
                and (_APC_PRODUCT_ID_TOKEN in hw_id or _APC_USAGE_PAGE_TOKEN in hw_id)
                for hw_id in hw_ids
            ):
                continue
            dev_path = ctypes.wstring_at(ctypes.addressof(buf) + 4)
            handle = kernel32.CreateFileW(
                dev_path, _GENERIC_READ | _GENERIC_WRITE, _FILE_SHARE_READ | _FILE_SHARE_WRITE,
                None, _OPEN_EXISTING, _FILE_ATTRIBUTE_NORMAL, None,
            )
            if not handle or handle == invalid_handle:
                _hid_error("No se pudo abrir la interfaz HID del UPS APC.")
                continue
            try:
                status = _read_hid_power_status(handle)
                if status is not None:
                    return status
            finally:
                kernel32.CloseHandle(handle)
    finally:
        setupapi.SetupDiDestroyDeviceInfoList(hdev)
    return PowerStatus(None, None, "windows")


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
        return _read_windows_hid_power_status(setupapi, kernel32)

    detail_cb_size = 8 if ctypes.sizeof(ctypes.c_void_p) == 8 else 6
    found_apc = False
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
            found_apc = True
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

    if not found_apc:
        return _read_windows_hid_power_status(setupapi, kernel32)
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
    power_restored = Signal()
    power_status_sampled = Signal(object)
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
        self.power_status_sampled.emit(status)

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
            self.power_restored.emit()
        elif self._outage_confirmed:
            self._outage_confirmed = False
            logger.info("[POWER] Red eléctrica restablecida antes del apagado de PC; sesión sigue interrumpida.")
            self.power_restored.emit()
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
