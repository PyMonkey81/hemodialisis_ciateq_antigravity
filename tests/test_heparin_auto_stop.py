import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from types import SimpleNamespace
from unittest.mock import MagicMock

from core.heparin_auto_stop_grafcet import HeparinAutoStopGrafcet, HeparinAutoStopStep
from core.operator_messages import CATALOG
from core.state_manager import GemmaState, TreatmentPhase
from gui.therapy.heparin_coordinator import HeparinCoordinator


def _make_window(elapsed_s=1800):
    events = []
    window = SimpleNamespace(
        state=SimpleNamespace(current_phase=TreatmentPhase.RUNNING, current_gemma_state=GemmaState.F1),
        current_values={
            "heparineInfusionEnabled": 1.0,
            "heparineTherapyHours": 3.0,
            "heparineTherapyMinutes": 0.0,
            "heparineAutoStopHours": 0.0,
            "heparineAutoStopMinutes": 30.0,
        },
        treatment_controller=SimpleNamespace(get_elapsed_seconds=lambda: elapsed_s),
        _ack_dialog_open=False,
        _write_boolean_command=MagicMock(),
        show_catalog_message=lambda clave: events.append(clave),
    )
    return window, events


def test_heparin_auto_stop_grafcet_fires_once_and_resets_only_on_new_therapy_cycle():
    window, events = _make_window(elapsed_s=1800)
    coord = HeparinCoordinator(window)

    # Inicialmente en S0_INICIAL tras A1 -> F2 -> F1
    coord.grafcet.on_gemma_state_changed(GemmaState.A1)
    coord.grafcet.on_gemma_state_changed(GemmaState.F2)
    coord.grafcet.on_gemma_state_changed(GemmaState.F1)
    assert coord.grafcet.step == HeparinAutoStopStep.S0_INICIAL

    # Cruza el corte -> S1_HEPARINA_DETENIDA y ejecuta acción una sola vez
    coord._update_heparin_auto_stop_timer()
    assert coord.grafcet.step == HeparinAutoStopStep.S1_HEPARINA_DETENIDA
    assert events == ["HEP_PARO_AUTO"]
    window._write_boolean_command.assert_called_once_with("heparinePumpsStopButton", True)

    # Sigue en RUNNING con receptividad verdadera: no vuelve a disparar
    coord._update_heparin_auto_stop_timer()
    assert len(events) == 1
    assert window._write_boolean_command.call_count == 1

    # Pasa por pausa (A3), defecto (D1/D2/A5), paro (A4), espera (A1), preparación (F2)
    # y desmarca heparina: sigue en S1_HEPARINA_DETENIDA
    for gemma, phase in (
        (GemmaState.A3, TreatmentPhase.PAUSED),
        (GemmaState.F1, TreatmentPhase.RUNNING),
        (GemmaState.D1, TreatmentPhase.ERROR),
        (GemmaState.D2, TreatmentPhase.ERROR),
        (GemmaState.A5, TreatmentPhase.ERROR),
        (GemmaState.A3, TreatmentPhase.PAUSED),
        (GemmaState.A4, TreatmentPhase.IDLE),
        (GemmaState.A1, TreatmentPhase.IDLE),
        (GemmaState.F2, TreatmentPhase.PREPARING),
    ):
        window.state.current_gemma_state = gemma
        window.state.current_phase = phase
        coord.grafcet.on_gemma_state_changed(gemma)
        coord._update_heparin_auto_stop_timer()
        assert coord.grafcet.step == HeparinAutoStopStep.S1_HEPARINA_DETENIDA

    window.current_values["heparineInfusionEnabled"] = 0.0
    coord._update_heparin_auto_stop_timer()
    window.current_values["heparineInfusionEnabled"] = 1.0
    coord._update_heparin_auto_stop_timer()
    assert len(events) == 1

    # Nuevo ciclo de terapia (F2 -> F1): vuelve a S0_INICIAL y puede disparar una vez
    window.state.current_gemma_state = GemmaState.F1
    window.state.current_phase = TreatmentPhase.RUNNING
    coord.grafcet.on_gemma_state_changed(GemmaState.F1)
    assert coord.grafcet.step == HeparinAutoStopStep.S0_INICIAL

    coord._update_heparin_auto_stop_timer()
    assert coord.grafcet.step == HeparinAutoStopStep.S1_HEPARINA_DETENIDA
    assert len(events) == 2
    assert window._write_boolean_command.call_count == 2


def test_heparin_auto_stop_does_not_open_second_dialog_when_already_open():
    window, events = _make_window(elapsed_s=1800)
    window._ack_dialog_open = True
    coord = HeparinCoordinator(window)

    coord._update_heparin_auto_stop_timer()
    assert coord.grafcet.step == HeparinAutoStopStep.S1_HEPARINA_DETENIDA
    assert events == []
    assert CATALOG["HEP_PARO_AUTO"]["presentation"] == "ack_button"
    assert CATALOG["HEP_PARO_AUTO"]["sound"] == "beep_short"
