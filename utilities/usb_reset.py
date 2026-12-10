"""Reinicio por software de adaptadores USB-Serial en Linux (sin abrir carcasa)."""

from __future__ import annotations

import logging
import os
import platform
from pathlib import Path
from typing import Tuple

logger = logging.getLogger(__name__)

_USBDEVFS_RESET = 0x5514  # _IO('U', 20) en Linux kernel


def reset_usb_serial_devices(sysfs_root: Path = Path("/sys/bus/usb/devices")) -> Tuple[int, list[str]]:
    """Envía USBDEVFS_RESET a los adaptadores USB-Serial detectados en Linux.

    Retorna (cantidad_reiniciados, lista_errores). En Windows no modifica hardware.
    """
    if platform.system() != "Linux":
        return 0, ["Reinicio USB por software solo disponible en Linux."]

    try:
        import fcntl
    except ImportError:
        return 0, ["Módulo fcntl no disponible."]

    reset_count = 0
    errors: list[str] = []
    seen_nodes: set[Path] = set()

    if not sysfs_root.exists():
        return 0, [f"No existe {sysfs_root}"]

    for tty_path in sysfs_root.glob("*/**/tty*"):
        if not (tty_path.name.startswith("ttyUSB") or tty_path.name.startswith("ttyACM")):
            continue
        # Subir hasta encontrar busnum y devnum del dispositivo USB padre
        usb_dir = tty_path.parent
        while usb_dir != sysfs_root and not ((usb_dir / "busnum").exists() and (usb_dir / "devnum").exists()):
            usb_dir = usb_dir.parent
        if not ((usb_dir / "busnum").exists() and (usb_dir / "devnum").exists()):
            continue
        try:
            busnum = int((usb_dir / "busnum").read_text(encoding="utf-8").strip())
            devnum = int((usb_dir / "devnum").read_text(encoding="utf-8").strip())
            dev_node = Path(f"/dev/bus/usb/{busnum:03d}/{devnum:03d}")
            if dev_node in seen_nodes or not dev_node.exists():
                continue
            seen_nodes.add(dev_node)
            fd = os.open(str(dev_node), os.O_WRONLY)
            try:
                fcntl.ioctl(fd, _USBDEVFS_RESET, 0)
            finally:
                os.close(fd)
            reset_count += 1
            logger.info("[USB-RESET] Reinicio USBDEVFS_RESET aplicado en %s (%s)", dev_node, tty_path.name)
        except Exception as exc:
            msg = f"{tty_path.name}: {exc}"
            errors.append(msg)
            logger.warning("[USB-RESET] No se pudo reiniciar %s: %s", tty_path.name, exc)

    return reset_count, errors
