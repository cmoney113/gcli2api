
import os
import sys
from PySide6.QtCore import QSize, Slot
from PySide6.QtWidgets import QApplication
from qfluentwidgets import FluentWindow, NavigationItemPosition, FluentIcon as FIF, SplashScreen

from .server_thread import ServerThread
from .api_client import ApiClient
from .pages.dashboard import Dashboard
from .pages.credentials import Credentials
from .pages.logs import Logs

class MainWindow(FluentWindow):
    def __init__(self):
        super().__init__()

        # Init API Client (Token will be updated if needed, default 'pwd')
        # We read env vars directly here as we are in the main process
        token = os.getenv("PANEL_PASSWORD") or os.getenv("PASSWORD") or "pwd"
        # Port is not known yet until server starts, but usually 7861
        port = os.getenv("PORT", "7861")
        host = os.getenv("HOST", "127.0.0.1")
        base_url = f"http://{host}:{port}"

        self.api_client = ApiClient(base_url, token)

        # UI Setup
        self.setWindowTitle("GCLI2API Manager")
        self.resize(1000, 700)

        # Pages
        self.dashboardInterface = Dashboard(self)
        self.credentialsInterface = Credentials(self.api_client, self)
        self.logsInterface = Logs(self)

        self.initNavigation()

        # Server Thread
        self.server_thread = ServerThread(self)
        self.server_thread.server_started.connect(self.on_server_started)
        self.server_thread.server_error.connect(self.on_server_error)
        self.server_thread.log_message.connect(self.on_log_message)

        self.server_thread.start()

    def initNavigation(self):
        self.addSubInterface(self.dashboardInterface, FIF.HOME, "Dashboard")
        self.addSubInterface(self.credentialsInterface, FIF.vpn, "Credentials")
        self.addSubInterface(self.logsInterface, FIF.ALIGNMENT, "Logs")

        self.navigationInterface.addItem(
            routeKey="GithubRepo",
            icon=FIF.GITHUB,
            text="GitHub",
            onClick=lambda: os.startfile("https://github.com/su-kaka/gcli2api"),
            position=NavigationItemPosition.BOTTOM
        )

    @Slot(str)
    def on_server_started(self, base_url):
        self.dashboardInterface.update_status(True, base_url)
        self.api_client.update_base_url(base_url)
        self.logsInterface.append_log("info", f"Server started at {base_url}")

        # Refresh pages that depend on server
        self.credentialsInterface.refresh_list()

    @Slot(str)
    def on_server_error(self, error):
        self.dashboardInterface.update_status(False)
        self.logsInterface.append_log("error", f"Server Error: {error}")

    @Slot(str, str)
    def on_log_message(self, level, message):
        self.logsInterface.append_log(level, message)

    def closeEvent(self, event):
        self.server_thread.stop()
        super().closeEvent(event)
