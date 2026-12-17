#core/state_manager.py

import logging
from enum import Enum, auto 
from datetime import datetime 
from typing import Dict, Any, Optional

from PySide6.QtCore import QObject, Signal 

logger = logging.getLogger(__name__)

class TreatmentPhase(Enum):
    IDLE = auto()
    PREPARING = auto()   # priming state - cebado 
    READY = auto()
    RUNNING = auto()
    PAUSED = auto()
    FINISHING = auto()
    CLEANING = auto()
    ERROR = auto()


class GemmaFamily(Enum):
    """Familias principales de la metodología GEMMA."""
    PZ = "PZ"  # Parte operativa sin alimentación
    A = "A"    # Procedimientos de parada
    F = "F"    # Procedimientos de funcionamiento
    D = "D"    # Procedimientos en defecto


class GemmaState(Enum):
    """Estados GEMMA adaptados a la máquina de hemodiálisis."""
    PZ = ("PZ", GemmaFamily.PZ, "Sin alimentación")
    A1 = ("A1", GemmaFamily.A, "Parada en estado inicial (Espera)")
    A2 = ("A2", GemmaFamily.A, "Parada solicitada a fin de terapia")
    A3 = ("A3", GemmaFamily.A, "Parada en estado determinado (Pausa)")
    A4 = ("A4", GemmaFamily.A, "Parada obtenida")
    A5 = ("A5", GemmaFamily.A, "Preparación para reanudación tras defecto")
    A6 = ("A6", GemmaFamily.A, "Puesta en estado inicial")
    F1 = ("F1", GemmaFamily.F, "Producción normal (Terapia en curso)")
    F2 = ("F2", GemmaFamily.F, "Marcha de preparación (Cebado / Listo)")
    F3 = ("F3", GemmaFamily.F, "Marcha de cierre (Limpieza / Desinfección)")
    F4 = ("F4", GemmaFamily.F, "Marcha de verificación / mantenimiento")
    D1 = ("D1", GemmaFamily.D, "Parada de emergencia / alarma crítica")
    D2 = ("D2", GemmaFamily.D, "Diagnóstico y tratamiento de fallos")
    D3 = ("D3", GemmaFamily.D, "Producción en modo degradado (Bypass / UF Off)")

    def __init__(self, code: str, family: GemmaFamily, description: str):
        self.code = code
        self.family = family
        self.description = description


GEMMA_TO_PHASE: Dict[GemmaState, TreatmentPhase] = {
    GemmaState.PZ: TreatmentPhase.IDLE,
    GemmaState.A1: TreatmentPhase.IDLE,
    GemmaState.A2: TreatmentPhase.FINISHING,
    GemmaState.A3: TreatmentPhase.PAUSED,
    GemmaState.A4: TreatmentPhase.IDLE,
    GemmaState.A5: TreatmentPhase.ERROR,
    GemmaState.A6: TreatmentPhase.IDLE,
    GemmaState.F1: TreatmentPhase.RUNNING,
    GemmaState.F2: TreatmentPhase.PREPARING,
    GemmaState.F3: TreatmentPhase.CLEANING,
    GemmaState.F4: TreatmentPhase.IDLE,
    GemmaState.D1: TreatmentPhase.ERROR,
    GemmaState.D2: TreatmentPhase.ERROR,
    GemmaState.D3: TreatmentPhase.RUNNING,
}


