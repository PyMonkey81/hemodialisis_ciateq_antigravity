# core/hardware_state_mapper.py
"""
Traductor centralizado entre estados del hardware y fases de la aplicación.
"""

import logging
from typing import Tuple
from core.state_manager import GemmaState, TreatmentPhase

logger = logging.getLogger(__name__)


class HardwareStateMapper:
    """Mapeo oficial y único de estados del hardware hacia GEMMA y TreatmentPhase."""

    STATUS_TO_PHASE = {
        1: TreatmentPhase.IDLE,
        9: TreatmentPhase.RUNNING,
        10: TreatmentPhase.PAUSED,
        11: TreatmentPhase.PAUSED,
        13: TreatmentPhase.READY,
        14: TreatmentPhase.RUNNING,
        15: TreatmentPhase.PAUSED,
        16: TreatmentPhase.IDLE,
    }

    STATUS_TO_GEMMA = {
        1: GemmaState.A1,    # ESPERA
        9: GemmaState.D3,    # BYPASS DE DIALIZADO (modo degradado, sangre sigue)
        10: GemmaState.A3,   # TANQUE / PAUSA
        11: GemmaState.A3,   # CIERRE (cierra registros en 16, no aquí)
        12: GemmaState.D3,   # Ultrafilt. Off (modo degradado)
        13: GemmaState.F2,   # LISTO PARA INICIAR (subfase READY)
        14: GemmaState.F1,   # TERAPIA EN CURSO
        15: GemmaState.A3,   # PAUSA DE SANGRE
        16: GemmaState.A4,   # TRATAMIENTO DETENIDO
    }

    PREPARING_STATUSES = {2, 3, 4, 5, 6, 7, 8, 12}

    @staticmethod
    def get_gemma_state(status_code: int, treatment_mode: int = 0) -> Tuple[GemmaState, TreatmentPhase, str]:
        """Devuelve (GemmaState, TreatmentPhase, substate_text) para un código de hardware."""
        code = int(status_code)
        mode = int(treatment_mode)
        display_text = HardwareStateMapper.get_display_text(code, mode)

        if mode == 3:
            if code == 6:
                return GemmaState.F3, TreatmentPhase.CLEANING, display_text
            if code in (2, 3, 4, 5):
                return GemmaState.F3, TreatmentPhase.PREPARING, display_text

        phase = HardwareStateMapper.get_phase(code, mode)
        if code in HardwareStateMapper.STATUS_TO_GEMMA:
            return HardwareStateMapper.STATUS_TO_GEMMA[code], phase, display_text

        if code in HardwareStateMapper.PREPARING_STATUSES:
            return GemmaState.F2, phase, display_text

        return GemmaState.A1, phase, display_text

    @staticmethod
    def get_phase(status_code: int, treatment_mode: int = 0) -> TreatmentPhase:
        """Devuelve fase considerando también el modo de tratamiento"""
        code = int(status_code)
        mode = int(treatment_mode)

        # Caso especial: Limpieza (solo cuando realmente está en modo limpieza)
        if mode == 3:
            if code == 6:
                return TreatmentPhase.CLEANING
            elif code in [2, 3, 4, 5]:  
                return TreatmentPhase.PREPARING   # Preparación de limpieza     
            

        # Estados normales
        if code in HardwareStateMapper.STATUS_TO_PHASE:
            return HardwareStateMapper.STATUS_TO_PHASE[code]

        if code in HardwareStateMapper.PREPARING_STATUSES:
            return TreatmentPhase.PREPARING

        return TreatmentPhase.IDLE

    @staticmethod
    def get_display_text(status_code: int, treatment_mode: int = 0) -> str:
        """Texto amigable para mostrar en UI (nunca números crudos)"""
        code = int(status_code)
        mode = int(treatment_mode)

        # Limpieza especial
        if mode == 3 and code == 6:
            return "LIMPIEZA EN\nPROGRESO..."
        # if mode == 3 and code in [2,3,4,5]:
        #     return "Preparando limpieza"

        descriptions = {
            1: "ESPERA",
            2: "LLENADO DE TANQUE",
            3: "LLENADO DE LINEA",
            4: "LLENADO DE CÁMARA",
            5: "CALENTAMIENTO",
            6: "INFUSIÓN",           # Solo se ve si NO es limpieza
            7: "COLOCAR FILTRO",
            8: "Diálisis",
            9: "BYPASS DE DIALIZADO",
            10: "TANQUE / PAUSA",
            11: "CIERRE",
            12: "Ultrafilt. Off",
            13: "LISTO PARA\nINICIAR ",
            14: "TERAPIA EN CURSO",
            15: "PAUSA DE SANGRE",
            16: "TRATAMIENTO\n DETENIDO",
        }

        return descriptions.get(code, f"Preparando ({code})")

    @staticmethod
    def should_count_operation_time(status_code: int, treatment_mode: int = 0) -> bool:
        """Solo cuenta tiempo de terapia cuando está realmente en tratamiento"""
        if int(treatment_mode) == 3:  # Limpieza no cuenta como operación
            return False
        return int(status_code) == 14

    @staticmethod
    def is_preparing(status_code: int) -> bool:
        return int(status_code) in HardwareStateMapper.PREPARING_STATUSES
    
