"""
Test module for UF profile linear interpolation fix.

Tests that linear/CUSTOM profiles interpolate correctly using real therapy duration,
not the frozen snapshot in the JSON profile.

Acceptance criteria:
- 180 min therapy, linear 1.5→0.5:
  - t=0 → out_Lh ≈ 1.50
  - t=90 → out_Lh ≈ 1.00 (arithmetic mean)
  - t=180 → out_Lh ≈ 0.50
  - Never flat at 0.5 from t=90
"""

import pytest
from types import SimpleNamespace
from unittest.mock import Mock, call

from core.state_manager import TreatmentPhase
from gui.therapy.profile_coordinator import ProfileCoordinator
from logic.calculos import UF_MAX_ML_POR_MINUTO, convertir_litros_h_a_ml_min
from logic.uf_profile import UFProfile, ProfileType, calculate_target_uf


class TestUFProfileLinearInterpolation:
    """Test suite for linear UF profile interpolation with real therapy duration."""

    def test_linear_profile_start_end_values(self):
        """Verify start and end values are returned correctly."""
        profile = UFProfile(
            enabled=True,
            profile_type=ProfileType.LINEAR,
            start_uf=1.5,
            end_uf=0.5,
            therapy_duration_min=180,
        )

        # At t=0, should return start value
        result_start = calculate_target_uf(profile, elapsed_min=0.0, therapy_duration_min=180)
        assert result_start is not None
        assert abs(result_start - 1.5) < 0.01, f"Expected ~1.50, got {result_start}"

        # At t=180, should return end value
        result_end = calculate_target_uf(profile, elapsed_min=180.0, therapy_duration_min=180)
        assert result_end is not None
        assert abs(result_end - 0.5) < 0.01, f"Expected ~0.50, got {result_end}"

    def test_linear_profile_midpoint(self):
        """Verify that at 50% of therapy, output is arithmetic mean."""
        profile = UFProfile(
            enabled=True,
            profile_type=ProfileType.LINEAR,
            start_uf=1.5,
            end_uf=0.5,
            therapy_duration_min=180,
        )

        # At t=90 (50% of 180), should be arithmetic mean: (1.5 + 0.5) / 2 = 1.0
        result_mid = calculate_target_uf(profile, elapsed_min=90.0, therapy_duration_min=180)
        assert result_mid is not None
        assert abs(result_mid - 1.0) < 0.01, f"Expected ~1.00 at 50%, got {result_mid}"

    def test_linear_profile_continuous_interpolation(self):
        """Verify continuous interpolation (not plateauing)."""
        profile = UFProfile(
            enabled=True,
            profile_type=ProfileType.LINEAR,
            start_uf=1.5,
            end_uf=0.5,
            therapy_duration_min=180,
        )

        # Test at several points: values should decrease monotonically
        times = [0.0, 30.0, 60.0, 90.0, 120.0, 150.0, 180.0]
        results = []
        for t in times:
            val = calculate_target_uf(profile, elapsed_min=t, therapy_duration_min=180)
            assert val is not None
            results.append(val)

        # Verify monotonic decrease (or stay same)
        for i in range(len(results) - 1):
            assert results[i] >= results[i + 1], \
                f"Values not decreasing: {results[i]} < {results[i + 1]} at times {times[i]}, {times[i + 1]}"

    def test_linear_profile_with_different_therapy_duration(self):
        """Verify correct behavior when real therapy duration != profile duration.

        This is the bug scenario: profile saved at 180 min, but therapy actually runs 240 min.
        """
        profile = UFProfile(
            enabled=True,
            profile_type=ProfileType.LINEAR,
            start_uf=1.5,
            end_uf=0.5,
            therapy_duration_min=180,  # Snapshot from JSON
        )

        # Real therapy is 240 min, pass it to the function
        therapy_duration_min = 240

        # At t=0, should still be start
        result_0 = calculate_target_uf(profile, elapsed_min=0.0, therapy_duration_min=therapy_duration_min)
        assert abs(result_0 - 1.5) < 0.01

        # At t=120 (50% of real 240 min), should be close to 1.0
        result_mid = calculate_target_uf(profile, elapsed_min=120.0, therapy_duration_min=therapy_duration_min)
        assert abs(result_mid - 1.0) < 0.01, f"Expected ~1.00 at 50% of 240min, got {result_mid}"

        # At t=180 (75% of real 240 min), should NOT be 0.5 yet
        result_75 = calculate_target_uf(profile, elapsed_min=180.0, therapy_duration_min=therapy_duration_min)
        expected_75 = 1.5 + (0.5 - 1.5) * 0.75  # = 1.5 - 0.75 = 0.75
        assert abs(result_75 - expected_75) < 0.01, \
            f"At 75%, expected ~{expected_75}, got {result_75}"

        # At t=240, should be 0.5
        result_end = calculate_target_uf(profile, elapsed_min=240.0, therapy_duration_min=therapy_duration_min)
        assert abs(result_end - 0.5) < 0.01

    def test_linear_profile_without_therapy_duration_param(self):
        """Verify fallback to profile.therapy_duration_min when not provided."""
        profile = UFProfile(
            enabled=True,
            profile_type=ProfileType.LINEAR,
            start_uf=1.5,
            end_uf=0.5,
            therapy_duration_min=180,
        )

        # Call without therapy_duration_min parameter (None)
        result = calculate_target_uf(profile, elapsed_min=90.0)
        # Should use profile.therapy_duration_min (180) and return 1.0
        assert abs(result - 1.0) < 0.01

    def test_exponential_profile_with_real_therapy_duration(self):
        """Verify CUSTOM (exponential) profile also uses real therapy duration."""
        profile = UFProfile(
            enabled=True,
            profile_type=ProfileType.CUSTOM,
            start_uf=1.5,
            end_uf=0.5,
            therapy_duration_min=180,
        )

        # With real 240 min therapy
        result_0 = calculate_target_uf(profile, elapsed_min=0.0, therapy_duration_min=240)
        assert abs(result_0 - 1.5) < 0.01

        result_240 = calculate_target_uf(profile, elapsed_min=240.0, therapy_duration_min=240)
        assert abs(result_240 - 0.5) < 0.01

        # At 50%, should be somewhere close to middle (exponential, not linear)
        result_mid = calculate_target_uf(profile, elapsed_min=120.0, therapy_duration_min=240)
        assert 0.5 < result_mid < 1.5  # Should be in valid range

    def test_step_profile_unaffected(self):
        """Verify STEP profile is not affected by therapy_duration_min parameter."""
        profile = UFProfile(
            enabled=True,
            profile_type=ProfileType.STEP,
            step_high=1.5,
            step_low=0.5,
            therapy_duration_min=180,
            points=[1.5, 0.5, 1.5, 0.5, 1.5, 0.5],
        )

        # STEP should return None (step index is handled separately in appMainHemodialysis)
        result = calculate_target_uf(profile, elapsed_min=90.0, therapy_duration_min=240)
        # STEP profile calculation requires step_index_by_seconds, not calculate_target_uf
        # For now, just verify no exception is raised
        assert result is None or isinstance(result, (int, float))

    def test_disabled_profile_returns_none(self):
        """Verify disabled profiles return None."""
        profile = UFProfile(
            enabled=False,
            profile_type=ProfileType.LINEAR,
            start_uf=1.5,
            end_uf=0.5,
        )

        result = calculate_target_uf(profile, elapsed_min=90.0, therapy_duration_min=180)
        assert result is None

    def test_none_profile_type_returns_none(self):
        """Verify NONE profile type returns None."""
        profile = UFProfile(
            enabled=True,
            profile_type=ProfileType.NONE,
            start_uf=1.5,
            end_uf=0.5,
        )

        result = calculate_target_uf(profile, elapsed_min=90.0, therapy_duration_min=180)
        assert result is None


