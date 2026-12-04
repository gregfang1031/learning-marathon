"""Small building blocks the screens share."""

from typing import Literal

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtGui import QIcon, QKeyEvent
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLayout,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from learning_marathon.ui import theme

# Shown while the plan is written and on the plan page, for a module whose search results the
# app couldn't read.
UNREADABLE_NOTICE = (
    "Claude Code searched the web, but the app couldn't read the results, so this module has "
    "no sources yet. Update Claude Code. If it's already up to date, update Learning Marathon."
)


def make_label(role: str, text: str = "") -> QLabel:
    label = QLabel(text)
    label.setProperty("role", role)
    label.setWordWrap(True)
    # The text can come from the AI or the learner, so tags in it ("<div>") stay as written.
    label.setTextFormat(Qt.TextFormat.PlainText)
    return label


def make_card() -> QFrame:
    """A card with a soft shadow and room inside; add widgets to `card_layout(card)`."""
    card = QFrame()
    card.setProperty("role", "card")
    theme.add_card_shadow(card)
    inside = QVBoxLayout(card)
    inside.setContentsMargins(*[theme.CARD_PADDING] * 4)
    inside.setSpacing(theme.FIELD_SPACING // 2)
    return card


def card_layout(card: QFrame) -> QVBoxLayout:
    inside = card.layout()
    assert isinstance(inside, QVBoxLayout)
    return inside


def clear_layout(layout: QLayout) -> None:
    while layout.count():
        item = layout.takeAt(0)
        if item is None:
            break
        if (widget := item.widget()) is not None:
            # Detach it now, so it's gone from the card at once, then let Qt delete it.
            # It is hidden first: a widget with no parent is a window of its own, and one
            # still marked visible would flash on screen as a window until it is deleted.
            widget.hide()
            widget.setParent(None)
            widget.deleteLater()
        elif (inner := item.layout()) is not None:
            clear_layout(inner)


def restyle(widget: QWidget) -> None:
    # Qt applies style sheet rules for a property only when the widget is polished again.
    widget.style().unpolish(widget)
    widget.style().polish(widget)


IconTone = Literal["muted", "text", "accent", "on_accent", "warning", "error"]


class IconLabel(QLabel):
    """One of the icons in `ui/icons/`, drawn in a theme color.

    A style sheet can't color an icon drawn in a label, so the label redraws it whenever the
    app's colors change (a Windows or Settings switch between light and dark).
    """

    def __init__(self, name: str, tone: IconTone = "muted") -> None:
        super().__init__()
        self.name = name
        self.tone: IconTone = tone
        self.setFixedSize(theme.ICON_SIZE, theme.ICON_SIZE)
        self.redraw()

    def changeEvent(self, event: QEvent) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.Type.PaletteChange:
            self.redraw()

    def redraw(self) -> None:
        icon = theme_icon(self.name, self.tone)
        self.setPixmap(icon.pixmap(theme.ICON_SIZE, theme.ICON_SIZE))


def theme_icon(name: str, tone: IconTone = "muted") -> QIcon:
    """An icon from `ui/icons/` in the current theme's color for `tone`."""
    palette = theme.current_palette
    color = {
        "muted": palette.text_muted,
        "text": palette.text,
        "accent": palette.accent,
        "on_accent": palette.on_accent,
        "warning": palette.warning,
        "error": palette.error,
    }[tone]
    return QIcon(theme.icon_url(name, color))


class IconButton(QPushButton):
    """A button with an icon beside its word; the icon follows light and dark mode."""

    def __init__(self, icon: str, text: str, role: str = "secondary") -> None:
        super().__init__(text)
        self.icon_name = icon
        # On the one solid main button the icon matches its light text.
        self.tone: IconTone = "on_accent" if role == "primary" else "text"
        self.setProperty("role", role)
        self.setIcon(theme_icon(icon, self.tone))

    def changeEvent(self, event: QEvent) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.Type.PaletteChange:
            self.setIcon(theme_icon(self.icon_name, self.tone))


def make_chip(icon: str, text: str) -> QFrame:
    """A small rounded chip: an icon with a word or number, never an icon alone."""
    chip = QFrame()
    chip.setProperty("role", "chip")
    # Always the same height, so its round ends stay round wherever it sits.
    chip.setFixedHeight(theme.CHIP_HEIGHT)
    row = QHBoxLayout(chip)
    row.setContentsMargins(theme.SPACE_S + 2, 2, theme.SPACE_S + 4, 2)
    row.setSpacing(theme.SPACE_S)
    row.addWidget(IconLabel(icon))
    label = make_label("chip_text", text)
    label.setWordWrap(False)
    row.addWidget(label)
    return chip


def chip_row(chips: list[QFrame]) -> QHBoxLayout:
    row = QHBoxLayout()
    row.setSpacing(theme.SPACE_S)
    for chip in chips:
        row.addWidget(chip)
    row.addStretch()
    return row


def make_stat(value: str, label: str) -> QFrame:
    """A small tile: a big value with a word under it."""
    tile = QFrame()
    tile.setProperty("role", "stat")
    column = QVBoxLayout(tile)
    column.setContentsMargins(
        theme.SPACE_M, theme.SPACE_S, theme.SPACE_M, theme.SPACE_S
    )
    column.setSpacing(0)
    column.addWidget(make_label("stat_value", value))
    column.addWidget(make_label("stat_label", label))
    return tile


class CircleLabel(QLabel):
    """A module's number in a circle: filled for the module the learner is on, a check once
    it is finished, outlined for the rest."""

    def __init__(self, number: int) -> None:
        super().__init__()
        self.number = number
        self.state = "upcoming"
        self.setProperty("role", "circle")
        self.setFixedSize(theme.CIRCLE_SIZE, theme.CIRCLE_SIZE)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.set_state("upcoming")

    def set_state(self, state: str) -> None:
        self.state = state
        self.setProperty("state", state)
        restyle(self)
        self.draw()

    def changeEvent(self, event: QEvent) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.Type.PaletteChange:
            self.draw()

    def draw(self) -> None:
        if self.state == "done":
            icon = theme_icon("check", "accent")
            self.setPixmap(icon.pixmap(theme.ICON_SIZE, theme.ICON_SIZE))
        else:
            self.setText(str(self.number))


# Each search lists the first few titles it found and counts the rest, so a run of eight
# searches stays readable.
TITLES_PER_SEARCH = 3


class SearchLines(QWidget):
    """One web search: its query and how many results it found, then the first titles."""

    def __init__(self, query: str) -> None:
        super().__init__()
        self.found = 0
        self.text = query
        self.query = make_label("search", f"“{query}”" if query else "Search results")
        self.count = make_chip("link", "")
        self.count.setVisible(False)
        heading = QHBoxLayout()
        heading.setSpacing(theme.SPACE_S)
        heading.addWidget(IconLabel("search"), alignment=Qt.AlignmentFlag.AlignTop)
        heading.addWidget(self.query, stretch=1)
        heading.addWidget(self.count, alignment=Qt.AlignmentFlag.AlignTop)
        self.titles = QVBoxLayout()
        self.titles.setContentsMargins(theme.RESULT_INDENT + theme.ICON_SIZE, 0, 0, 0)
        self.titles.setSpacing(0)
        self.more = make_label("result")
        self.more.setVisible(False)
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(2)
        column.addLayout(heading)
        column.addLayout(self.titles)
        self.titles.addWidget(self.more)

    def add_result(self, title: str) -> None:
        self.found += 1
        chip_text = next(
            label
            for label in self.count.findChildren(QLabel)
            if label.property("role") == "chip_text"
        )
        chip_text.setText(f"{self.found} {'result' if self.found == 1 else 'results'}")
        self.count.setVisible(True)
        if self.found <= TITLES_PER_SEARCH:
            # Before the "and N more" line, which stays last.
            self.titles.insertWidget(
                self.titles.count() - 1, make_label("result", title)
            )
        else:
            self.more.setText(f"and {self.found - TITLES_PER_SEARCH} more")
            self.more.setVisible(True)


class SendOnEnter(QObject):
    """Enter sends the message; Shift+Enter starts a new line."""

    def __init__(self, box: QPlainTextEdit, send: QPushButton) -> None:
        super().__init__(box)
        self.send = send
        box.installEventFilter(self)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if (
            event.type() == QEvent.Type.KeyPress
            and isinstance(event, QKeyEvent)
            and event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)
            and not event.modifiers() & Qt.KeyboardModifier.ShiftModifier
        ):
            if self.send.isEnabled():
                self.send.click()
            return True
        return super().eventFilter(watched, event)
