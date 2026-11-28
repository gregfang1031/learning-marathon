"""The home screen: every marathon as a card, and a button to start a new one."""

from datetime import date

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeyEvent, QMouseEvent
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QProgressBar,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from learning_marathon.core.home import MarathonCard
from learning_marathon.ui import theme
from learning_marathon.ui.widgets import (
    IconButton,
    card_layout,
    chip_row,
    clear_layout,
    make_card,
    make_chip,
    make_label,
)

CARD_COLUMNS = 2


class HomePage(QWidget):
    # Sent with a marathon's id when its card is opened.
    open_marathon = Signal(int)
    new_marathon = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.cards: list[CardWidget] = []
        self.new_button = IconButton("plus", "New marathon", role="primary")
        self.new_button.clicked.connect(self.new_marathon)
        heading = QHBoxLayout()
        heading.addWidget(make_label("title", "Your marathons"), stretch=1)
        heading.addWidget(self.new_button)
        self.grid = QGridLayout()
        self.grid.setSpacing(theme.SPACE_L)
        self.empty = make_card()
        inside = card_layout(self.empty)
        inside.setSpacing(theme.SPACE_M)
        inside.addWidget(make_label("heading", "Start your first marathon!"))
        inside.addWidget(
            make_label(
                "hint",
                "Tell the app what you want to learn and by when, and it plans the way "
                "there. Press New marathon to begin.",
            )
        )

        content = QWidget()
        content.setMaximumWidth(theme.WIDE_PAGE_MAX_WIDTH)
        column = QVBoxLayout(content)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(theme.SPACE_L)
        column.addLayout(heading)
        column.addWidget(self.empty)
        column.addLayout(self.grid)
        column.addStretch()
        centered = QWidget()
        around = QHBoxLayout(centered)
        around.setContentsMargins(*[theme.PAGE_MARGIN] * 4)
        around.addStretch()
        around.addWidget(content, stretch=1)
        around.addStretch()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(centered)
        page = QVBoxLayout(self)
        page.setContentsMargins(0, 0, 0, 0)
        page.addWidget(scroll)

    def show_cards(self, cards: list[MarathonCard]) -> None:
        clear_layout(self.grid)
        self.cards = []
        self.empty.setVisible(not cards)
        for index, card in enumerate(cards):
            widget = CardWidget(card)
            widget.clicked.connect(self.open_marathon)
            self.grid.addWidget(widget, index // CARD_COLUMNS, index % CARD_COLUMNS)
            self.cards.append(widget)
        for column in range(CARD_COLUMNS):
            self.grid.setColumnStretch(column, 1)


class CardWidget(QFrame):
    """One marathon: its title, dates and where it stands. Opens with a click or Enter."""

    clicked = Signal(int)

    def __init__(self, card: MarathonCard) -> None:
        super().__init__()
        self.card = card
        self.setProperty("role", "marathon_card")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName(f"Open {card.title}")
        column = QVBoxLayout(self)
        pad = theme.CARD_PADDING // 2 + theme.SPACE_S
        column.setContentsMargins(pad, pad, pad, pad)
        column.setSpacing(theme.SPACE_M)
        column.addWidget(make_label("track_title", card.title))
        basics = card.basics
        chips = [
            make_chip(
                "calendar",
                f"{short_date(basics.start_date)} to {short_date(basics.end_date)}",
            ),
            make_chip("clock", f"{basics.hours_per_week:g} h a week"),
        ]
        column.addLayout(chip_row(chips))
        if card.stage == "plan":
            bar = QProgressBar()
            bar.setTextVisible(False)
            bar.setRange(0, 100)
            bar.setValue(card.percent)
            column.addWidget(bar)
            where = (
                f"module {card.module_now} of {card.module_count}"
                if card.module_now is not None
                else "every module finished"
            )
            column.addWidget(make_label("meta", f"{card.percent}% done · {where}"))
        elif card.stage == "building":
            column.addLayout(chip_row([make_chip("list-check", "Plan not built yet")]))
        else:
            column.addLayout(chip_row([make_chip("clock", "Interview not finished")]))
        column.addStretch()  # cards in a row share a height; content stays at the top

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        super().mouseReleaseEvent(event)
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.card.marathon_id)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.clicked.emit(self.card.marathon_id)
            return
        super().keyPressEvent(event)


def short_date(day: date) -> str:
    return f"{day:%b} {day.day}, {day.year}"
