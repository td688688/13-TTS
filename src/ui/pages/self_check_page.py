from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, 
                             QPushButton, QFrame, QScrollArea)
from PySide6.QtCore import Qt, Signal

class SelfCheckItem(QFrame):
    def __init__(self, data, parent=None):
        super().__init__(parent)
        self.data = data
        self.init_ui()

    def init_ui(self):
        self.setFrameShape(QFrame.StyledPanel)
        layout = QHBoxLayout(self)
        
        # Status icon/text
        status = self.data.get("status", "fail")
        icon = "✔" if status == "pass" else "⚠" if status == "warning" else "✘"
        color = '#00ff00' if status == 'pass' else '#ffaa00' if status == 'warning' else '#ff0000'
        
        icon_lbl = QLabel(icon)
        icon_lbl.setStyleSheet(f"color: {color}; font-size: 18px; font-weight: bold;")
        layout.addWidget(icon_lbl)
        
        # Name and message
        info_layout = QVBoxLayout()
        name_lbl = QLabel(self.data.get("name", "未知项"))
        name_lbl.setStyleSheet("font-weight: bold; font-size: 14px;")
        msg_lbl = QLabel(self.data.get("message", ""))
        msg_lbl.setStyleSheet("color: #aaaaaa;")
        info_layout.addWidget(name_lbl)
        info_layout.addWidget(msg_lbl)
        
        if status != "pass" and self.data.get("suggestion"):
            sug_lbl = QLabel(f"建议: {self.data['suggestion']}")
            sug_lbl.setStyleSheet("color: #ffaa00; font-size: 11px;")
            sug_lbl.setWordWrap(True)
            info_layout.addWidget(sug_lbl)
            
        layout.addLayout(info_layout)
        layout.addStretch()

class SelfCheckPage(QWidget):
    finished = Signal(bool) # True if all passed

    def __init__(self, parent=None):
        super().__init__(parent)
        self.init_ui()

    def init_ui(self):
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(50, 50, 50, 50)
        self.layout.setSpacing(20)

        title = QLabel("系统启动自检")
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("font-size: 28px; font-weight: bold; margin-bottom: 20px;")
        self.layout.addWidget(title)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll_content = QWidget()
        self.items_layout = QVBoxLayout(self.scroll_content)
        self.scroll.setWidget(self.scroll_content)
        self.layout.addWidget(self.scroll)

        self.btn_layout = QHBoxLayout()
        self.btn_retry = QPushButton("重新检查")
        self.btn_retry.setFixedWidth(120)
        self.btn_retry.setFixedHeight(40)
        
        self.btn_diagnostic = QPushButton("导出诊断包")
        self.btn_diagnostic.setFixedWidth(120)
        self.btn_diagnostic.setFixedHeight(40)

        self.btn_continue = QPushButton("进入应用")
        self.btn_continue.setFixedWidth(120)
        self.btn_continue.setFixedHeight(40)
        self.btn_continue.setEnabled(False)
        self.btn_continue.setStyleSheet("background-color: #0078d4; color: white;")

        self.btn_layout.addStretch()
        self.btn_layout.addWidget(self.btn_retry)
        self.btn_layout.addWidget(self.btn_diagnostic)
        self.btn_layout.addWidget(self.btn_continue)
        self.btn_layout.addStretch()
        
        self.layout.addLayout(self.btn_layout)

    def display_results(self, results):
        # Clear old items
        while self.items_layout.count():
            item = self.items_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        
        all_passed = True
        for res in results:
            if res["status"] == "fail":
                all_passed = False
            self.items_layout.addWidget(SelfCheckItem(res))
        
        self.items_layout.addStretch()
        self.btn_continue.setEnabled(all_passed)
        return all_passed
