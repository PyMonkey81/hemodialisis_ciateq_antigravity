import logging
import math
from dataclasses import replace
from PySide6.QtCore import QDateTime

from core.state_manager import TreatmentPhase
from logic.calculos import UF_MAX_LITROS_POR_HORA, UF_MAX_ML_POR_MINUTO, convertir_litros_h_a_ml_min
from logic.conductivity_profile import (
    ConductivityProfile,
    ProfileType,
    calculate_target_conductivity,
    load_profile,
    save_profile,
    step_index_by_seconds,
    validate_profile,
)
from logic.uf_profile import (
    UFProfile,
    scale_uf_profile,
    load_profile as load_uf_profile,
    save_profile as save_uf_profile,
    validate_profile as validate_uf_profile,
)

logger = logging.getLogger(__name__)


class ProfileCoordinator:
    def __init__(self, window):
        self.window = window
        self._uf_plan = None
        self._uf_plan_error_reported = False
        self._uf_session_active = False
        self._last_uf_elapsed_min = None

    def load_profiles(self):
        self.window._original_conductivity_setpoint = None  # Para almacenar el setpoint original de conductividad antes de cualquier ajuste por terapia
        self.window.conductivity_profile: ConductivityProfile = load_profile()
        self.window._last_profile_target = None
        self.window._last_profile_written = None  # último SP enviado por el perfil
        self.window._last_profile_step_index = None
        self.window._last_profile_write_ts = 0  # epoch seconds
        self.window._last_profile_step_ts_s = 0  # t_terapia_s del último cambio de escalón
        self.window._last_profile_log_second = -1

        self.window.uf_profile: UFProfile = load_uf_profile()
        self.window._last_uf_profile_target = None
        self.window._last_uf_profile_written = None
        self.window._last_uf_profile_step_index = None
        self.window._last_uf_profile_write_ts = 0
        self.window._last_uf_profile_step_ts_s = 0

    def can_configure_conductivity_profile(self, allow_disable: bool = False) -> tuple[bool, str]:
        phase = self.window.state.current_phase
        if phase not in (TreatmentPhase.RUNNING, TreatmentPhase.PAUSED):
            return True, ""

        remaining_min = self.window.get_remaining_therapy_minutes()
        if remaining_min < 30.0 and not allow_disable:
            return (
                False,
                "No se puede configurar el perfil de conductividad cuando faltan menos de 30 minutos de terapia.",
            )

        return True, ""

    def is_conductivity_profile_active(self) -> bool:
        return bool(
            self.window.conductivity_profile.enabled
            and self.window.conductivity_profile.profile_type != ProfileType.NONE
        )

    def set_conductivity_profile(self, profile: ConductivityProfile, show_message: bool = False) -> bool:
        profile.therapy_duration_min = max(1, self.window.get_therapy_duration_minutes())

        if profile.enabled:
            can_change, msg = self.can_configure_conductivity_profile(allow_disable=False)
            if not can_change:
                if show_message:
                    self.window.show_ack_alert(msg)
                return False

        ok, msg = validate_profile(profile)
        if not ok:
            if show_message:
                self.window.show_warning_message(msg, 4500)
            return False

        if not save_profile(profile):
            if show_message:
                self.window.show_ack_alert("No se pudo guardar el perfil de conductividad")
            return False

        self.window.conductivity_profile = profile
        self.window._last_profile_target = None
        self.window._last_profile_written = None
        self.window._last_profile_step_index = None
        self.window._last_profile_write_ts = 0
        self.window._last_profile_step_ts_s = 0

        if show_message:
            if self.is_conductivity_profile_active():
                self.window.show_success_message("Perfil de conductividad activado", 3500)
            else:
                self.window.show_info_message("Perfil de conductividad desactivado", 3500)

        if hasattr(self.window.therapy_config_screen, "_refresh_conductivity_profile_button"):
            self.window.therapy_config_screen._refresh_conductivity_profile_button()
        if hasattr(self.window, "dialysis_screen") and hasattr(self.window.dialysis_screen, "_refresh_conductivity_profile_button"):
            self.window.dialysis_screen._refresh_conductivity_profile_button()

        self._apply_conductivity_profile_from_state(log_forced=True)
        return True

    def disable_conductivity_profile(self, show_message: bool = False) -> bool:
        can_disable, msg = self.can_configure_conductivity_profile(allow_disable=True)
        if not can_disable:
            if show_message:
                self.window.show_warning_message(msg, 4500)
            return False

        disabled = ConductivityProfile.from_dict(self.window.conductivity_profile.to_dict())
        disabled.enabled = False
        disabled.profile_type = ProfileType.NONE

        if not save_profile(disabled):
            if show_message:
                self.window.show_ack_alert("No se pudo desactivar el perfil de conductividad")
            return False

        self.window.conductivity_profile = disabled
        self.window._last_profile_target = None
        self.window._last_profile_written = None
        self.window._last_profile_step_index = None
        self.window._last_profile_write_ts = 0
        self.window._last_profile_step_ts_s = 0

        if hasattr(self.window.therapy_config_screen, "_refresh_conductivity_profile_button"):
            self.window.therapy_config_screen._refresh_conductivity_profile_button()
        if hasattr(self.window, "dialysis_screen") and hasattr(self.window.dialysis_screen, "_refresh_conductivity_profile_button"):
            self.window.dialysis_screen._refresh_conductivity_profile_button()

        if show_message:
            self.window.show_info_message("Perfil de conductividad desactivado", 3500)
        return True

    def _apply_conductivity_profile_from_state(self, log_forced: bool = False):
        phase = self.window.state.current_phase
        if phase not in (TreatmentPhase.PREPARING, TreatmentPhase.RUNNING, TreatmentPhase.PAUSED):
            return

        if not self.is_conductivity_profile_active():
            return

        # El avance SOLO depende del reloj de terapia (RUNNING/PAUSED), nunca de
        # la UI (show/hide de pantallas) ni del muestreo serial.
        elapsed_seconds = 0
        if phase in (TreatmentPhase.RUNNING, TreatmentPhase.PAUSED):
            elapsed_seconds = int(self.window.treatment_controller.get_elapsed_seconds())
        elapsed_min = elapsed_seconds / 60.0

        # Usar duración real de terapia en curso, no el snapshot congelado en JSON
        therapy_duration_min = self.window.get_therapy_duration_minutes()
        
        target = calculate_target_conductivity(self.window.conductivity_profile, elapsed_min, therapy_duration_min=therapy_duration_min)
        if target is None:
            return

        target = round(float(target), 2)
        now = QDateTime.currentDateTime().toSecsSinceEpoch()

        if self.window.conductivity_profile.profile_type == ProfileType.STEP:
            # Periodo fijo de 30*60 s de terapia por escalón (ver step_index_by_seconds).
            idx = step_index_by_seconds(elapsed_seconds)
            if idx != self.window._last_profile_step_index or self.window._last_profile_written is None:
                dt_s = elapsed_seconds - self.window._last_profile_step_ts_s if self.window._last_profile_step_index is not None else 0
                self.window._write_setpoint("dialyCondControlSetPoint", target)
                self.window._last_profile_target = target
                self.window._last_profile_written = target
                self.window._last_profile_step_index = idx
                self.window._last_profile_write_ts = now
                self.window._last_profile_step_ts_s = elapsed_seconds
                logger.info(
                    "[PROFILE] step i=%s out=%.2f t_terapia_s=%s dt_s=%s",
                    idx,
                    target,
                    elapsed_seconds,
                    dt_s,
                )
        else:
            changed = self.window._last_profile_written is None or abs(target - self.window._last_profile_written) >= 0.01
            due = (now - self.window._last_profile_write_ts) >= 10
            if self.window._last_profile_written is None or (changed and due):
                self.window._write_setpoint("dialyCondControlSetPoint", target)
                self.window._last_profile_target = target
                self.window._last_profile_written = target
                self.window._last_profile_write_ts = now
                # Calcular progreso para logging
                progress = 0.0
                if therapy_duration_min > 0:
                    progress = min(1.0, elapsed_min / therapy_duration_min)
                logger.info(
                    "[PROFILE] mode=%s out=%.2f t_s=%.1f T_s=%.1f progress=%.1f%% start=%.2f end=%.2f",
                    self.window.conductivity_profile.profile_type.value,
                    target,
                    elapsed_min,
                    therapy_duration_min,
                    progress * 100.0,
                    self.window.conductivity_profile.start_conductivity,
                    self.window.conductivity_profile.end_conductivity,
                )

        if log_forced:
            logger.info(
                "Perfil conductividad aplicado: type=%s elapsed=%.2f target=%.2f",
                self.window.conductivity_profile.profile_type.value,
                elapsed_min,
                target,
            )
            return

        current_second = now
        if current_second % 10 == 0 and current_second != self.window._last_profile_log_second:
            self.window._last_profile_log_second = current_second
            logger.info(
                "Perfil conductividad tick: type=%s elapsed=%.2f target=%.2f",
                self.window.conductivity_profile.profile_type.value,
                elapsed_min,
                target,
            )

    # ────────────────────────────────────────────────
    #              Perfil de Ultrafiltración (UF)
    # ────────────────────────────────────────────────

    def can_configure_uf_profile(self, allow_disable: bool = False) -> tuple[bool, str]:
        phase = self.window.state.current_phase
        if phase not in (TreatmentPhase.RUNNING, TreatmentPhase.PAUSED):
            return True, ""

        remaining_min = self.window.get_remaining_therapy_minutes()
        if remaining_min < 60.0:
            return (
                False,
                "No se puede cambiar el perfil ni el objetivo de UF cuando faltan menos de 60 minutos de terapia.",
            )

        return True, ""

    def is_uf_profile_active(self) -> bool:
        return bool(
            self.window.uf_profile.enabled
            and self.window.uf_profile.profile_type != ProfileType.NONE
        )

    def set_uf_profile(self, profile: UFProfile, show_message: bool = False) -> bool:
        profile = replace(
            profile,
            therapy_duration_min=max(1, self.window.get_therapy_duration_minutes()),
            points=list(profile.points),
        )

        can_change, msg = self.can_configure_uf_profile()
        if not can_change:
            if show_message:
                self.window.show_ack_alert(msg)
            return False

        ok, msg = validate_uf_profile(profile)
        if not ok:
            if show_message:
                self.window.show_warning_message(msg, 4500)
            return False

        plan = None
        if profile.enabled and profile.profile_type != ProfileType.NONE:
            try:
                plan = self._make_uf_plan(profile, self.window.current_values.get("uf_goal_liters", 0.0))
            except ValueError as exc:
                if show_message:
                    self.window.show_ack_alert(str(exc))
                logger.warning("Perfil de UF rechazado: %s", exc)
                return False

        if not save_uf_profile(profile):
            if show_message:
                self.window.show_ack_alert("No se pudo guardar el perfil de UF")
            return False

        self.window.uf_profile = profile
        self._uf_plan = plan
        self._uf_plan_error_reported = False
        self._uf_session_active = self.window.state.current_phase in (TreatmentPhase.RUNNING, TreatmentPhase.PAUSED)
        self._last_uf_elapsed_min = self._uf_elapsed_minutes()
        self.window._last_uf_profile_target = None
        self.window._last_uf_profile_written = None
        self.window._last_uf_profile_step_index = None
        self.window._last_uf_profile_write_ts = 0
        self.window._last_uf_profile_step_ts_s = 0

        if show_message:
            if self.is_uf_profile_active():
                self.window.show_success_message("Perfil de UF activado", 3500)
            else:
                if hasattr(self.window, "show_catalog_message"):
                    self.window.show_catalog_message("UF_PERFIL_DESACTIVADO")
                else:
                    self.window.show_info_message("Perfil de UF desactivado", 3500)

        if hasattr(self.window.therapy_config_screen, "_refresh_uf_profile_button"):
            self.window.therapy_config_screen._refresh_uf_profile_button()
        if hasattr(self.window, "dialysis_screen") and hasattr(self.window.dialysis_screen, "_refresh_uf_profile_button"):
            self.window.dialysis_screen._refresh_uf_profile_button()

        self._apply_uf_profile_from_state(log_forced=True)
        return True

    def disable_uf_profile(self, show_message: bool = False) -> bool:
        can_disable, msg = self.can_configure_uf_profile(allow_disable=True)
        if not can_disable:
            if show_message:
                self.window.show_warning_message(msg, 4500)
            return False

        disabled = UFProfile.from_dict(self.window.uf_profile.to_dict())
        disabled.enabled = False
        disabled.profile_type = ProfileType.NONE

        if not save_uf_profile(disabled):
            if show_message:
                if hasattr(self.window, "show_catalog_message"):
                    self.window.show_catalog_message("UF_PERFIL_ERROR_DESACTIVAR")
                else:
                    self.window.show_ack_alert("No se pudo desactivar el perfil de UF")
            return False

        self.window.uf_profile = disabled
        self._uf_plan = None
        self.window._last_uf_profile_target = None
        self.window._last_uf_profile_written = None
        self.window._last_uf_profile_step_index = None
        self.window._last_uf_profile_write_ts = 0
        self.window._last_uf_profile_step_ts_s = 0

        if hasattr(self.window.therapy_config_screen, "_refresh_uf_profile_button"):
            self.window.therapy_config_screen._refresh_uf_profile_button()
        if hasattr(self.window, "dialysis_screen") and hasattr(self.window.dialysis_screen, "_refresh_uf_profile_button"):
            self.window.dialysis_screen._refresh_uf_profile_button()

        if show_message:
            if hasattr(self.window, "show_catalog_message"):
                self.window.show_catalog_message("UF_PERFIL_DESACTIVADO")
            else:
                self.window.show_info_message("Perfil de UF desactivado", 3500)
        return True

    def _uf_elapsed_minutes(self) -> float:
        if self.window.state.current_phase in (TreatmentPhase.RUNNING, TreatmentPhase.PAUSED):
            return max(0.0, float(self.window.treatment_controller.get_elapsed_seconds()) / 60.0)
        return 0.0

    def _make_uf_plan(self, profile: UFProfile, goal: float, existing=None):
        elapsed = self._uf_elapsed_minutes()
        removed, remaining = self.window.get_uf_recalculation_inputs()
        start = existing.start_min if existing is not None else elapsed
        duration = elapsed + remaining - start
        return scale_uf_profile(profile, start, duration, elapsed, max(0.0, float(goal) - removed))

    def prepare_uf_manual_rate(self, rate: float, show_message: bool = False) -> bool:
        rate = float(rate)
        if not math.isfinite(rate) or not 0.0 <= rate <= UF_MAX_LITROS_POR_HORA:
            if show_message:
                if hasattr(self.window, "show_catalog_message"):
                    self.window.show_catalog_message("UF_FUERA_RANGO", max_rate="4.00")
                else:
                    self.window.show_ack_alert("Flujo UF fuera de rango (máximo 4.00 L/h)")
            return False
        can_change, msg = self.can_configure_uf_profile()
        if not can_change:
            if show_message:
                self.window.show_ack_alert(msg)
            return False
        removed, remaining = self.window.get_uf_recalculation_inputs()
        if remaining <= 0:
            if show_message:
                if hasattr(self.window, "show_catalog_message"):
                    self.window.show_catalog_message("UF_SIN_TIEMPO")
                else:
                    self.window.show_ack_alert("No queda tiempo de terapia para recalcular la UF.")
            return False
        if self.is_uf_profile_active() and not self.disable_uf_profile(show_message=show_message):
            return False
        self.window.current_values["uf_goal_liters"] = round(removed + rate * remaining / 60.0, 2)
        return True

    def set_uf_goal(self, goal: float, show_message: bool = False) -> bool:
        current = float(self.window.current_values.get("uf_goal_liters", 0.0) or 0.0)
        goal = float(goal)
        if not math.isfinite(goal) or goal < 0:
            if show_message:
                if hasattr(self.window, "show_catalog_message"):
                    self.window.show_catalog_message("UF_OBJETIVO_INVALIDO")
                else:
                    self.window.show_ack_alert("El objetivo de UF no es válido.")
            return False
        if goal == current:
            return True
        can_change, msg = self.can_configure_uf_profile()
        if not can_change:
            if show_message:
                self.window.show_ack_alert(msg)
            return False
        plan = None
        if self.is_uf_profile_active():
            try:
                plan = self._make_uf_plan(self.window.uf_profile, goal, self._uf_plan)
            except ValueError as exc:
                if show_message:
                    self.window.show_ack_alert(str(exc))
                logger.warning("Objetivo de UF rechazado: %s", exc)
                return False
        self.window.current_values["uf_goal_liters"] = goal
        if plan is not None:
            self._uf_plan = plan
            self.window._last_uf_profile_written = None
            self._apply_uf_profile_from_state(log_forced=True)
        return True

    def _apply_uf_profile_from_state(self, log_forced: bool = False):
        phase = self.window.state.current_phase
        if phase not in (TreatmentPhase.PREPARING, TreatmentPhase.RUNNING, TreatmentPhase.PAUSED):
            self._uf_session_active = False
            self._uf_plan = None
            self._last_uf_elapsed_min = None
            return

        if not self.is_uf_profile_active():
            return

        if phase in (TreatmentPhase.RUNNING, TreatmentPhase.PAUSED):
            if not self._uf_session_active:
                self._uf_plan = None
                self.window._last_uf_profile_written = None
            self._uf_session_active = True
        else:
            self._uf_session_active = False

        elapsed_min = self._uf_elapsed_minutes()
        if self._last_uf_elapsed_min is not None and elapsed_min < self._last_uf_elapsed_min:
            self._uf_plan = None
            self.window._last_uf_profile_written = None
        self._last_uf_elapsed_min = elapsed_min
        removed, remaining = self.window.get_uf_recalculation_inputs()
        if remaining > 0 and self._uf_plan is not None:
            if abs(self._uf_plan.start_min + self._uf_plan.duration_min - elapsed_min - remaining) > 1e-6:
                try:
                    self._uf_plan = self._make_uf_plan(
                        self.window.uf_profile, self.window.current_values.get("uf_goal_liters", 0.0), self._uf_plan
                    )
                    self.window._last_uf_profile_written = None
                    self._uf_plan_error_reported = False
                except ValueError as exc:
                    if not self._uf_plan_error_reported:
                        logger.error("No se puede ajustar el perfil de UF: %s", exc)
                        self.window.show_ack_alert(str(exc))
                        self._uf_plan_error_reported = True
                    return
        if remaining > 0 and self._uf_plan is None:
            try:
                self._uf_plan = self._make_uf_plan(
                    self.window.uf_profile, self.window.current_values.get("uf_goal_liters", 0.0)
                )
                self._uf_plan_error_reported = False
            except ValueError as exc:
                if not self._uf_plan_error_reported:
                    logger.error("No se puede aplicar el perfil de UF: %s", exc)
                    self.window.show_ack_alert(str(exc))
                    self._uf_plan_error_reported = True
                return
        goal = float(self.window.current_values.get("uf_goal_liters", 0.0) or 0.0)
        target_l_h = 0.0 if remaining <= 0 or removed >= goal else self._uf_plan.rate(elapsed_min)

        target_l_h = round(float(target_l_h), 2)
        ml_min = min(convertir_litros_h_a_ml_min(target_l_h), UF_MAX_ML_POR_MINUTO)
        now = QDateTime.currentDateTime().toSecsSinceEpoch()

        def _write_uf_setpoint():
            self.window.current_values["ultraFilterPumpSpeed"] = target_l_h
            self.window._write_setpoint("ultraFilterPumpSpeed", ml_min)
            # Mismo hold-off de 3 s que el numpad manual, para no pelear con el echo serial.
            if hasattr(self.window.therapy_config_screen, "write_hold_off"):
                self.window.therapy_config_screen.write_hold_off["ultraFilterPumpSpeed"] = (
                    QDateTime.currentMSecsSinceEpoch() + 3000
                )

        changed = self.window._last_uf_profile_written is None or abs(target_l_h - self.window._last_uf_profile_written) >= 0.01
        due = (now - self.window._last_uf_profile_write_ts) >= 10
        if self.window._last_uf_profile_written is None or (
            changed and (due or target_l_h == 0.0 or self.window.uf_profile.profile_type == ProfileType.STEP)
        ):
            _write_uf_setpoint()
            self.window._last_uf_profile_target = target_l_h
            self.window._last_uf_profile_written = target_l_h
            self.window._last_uf_profile_write_ts = now

        if log_forced:
            logger.info(
                "Perfil UF aplicado: type=%s elapsed=%.2f target_Lh=%.2f",
                self.window.uf_profile.profile_type.value,
                elapsed_min,
                target_l_h,
            )

    def on_second(self):
        self._apply_conductivity_profile_from_state()
        self._apply_uf_profile_from_state()