@pytest.mark.parametrize("kind", [ProfileType.LINEAR, ProfileType.CUSTOM, ProfileType.STEP])
def test_scaled_profile_area_and_remaining_shape(kind):
    from logic.uf_profile import scale_uf_profile

    profile = UFProfile(
        enabled=True, profile_type=kind, start_uf=1.5, end_uf=0.5,
        points=[1.5, 0.5, 1.5, 0.5, 1.5, 0.5],
    )
    plan = scale_uf_profile(profile, 60, 120, 60, 2.5)
    samples = 12000
    area = sum(plan.rate(60 + (i + 0.5) * 120 / samples) for i in range(samples)) * 2 / samples
    assert area == pytest.approx(2.5, abs=1e-5)
    revised = scale_uf_profile(profile, plan.start_min, plan.duration_min, 90, 3.0)
    area = sum(revised.rate(90 + (i + 0.5) * 90 / samples) for i in range(samples)) * 1.5 / samples
    assert area == pytest.approx(3.0, abs=1e-5)
    assert revised.rate(90) / plan.rate(90) == pytest.approx(revised.scale / plan.scale)


def test_scaled_profile_rejects_peak_over_four_and_zero_shape():
    from logic.uf_profile import scale_uf_profile

    profile = UFProfile(enabled=True, profile_type=ProfileType.LINEAR, start_uf=2, end_uf=0)
    with pytest.raises(ValueError, match="4.00"):
        scale_uf_profile(profile, 0, 60, 0, 2.1)
    profile.start_uf = 0
    with pytest.raises(ValueError, match="forma"):
        scale_uf_profile(profile, 0, 60, 0, 1)


