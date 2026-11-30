"""What the learner writes about themselves, in Settings: one note for every marathon, in
Global settings and kept as an app setting, and one for each marathon, in its own Settings and
kept in its database (the same split as the sites to leave out).

Both go, fenced, into every call that plans or checks their learning, and into chat replies
whose "Use my profile" is on; never into the interview. Where they disagree, the more specific
wins (see `core.plan.describe_personal`).
"""

import sqlite3
from collections.abc import Callable

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import (
    QHBoxLayout,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from learning_marathon.core.plan import Personal
from learning_marathon.storage.marathons import get_about_you
from learning_marathon.ui import theme
from learning_marathon.ui.widgets import make_label

ABOUT_YOU_SETTING = "personalization/about_you"
MAX_ABOUT_CHARS = 3000
BOX_HEIGHT = 140


def saved_about_you() -> str:
    """The learner's note for every marathon, as last saved in Global settings."""
    return str(QSettings().value(ABOUT_YOU_SETTING, "") or "")[:MAX_ABOUT_CHARS]


def save_about_you(text: str) -> None:
    QSettings().setValue(ABOUT_YOU_SETTING, text.strip())


def personal_for(connection: sqlite3.Connection, marathon_id: int) -> Personal:
    """Both of the learner's notes, as a call about this marathon reads them."""
    return Personal(saved_about_you(), get_about_you(connection, marathon_id))


class AboutYouBox(QWidget):
    """A free-text note under its label, with a Save button and a count of what's left."""

    def __init__(self, label: str, hint: str, placeholder: str) -> None:
        super().__init__()
        self.key: object = None  # which note is shown
        self.saved_text = ""
        self.load: Callable[[], str] = lambda: ""
        self.store: Callable[[str], None] = lambda _: None
        self.box = QPlainTextEdit()
        self.box.setPlaceholderText(placeholder)
        self.box.setFixedHeight(BOX_HEIGHT)
        self.box.textChanged.connect(self.changed)
        self.count = make_label("meta")
        self.note = make_label("hint")
        self.error = make_label("error")
        self.error.hide()
        self.save_button = QPushButton("Save")
        self.save_button.setProperty("role", "secondary")
        self.save_button.clicked.connect(self.save)
        row = QHBoxLayout()
        row.addWidget(self.count)
        row.addStretch()
        row.addWidget(self.note)
        row.addWidget(self.save_button)
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(theme.SPACE_M)
        column.addWidget(make_label("label", label))
        column.addWidget(make_label("hint", hint))
        column.addWidget(self.box)
        column.addLayout(row)
        column.addWidget(self.error)

    def show_store(
        self, key: object, load: Callable[[], str], store: Callable[[str], None]
    ) -> None:
        """Show the note kept by `load` (which note: `key`), which Save hands to `store`.
        Shown again with edits not saved yet, it keeps them, so leaving the page and
        coming back never throws away what the learner typed."""
        if key == self.key and self.unsaved():
            return
        self.key, self.load, self.store = key, load, store
        self.show_saved()

    def unsaved(self) -> bool:
        return self.box.toPlainText().strip() != self.saved_text

    def show_saved(self) -> None:
        self.error.hide()
        try:
            text = self.load()
        except sqlite3.Error as error:
            self.error.setText(f"Couldn't read it: {error}")
            self.error.show()
            text = ""
        self.saved_text = text.strip()
        self.box.blockSignals(True)
        self.box.setPlainText(text)
        self.box.blockSignals(False)
        self.show_count()
        self.note.setText("")
        self.save_button.setEnabled(False)

    def changed(self) -> None:
        self.show_count()
        self.note.setText("")
        text = self.box.toPlainText().strip()
        self.save_button.setEnabled(
            text != self.saved_text and len(text) <= MAX_ABOUT_CHARS
        )

    def show_count(self) -> None:
        used = len(self.box.toPlainText().strip())
        self.count.setText(f"{used} / {MAX_ABOUT_CHARS}")
        self.count.setProperty("role", "error" if used > MAX_ABOUT_CHARS else "meta")
        self.count.style().polish(self.count)

    def save(self) -> None:
        text = self.box.toPlainText().strip()
        if len(text) > MAX_ABOUT_CHARS:
            return
        try:
            self.store(text)
        except sqlite3.Error as error:
            self.error.setText(f"Couldn't save it: {error}")
            self.error.show()
            return
        self.error.hide()
        self.saved_text = text
        self.save_button.setEnabled(False)
        self.note.setText("Saved. AI calls from now on read it.")
