"""Running a slow AI call on a background thread, so the window never freezes."""

from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal

from learning_marathon.ai.channel import AiError, AiRequest, Channel


class WorkerSignals(QObject):
    # Created on the main thread, so whatever these signals call runs on the main thread too,
    # where it is safe to change widgets.
    succeeded = Signal(object)
    failed = Signal(str)


class AiWorker(QRunnable):
    def __init__(self, channel: Channel, request: AiRequest[Any]) -> None:
        super().__init__()
        self.channel = channel
        self.request = request
        self.signals = WorkerSignals()

    def run(self) -> None:
        try:
            reply = self.channel.run(self.request)
        except AiError as error:
            self.report(self.signals.failed, str(error))
        except Exception as error:  # noqa: BLE001  a bug must still reach the screen
            self.report(self.signals.failed, f"Something went wrong: {error}")
        else:
            self.report(self.signals.succeeded, reply)

    def report(self, signal: Any, value: object) -> None:
        try:
            signal.emit(value)
        except RuntimeError:
            pass  # the window was closed while the call ran; there is no one left to tell


def run_in_background(
    channel: Channel,
    request: AiRequest[Any],
    on_success: Callable[[Any], None],
    on_failure: Callable[[str], None],
) -> AiWorker:
    """Start the call on Qt's thread pool. Keep the returned worker while it runs."""
    worker = AiWorker(channel, request)
    worker.signals.succeeded.connect(on_success)
    worker.signals.failed.connect(on_failure)
    QThreadPool.globalInstance().start(worker)
    return worker
