"""Running slow AI work on a background thread, so the window never freezes.

A job is any function that takes a progress callback and returns a result. Its progress events
and its result come back to the window as signals, on the main thread, where it is safe to
change widgets.
"""

import traceback
from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal

from learning_marathon.ai.channel import AiError, AiRequest, Channel
from learning_marathon.ai.progress import Progress, ProgressCallback
from learning_marathon.core.guardrails import ask_ai
from learning_marathon.ui.activity import Activity, ActivityLog

type Job = Callable[[ProgressCallback], object]


class WorkerSignals(QObject):
    # Created on the main thread, so whatever these signals call runs on the main thread too.
    # With an owner they are deleted along with it, so a late result reaches no one.
    succeeded = Signal(object)
    failed = Signal(str)
    progressed = Signal(object)


class AiWorker(QRunnable):
    def __init__(self, job: Job, owner: QObject | None = None) -> None:
        super().__init__()
        self.job = job
        self.signals = WorkerSignals(owner)
        # A second set for the activity log, so the record ends even if the owner is gone.
        self.records: WorkerSignals | None = None

    def run(self) -> None:
        try:
            result = self.job(self.report_progress)
        except AiError as error:
            self.tell("failed", str(error))
        except Exception as error:  # noqa: BLE001  a bug must still reach the screen
            traceback.print_exc()  # the full story, for whoever fixes the bug
            self.tell("failed", f"Something went wrong: {error!r}")
        else:
            self.tell("succeeded", result)

    def report_progress(self, progress: Progress) -> None:
        self.tell("progressed", progress)

    def tell(self, name: str, value: object) -> None:
        for signals in (self.signals, self.records):
            if signals is not None:
                self.report(getattr(signals, name), value)

    def report(self, signal: Any, value: object) -> None:
        try:
            signal.emit(value)
        except RuntimeError as error:
            if "deleted" not in str(error):
                raise
            # The window was closed while the call ran; there is no one left to tell.


def ask(channel: Channel, request: AiRequest[Any]) -> Job:
    """A job that sends one request through the guardrails' retry (ADR-0005)."""
    return lambda on_progress: ask_ai(channel, request, on_progress)


def run_in_background(
    job: Job,
    on_success: Callable[[Any], None],
    on_failure: Callable[[str], None],
    on_progress: Callable[[Progress], None] | None = None,
    *,
    owner: QObject | None = None,
    activity: Activity | None = None,
    log: ActivityLog | None = None,
) -> AiWorker:
    """Start the job on Qt's thread pool. Keep the returned worker while it runs.

    Give the `owner` whose callbacks these are when they aren't its own methods, so they
    stop when it is deleted, as Qt does for an object's methods by itself. With an
    `activity` and a `log`, the call and each of its steps show in the AI activity tab."""
    worker = AiWorker(job, owner)
    if activity is not None and log is not None:
        call = log.start(activity)
        worker.records = WorkerSignals(log)
        worker.records.progressed.connect(lambda progress: log.record(call, progress))
        # These signals stay with the log for the rest of the session: one small object
        # per call, which is cheaper than the risk of freeing it while Qt still uses it.
        worker.records.succeeded.connect(lambda _: log.finish(call, "done"))
        worker.records.failed.connect(lambda reason: log.finish(call, "failed", reason))
    worker.signals.succeeded.connect(on_success)
    worker.signals.failed.connect(on_failure)
    if on_progress is not None:
        worker.signals.progressed.connect(on_progress)
    QThreadPool.globalInstance().start(worker)
    return worker
