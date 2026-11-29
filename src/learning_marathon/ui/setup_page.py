"""First-run setup: the one screen the app shows the very first time it opens, before Home.

The learner picks an AI channel and tests it, with the same section as Global settings.
Continue opens once the test passes, so the app never starts without a channel that works.
"""

from PySide6.QtCore import QSettings, Signal
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QVBoxLayout, QWidget

from learning_marathon.ai.chosen import ChosenChannel
from learning_marathon.ui import theme
from learning_marathon.ui.channel_settings import ChannelSection
from learning_marathon.ui.settings import scrolling_page
from learning_marathon.ui.tasks import AiTasks
from learning_marathon.ui.widgets import card_layout, make_card, make_label

SETUP_SETTING = "setup/done"


def setup_done() -> bool:
    return str(QSettings().value(SETUP_SETTING, "")).lower() == "true"


class SetupPage(QWidget):
    finished = Signal()

    def __init__(self, chosen: ChosenChannel, tasks: AiTasks) -> None:
        super().__init__()
        self.channels = ChannelSection(chosen, tasks)
        self.continue_button = QPushButton("Continue")
        self.continue_button.setProperty("role", "primary")
        self.continue_button.setEnabled(False)
        self.continue_button.clicked.connect(self.finish)
        self.waiting = make_label("hint", "Test the channel to continue.")
        self.waiting.setWordWrap(False)  # one short line beside Continue
        self.channels.works.connect(self.ready)
        self.channels.changed.connect(self.not_ready)

        card = make_card()
        card.setMaximumWidth(theme.CARD_MAX_WIDTH)
        inside = card_layout(card)
        inside.setSpacing(theme.SPACE_M)
        inside.addWidget(make_label("heading", "Welcome! Let's connect an AI!"))
        inside.addWidget(
            make_label(
                "hint",
                "Learning Marathon sends its AI work through a channel you choose. Pick "
                "one, test it, and you're set. You can change it later in Global "
                "settings.",
            )
        )
        inside.addSpacing(theme.SPACE_S)
        inside.addWidget(self.channels)
        inside.addSpacing(theme.SPACE_S)
        row = QHBoxLayout()
        row.addWidget(self.waiting)
        row.addStretch()  # Continue stays on the right, its own size
        row.addWidget(self.continue_button)
        inside.addLayout(row)

        content = QWidget()
        centered = QHBoxLayout()
        centered.addStretch()
        centered.addWidget(card, stretch=1)
        centered.addStretch()
        column = QVBoxLayout(content)
        column.setContentsMargins(0, 0, 0, 0)
        column.addLayout(centered)
        column.addStretch()
        page = QVBoxLayout(self)
        page.setContentsMargins(0, 0, 0, 0)
        page.addWidget(scrolling_page(content))

    def ready(self) -> None:
        self.continue_button.setEnabled(True)
        self.waiting.hide()

    def not_ready(self) -> None:
        self.continue_button.setEnabled(False)
        self.waiting.show()

    def finish(self) -> None:
        QSettings().setValue(SETUP_SETTING, True)
        self.finished.emit()
