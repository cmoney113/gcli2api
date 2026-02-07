
import os
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QFileDialog, QTableWidgetItem
from qfluentwidgets import (TitleLabel, BodyLabel, TableWidget, PushButton,
                            FluentIcon as FIF, SegmentedWidget, InfoBar,
                            CommandBar, Action, Dialog)

class Credentials(QWidget):
    def __init__(self, api_client, parent=None):
        super().__init__(parent)
        self.api_client = api_client
        self.current_mode = "geminicli"

        self.vBoxLayout = QVBoxLayout(self)
        self.vBoxLayout.setContentsMargins(30, 30, 30, 30)
        self.vBoxLayout.setSpacing(10)

        # Header
        self.headerLayout = QHBoxLayout()
        self.titleLabel = TitleLabel("Credentials Manager", self)
        self.headerLayout.addWidget(self.titleLabel)
        self.headerLayout.addStretch(1)
        self.vBoxLayout.addLayout(self.headerLayout)

        # Mode Switcher
        self.segment = SegmentedWidget(self)
        self.segment.addItem("geminicli", "Geminicli")
        self.segment.addItem("antigravity", "Antigravity")
        self.segment.setCurrentItem("geminicli")
        self.segment.currentItemChanged.connect(self.on_mode_changed)
        self.vBoxLayout.addWidget(self.segment)

        # Toolbar
        self.commandBar = CommandBar(self)
        self.actionUpload = Action(FIF.UPLOAD, "Upload", triggered=self.on_upload)
        self.actionRefresh = Action(FIF.SYNC, "Refresh Emails", triggered=self.on_refresh_emails)
        self.actionDownloadAll = Action(FIF.DOWNLOAD, "Download All", triggered=self.on_download_all)
        self.actionReload = Action(FIF.UPDATE, "Reload List", triggered=self.refresh_list)

        self.commandBar.addActions([self.actionUpload, self.actionRefresh, self.actionDownloadAll, self.actionReload])
        self.vBoxLayout.addWidget(self.commandBar)

        # Table
        self.table = TableWidget(self)
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels(["Filename", "Email", "Status", "Errors", "Preview", "Actions"])
        self.table.verticalHeader().hide()
        self.vBoxLayout.addWidget(self.table)

        # Initialize
        # self.refresh_list() # Don't auto refresh on init if server not ready

    def on_mode_changed(self, k):
        self.current_mode = k
        self.refresh_list()

    def refresh_list(self):
        if not self.api_client.check_connection():
            # InfoBar.error("Error", "Server not running or unreachable", parent=self)
            return

        try:
            # Fetch status
            data = self.api_client.get_creds_status(limit=1000, mode=self.current_mode)
            items = data.get("items", [])

            self.table.setRowCount(len(items))

            for i, item in enumerate(items):
                filename = item.get("filename")
                email = item.get("user_email") or "N/A"
                disabled = item.get("disabled")
                error_codes = item.get("error_codes") or []
                preview = item.get("preview")

                status_text = "Disabled" if disabled else "Active"

                self.table.setItem(i, 0, QTableWidgetItem(filename))
                self.table.setItem(i, 1, QTableWidgetItem(email))
                self.table.setItem(i, 2, QTableWidgetItem(status_text))
                self.table.setItem(i, 3, QTableWidgetItem(str(error_codes) if error_codes else ""))
                self.table.setItem(i, 4, QTableWidgetItem("Yes" if preview else "No"))

                # Actions (placeholder for buttons? standard TableWidget doesn't easily support widgets in cells without setCellWidget)
                # For simplicity, we can use context menu or select + toolbar actions.
                # Or double click to detail.
                self.table.setItem(i, 5, QTableWidgetItem("..."))

        except Exception as e:
            InfoBar.error("Error", str(e), parent=self)

    def on_upload(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "Upload Credentials", "", "JSON/ZIP Files (*.json *.zip)")
        if file_path:
            try:
                res = self.api_client.upload_creds(file_path, mode=self.current_mode)
                InfoBar.success("Success", res.get("message", "Uploaded"), parent=self)
                self.refresh_list()
            except Exception as e:
                InfoBar.error("Upload Failed", str(e), parent=self)

    def on_refresh_emails(self):
        try:
            self.api_client.refresh_all_emails(mode=self.current_mode)
            InfoBar.success("Started", "Refreshing emails in background...", parent=self)
            # This might take time, should ideally poll or wait
        except Exception as e:
            InfoBar.error("Error", str(e), parent=self)

    def on_download_all(self):
        pass # To implement file save dialog
