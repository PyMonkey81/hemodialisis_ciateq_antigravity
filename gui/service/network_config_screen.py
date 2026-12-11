#gui/service/network_config_screen.py

from PySide6.QtWidgets import *
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
import logging
logger = logging.getLogger(__name__)


class NetworkConfigScreen(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.parent_window = parent
        self.values = parent.current_values if parent else {}

        self.setFixedSize(1536,726)
        self.setStyleSheet("background: #0f172a;")

        self.setup_ui()
    
    def setup_ui(self):
        layout = QGridLayout(self)
        layout.setContentsMargins(50, 50, 50, 50)
        layout.setSpacing(20)

        titulo = QLabel("Configuración de red")
        titulo.setStyleSheet("color: #ffffff; font-size: 18px; font-weight: bold;")
        titulo.setAlignment(Qt.AlignCenter)
        layout.addWidget(titulo, 0, 0, 1, 4)

        close_row = QHBoxLayout()
        close_row.addStretch()
        self.btn_close = QPushButton("Cerrar")
        self.btn_close.setFixedSize(180, 52)
        if self.parent_window and hasattr(self.parent_window, "show_options_screen"):
            self.btn_close.clicked.connect(self.parent_window.show_options_screen)
        close_row.addWidget(self.btn_close)
        layout.addLayout(close_row, 1, 0, 1, 4)