def test_uf_profile_activation_rescale_and_sixty_minute_lock(monkeypatch):
    elapsed = [60.0]
    removed = [0.5]
    window = SimpleNamespace(
        state=SimpleNamespace(current_phase=TreatmentPhase.RUNNING),
        treatment_controller=SimpleNamespace(get_elapsed_seconds=lambda: elapsed[0] * 60),
        current_values={"uf_goal_liters": 3.0, "ultraFilterPumpSpeed": 1.0},
        get_therapy_duration_minutes=lambda: 180,
        get_remaining_therapy_minutes=lambda: 180 - elapsed[0],
        get_uf_recalculation_inputs=lambda: (removed[0], 180 - elapsed[0]),
        uf_profile=UFProfile(),
        therapy_config_screen=SimpleNamespace(write_hold_off={}),
        _write_setpoint=Mock(),
        show_ack_alert=Mock(),
        show_success_message=Mock(),
        show_info_message=Mock(),
        show_warning_message=Mock(),
    )
    monkeypatch.setattr("gui.therapy.profile_coordinator.save_uf_profile", lambda profile: True)
    coordinator = ProfileCoordinator(window)
    profile = UFProfile(enabled=True, profile_type=ProfileType.LINEAR, start_uf=1.5, end_uf=0.5)
    assert coordinator.set_uf_profile(profile, show_message=True)
    assert window.current_values["uf_goal_liters"] == 3.0
    assert window.current_values["ultraFilterPumpSpeed"] == pytest.approx(1.88)
    assert window._write_setpoint.call_args == call("ultraFilterPumpSpeed", convertir_litros_h_a_ml_min(1.88))
    origin = coordinator._uf_plan.start_min

    elapsed[0] = 75
    window._last_uf_profile_write_ts = 0
    coordinator._apply_uf_profile_from_state()
    assert window.current_values["uf_goal_liters"] == 3.0
    assert window.current_values["ultraFilterPumpSpeed"] == pytest.approx(1.72)

    elapsed[0] = 90
    removed[0] = 1.0
    assert coordinator.set_uf_goal(4.0, show_message=True)
    assert window.current_values["uf_goal_liters"] == 4.0
    assert coordinator._uf_plan.start_min == origin
    assert window.current_values["ultraFilterPumpSpeed"] == pytest.approx(2.86)

    before_writes = window._write_setpoint.call_count
    assert not coordinator.set_uf_goal(9.0, show_message=True)
    assert window.current_values["uf_goal_liters"] == 4.0
    assert window._write_setpoint.call_count == before_writes
    assert "4.00" in window.show_ack_alert.call_args.args[0]

    removed[0] = 4.0
    window._last_uf_profile_write_ts = 0
    coordinator._apply_uf_profile_from_state()
    assert window.current_values["uf_goal_liters"] == 4.0
    assert window.current_values["ultraFilterPumpSpeed"] == 0.0

    elapsed[0] = 120
    assert coordinator.can_configure_uf_profile()[0]
    elapsed[0] = 121
    assert not coordinator.set_uf_goal(3.0, show_message=True)
    assert not coordinator.disable_uf_profile(show_message=True)
    assert not coordinator.set_uf_profile(profile, show_message=True)
    assert window.current_values["uf_goal_liters"] == 4.0
    assert window.uf_profile.enabled
    assert "60 minutos" in window.show_ack_alert.call_args.args[0]


