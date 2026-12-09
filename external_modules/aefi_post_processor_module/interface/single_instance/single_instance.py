"""
single_instance - One post-processor window for the bench: the open window listens on a local channel, and the
acquisition app asks it to show a new acquisition before opening another window (see single_instance_intention.md).
"""

import logging
from typing import Callable, Dict

from PySide6.QtNetwork import QLocalServer, QLocalSocket

logger = logging.getLogger(__name__)

CHANNEL_NAME = "aefi-post-processor"
CONNECT_TIMEOUT_MS = 500
# The window refreshes its list before it answers: as long as listing the export folder when it opens.
ANSWER_TIMEOUT_MS = 30_000
_YES, _NO = b"yes\n", b"no\n"


def ask_running_window(acquisition_folder: str, channel_name: str = CHANNEL_NAME) -> bool:
    """Ask the open window to show this acquisition folder; True only when a window answered yes. Blocking: called
    from the worker thread that runs the post-processing at the end of a scan."""
    socket = QLocalSocket()
    socket.connectToServer(channel_name)
    if not socket.waitForConnected(CONNECT_TIMEOUT_MS):
        logger.info("post_processor.window_absent channel=%s reason=%s", channel_name, socket.errorString())
        return False
    socket.write(acquisition_folder.encode("utf-8") + b"\n")
    socket.waitForBytesWritten(CONNECT_TIMEOUT_MS)
    answer = b""
    while not answer.endswith(b"\n") and socket.waitForReadyRead(ANSWER_TIMEOUT_MS):
        answer += socket.readAll().data()
    socket.disconnectFromServer()
    shown = answer == _YES
    logger.info("post_processor.window_asked folder=%s shown=%s answer=%r", acquisition_folder, shown, answer)
    return shown


class SingleInstanceChannel:
    """Listens on `channel_name` while the window lives; `show_acquisition(folder)` shows that acquisition and
    returns whether this window covers it."""

    def __init__(self, show_acquisition: Callable[[str], bool], channel_name: str = CHANNEL_NAME):
        self._show = show_acquisition
        self._open: Dict[QLocalSocket, bytearray] = {}  # each open request and what it has sent so far
        self._server = QLocalServer()
        self._server.newConnection.connect(self._on_connection)
        self.listening = self._server.listen(channel_name)
        if not self.listening:
            # No window answered the app before this one was started: a name still taken is a leftover.
            QLocalServer.removeServer(channel_name)
            self.listening = self._server.listen(channel_name)
        if self.listening:
            logger.info("post_processor.channel_listening channel=%s", channel_name)
        else:
            logger.warning(
                "post_processor.channel_unavailable channel=%s reason=%s : the next scans open their own window",
                channel_name, self._server.errorString(),
            )

    def _on_connection(self) -> None:
        while self._server.hasPendingConnections():
            socket = self._server.nextPendingConnection()
            received = bytearray()
            self._open[socket] = received  # the Python side holds the socket until it closes
            socket.readyRead.connect(lambda s=socket: self._on_ready_read(s))
            socket.disconnected.connect(lambda s=socket: self._close(s))
            if socket.bytesAvailable():  # the request may arrive with the connection: no readyRead follows it
                self._on_ready_read(socket)

    def _close(self, socket: QLocalSocket) -> None:
        if self._open.pop(socket, None) is not None:
            socket.deleteLater()

    def _on_ready_read(self, socket: QLocalSocket) -> None:
        received = self._open.get(socket)
        if received is None or received.endswith(b"\n"):  # closed, or already answered
            return
        received += socket.readAll().data()
        if not received.endswith(b"\n"):
            return
        folder = bytes(received).decode("utf-8").strip()
        try:
            shown = bool(self._show(folder))
        except Exception:
            logger.exception("post_processor.show_failed folder=%s", folder)
            shown = False
        socket.write(_YES if shown else _NO)
        socket.flush()
        socket.disconnectFromServer()
