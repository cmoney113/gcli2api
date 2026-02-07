
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel
from qfluentwidgets import (TitleLabel, BodyLabel, CardWidget, IconWidget,
                            FluentIcon as FIF, InfoBadge, PushButton, SimpleCardWidget, InfoBar)
from src.tools.injector import inject_provider

class Dashboard(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.vBoxLayout = QVBoxLayout(self)
        self.vBoxLayout.setContentsMargins(30, 30, 30, 30)
        self.vBoxLayout.setSpacing(20)

        # Title
        self.titleLabel = TitleLabel("Dashboard", self)
        self.vBoxLayout.addWidget(self.titleLabel)

        # Status Section
        self.statusCard = SimpleCardWidget(self)
        self.statusCard.headerLabel.setText("Server Status")

        self.statusContent = QWidget()
        self.statusLayout = QVBoxLayout(self.statusContent)

        self.statusIndicator = InfoBadge.error("Stopped")
        self.urlLabel = BodyLabel("URL: Not Running", self)

        self.statusLayout.addWidget(self.statusIndicator)
        self.statusLayout.addWidget(self.urlLabel)

        # Add content to card (SimpleCardWidget doesn't have setContent, we might need standard CardWidget or just layouts)
        # Actually SimpleCardWidget structure is fixed. Let's use CardWidget.

        self.statusCard = CardWidget(self)
        self.statusLayout = QVBoxLayout(self.statusCard)
        self.statusLayout.setContentsMargins(20, 20, 20, 20)

        self.headerLayout = QHBoxLayout()
        self.headerIcon = IconWidget(FIF.INFO)
        self.headerTitle = BodyLabel("System Status")
        self.headerLayout.addWidget(self.headerIcon)
        self.headerLayout.addWidget(self.headerTitle)
        self.headerLayout.addStretch(1)
        self.headerLayout.addWidget(self.statusIndicator)

        self.statusLayout.addLayout(self.headerLayout)
        self.statusLayout.addSpacing(10)
        self.statusLayout.addWidget(self.urlLabel)

        self.vBoxLayout.addWidget(self.statusCard)

        # Tools Integration Section
        self.toolsCard = CardWidget(self)
        self.toolsLayout = QVBoxLayout(self.toolsCard)
        self.toolsLayout.setContentsMargins(20, 20, 20, 20)

        self.toolsHeader = BodyLabel("Tools Integration")
        self.toolsLayout.addWidget(self.toolsHeader)
        self.toolsLayout.addSpacing(10)

        self.injectBtn = PushButton(FIF.CONSTRUCTOR, "Inject 'Unified_Free_Models' Provider", self)
        self.injectBtn.setToolTip("Automatically configure OpenCode, iFlow, etc. to use this proxy")
        self.injectBtn.clicked.connect(self.on_inject)
        self.toolsLayout.addWidget(self.injectBtn)

        self.vBoxLayout.addWidget(self.toolsCard)

        self.vBoxLayout.addStretch(1)

    def on_inject(self):
        try:
            results = inject_provider()
            if not results:
                InfoBar.warning("No Tools Found", "Could not find configuration files for supported tools.", parent=self)
            else:
                msg = "\n".join(results)
                InfoBar.success("Injection Complete", msg, duration=5000, parent=self)
        except Exception as e:
            InfoBar.error("Injection Failed", str(e), parent=self)

    def update_status(self, running: bool, url: str = ""):
        if running:
            self.statusIndicator.setText("Running")
            # InfoBadge doesn't have explicit color change methods easily exposed sometimes,
            # usually created with factory methods.
            # We can replace the widget or try to style it.
            # Simpler: Create a new badge
            self.headerLayout.removeWidget(self.statusIndicator)
            self.statusIndicator.deleteLater()
            self.statusIndicator = InfoBadge.success("Running")
            self.headerLayout.addWidget(self.statusIndicator)

            self.urlLabel.setText(f"URL: {url}")
        else:
            self.headerLayout.removeWidget(self.statusIndicator)
            self.statusIndicator.deleteLater()
            self.statusIndicator = InfoBadge.error("Stopped")
            self.headerLayout.addWidget(self.statusIndicator)

            self.urlLabel.setText("URL: Not Running")