def test_profile_output_caps_firmware_rate_without_rounding_above_limit(monkeypatch):
    window = SimpleNamespace(
        state=SimpleNamespace(current_phase=TreatmentPhase.RUNNING),
        treatment_controller=SimpleNamespace(get_elapsed_seconds=lambda: 0),
        current_values={"uf_goal_liters": 4.0},
        get_therapy_duration_minutes=lambda: 60,
        get_remaining_therapy_minutes=lambda: 60,
        get_uf_recalculation_inputs=lambda: (0.0, 60.0),
        uf_profile=UFProfile(),
        therapy_config_screen=SimpleNamespace(write_hold_off={}),
        _write_setpoint=Mock(),
        show_ack_alert=Mock(),
    )
    monkeypatch.setattr("gui.therapy.profile_coordinator.save_uf_profile", lambda profile: True)
    coordinator = ProfileCoordinator(window)
    assert coordinator.set_uf_profile(UFProfile(
        enabled=True, profile_type=ProfileType.LINEAR, start_uf=1.0, end_uf=1.0
    ))
    assert window.current_values["ultraFilterPumpSpeed"] == 4.0
    assert window._write_setpoint.call_args.args[1] <= UF_MAX_ML_POR_MINUTO


def test_uf_screen_keeps_goal_and_rescales_with_pulse_volume(monkeypatch):
    from PySide6.QtWidgets import QApplication, QWidget
    from gui.therapy.dialysis_screenV2 import DialysisScreen
    from logic.uf_volume import litros_removidos

    app = QApplication.instance() or QApplication([])
    parent = QWidget()
    elapsed = [60.0]
    parent.state = SimpleNamespace(current_phase=TreatmentPhase.RUNNING)
    parent.treatment_controller = SimpleNamespace(get_elapsed_seconds=lambda: elapsed[0] * 60)
    parent.current_values = {
        "uf_goal_liters": 3.0, "ultraFilterPumpSpeed": 1.0, "ultraFilterCycleCount": 531,
    }
    parent.get_therapy_duration_minutes = lambda: 180
    parent.get_remaining_therapy_minutes = lambda: 180 - elapsed[0]
    parent.get_uf_recalculation_inputs = lambda: (
        litros_removidos(parent.current_values["ultraFilterCycleCount"]), 180 - elapsed[0]
    )
    parent.uf_profile = UFProfile()
    parent.therapy_config_screen = SimpleNamespace(write_hold_off={})
    parent._write_setpoint = Mock()
    parent.show_ack_alert = Mock()
    parent.show_warning_message = Mock()
    parent.show_info_message = Mock()
    coordinator = ProfileCoordinator(parent)
    parent.is_uf_profile_active = coordinator.is_uf_profile_active
    parent.set_uf_goal = coordinator.set_uf_goal
    parent.prepare_uf_manual_rate = coordinator.prepare_uf_manual_rate
    monkeypatch.setattr("gui.therapy.profile_coordinator.save_uf_profile", lambda profile: True)
    screen = DialysisScreen(parent, values_dict=parent.current_values)
    parent.dialysis_screen = screen
    screen.request_setpoint_change.connect(parent._write_setpoint)
    assert coordinator.set_uf_profile(UFProfile(
        enabled=True, profile_type=ProfileType.LINEAR, start_uf=1.5, end_uf=0.5
    ))
    screen.update_values(parent.current_values)
    assert screen.uf_goal_val.text() == "3.00"
    assert screen.uf_rate_val.text() == "1.88 L/hora"

    class Numpad:
        value = 4.0
        def __init__(self, *args, **kwargs):
            pass
        def exec(self):
            return True
        def get_value(self):
            return self.value

    monkeypatch.setattr("gui.therapy.dialysis_screenV2.NumpadDialog", Numpad)
    elapsed[0] = 90
    parent.current_values["ultraFilterCycleCount"] = 1062
    screen._open_uf_goal_numpad()
    assert screen.uf_goal_val.text() == "4.00"
    assert screen.uf_rate_val.text() == "2.86 L/hora"
    assert coordinator._uf_plan.start_min == 60
    elapsed[0] = 121
    Numpad.value = 3.0
    screen._open_uf_goal_numpad()
    assert parent.current_values["uf_goal_liters"] == 4.0
    parent.show_ack_alert.assert_called()
    before_writes = parent._write_setpoint.call_count
    Numpad.value = 1.5
    screen._open_uf_rate_numpad()
    assert coordinator.is_uf_profile_active()
    assert parent.current_values["uf_goal_liters"] == 4.0
    assert parent._write_setpoint.call_count == before_writes
    elapsed[0] = 90
    monkeypatch.setattr("gui.therapy.profile_coordinator.save_uf_profile", lambda profile: False)
    screen._open_uf_rate_numpad()
    assert coordinator.is_uf_profile_active()
    assert parent.current_values["uf_goal_liters"] == 4.0
    assert parent._write_setpoint.call_count == before_writes
    monkeypatch.setattr("gui.therapy.profile_coordinator.save_uf_profile", lambda profile: True)
    screen._open_uf_rate_numpad()
    assert parent.current_values["uf_goal_liters"] == 3.25
    assert screen.uf_goal_val.text() == "3.25"
    assert screen.uf_rate_val.text() == "1.50 L/hora"
    assert parent.current_values["ultraFilterPumpSpeed"] == 1.5
    assert not coordinator.is_uf_profile_active()
    assert parent._write_setpoint.call_args == call("ultraFilterPumpSpeed", 25.0)
    assert parent._write_setpoint.call_count == before_writes + 1
    Numpad.value = 1.0
    screen._open_uf_rate_numpad()
    assert parent.current_values["uf_goal_liters"] == 2.5
    assert parent.current_values["ultraFilterPumpSpeed"] == 1.0
    assert parent._write_setpoint.call_args == call("ultraFilterPumpSpeed", 16.7)
    assert app is not None


