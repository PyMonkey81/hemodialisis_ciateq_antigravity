import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from unittest.mock import MagicMock, patch

from PySide6.QtWidgets import QApplication, QWidget

from gui.therapy.patient_config_screen import PatientConfigScreen


def _ensure_qapp():
    return QApplication.instance() or QApplication([])


def _make_screen(tmp_path, monkeypatch, initial_patients):
    _ensure_qapp()
    patients_file = tmp_path / "patients.json"
    monkeypatch.setattr(
        "gui.therapy.patient_config_screen.PATIENTS_CONFIG_FILE",
        patients_file,
    )
    parent = QWidget()
    parent.current_values = {}
    screen = PatientConfigScreen(parent=parent)
    screen.patients_db = dict(initial_patients)
    screen._refresh_patient_list()
    screen.show_warning_message = MagicMock()
    screen._save_patients_to_file = MagicMock()
    return screen, patients_file


def test_new_patient_assigns_next_sequential_id_without_keyboard(tmp_path, monkeypatch):
    initial = {f"P00{i}": {"patient_id": f"P00{i}", "patient_name": f"Pac {i}"} for i in range(1, 5)}
    screen, _ = _make_screen(tmp_path, monkeypatch, initial)

    with patch("gui.therapy.patient_config_screen.KeyboardDialog") as MockKbd:
        screen._open_new_patient_dialog()
        MockKbd.assert_not_called()

    assert "P005" in screen.patients_db
    assert screen.fields["patient_id"].text() == "P005"
    assert screen.patient_list.currentItem().text().startswith("P005")
    for i in range(1, 5):
        assert screen.patients_db[f"P00{i}"]["patient_name"] == f"Pac {i}"


def test_new_patient_uses_smallest_free_gap(tmp_path, monkeypatch):
    initial = {
        "P001": {"patient_id": "P001", "patient_name": "Uno"},
        "P003": {"patient_id": "P003", "patient_name": "Tres"},
        "P004": {"patient_id": "P004", "patient_name": "Cuatro"},
    }
    screen, _ = _make_screen(tmp_path, monkeypatch, initial)

    screen._open_new_patient_dialog()

    assert "P002" in screen.patients_db
    assert screen.fields["patient_id"].text() == "P002"


def test_open_touch_input_ignores_patient_id(tmp_path, monkeypatch):
    screen, _ = _make_screen(tmp_path, monkeypatch, {})
    screen.fields["patient_id"].setText("P001")

    with patch("gui.therapy.patient_config_screen.KeyboardDialog") as MockKbd, patch(
        "gui.therapy.patient_config_screen.NumpadDialog"
    ) as MockNum:
        screen.open_touch_input("patient_id", screen.fields["patient_id"], mode="text")
        MockKbd.assert_not_called()
        MockNum.assert_not_called()

    assert screen.fields["patient_id"].text() == "P001"


def test_save_patient_rejects_invalid_id_format(tmp_path, monkeypatch):
    existing = {"LEGACY_1": {"patient_id": "LEGACY_1", "patient_name": "Existente"}}
    screen, _ = _make_screen(tmp_path, monkeypatch, existing)

    for bad_id in ("", "P1", "P0001", "A005", "p005", "LEGACY_1"):
        screen.show_warning_message.reset_mock()
        screen._save_patients_to_file.reset_mock()
        screen.fields["patient_id"].setText(bad_id)
        screen.fields["patient_name"].setText("Paciente Prueba")
        screen.fields["gender"].setCurrentIndex(1)

        screen._save_patient()

        screen.show_warning_message.assert_called_once_with(
            "El ID debe ser P y tres números, por ejemplo P005.", 2500
        )
        screen._save_patients_to_file.assert_not_called()
        assert screen.patients_db["LEGACY_1"]["patient_name"] == "Existente"