GEMMA_ALLOWED_TRANSITIONS: Dict[GemmaState, set[GemmaState]] = {
    GemmaState.PZ: {GemmaState.A1},
    GemmaState.A1: {GemmaState.F2, GemmaState.F3, GemmaState.F4, GemmaState.D1, GemmaState.D3, GemmaState.PZ},
    GemmaState.F2: {GemmaState.F1, GemmaState.A6, GemmaState.A4, GemmaState.A1, GemmaState.F3, GemmaState.D1, GemmaState.D3, GemmaState.PZ},
    GemmaState.F1: {GemmaState.A3, GemmaState.A2, GemmaState.A4, GemmaState.D3, GemmaState.D1, GemmaState.PZ},
    GemmaState.D3: {GemmaState.F1, GemmaState.F2, GemmaState.A1, GemmaState.A3, GemmaState.A4, GemmaState.D1, GemmaState.PZ},
    GemmaState.A3: {GemmaState.F1, GemmaState.A2, GemmaState.A4, GemmaState.A6, GemmaState.D1, GemmaState.D3, GemmaState.PZ},
    GemmaState.A2: {GemmaState.A4, GemmaState.A1, GemmaState.D1, GemmaState.PZ},
    GemmaState.A4: {GemmaState.A1, GemmaState.A6, GemmaState.D1, GemmaState.PZ},
    GemmaState.A6: {GemmaState.A1, GemmaState.D1, GemmaState.PZ},
    GemmaState.F3: {GemmaState.A4, GemmaState.A1, GemmaState.D1, GemmaState.PZ},
    GemmaState.F4: {GemmaState.A1, GemmaState.D1, GemmaState.PZ},
    GemmaState.D1: {GemmaState.D2, GemmaState.D3, GemmaState.A5, GemmaState.PZ},
    GemmaState.D2: {GemmaState.A5, GemmaState.D3, GemmaState.PZ},
    GemmaState.A5: {GemmaState.A3, GemmaState.A6, GemmaState.A1, GemmaState.D1, GemmaState.PZ},
}


