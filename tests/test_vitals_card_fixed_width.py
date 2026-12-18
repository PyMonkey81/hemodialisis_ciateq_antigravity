import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import QApplication, QSizePolicy, QWidget

from gui.therapy.dialysis_screenV2 import DialysisScreen


def _ensure_qapp():
    return QApplication.instance() or QApplication([])


def test_vitals_card_and_labels_keep_fixed_width_across_nibp_and_spo2_updates():
    app = _ensure_qapp()
    parent = QWidget()
    ds = DialysisScreen(parent=parent, values_dict={})
    ds.show()
    app.processEvents()

    assert ds.vitals_card.sizePolicy().horizontalPolicy() == QSizePolicy.Fixed
    assert ds.vitals_card.minimumWidth() == ds.vitals_card.maximumWidth()

    assert bool(ds.nibp_value.alignment() & Qt.AlignRight)
    assert bool(ds.hr_value.alignment() & Qt.AlignRight)
    assert bool(ds.spo2_value.alignment() & Qt.AlignRight)

    assert ds.nibp_value.width() >= QFontMetrics(ds.nibp_value.font()).horizontalAdvance("999 / 999")
    assert ds.hr_value.width() >= QFontMetrics(ds.hr_value.font()).horizontalAdvance("999")
    assert ds.spo2_value.width() >= QFontMetrics(ds.spo2_value.font()).horizontalAdvance("100 %")

    initial_width = ds.vitals_card.width()

    ds.update_nibp_measurement(136, 95, 110, 72)
    app.processEvents()
    assert ds.nibp_value.text() == "136 / 95"
    assert ds.vitals_card.width() == initial_width

    ds.update_nibp_measurement(-1, -1, -1, -1)
    app.processEvents()
    assert ds.nibp_value.text() == "-- / --"
    assert ds.vitals_card.width() == initial_width

    ds.spo2_status_label.setText("Sensor desconectado — texto suficientemente largo")
    app.processEvents()
    assert ds.vitals_card.width() == initial_width
