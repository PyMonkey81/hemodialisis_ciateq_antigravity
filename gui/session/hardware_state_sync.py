import logging

from core.state_manager import GemmaState, TreatmentPhase
from utilities.platform_runtime import safe_int

logger = logging.getLogger(__name__)


class HardwareStateSync:
    def __init__(self, window):
        self.window = window

    def _sync_state_with_hardware(self):
        return sync_state_with_hardware(self.window)


def sync_state_with_hardware(window):
    """Sincroniza el estado interno con el estado real del hardware (fuente de verdad)"""
    if not hasattr(window, "current_values"):
        return
    if getattr(window.state, "power_outage_active", False) or getattr(window.state, "power_status_pending", False):
        return

    status_code = safe_int(window.current_values.get("primingProcessStatus", 0), 0)
    treatment_mode = safe_int(window.current_values.get("treatmentModeSelection", 0), 0)
    reason = "Sincronización automática con hardware"

    logger.info(f"Sincronizando estado - Status: {status_code}, Mode: {treatment_mode}")

    mapper = getattr(window, "hardware_mapper", None)
    if mapper is not None:
        if hasattr(mapper, "get_gemma_state") and hasattr(window.state, "set_gemma_state"):
            target_gemma, target_phase, display_text = mapper.get_gemma_state(status_code, treatment_mode)
            if target_gemma == GemmaState.F3:
                window.state.set_gemma_state(
                    GemmaState.F3,
                    reason=reason,
                    substate=display_text,
                    phase_override=target_phase,
                )
                if hasattr(window, "current_process_status") and window.current_process_status is not None:
                    window.current_process_status.setText(display_text)
                if hasattr(window, "screen_state_manager") and window.screen_state_manager is not None:
                    window.screen_state_manager.update_all_screens(target_phase)
                window._update_treatment_mode_label_state()
                return
            if target_phase == TreatmentPhase.IDLE and status_code not in (1, 16):
                window.state.set_gemma_state(
                    GemmaState.A1,
                    reason="Sincronización inicial - Sin actividad",
                    substate="ESPERA",
                )
            else:
                window.state.set_gemma_state(
                    target_gemma,
                    reason=reason,
                    substate=display_text,
                    phase_override=target_phase,
                )
            if hasattr(window, "screen_state_manager") and window.screen_state_manager is not None:
                window.screen_state_manager.update_all_screens(window.state.current_phase)
            return

        target_phase = mapper.get_phase(status_code, treatment_mode)
        if target_phase == TreatmentPhase.CLEANING:
            window.state.set_phase(TreatmentPhase.CLEANING, reason)
            if hasattr(window, "current_process_status") and window.current_process_status is not None:
                window.current_process_status.setText(mapper.get_display_text(status_code, treatment_mode))
            if hasattr(window, "screen_state_manager") and window.screen_state_manager is not None:
                window.screen_state_manager.update_all_screens(TreatmentPhase.CLEANING)
            window._update_treatment_mode_label_state()
            return
        elif target_phase == TreatmentPhase.IDLE and status_code not in (1, 16):
            window.state.set_phase(TreatmentPhase.IDLE, "Sincronización inicial - Sin actividad")
        else:
            window.state.set_phase(target_phase, reason)
        if hasattr(window, "screen_state_manager") and window.screen_state_manager is not None:
            window.screen_state_manager.update_all_screens(target_phase)
        return

    # Modo Limpieza (sin mapper)
    use_gemma = hasattr(window.state, "set_gemma_state")
    if treatment_mode == 3:
        if status_code == 6:  # Infusión = limpieza activa
            if use_gemma:
                window.state.set_gemma_state(GemmaState.F3, reason=reason, phase_override=TreatmentPhase.CLEANING)
            else:
                window.state.set_phase(TreatmentPhase.CLEANING, reason)
            if hasattr(window, "screen_state_manager") and window.screen_state_manager is not None:
                window.screen_state_manager.update_all_screens(TreatmentPhase.CLEANING)
            window._update_treatment_mode_label_state()
        elif status_code in [2, 3, 4, 5]:
            if use_gemma:
                window.state.set_gemma_state(GemmaState.F3, reason=reason, phase_override=TreatmentPhase.PREPARING)
            else:
                window.state.set_phase(TreatmentPhase.PREPARING, reason)
            if hasattr(window, "screen_state_manager") and window.screen_state_manager is not None:
                window.screen_state_manager.update_all_screens(TreatmentPhase.PREPARING)
        else:
            window.state.reset_to_idle(reason)
        return

    if status_code == 13:
        if use_gemma:
            window.state.set_gemma_state(GemmaState.F2, reason=reason, substate="READY", phase_override=TreatmentPhase.READY)
        else:
            window.state.set_phase(TreatmentPhase.READY, reason)
        window.screen_state_manager.update_all_screens(TreatmentPhase.READY)
    elif status_code == 14:
        if use_gemma:
            window.state.set_gemma_state(GemmaState.F1, reason=reason)
        else:
            window.state.set_phase(TreatmentPhase.RUNNING, reason)
        window.screen_state_manager.update_all_screens(TreatmentPhase.RUNNING)
    elif status_code in (10, 11, 15):
        if use_gemma:
            window.state.set_gemma_state(GemmaState.A3, reason=reason)
        else:
            window.state.set_phase(TreatmentPhase.PAUSED, reason)
        window.screen_state_manager.update_all_screens(TreatmentPhase.PAUSED)
    elif status_code == 9:
        if use_gemma:
            window.state.set_gemma_state(GemmaState.D3, reason=reason, phase_override=TreatmentPhase.RUNNING)
        else:
            window.state.set_phase(TreatmentPhase.RUNNING, reason)
        window.screen_state_manager.update_all_screens(TreatmentPhase.RUNNING)
    elif status_code in [2, 3, 4, 5, 6, 7, 8, 12]:
        if use_gemma:
            if status_code == 12:
                window.state.set_gemma_state(GemmaState.D3, reason=reason, phase_override=TreatmentPhase.PREPARING)
            else:
                window.state.set_gemma_state(GemmaState.F2, reason=reason)
        else:
            window.state.set_phase(TreatmentPhase.PREPARING, reason)
        window.screen_state_manager.update_all_screens(TreatmentPhase.PREPARING)
    else:
        if use_gemma:
            window.state.set_gemma_state(GemmaState.A1, reason="Sincronización inicial - Sin actividad")
        else:
            window.state.set_phase(TreatmentPhase.IDLE, "Sincronización inicial - Sin actividad")
        window.screen_state_manager.update_all_screens(TreatmentPhase.IDLE)
