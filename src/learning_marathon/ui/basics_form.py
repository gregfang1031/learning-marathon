"""The basics form: what the user wants to learn, the goal, and the time they have."""

from datetime import date

from PySide6.QtCore import QDate, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QDateEdit,
    QDoubleSpinBox,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from learning_marathon.storage.marathons import MarathonBasics
from learning_marathon.ui import theme

MEDIA_CHOICES = ("videos", "articles", "books", "interactive exercises", "podcasts")
DEFAULT_HOURS_PER_WEEK = 3.0
DEFAULT_LENGTH_DAYS = 28


def check_basics(topic: str, goal: str, start: date, end: date) -> dict[str, str]:
    """Return a message for each field that has a problem; an empty dict means all is well."""
    problems: dict[str, str] = {}
    if not topic.strip():
        problems["topic"] = "Add what you want to learn or do to get going!"
    if not goal.strip():
        problems["goal"] = "Add your goal, even a rough one!"
    if end < start:
        problems["end_date"] = "Your finish line can't come before your start!"
    return problems


def join_media(chosen: list[str], other: str) -> str | None:
    """Turn the ticked boxes and the 'other' text into one line, or None if nothing was given."""
    parts = [*chosen, other.strip()] if other.strip() else chosen
    return ", ".join(parts) or None


class BasicsForm(QWidget):
    # Sent with a MarathonBasics when the user presses the button and every field is valid.
    submitted = Signal(object)

    def __init__(self) -> None:
        super().__init__()
        self.topic = QLineEdit()
        self.topic.setPlaceholderText("Watercolor, Spanish, your first app…")
        self.goal = QPlainTextEdit()
        self.goal.setPlaceholderText(
            "What will you make or do when you cross the finish line?"
        )
        self.goal.setFixedHeight(80)
        self.hours = QDoubleSpinBox()
        self.hours.setRange(0.5, 40)
        self.hours.setDecimals(1)
        self.hours.setSingleStep(0.5)
        self.hours.setValue(DEFAULT_HOURS_PER_WEEK)
        self.hours.lineEdit().setTextMargins(theme.SPIN_BOX_TEXT_INDENT, 0, 0, 0)
        self.start_date = make_date_edit(QDate.currentDate())
        self.end_date = make_date_edit(QDate.currentDate().addDays(DEFAULT_LENGTH_DAYS))
        self.media_boxes = [QCheckBox(choice) for choice in MEDIA_CHOICES]
        self.other_media = QLineEdit()
        self.other_media.setPlaceholderText("Something else?")
        self.errors = {
            name: make_error_label() for name in ("topic", "goal", "end_date")
        }
        self.start_button = QPushButton("Next")
        self.start_button.setProperty("role", "primary")
        self.start_button.clicked.connect(self.submit)

        media = QGridLayout()
        for index, box in enumerate(self.media_boxes):
            media.addWidget(box, index // 3, index % 3)
        media.addWidget(self.other_media, 2, 0, 1, 3)

        form = QFormLayout()
        form.setVerticalSpacing(theme.FIELD_SPACING)
        form.setHorizontalSpacing(theme.FIELD_SPACING)
        form.addRow(field_label("What do you want to learn or do?"), self.topic)
        form.addRow("", self.errors["topic"])
        form.addRow(field_label("What's your goal?"), self.goal)
        form.addRow("", self.errors["goal"])
        form.addRow(field_label("How many hours a week?"), self.hours)
        form.addRow(field_label("When do you start?"), self.start_date)
        form.addRow(field_label("When's your finish line?"), self.end_date)
        form.addRow("", self.errors["end_date"])
        form.addRow(field_label("Any favorite formats? (optional)"), media)

        heading = QLabel("Let's start your marathon!")
        heading.setProperty("role", "heading")
        button_row = QHBoxLayout()
        button_row.addStretch()
        button_row.addWidget(self.start_button)

        self.card = QFrame()
        self.card.setProperty("role", "card")
        self.card.setMaximumWidth(theme.CARD_MAX_WIDTH)
        theme.add_card_shadow(self.card)
        inside = QVBoxLayout(self.card)
        inside.setContentsMargins(*[theme.CARD_PADDING] * 4)
        inside.setSpacing(theme.CARD_PADDING // 2)
        inside.addWidget(heading)
        inside.addLayout(form)
        inside.addLayout(button_row)

        # The card sits centered at the top of the page, with room around it.
        centered = QHBoxLayout()
        centered.addStretch()
        centered.addWidget(self.card, stretch=1)
        centered.addStretch()
        page = QVBoxLayout(self)
        page.setContentsMargins(*[theme.PAGE_MARGIN] * 4)
        page.addLayout(centered)
        page.addStretch()

    def submit(self) -> None:
        start = self.start_date.date().toPython()
        end = self.end_date.date().toPython()
        assert isinstance(start, date) and isinstance(end, date)
        problems = check_basics(self.topic.text(), self.goal.toPlainText(), start, end)
        for name, label in self.errors.items():
            label.setText(problems.get(name, ""))
            label.setVisible(name in problems)
        if problems:
            return
        chosen = [box.text() for box in self.media_boxes if box.isChecked()]
        basics = MarathonBasics(
            topic=self.topic.text().strip(),
            goal=self.goal.toPlainText().strip(),
            # Typed values aren't snapped to the arrow step, so round to the nearest half hour.
            hours_per_week=round(self.hours.value() * 2) / 2,
            start_date=start,
            end_date=end,
            preferred_media=join_media(chosen, self.other_media.text()),
        )
        self.submitted.emit(basics)


def make_date_edit(initial: QDate) -> QDateEdit:
    edit = QDateEdit(initial)
    edit.setCalendarPopup(True)
    edit.setDisplayFormat("yyyy-MM-dd")
    return edit


def make_error_label() -> QLabel:
    label = QLabel()
    label.setProperty("role", "error")
    label.setVisible(False)
    return label


def field_label(text: str) -> QLabel:
    label = QLabel(text)
    label.setProperty("role", "field")
    return label
