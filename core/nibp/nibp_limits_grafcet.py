"""Modelo GRAFCET para vigilancia de límites de presión arterial (NIBP) sin hardware."""

import logging
from enum import Enum, auto
from typing import Callable, Dict, List, Optional, Tuple

from PySide6.QtCore import QObject

from gui.therapy.nibp_limits_screen import load_nibp_limits

logger = logging.getLogger(__name__)


class NibpLimitsStep(Enum):
    S0_REPOSO = auto()
    S1_ARMADO = auto()
    S2_EN_RANGO = auto()
    S3_ALARMA = auto()
    S4_RETENIDO = auto()


class NibpLimitsGrafcet(QObject):
    """
    GRAFCET de vigilancia de límites NIBP (Sistólica, Diastólica y Ritmo).

    Solo lee el estado GEMMA; nunca llama a set_gemma_state ni a handle_alarm.
    """

    def __init__(
        self,
        on_alarm_triggered: Optional[Callable[[str], None]] = None,
        on_alarm_cleared: Optional[Callable[[], None]] = None,
        limits_loader: Optional[Callable[[], Dict[str, int]]] = None,
        parent=None,
    ):
        super().__init__(parent)
        self.step: NibpLimitsStep = NibpLimitsStep.S0_REPOSO
        self._retained_step: Optional[NibpLimitsStep] = None
        self.alarm_active: bool = False
        self.buzzer_silenced: bool = False
        self.out_of_range_params: Tuple[str, ...] = ()
        self.last_alarm_text: str = ""

        self._on_alarm_triggered = on_alarm_triggered
        self._on_alarm_cleared = on_alarm_cleared
        self._limits_loader = limits_loader or load_nibp_limits

    @staticmethod
    def _extract_gemma_code(gemma_state) -> str:
        if gemma_state is None:
            return ""
        code = getattr(gemma_state, "code", None)
        if code is not None:
            return str(code)
        return str(gemma_state)

    def on_gemma_state_changed(self, gemma_state) -> None:
        """Actualiza el paso del GRAFCET según el estado GEMMA actual."""
        code = self._extract_gemma_code(gemma_state)

        if code in ("F1", "D3"):
            if self.step == NibpLimitsStep.S4_RETENIDO and self._retained_step is not None:
                self.step = self._retained_step
                self._retained_step = None
                logger.info("[NIBP-GRAFCET] S4 -> %s (retorno de pausa)", self.step.name)
            elif self.step == NibpLimitsStep.S0_REPOSO:
                self.step = NibpLimitsStep.S1_ARMADO
                self.alarm_active = False
                self.buzzer_silenced = False
                self.out_of_range_params = ()
                self.last_alarm_text = ""
                logger.info("[NIBP-GRAFCET] S0 -> S1_ARMADO (%s)", code)
            return

        if code == "A3":
            if self.step in (
                NibpLimitsStep.S1_ARMADO,
                NibpLimitsStep.S2_EN_RANGO,
                NibpLimitsStep.S3_ALARMA,
            ):
                self._retained_step = self.step
                self.step = NibpLimitsStep.S4_RETENIDO
                logger.info("[NIBP-GRAFCET] %s -> S4_RETENIDO (A3)", self._retained_step.name)
            return

        # Cualquier otro estado (A1, A2, A4, F2, F3, PZ, D1, D2, etc.) vuelve a S0 y quita alarma
        was_alarm = self.alarm_active
        if self.step != NibpLimitsStep.S0_REPOSO or was_alarm:
            logger.info("[NIBP-GRAFCET] %s -> S0_REPOSO (%s)", self.step.name, code or "NONE")
        self.step = NibpLimitsStep.S0_REPOSO
        self._retained_step = None
        self.alarm_active = False
        self.buzzer_silenced = False
        self.out_of_range_params = ()
        self.last_alarm_text = ""
        if was_alarm and callable(self._on_alarm_cleared):
            self._on_alarm_cleared()

    def on_module_error(self) -> None:
        """Un error del módulo no cambia de paso ni quita la alarma."""
        logger.debug("[NIBP-GRAFCET] Error de módulo ignorado en paso %s", self.step.name)

    def silence_buzzer(self) -> None:
        """Silencia el buzzer sin quitar la alarma ni salir de S3."""
        if self.alarm_active:
            self.buzzer_silenced = True

    def on_measurement(self, sys_mmhg: int, dia_mmhg: int, map_mmhg: int, hr_bpm: int) -> None:
        """Evalúa sistólica, diastólica y ritmo contra load_nibp_limits() en F1/D3."""
        if self.step not in (
            NibpLimitsStep.S1_ARMADO,
            NibpLimitsStep.S2_EN_RANGO,
            NibpLimitsStep.S3_ALARMA,
        ):
            return

        if (
            sys_mmhg is None
            or dia_mmhg is None
            or hr_bpm is None
            or sys_mmhg < 0
            or dia_mmhg < 0
            or hr_bpm < 0
        ):
            return

        limits = self._limits_loader()
        failed_keys: List[str] = []
        failed_msgs: List[str] = []

        sys_min, sys_max = limits["sys_min"], limits["sys_max"]
        if sys_mmhg < sys_min or sys_mmhg > sys_max:
            failed_keys.append("sys")
            failed_msgs.append(f"Sistólica {sys_mmhg} mmHg fuera de {sys_min}–{sys_max}.")

        dia_min, dia_max = limits["dia_min"], limits["dia_max"]
        if dia_mmhg < dia_min or dia_mmhg > dia_max:
            failed_keys.append("dia")
            failed_msgs.append(f"Diastólica {dia_mmhg} mmHg fuera de {dia_min}–{dia_max}.")

        hr_min, hr_max = limits["hr_min"], limits["hr_max"]
        if hr_bpm < hr_min or hr_bpm > hr_max:
            failed_keys.append("hr")
            failed_msgs.append(f"Ritmo {hr_bpm} lpm fuera de {hr_min}–{hr_max}.")

        if not failed_keys:
            was_alarm = self.alarm_active
            self.step = NibpLimitsStep.S2_EN_RANGO
            self.alarm_active = False
            self.buzzer_silenced = False
            self.out_of_range_params = ()
            self.last_alarm_text = ""
            if was_alarm and callable(self._on_alarm_cleared):
                self._on_alarm_cleared()
            return

        prev_step = self.step
        prev_params = self.out_of_range_params
        new_params = tuple(failed_keys)
        text = " ".join(failed_msgs)

        self.step = NibpLimitsStep.S3_ALARMA
        self.alarm_active = True
        self.out_of_range_params = new_params
        self.last_alarm_text = text

        if prev_step != NibpLimitsStep.S3_ALARMA or new_params != prev_params:
            self.buzzer_silenced = False
            if callable(self._on_alarm_triggered):
                self._on_alarm_triggered(text)
