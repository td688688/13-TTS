from PySide6.QtWidgets import QWidget, QVBoxLayout, QPushButton, QButtonGroup
from PySide6.QtCore import Signal

class Sidebar(QWidget):
    page_changed = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(5, 5, 5, 5)
        layout.setSpacing(10)

        self.button_group = QButtonGroup(self)
        
        buttons = [
            ("播放", 0),
            ("音色库", 1),
            ("验收工装", 2),
            ("设置", 3)
        ]

        for text, index in buttons:
            btn = QPushButton(text)
            btn.setCheckable(True)
            if index == 0:
                btn.setChecked(True)
            layout.addWidget(btn)
            self.button_group.addButton(btn, index)

        self.button_group.idClicked.connect(self.page_changed.emit)
        layout.addStretch()
        
        self.setFixedWidth(120)
        self.setStyleSheet("""
            QPushButton {
                padding: 10px;
                text-align: left;
                border: none;
                border-radius: 5px;
            }
            QPushButton:checked {
                background-color: #3d3d3d;
                color: white;
                font-weight: bold;
            }
            QPushButton:hover:!checked {
                background-color: #2d2d2d;
            }
        """)
