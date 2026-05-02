from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QTextEdit, QPushButton
from PySide6.QtCore import Qt

class BottomBar(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.init_ui()

    def init_ui(self):
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(0)

        # Status Indicators
        self.status_widget = QWidget()
        status_layout = QHBoxLayout(self.status_widget)
        
        self.lbl_device = QLabel("推理设备: CPU")
        self.lbl_queue = QLabel("队列水位: 0")
        self.lbl_cache = QLabel("缓存占用: 0 MB / 1024 MB")
        
        status_layout.addWidget(self.lbl_device)
        status_layout.addStretch()
        status_layout.addWidget(self.lbl_queue)
        status_layout.addSpacing(20)
        status_layout.addWidget(self.lbl_cache)
        
        self.btn_toggle_log = QPushButton("日志面板 ▲")
        self.btn_toggle_log.setCheckable(True)
        self.btn_toggle_log.clicked.connect(self.toggle_log)
        status_layout.addWidget(self.btn_toggle_log)

        self.main_layout.addWidget(self.status_widget)

        # Log Area
        self.log_area = QTextEdit()
        self.log_area.setReadOnly(True)
        self.log_area.setVisible(False)
        self.log_area.setMaximumHeight(200)
        self.main_layout.addWidget(self.log_area)

        self.setStyleSheet("""
            BottomBar {
                border-top: 1px solid #3d3d3d;
                background-color: #1e1e1e;
            }
            QLabel {
                color: #cccccc;
                font-size: 11px;
            }
            QTextEdit {
                background-color: #000000;
                color: #00ff00;
                font-family: Consolas, monospace;
                font-size: 10px;
                border: none;
            }
        """)

    def toggle_log(self, checked):
        self.log_area.setVisible(checked)
        self.btn_toggle_log.setText("日志面板 ▼" if checked else "日志面板 ▲")

    def append_log(self, message, level):
        self.log_area.append(message)
        # Auto scroll to bottom
        self.log_area.verticalScrollBar().setValue(self.log_area.verticalScrollBar().maximum())

    def update_status(self, device=None, queue=None, cache=None):
        if device: self.lbl_device.setText(f"推理设备: {device}")
        if queue is not None: self.lbl_queue.setText(f"队列水位: {queue}")
        if cache is not None: self.lbl_cache.setText(f"缓存占用: {cache} MB / 1024 MB")