class AppStateManager(QObject):
    """Gestor centralizado de estados"""

    #==================SEÑALES======================350405855393267


    state_changed = Signal(TreatmentPhase, str)     # fase - motivo de activación 
    gemma_state_changed = Signal(object, str)       # GemmaState - motivo de activación
    treatment_started = Signal(datetime)
    treatment_paused = Signal()
    treatment_ready = Signal()
    treatment_resumed = Signal()
    treatment_finished = Signal()
    cleaning_started = Signal()
    cleaning_finished = Signal()
    error_occurred = Signal(str)

    def __init__(self):
        super().__init__()  # heredar de QObject
        self.current_gemma_state: GemmaState = GemmaState.A1
        self.current_substate: str = "ESPERA"
        self.current_phase: TreatmentPhase = TreatmentPhase.IDLE
        self.power_outage_active = False
        self.power_status_pending = False
        self.priming_restart_blocked = False
        self.previous_gemma_before_pz: Optional[GemmaState] = None
        self.therapy_start_time: Optional[datetime] = None
        self.last_state_change = datetime.now()
        self.state_history: list = []

    # ===================== MÉTODOS PRINCIPALES =====================

    def is_valid_gemma_transition(self, current: GemmaState, new: GemmaState) -> bool:
        """Valida si la transición GEMMA está permitida según la matriz."""
        if current == new:
            return True
        return new in GEMMA_ALLOWED_TRANSITIONS.get(current, set())

    def set_gemma_state(
        self,
        new_gemma: GemmaState,
        reason: str = "",
        substate: str = "",
        phase_override: Optional[TreatmentPhase] = None,
    ) -> bool:
        """Cambia el estado GEMMA de forma segura y sincroniza TreatmentPhase."""
        derived_phase = phase_override or GEMMA_TO_PHASE.get(new_gemma, TreatmentPhase.IDLE)

        if self.priming_restart_blocked and self.current_gemma_state == GemmaState.A1 and new_gemma == GemmaState.F2:
            logger.warning("[GEMMA] Cebado anterior al corte ignorado hasta espera o nuevo inicio.")
            return False

        if (
            (self.power_outage_active or self.power_status_pending)
            and self.current_gemma_state == GemmaState.PZ
            and new_gemma != GemmaState.PZ
        ):
            logger.warning("[GEMMA] Salida de PZ bloqueada por estado de alimentación pendiente.")
            return False

        if self.current_gemma_state == new_gemma and self.current_phase == derived_phase:
            if substate:
                self.current_substate = substate
            logger.debug("Estado GEMMA igual, no se cambia")
            return True

        if not self.is_valid_gemma_transition(self.current_gemma_state, new_gemma):
            msg = f"Transición GEMMA inválida: {self.current_gemma_state.code} → {new_gemma.code} | {reason}"
            logger.error(msg)
            self.error_occurred.emit(msg)
            return False

        old_gemma = self.current_gemma_state
        old_phase = self.current_phase

        if new_gemma == GemmaState.PZ and old_gemma != GemmaState.PZ:
            self.previous_gemma_before_pz = old_gemma
        elif old_gemma == GemmaState.PZ and new_gemma != GemmaState.PZ:
            self.previous_gemma_before_pz = None
        self.current_gemma_state = new_gemma
        self.current_substate = substate or new_gemma.description
        self.current_phase = derived_phase
        self.last_state_change = datetime.now()

        self._update_derived_flags()
        self._handle_phase_transitions(old_phase, derived_phase, reason)

        self.state_history.append({
            "timestamp": self.last_state_change.isoformat(),
            "from_gemma": old_gemma.code,
            "to_gemma": new_gemma.code,
            "substate": self.current_substate,
            "from": old_phase.name,
            "to": derived_phase.name,
            "reason": reason,
        })

        logger.info(
            f"[GEMMA] {old_gemma.code}({old_phase.name}) → {new_gemma.code}({derived_phase.name}) | {reason}"
        )

        self.gemma_state_changed.emit(new_gemma, reason)
        if derived_phase != old_phase:
            self.state_changed.emit(derived_phase, reason)

        return True

    def _resolve_gemma_for_phase(self, new_phase: TreatmentPhase) -> GemmaState:
        """Mapea una solicitud legacy de TreatmentPhase al estado GEMMA adecuado."""
        if new_phase == TreatmentPhase.IDLE:
            if self.current_gemma_state in (GemmaState.F1, GemmaState.A2, GemmaState.A3, GemmaState.F3):
                return GemmaState.A4
            return GemmaState.A1
        if new_phase in (TreatmentPhase.PREPARING, TreatmentPhase.READY):
            return GemmaState.F2
        if new_phase == TreatmentPhase.RUNNING:
            return GemmaState.F1
        if new_phase == TreatmentPhase.PAUSED:
            return GemmaState.A3
        if new_phase == TreatmentPhase.FINISHING:
            return GemmaState.A2
        if new_phase == TreatmentPhase.CLEANING:
            return GemmaState.F3
        if new_phase == TreatmentPhase.ERROR:
            return GemmaState.D1
        return GemmaState.A1

    def set_phase(self, new_phase: TreatmentPhase, reason: str = "") -> bool:
        """Cambia de fase de forma segura (wrapper compatible con GEMMA) y emite señales."""
        if self.current_phase == new_phase:
            logger.debug("Estado igual, no se cambia")
            return True

        target_gemma = self._resolve_gemma_for_phase(new_phase)
        if not self.is_valid_gemma_transition(self.current_gemma_state, target_gemma):
            logger.error(
                f"Transición inválida: {self.current_phase.name} ({self.current_gemma_state.code}) "
                f"→ {new_phase.name} ({target_gemma.code}) | {reason}"
            )
            self.error_occurred.emit(f"Transición inválida: {self.current_phase.name} → {new_phase.name}")
            return False

        return self.set_gemma_state(target_gemma, reason=reason, phase_override=new_phase)

    
    def _update_derived_flags(self):
        """Actualiza flags derivados"""
        pass  # agregar propiedades si son necesarias 

    def _handle_phase_transitions(self, old, new, reason):
        """Maneja lógica específica por transición"""
        if new == TreatmentPhase.RUNNING and old != TreatmentPhase.RUNNING:
            if not self.therapy_start_time:
                self.therapy_start_time = datetime.now()
            self.treatment_started.emit(self.therapy_start_time)

        elif new == TreatmentPhase.PAUSED:
            self.treatment_paused.emit()
        elif new == TreatmentPhase.RUNNING and old == TreatmentPhase.PAUSED:
            self.treatment_resumed.emit()
        elif new == TreatmentPhase.READY:
            self.treatment_ready.emit()
        elif new == TreatmentPhase.FINISHING:
            self.treatment_finished.emit()
        elif new == TreatmentPhase.CLEANING:
            self.cleaning_started.emit()
        elif new == TreatmentPhase.IDLE:
            if old == TreatmentPhase.CLEANING:
                self.cleaning_finished.emit()
            if old in (TreatmentPhase.RUNNING, TreatmentPhase.PAUSED, TreatmentPhase.READY):
                self.treatment_finished.emit()

    def reset_to_idle(self, reason: str = "Reset manual"):
        """Vuelve a estado inicial A1 (pasando por A6 si viene de parada o defecto)."""
        self.therapy_start_time = None
        if self.current_gemma_state in (GemmaState.F2, GemmaState.A3, GemmaState.A4, GemmaState.A5):
            if self.set_gemma_state(GemmaState.A6, reason=f"{reason} (puesta en estado inicial)"):
                return self.set_gemma_state(GemmaState.A1, reason=reason)
            return False
        if self.current_gemma_state in (GemmaState.D1, GemmaState.D2):
            return self.recover_from_fault(resume_to_pause=False, reason=reason)
        return self.set_gemma_state(GemmaState.A1, reason=reason)

    def recover_from_fault(
        self,
        resume_to_pause: bool = False,
        reason: str = "Recuperación confirmada por operador",
    ) -> bool:
        """Ejecuta la secuencia segura GEMMA tras un defecto: D1 -> D2 -> A5 -> (A3 | A6 -> A1)."""
        if self.current_gemma_state == GemmaState.D1:
            if not self.set_gemma_state(GemmaState.D2, reason=f"{reason} (diagnóstico)"):
                return False

        if self.current_gemma_state == GemmaState.D2:
            if not self.set_gemma_state(GemmaState.A5, reason=f"{reason} (listo para recuperación)"):
                return False

        if self.current_gemma_state != GemmaState.A5:
            return False

        if resume_to_pause:
            return self.set_gemma_state(GemmaState.A3, reason=reason)

        self.therapy_start_time = None
        if self.set_gemma_state(GemmaState.A6, reason=f"{reason} (puesta en estado inicial)"):
            return self.set_gemma_state(GemmaState.A1, reason=reason)
        return False

    def get_state_info(self) -> Dict[str, Any]:
        """Información actual del estado"""
        return {
            "phase": self.current_phase.name,
            "gemma_state": self.current_gemma_state.code,
            "gemma_family": self.current_gemma_state.family.value,
            "substate": self.current_substate,
            "is_treatment_running": self.current_phase in (TreatmentPhase.RUNNING, TreatmentPhase.PAUSED, TreatmentPhase.READY),
            "is_cleaning_in_progress": self.current_phase == TreatmentPhase.CLEANING,
            "is_paused": self.current_phase == TreatmentPhase.PAUSED,
            "is_ready": self.current_phase == TreatmentPhase.READY,
            "is_degraded": self.current_gemma_state == GemmaState.D3,
            "is_fault": self.current_gemma_state in (GemmaState.D1, GemmaState.D2),
            "therapy_duration_minutes": self.get_therapy_duration(),
            "last_change": self.last_state_change.isoformat()
        }

    def get_therapy_duration(self) -> int:
        if not self.therapy_start_time:
            return 0
        return int((datetime.now() - self.therapy_start_time).total_seconds() / 60)

    def _is_valid_transition(self, current: TreatmentPhase, new: TreatmentPhase) -> bool:
        """Compatibilidad: valida transición usando la matriz GEMMA."""
        if current == new:
            return True
        target_gemma = self._resolve_gemma_for_phase(new)
        return self.is_valid_gemma_transition(self.current_gemma_state, target_gemma)


