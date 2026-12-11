"""Registro persistente diario de transiciones de alarma en CSV (logs/alarmas)."""

from __future__ import annotations

import csv
import logging
import os
import re
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Optional

from core.state_manager import TreatmentPhase
from utilities.platform_runtime import get_runtime_data_path

logger = logging.getLogger(__name__)

ALARM_CSV_COLUMNS = [
    "fecha",
    "hora",
    "estado",
    "nombre",
    "tag",
    "valor",
    "limite_inferior",
    "limite_superior",
    "severidad",
    "fase",
]

_PHASE_LABELS = {
    TreatmentPhase.IDLE: "ESPERA",
    TreatmentPhase.PREPARING: "ESPERA",
    TreatmentPhase.READY: "ESPERA",
    TreatmentPhase.RUNNING: "CORRIENDO",
    TreatmentPhase.PAUSED: "PAUSA",
    TreatmentPhase.FINISHING: "PAUSA",
    TreatmentPhase.CLEANING: "LIMPIEZA",
    TreatmentPhase.ERROR: "ERROR",
}

_DATE_FILE_RE = re.compile(r"^alarmas_(\d{4}-\d{2}-\d{2})\.csv$")


def map_phase_label(state_manager: Any) -> str:
    """Devuelve la fase clínica en español (ESPERA, CORRIENDO, PAUSA, LIMPIEZA, ERROR)."""
    if state_manager is None:
        return "ESPERA"
    phase = getattr(state_manager, "current_phase", None)
    if phase in _PHASE_LABELS:
        return _PHASE_LABELS[phase]
    return "ESPERA"


def _format_limit(limit_val: Any) -> str:
    if limit_val is None or limit_val == "":
        return ""
    try:
        return f"{float(limit_val):g}"
    except (TypeError, ValueError):
        return str(limit_val)


def _format_value(value: Any) -> str:
    if value is None or value == "":
        return ""
    try:
        return f"{float(value):.3f}"
    except (TypeError, ValueError):
        return str(value)


class AlarmCsvLogger:
    """Escribe cada activación o desactivación de alarma en logs/alarmas/alarmas_YYYY-MM-DD.csv."""

    def __init__(self, log_dir: Optional[Path] = None, retention_days: int = 30):
        self.log_dir = Path(log_dir) if log_dir is not None else get_runtime_data_path("logs", "alarmas")
        self.retention_days = int(retention_days)
        self._ensure_dir_and_cleanup()

    def _ensure_dir_and_cleanup(self) -> None:
        try:
            self.log_dir.mkdir(parents=True, exist_ok=True)
        except Exception as exc:
            logger.error("No se pudo crear carpeta de logs de alarmas %s: %s", self.log_dir, exc)
            return
        self.cleanup_old_logs()

    def cleanup_old_logs(self, reference_now: Optional[datetime] = None) -> None:
        """Elimina archivos de alarmas con más de retention_days días."""
        now = reference_now or datetime.now()
        cutoff_date = (now - timedelta(days=self.retention_days)).date()
        cutoff_ts = (now - timedelta(days=self.retention_days)).timestamp()

        try:
            if not self.log_dir.exists():
                return
            for entry in self.log_dir.iterdir():
                if not entry.is_file() or entry.suffix.lower() != ".csv":
                    continue
                match = _DATE_FILE_RE.match(entry.name)
                is_expired = False
                if match:
                    try:
                        file_date = datetime.strptime(match.group(1), "%Y-%m-%d").date()
                        is_expired = file_date < cutoff_date
                    except ValueError:
                        is_expired = entry.stat().st_mtime < cutoff_ts
                else:
                    is_expired = entry.stat().st_mtime < cutoff_ts

                if is_expired:
                    try:
                        entry.unlink()
                    except Exception as exc:
                        logger.error("No se pudo borrar log antiguo de alarmas %s: %s", entry, exc)
        except Exception as exc:
            logger.error("Error limpiando logs antiguos de alarmas en %s: %s", self.log_dir, exc)

    def log_edge(
        self,
        estado: str,
        nombre: str,
        tag: str,
        valor: Any,
        limits: Any,
        severidad: str,
        fase: str,
        now: Optional[datetime] = None,
    ) -> None:
        """Agrega una fila de flanco (ACTIVADA/DESACTIVADA) y vacía a disco de inmediato."""
        ts = now or datetime.now()
        fecha = ts.strftime("%Y-%m-%d")
        hora = ts.strftime("%H:%M:%S.%f")[:-3]

        lim_inf = ""
        lim_sup = ""
        if isinstance(limits, (tuple, list)) and len(limits) >= 2:
            lim_inf = _format_limit(limits[0])
            lim_sup = _format_limit(limits[1])

        row = [
            fecha,
            hora,
            str(estado),
            str(nombre or ""),
            str(tag or ""),
            _format_value(valor),
            lim_inf,
            lim_sup,
            str(severidad or ""),
            str(fase or ""),
        ]

        file_path = self.log_dir / f"alarmas_{fecha}.csv"
        try:
            self.log_dir.mkdir(parents=True, exist_ok=True)
            write_header = not file_path.exists() or file_path.stat().st_size == 0
            with open(file_path, mode="a", newline="", encoding="utf-8") as fh:
                writer = csv.writer(fh)
                if write_header:
                    writer.writerow(ALARM_CSV_COLUMNS)
                writer.writerow(row)
                fh.flush()
                os.fsync(fh.fileno())
        except Exception as exc:
            logger.error("No se pudo escribir el log persistente de alarmas (%s): %s", file_path, exc)
