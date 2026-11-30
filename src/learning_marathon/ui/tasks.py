"""The app's one AI task at a time, and the marathon it belongs to.

An interview call, a plan build or a module write runs in the background, and the learner can
open other marathons meanwhile to read and tick them. A second AI step waits until the first
is done, so two runs never compete for the same screen or the same Claude Code sign-in.
"""

from PySide6.QtCore import QObject, Signal

from learning_marathon.ui.activity import ActivityLog


class AiTasks(QObject):
    # Sent whenever a task starts or finishes, so screens can update what they offer.
    changed = Signal()

    def __init__(self) -> None:
        super().__init__()
        # Whether a task is running, and the marathon it belongs to: None for a lookup in
        # Global settings, which belongs to no marathon.
        self.active = False
        self.marathon_id: int | None = None
        self.label = ""
        # Every AI call since the app opened, for the AI activity tab.
        self.activity = ActivityLog()
        # A site lookup in Settings isn't one of the marathon's own steps, so even that
        # marathon's steps wait for it.
        self.in_settings = False
        # Chat replies run beside the one task (Greg's choice), so they are only counted,
        # for what must wait for every call on the channel, such as switching channels.
        self.chats = 0

    def start(
        self, marathon_id: int | None, label: str, *, in_settings: bool = False
    ) -> None:
        self.active = True
        self.marathon_id = marathon_id
        self.label = label
        self.in_settings = in_settings
        self.changed.emit()

    def finish(self, marathon_id: int | None) -> None:
        if self.active and self.marathon_id == marathon_id:
            self.active = False
            self.marathon_id = None
            self.label = ""
            self.in_settings = False
            self.changed.emit()

    def busy_for_another(self, marathon_id: int | None) -> bool:
        """Some other marathon's AI step, or a lookup in Settings, is running, so this
        one's has to wait."""
        if not self.active:
            return False
        return self.in_settings or self.marathon_id != marathon_id

    @property
    def busy(self) -> bool:
        return self.active

    def chat_started(self) -> None:
        self.chats += 1
        self.changed.emit()

    def chat_finished(self) -> None:
        self.chats -= 1  # each chat call's worker finishes it exactly once
        self.changed.emit()

    @property
    def channel_in_use(self) -> bool:
        """The one task or a chat reply is running on the channel."""
        return self.active or self.chats > 0

    def running_note(self) -> str:
        """Says what is running, for something that waits for every call on the channel."""
        running = f"“{self.label}” is" if self.active else "A chat reply is"
        return f"{running} still running. Switch when it's done."

    def wait_note(self) -> str:
        if self.in_settings:
            return (
                f"Settings is still looking up “{self.label}”. "
                "One at a time, so this waits for it."
            )
        return f"“{self.label}” is still being written. One at a time, so this waits for it."
