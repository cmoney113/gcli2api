
import asyncio
import sys
import os
from PySide6.QtCore import QThread, Signal

# Add project root to sys.path
sys.path.append(os.getcwd())

import web
import log
from config import get_server_port, get_server_host

class ServerThread(QThread):
    server_started = Signal(str)
    server_error = Signal(str)
    log_message = Signal(str, str)  # level, message

    def __init__(self, parent=None):
        super().__init__(parent)
        self._loop = None
        self._original_log = None

    def run(self):
        try:
            # Patch logger
            self._original_log = log._log

            def intercepted_log(level, message):
                self.log_message.emit(level, message)
                # Also print to stdout/stderr for development
                if self._original_log:
                    self._original_log(level, message)

            log._log = intercepted_log

            # Create new event loop for this thread
            self._loop = asyncio.new_event_loop()
            asyncio.set_event_loop(self._loop)

            # Run server
            self._loop.run_until_complete(self._run_server())

        except Exception as e:
            self.server_error.emit(str(e))
        finally:
            if self._loop:
                self._loop.close()
            # Restore logger
            if self._original_log:
                log._log = self._original_log

    async def _run_server(self):
        from hypercorn.asyncio import serve
        from hypercorn.config import Config

        port = await get_server_port()
        host = await get_server_host()
        base_url = f"http://{host}:{port}"

        self.server_started.emit(base_url)
        self.log_message.emit("info", f"Starting server at {base_url}")

        config = Config()
        config.bind = [f"{host}:{port}"]
        # Disable default hypercorn loggers to avoid double logging if possible,
        # or we capture stdout. Hypercorn logs to console by default.
        # We'll rely on our application logs for now.
        config.accesslog = "-"
        config.errorlog = "-"
        config.loglevel = "INFO"
        config.keep_alive_timeout = 600
        config.read_timeout = 600

        # Run the app
        await serve(web.app, config)

    def stop(self):
        if self.isRunning():
            # This is a hard kill, ideally we should signal the loop to stop.
            # But hypercorn serves until signal.
            self.terminate()
            self.wait()
