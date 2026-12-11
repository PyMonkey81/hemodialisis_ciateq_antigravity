# gui/screen_state_manager.py
import logging
from typing import Optional
from PySide6.QtCore import QObject
from core.state_manager import GemmaState, TreatmentPhase

logger = logging.getLogger(__name__)

class ScreenStateManager(QObject):
    """
    Gestor centralizado para actualizar el estado visual de todas las pantallas
    según el TreatmentPhase y GemmaState actual.
    """

    def __init__(self, main_window):
        super().__init__()
        self.main = main_window

    def update_all_screens(self, phase: TreatmentPhase, gemma_state: Optional[GemmaState] = None):
        """Actualiza todas las pantallas según el estado actual."""
        if gemma_state is None and hasattr(self.main, "state") and self.main.state is not None:
            gemma_state = getattr(self.main.state, "current_gemma_state", None)
        logger.debug(
            "Actualizando pantallas para estado: %s (GEMMA: %s)",
            phase.name,
            gemma_state.code if gemma_state is not None else "N/A",
        )

        screen_attrs = (
            "_main_screen",
            "dialysis_screen",
            "cleaning_screen",
            "maintenance_screen",
            "KTVScreen",
            "therapy_config_screen",
            "conductivity_profile_screen",
            "uf_profile_screen",
            "heparin_config_screen",
        )
        for attr in screen_attrs:
            screen = getattr(self.main, attr, None)
            if screen is None:
                continue
            if hasattr(screen, "update_state"):
                screen.update_state(phase)
            if gemma_state is not None and hasattr(screen, "update_gemma_state"):
                screen.update_gemma_state(gemma_state)

        logger.debug(f"Actualización de pantallas completada para {phase.name}")