
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget, QVBoxLayout, QTextEdit
from qfluentwidgets import TitleLabel, PushButton, FluentIcon as FIF

class Logs(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.vBoxLayout = QVBoxLayout(self)
        self.vBoxLayout.setContentsMargins(30, 30, 30, 30)

        self.headerLayout = QVBoxLayout()
        self.titleLabel = TitleLabel("System Logs", self)
        self.headerLayout.addWidget(self.titleLabel)

        self.clearBtn = PushButton(FIF.DELETE, "Clear Logs", self)
        self.clearBtn.clicked.connect(self.clear_logs)
        self.headerLayout.addWidget(self.clearBtn)

        self.vBoxLayout.addLayout(self.headerLayout)

        self.logView = QTextEdit(self)
        self.logView.setReadOnly(True)
        self.logView.setStyleSheet("font-family: Consolas, monospace; font-size: 12px;")
        self.vBoxLayout.addWidget(self.logView)

    def append_log(self, level, message):
        color = "black"
        if level.lower() == "error":
            color = "red"
        elif level.lower() == "warning":
            color = "orange"
        elif level.lower() == "info":
            color = "green"

        html = f'<span style="color:{color}">[{level.upper()}] {message}</span>'
        self.logView.append(html)

    def clear_logs(self):
        self.logView.clear()