@pytest.mark.parametrize("kind", ["goal", "rate"])
@pytest.mark.parametrize("value, accepted", [(3.5, True), (4.0, True), (4.001, False)])
def test_manual_uf_screen_enforces_four_liters_per_hour(monkeypatch, kind, value, accepted):
    from PySide6.QtWidgets import QApplication, QWidget
    from gui.therapy.dialysis_screenV2 import DialysisScreen

    app = QApplication.instance() or QApplication([])
    parent = QWidget()
    parent.current_values = {"uf_goal_liters": 1.0, "ultraFilterPumpSpeed": 1.0}
    parent.get_uf_recalculation_inputs = lambda: (0.0, 60.0)
    parent.show_ack_alert = Mock()
    screen = DialysisScreen(parent, values_dict=parent.current_values)
    written = Mock()
    screen.request_setpoint_change.connect(written)
    dialog = Mock()
    dialog.exec.return_value = True
    dialog.get_value.return_value = value
    monkeypatch.setattr("gui.therapy.dialysis_screenV2.NumpadDialog", lambda *a, **k: dialog)

    if kind == "goal":
        screen._open_uf_goal_numpad()
    else:
        screen._open_uf_rate_numpad()
    if accepted:
        assert parent.current_values["ultraFilterPumpSpeed"] == pytest.approx(value)
        assert written.call_args.args[1] <= UF_MAX_ML_POR_MINUTO
    else:
        assert parent.current_values["uf_goal_liters"] == 1.0
        assert parent.current_values["ultraFilterPumpSpeed"] == 1.0
        written.assert_not_called()
        assert "4.00" in parent.show_ack_alert.call_args.args[0]
    assert app is not None


@pytest.mark.parametrize("goal, accepted", [(3.5, True), (4.0, True), (4.001, False)])
def test_recalculate_manual_uf_enforces_four_liters(goal, accepted):
    from gui.appMainHemodialysis import HemodialysisHMI

    window = SimpleNamespace(
        state=SimpleNamespace(current_gemma_state=None),
        is_uf_profile_active=lambda: False,
        current_values={"uf_goal_liters": goal, "ultraFilterPumpSpeed": 1.0},
        get_uf_recalculation_inputs=lambda: (0.0, 60.0),
        _write_setpoint=Mock(),
        show_ack_alert=Mock(),
    )
    assert HemodialysisHMI.recalculate_and_write_uf_rate(window) is accepted
    if accepted:
        assert window.current_values["ultraFilterPumpSpeed"] == pytest.approx(goal)
        assert window._write_setpoint.call_args.args[1] <= UF_MAX_ML_POR_MINUTO
    else:
        assert window.current_values["ultraFilterPumpSpeed"] == 1.0
        window._write_setpoint.assert_not_called()
        assert "4.00" in window.show_ack_alert.call_args.args[0]


