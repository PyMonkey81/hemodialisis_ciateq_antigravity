"""Modelo GRAFCET para paro automático de bomba de heparina por temporizador."""

import logging
from enum import Enum, auto
from typing import Callable, Optional

from PySide6.QtCore import QObject

logger = logging.getLogger(__name__)


class HeparinAutoStopStep(Enum):
    S0_INICIAL = auto()
    S1_HEPARINA_DETENIDA = auto()


class HeparinAutoStopGrafcet(QObject):
    """
    GRAFCET de paro automático de heparina (corte de los últimos 30 minutos).

    Solo lee el estado GEMMA; nunca llama a set_gemma_state.
    """

    def __init__(
        self,
        on_stop_triggered: Optional[Callable[[], None]] = None,
        parent=None,
    ):
        super().__init__(parent)
        self.step: HeparinAutoStopStep = HeparinAutoStopStep.S0_INICIAL
        self._last_gemma_code: str = ""
        self._on_stop_triggered = on_stop_triggered

    @staticmethod
    def _extract_gemma_code(gemma_state) -> str:
        if gemma_state is None:
            return ""
        code = getattr(gemma_state, "code", None)
        if code is not None:
            return str(code)
        return str(gemma_state)

    def on_gemma_state_changed(self, gemma_state) -> None:
        """
        Reinicia a S0_INICIAL únicamente cuando GemmaState entra a un ciclo de terapia nuevo.
        No reinicia en defecto (D1/D2/D3/A5), paro/pausa (A3/A2/A4) ni preparación (F2).
        """
        code = self._extract_gemma_code(gemma_state)
        if code == "F1" and self._last_gemma_code in ("F2", "A1"):
            if self.step != HeparinAutoStopStep.S0_INICIAL:
                logger.info(
                    "[HEPARIN-GRAFCET] %s -> S0_INICIAL (nuevo ciclo %s -> F1)",
                    self.step.name,
                    self._last_gemma_code,
                )
            self.step = HeparinAutoStopStep.S0_INICIAL
        if code:
            self._last_gemma_code = code

    def evaluate(self, receptivity: bool) -> None:
        """
        Evalúa la transición S0_INICIAL -> S1_HEPARINA_DETENIDA.
        La acción se ejecuta una sola vez en el flanco de activación.
        """
        if self.step == HeparinAutoStopStep.S0_INICIAL and receptivity:
            self.step = HeparinAutoStopStep.S1_HEPARINA_DETENIDA
            logger.info("[HEPARIN-GRAFCET] S0_INICIAL -> S1_HEPARINA_DETENIDA")
            if callable(self._on_stop_triggered):
                self._on_stop_triggered()
