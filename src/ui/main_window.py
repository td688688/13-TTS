from PySide6.QtWidgets import QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QStackedWidget
from .sidebar import Sidebar
from .bottom_bar import BottomBar
from .pages.placeholders import PlayPage, VoiceLibraryPage, HarnessPage, SettingsPage
from .pages.self_check_page import SelfCheckPage

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("AI语音直播助手 V3.0.4.2")
        self.resize(1000, 700)
        self.init_ui()

    def init_ui(self):
        self.central_stack = QStackedWidget()
        self.setCentralWidget(self.central_stack)
        
        # Page 0: Self Check
        self.self_check_page = SelfCheckPage()
        self.central_stack.addWidget(self.self_check_page)
        
        # Page 1: Main Content
        self.main_content = QWidget()
        self.central_stack.addWidget(self.main_content)
        
        main_layout = QHBoxLayout(self.main_content)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Sidebar
        self.sidebar = Sidebar()
        main_layout.addWidget(self.sidebar)

        # Content Area
        content_container = QWidget()
        content_layout = QVBoxLayout(content_container)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)

        self.stacked_widget = QStackedWidget()
        self.play_page = PlayPage()
        self.voice_library_page = VoiceLibraryPage()
        self.harness_page = HarnessPage()
        self.settings_page = SettingsPage()

        self.stacked_widget.addWidget(self.play_page)
        self.stacked_widget.addWidget(self.voice_library_page)
        self.stacked_widget.addWidget(self.harness_page)
        self.stacked_widget.addWidget(self.settings_page)

        content_layout.addWidget(self.stacked_widget)

        # Bottom Bar
        self.bottom_bar = BottomBar()
        content_layout.addWidget(self.bottom_bar)

        main_layout.addWidget(content_container)

        # Connections
        self.sidebar.page_changed.connect(self.stacked_widget.setCurrentIndex)
        self.self_check_page.btn_continue.clicked.connect(lambda: self.central_stack.setCurrentIndex(1))

    def show_self_check(self, results):
        all_passed = self.self_check_page.display_results(results)
        self.central_stack.setCurrentIndex(0)
        return all_passed
