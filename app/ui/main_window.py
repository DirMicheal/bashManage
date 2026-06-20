from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QListWidget,
    QListWidgetItem, QStackedWidget, QLabel, QFrame
)
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QIcon, QFont

from app.core.app_service import ApplicationService
from app.ui.env_panel import EnvPanel
from app.ui.path_panel import PathPanel
from app.ui.alias_panel import AliasPanel
from app.ui.lang_panel import LangPanel
from app.ui.function_panel import FunctionPanel
from app.ui.ps1_panel import PS1Panel
from app.ui.deploy_panel import DeployPanel


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('BashManage - Bash 配置可视化工具')
        self.resize(1100, 720)
        self.setMinimumSize(900, 600)

        self.service = ApplicationService()
        self.service.load_all()

        self._build_ui()
        self._apply_style()

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        sidebar = QFrame()
        sidebar.setObjectName('sidebar')
        sidebar.setFixedWidth(220)
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(0, 0, 0, 0)
        sidebar_layout.setSpacing(0)

        logo_label = QLabel('⚙️ BashManage')
        logo_label.setObjectName('logo')
        logo_label.setAlignment(Qt.AlignCenter)
        sidebar_layout.addWidget(logo_label)

        self.nav_list = QListWidget()
        self.nav_list.setObjectName('navList')
        self.nav_list.setIconSize(QSize(20, 20))
        self.nav_list.setSpacing(2)
        self.nav_list.setFocusPolicy(Qt.NoFocus)

        nav_items = [
            ('🌐 环境变量', 'env'),
            ('🛤️  PATH 管理', 'path'),
            ('🏷️  Alias 别名', 'alias'),
            ('🀄  LANG 编码', 'lang'),
            ('ƒ  自定义函数', 'func'),
            ('💻  PS1 提示符', 'ps1'),
            ('🚀  生效分发', 'deploy'),
        ]
        for label, key in nav_items:
            item = QListWidgetItem(label)
            item.setData(Qt.UserRole, key)
            item.setSizeHint(QSize(0, 44))
            self.nav_list.addItem(item)

        self.nav_list.currentRowChanged.connect(self._on_nav_change)
        sidebar_layout.addWidget(self.nav_list, 1)

        version_label = QLabel('v1.0.0')
        version_label.setObjectName('version')
        version_label.setAlignment(Qt.AlignCenter)
        sidebar_layout.addWidget(version_label)

        main_layout.addWidget(sidebar)

        content_frame = QFrame()
        content_frame.setObjectName('contentFrame')
        content_layout = QVBoxLayout(content_frame)
        content_layout.setContentsMargins(20, 20, 20, 20)

        header = QLabel()
        header.setObjectName('contentHeader')
        content_layout.addWidget(header)

        self.stack = QStackedWidget()

        self.env_panel = EnvPanel(self.service)
        self.path_panel = PathPanel(self.service)
        self.alias_panel = AliasPanel(self.service)
        self.lang_panel = LangPanel(self.service)
        self.func_panel = FunctionPanel(self.service)
        self.ps1_panel = PS1Panel(self.service)
        self.deploy_panel = DeployPanel(self.service)

        self.stack.addWidget(self.env_panel)
        self.stack.addWidget(self.path_panel)
        self.stack.addWidget(self.alias_panel)
        self.stack.addWidget(self.lang_panel)
        self.stack.addWidget(self.func_panel)
        self.stack.addWidget(self.ps1_panel)
        self.stack.addWidget(self.deploy_panel)

        content_layout.addWidget(self.stack, 1)
        main_layout.addWidget(content_frame, 1)

        self.nav_list.setCurrentRow(0)

    def _on_nav_change(self, row):
        self.stack.setCurrentIndex(row)

    def _apply_style(self):
        self.setStyleSheet("""
            QMainWindow {
                background-color: #f5f6f8;
            }
            #sidebar {
                background-color: #2c3e50;
                border: none;
            }
            #logo {
                color: #ecf0f1;
                font-size: 18px;
                font-weight: bold;
                padding: 24px 16px;
                border-bottom: 1px solid #34495e;
            }
            #navList {
                background-color: #2c3e50;
                border: none;
                padding: 8px 0;
                outline: none;
            }
            #navList::item {
                color: #bdc3c7;
                padding: 0 20px;
                border: none;
                border-left: 3px solid transparent;
            }
            #navList::item:hover {
                background-color: #34495e;
                color: #ffffff;
            }
            #navList::item:selected {
                background-color: #34495e;
                color: #ffffff;
                border-left: 3px solid #3498db;
                font-weight: bold;
            }
            #version {
                color: #7f8c8d;
                padding: 12px;
                border-top: 1px solid #34495e;
                font-size: 11px;
            }
            #contentFrame {
                background-color: #f5f6f8;
            }
            #contentHeader {
                padding-bottom: 10px;
            }
            QPushButton {
                padding: 6px 14px;
                background-color: #ffffff;
                border: 1px solid #d0d7de;
                border-radius: 4px;
                color: #24292f;
            }
            QPushButton:hover {
                background-color: #f3f4f6;
                border-color: #afb8c1;
            }
            QPushButton:pressed {
                background-color: #e5e7eb;
            }
            QLineEdit, QTextEdit, QComboBox, QTableWidget, QListWidget {
                border: 1px solid #d0d7de;
                border-radius: 4px;
                background-color: #ffffff;
                padding: 4px 8px;
                selection-background-color: #3498db;
            }
            QLineEdit:focus, QTextEdit:focus, QComboBox:focus, QTableWidget:focus {
                border-color: #3498db;
            }
            QTableWidget {
                gridline-color: #e5e7eb;
            }
            QHeaderView::section {
                background-color: #f6f8fa;
                padding: 8px;
                border: none;
                border-bottom: 1px solid #d0d7de;
                font-weight: bold;
            }
            QGroupBox {
                border: 1px solid #d0d7de;
                border-radius: 6px;
                margin-top: 12px;
                padding-top: 10px;
                background-color: #ffffff;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 12px;
                padding: 0 6px;
                font-weight: bold;
                color: #24292f;
            }
            QCheckBox {
                spacing: 6px;
            }
            QCheckBox::indicator {
                width: 16px;
                height: 16px;
                border: 1px solid #d0d7de;
                border-radius: 3px;
                background-color: #ffffff;
            }
            QCheckBox::indicator:checked {
                background-color: #3498db;
                border-color: #3498db;
            }
            QRadioButton {
                spacing: 8px;
            }
            QRadioButton::indicator {
                width: 16px;
                height: 16px;
                border: 1px solid #d0d7de;
                border-radius: 8px;
                background-color: #ffffff;
            }
            QRadioButton::indicator:checked {
                border: 5px solid #3498db;
            }
            QSplitter::handle {
                background-color: #e5e7eb;
                width: 2px;
            }
            QScrollBar:vertical {
                width: 8px;
                background-color: transparent;
            }
            QScrollBar::handle:vertical {
                background-color: #c4cdd5;
                border-radius: 4px;
                min-height: 30px;
            }
            QScrollBar::handle:vertical:hover {
                background-color: #95a5a6;
            }
        """)
