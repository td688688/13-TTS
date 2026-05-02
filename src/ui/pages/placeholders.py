from PySide6.QtWidgets import (QWidget, QVBoxLayout, QLabel, QPushButton, QHBoxLayout, 
                             QTextEdit, QComboBox, QMessageBox, QListWidget, QListWidgetItem,
                             QLineEdit, QDialog, QFormLayout)
from PySide6.QtCore import Signal, Qt

class BasePage(QWidget):
    def __init__(self, title, parent=None):
        super().__init__(parent)
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(20, 20, 20, 20)
        lbl = QLabel(title)
        lbl.setStyleSheet("font-size: 24px; font-weight: bold;")
        self.layout.addWidget(lbl)

class PlayPage(BasePage):
    def __init__(self, parent=None):
        super().__init__("播放 (TTS + 播放控制)", parent)
        
        self.layout.addSpacing(10)
        
        # Voice Selection Row
        voice_row = QHBoxLayout()
        voice_row.addWidget(QLabel("选择音色:"))
        self.combo_voices = QComboBox()
        self.combo_voices.setMinimumWidth(200)
        voice_row.addWidget(self.combo_voices)
        voice_row.addStretch()
        self.layout.addLayout(voice_row)

        self.layout.addSpacing(10)
        self.layout.addWidget(QLabel("文本输入:"))
        
        self.text_edit = QTextEdit()
        self.text_edit.setPlaceholderText("在此输入要转语音的文本...")
        self.text_edit.setText("欢迎使用AI语音直播助手。这是一个离线TTS测试。")
        self.layout.addWidget(self.text_edit)
        
        btn_layout = QHBoxLayout()
        self.btn_play = QPushButton("播放")
        self.btn_play.setFixedHeight(40)
        self.btn_play.setStyleSheet("background-color: #2e7d32; color: white; font-weight: bold;")
        
        self.btn_stop = QPushButton("停止")
        self.btn_stop.setFixedHeight(40)
        self.btn_stop.setStyleSheet("background-color: #c62828; color: white; font-weight: bold;")
        
        btn_layout.addWidget(self.btn_play)
        btn_layout.addWidget(self.btn_stop)
        self.layout.addLayout(btn_layout)
        
        self.status_label = QLabel("就绪")
        self.status_label.setStyleSheet("color: #aaaaaa;")
        self.layout.addWidget(self.status_label)

        self.layout.addSpacing(10)
        mode_layout = QHBoxLayout()
        mode_layout.addWidget(QLabel("生成模式:"))
        self.combo_mode = QComboBox()
        self.combo_mode.addItem("实时优先 (Low Latency)", "realtime_prefer")
        self.combo_mode.addItem("预生成优先 (Stable)", "pregen_prefer")
        mode_layout.addWidget(self.combo_mode)
        mode_layout.addStretch()
        self.layout.addLayout(mode_layout)
        
        self.layout.addStretch()

class VoiceLibraryPage(BasePage):
    def __init__(self, parent=None):
        super().__init__("音色库", parent)
        self.layout.addSpacing(10)
        
        self.layout.addWidget(QLabel("已保存的音色:"))
        
        self.list_voices = QListWidget()
        self.list_voices.setStyleSheet("""
            QListWidget {
                background-color: #1e1e1e;
                border: 1px solid #333333;
                border-radius: 5px;
                padding: 5px;
            }
            QListWidget::item {
                padding: 10px;
                border-bottom: 1px solid #2a2a2a;
            }
            QListWidget::item:selected {
                background-color: #333333;
                color: #4CAF50;
            }
        """)
        self.layout.addWidget(self.list_voices)
        
        btn_layout = QHBoxLayout()
        self.btn_clone = QPushButton("新建音色克隆")
        self.btn_clone.setStyleSheet("background-color: #1976d2; color: white; font-weight: bold;")
        self.btn_rename = QPushButton("重命名")
        self.btn_delete = QPushButton("删除")
        self.btn_delete.setStyleSheet("color: #ff5555;")
        
        btn_layout.addWidget(self.btn_clone)
        btn_layout.addWidget(self.btn_rename)
        btn_layout.addWidget(self.btn_delete)
        self.layout.addLayout(btn_layout)
        
        self.layout.addStretch()

class CloneDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("音色克隆向导")
        self.setFixedWidth(450)
        
        layout = QVBoxLayout(self)
        form = QFormLayout()
        
        self.edit_name = QLineEdit()
        self.edit_name.setPlaceholderText("例如: 我的克隆音色")
        form.addRow("音色名称:", self.edit_name)
        
        self.edit_prompt = QLineEdit()
        self.edit_prompt.setPlaceholderText("参考音频中说话的内容")
        form.addRow("参考文本:", self.edit_prompt)
        
        file_layout = QHBoxLayout()
        self.edit_file = QLineEdit()
        self.edit_file.setReadOnly(True)
        self.btn_browse = QPushButton("浏览...")
        file_layout.addWidget(self.edit_file)
        file_layout.addWidget(self.btn_browse)
        form.addRow("参考音频 (3-5s):", file_layout)
        
        layout.addLayout(form)
        
        hint = QLabel("提示: 请选择 3-5 秒左右的清晰音频片段。")
        hint.setStyleSheet("color: #aaaaaa; font-size: 11px;")
        layout.addWidget(hint)
        
        layout.addSpacing(10)
        
        btns = QHBoxLayout()
        self.btn_ok = QPushButton("生成音色")
        self.btn_ok.setStyleSheet("background-color: #2e7d32; color: white; font-weight: bold;")
        self.btn_cancel = QPushButton("取消")
        btns.addWidget(self.btn_ok)
        btns.addWidget(self.btn_cancel)
        layout.addLayout(btns)
        
        # Connections (UI only)
        self.btn_cancel.clicked.connect(self.reject)
        self.btn_browse.clicked.connect(self.on_browse)
        self.btn_ok.clicked.connect(self.on_submit)
        
    def on_browse(self):
        from PySide6.QtWidgets import QFileDialog
        file_path, _ = QFileDialog.getOpenFileName(self, "选择参考音频", "", "WAV Files (*.wav)")
        if file_path:
            self.edit_file.setText(file_path)
            
    def on_submit(self):
        if not self.edit_name.text().strip():
            QMessageBox.warning(self, "警告", "请输入音色名称。")
            return
        if not self.edit_file.text().strip():
            QMessageBox.warning(self, "警告", "请选择参考音频文件。")
            return
        self.accept()
        
    def get_data(self):
        return {
            "name": self.edit_name.text().strip(),
            "prompt": self.edit_prompt.text().strip(),
            "file_path": self.edit_file.text().strip()
        }

class HarnessPage(BasePage):
    def __init__(self, parent=None):
        super().__init__("验收工装", parent)
        self.layout.addSpacing(10)
        
        self.layout.addWidget(QLabel("选择测试跑道 (Runway Suite):"))
        
        self.combo_suites = QComboBox()
        self.combo_suites.setFixedHeight(35)
        self.layout.addWidget(self.combo_suites)
        
        self.suite_desc = QLabel("")
        self.suite_desc.setWordWrap(True)
        self.suite_desc.setStyleSheet("color: #aaaaaa; font-style: italic;")
        self.layout.addWidget(self.suite_desc)
        
        self.layout.addSpacing(10)
        
        btn_layout = QHBoxLayout()
        self.btn_run = QPushButton("启动跑道")
        self.btn_run.setFixedHeight(40)
        self.btn_run.setStyleSheet("background-color: #1976d2; color: white; font-weight: bold;")
        
        self.btn_export_run = QPushButton("导出本次结果")
        self.btn_export_run.setFixedHeight(40)
        self.btn_export_run.setEnabled(False)
        
        btn_layout.addWidget(self.btn_run)
        btn_layout.addWidget(self.btn_export_run)
        self.layout.addLayout(btn_layout)
        
        self.layout.addSpacing(20)
        
        status_lbl = QLabel("运行状态")
        status_lbl.setStyleSheet("font-size: 18px; font-weight: bold; color: #aaaaaa;")
        self.layout.addWidget(status_lbl)
        
        self.run_status = QTextEdit()
        self.run_status.setReadOnly(True)
        self.run_status.setStyleSheet("background-color: #000000; color: #00ff00; font-family: Consolas;")
        self.layout.addWidget(self.run_status)
        
        self.layout.addStretch()

class SettingsPage(BasePage):
    def __init__(self, parent=None):
        super().__init__("设置", parent)
        
        self.layout.addSpacing(20)
        
        # Audio Device Section
        audio_lbl = QLabel("音频输出设备")
        audio_lbl.setStyleSheet("font-size: 18px; font-weight: bold; color: #aaaaaa;")
        self.layout.addWidget(audio_lbl)
        
        self.combo_devices = QComboBox()
        self.combo_devices.setFixedHeight(30)
        self.layout.addWidget(self.combo_devices)
        
        self.layout.addSpacing(20)
        
        # Diagnostic Section
        diag_layout = QHBoxLayout()
        diag_lbl = QLabel("诊断与支持")
        diag_lbl.setStyleSheet("font-size: 18px; font-weight: bold; color: #aaaaaa;")
        diag_layout.addWidget(diag_lbl)
        diag_layout.addStretch()
        self.layout.addLayout(diag_layout)
        
        self.btn_diagnostic = QPushButton("导出诊断包")
        self.btn_diagnostic.setFixedWidth(150)
        self.btn_diagnostic.setFixedHeight(40)
        self.layout.addWidget(self.btn_diagnostic)
        
        self.layout.addStretch()