def test_therapy_config_manual_rate_disables_profile_and_honors_lock(monkeypatch):
    from PySide6.QtWidgets import QApplication, QWidget
    from gui.therapy.therapy_config_screenV2 import TherapyConfigScreen

    app = QApplication.instance() or QApplication([])
    parent = QWidget()
    elapsed = [90.0]
    parent.state = SimpleNamespace(current_phase=TreatmentPhase.RUNNING)
    parent.current_values = {"uf_goal_liters": 3.25, "ultraFilterPumpSpeed": 1.0}
    parent.treatment_controller = SimpleNamespace(get_elapsed_seconds=lambda: elapsed[0] * 60)
    parent.get_therapy_duration_minutes = lambda: 180
    parent.get_remaining_therapy_minutes = lambda: 180 - elapsed[0]
    parent.get_uf_recalculation_inputs = lambda: (1.0, 180 - elapsed[0])
    parent.uf_profile = UFProfile()
    parent._write_setpoint = Mock()
    parent.show_ack_alert = Mock()
    parent.show_warning_message = Mock()
    parent.show_info_message = Mock()
    screen = TherapyConfigScreen(parent=parent, values_dict=parent.current_values)
    parent.therapy_config_screen = screen
    coordinator = ProfileCoordinator(parent)
    parent.prepare_uf_manual_rate = coordinator.prepare_uf_manual_rate
    monkeypatch.setattr("gui.therapy.profile_coordinator.save_uf_profile", lambda profile: True)
    assert coordinator.set_uf_profile(UFProfile(
        enabled=True, profile_type=ProfileType.LINEAR, start_uf=1.0, end_uf=1.0
    ))
    written = Mock()
    screen.request_setpoint_change.connect(written)
    dialog = Mock()
    dialog.exec.return_value = True
    dialog.get_value.return_value = "1.5"
    monkeypatch.setattr("gui.therapy.therapy_config_screenV2.NumpadDialog", lambda *a, **k: dialog)

    elapsed[0] = 121
    screen._handle_uf_flow_input()
    assert coordinator.is_uf_profile_active()
    assert parent.current_values["uf_goal_liters"] == 3.25
    written.assert_not_called()

    elapsed[0] = 90
    screen._handle_uf_flow_input()
    assert not coordinator.is_uf_profile_active()
    assert parent.current_values["uf_goal_liters"] == 3.25
    assert parent.current_values["ultraFilterPumpSpeed"] == 1.5
    written.assert_called_once_with("ultraFilterPumpSpeed", 25.0)
    assert app is not None


def test_patient_selection_derives_goal_from_weights_and_respects_rejection():
    from gui.therapy.patient_config_screen import PatientConfigScreen

    parent = SimpleNamespace(set_uf_goal=Mock(return_value=False))
    screen = SimpleNamespace(
        parent_window=parent,
        patients_db={"P": {
            "patient_pre_weight_kg": 72.0,
            "patient_dry_weight_kg": 68.0,
            "uf_goal_liters": 9.0,
        }},
        current_values={"uf_goal_liters": 3.0},
        _populate_form=Mock(),
        _set_form_editable=Mock(),
        btn_delete=Mock(),
        btn_save=Mock(),
    )
    item = SimpleNamespace(text=lambda: "P - paciente")
    PatientConfigScreen._load_selected_patient(screen, item)
    parent.set_uf_goal.assert_called_once_with(4.0, show_message=True)
    screen._populate_form.assert_not_called()
    assert screen.current_values["uf_goal_liters"] == 3.0


class TestConductivityProfileLinearInterpolation:
    """Test suite for linear conductivity profile interpolation with real therapy duration."""

    def test_conductivity_linear_interpolation(self):
        """Verify conductivity linear profile works with real therapy duration."""
        from logic.conductivity_profile import ConductivityProfile, calculate_target_conductivity

        profile = ConductivityProfile(
            enabled=True,
            profile_type=ProfileType.LINEAR,
            start_conductivity=14.0,
            end_conductivity=12.0,
            therapy_duration_min=180,
        )

        # At 50%, should be arithmetic mean
        result = calculate_target_conductivity(profile, elapsed_min=90.0, therapy_duration_min=180)
        assert result is not None
        assert abs(result - 13.0) < 0.01

        # With different real duration (240 min)
        result_real = calculate_target_conductivity(profile, elapsed_min=120.0, therapy_duration_min=240)
        assert abs(result_real - 13.0) < 0.01  # At 50% of real duration

    def test_conductivity_without_therapy_duration_param(self):
        """Verify fallback to profile.therapy_duration_min for conductivity."""
        from logic.conductivity_profile import ConductivityProfile, calculate_target_conductivity

        profile = ConductivityProfile(
            enabled=True,
            profile_type=ProfileType.LINEAR,
            start_conductivity=14.0,
            end_conductivity=12.0,
            therapy_duration_min=180,
        )

        # Without parameter, should use profile.therapy_duration_min
        result = calculate_target_conductivity(profile, elapsed_min=90.0)
        assert abs(result - 13.0) < 0.01


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
