"""Small building blocks the screens share."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QLabel, QLayout, QVBoxLayout, QWidget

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
            widget.setParent(None)
            widget.deleteLater()
        elif (inner := item.layout()) is not None:
            clear_layout(inner)


def restyle(widget: QWidget) -> None:
    # Qt applies style sheet rules for a property only when the widget is polished again.
    widget.style().unpolish(widget)
    widget.style().polish(widget)
