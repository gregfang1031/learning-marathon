"""The app's one AI task at a time, and the marathon it belongs to.

An interview call, a plan build or a module write runs in the background, and the learner can
open other marathons meanwhile to read and tick them. A second AI step waits until the first
is done, so two runs never compete for the same screen or the same Claude Code sign-in.
"""

from PySide6.QtCore import QObject, Signal


class AiTasks(QObject):
    # Sent whenever a task starts or finishes, so screens can update what they offer.
    changed = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.marathon_id: int | None = None
        self.label = ""

    def start(self, marathon_id: int, label: str) -> None:
        self.marathon_id = marathon_id
        self.label = label
        self.changed.emit()

    def finish(self, marathon_id: int) -> None:
        if self.marathon_id == marathon_id:
            self.marathon_id = None
            self.label = ""
            self.changed.emit()

    def busy_for_another(self, marathon_id: int | None) -> bool:
        """Some other marathon's AI step is running, so this one's has to wait."""
        return self.marathon_id is not None and self.marathon_id != marathon_id

    def wait_note(self) -> str:
        return f"“{self.label}” is still being written. One at a time, so this waits for it."
