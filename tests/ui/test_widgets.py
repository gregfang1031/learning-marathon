from PySide6.QtCore import QEvent, QObject
from PySide6.QtWidgets import QApplication, QFrame, QLabel, QVBoxLayout, QWidget
from pytestqt.qtbot import QtBot

from learning_marathon.ui.widgets import clear_layout


class WindowsShown(QObject):
    """Notes every widget shown as a window of its own, even one deleted a moment later."""

    def __init__(self) -> None:
        super().__init__()
        self.names: list[str] = []

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if (
            event.type() == QEvent.Type.Show
            and isinstance(watched, QWidget)
            and watched.isWindow()
        ):
            self.names.append(type(watched).__name__)
        return False


def test_a_card_drawn_again_at_once_opens_no_windows(
    qtbot: QtBot, qapp: QApplication
) -> None:
    card = QWidget()
    qtbot.addWidget(card)
    column = QVBoxLayout(card)
    card.show()
    shown = WindowsShown()
    qapp.installEventFilter(shown)
    # Widgets added to a card on screen are shown a moment later, not at once. A card
    # drawn again before then (progress coming in fast) clears them first.
    column.addWidget(QLabel("A line"))
    inner = QVBoxLayout()  # a layout inside a layout, as cards are built
    inner.addWidget(QFrame())
    column.addLayout(inner)

    clear_layout(column)
    qtbot.wait(50)  # the moment in which they would be shown
    qapp.removeEventFilter(shown)

    assert shown.names == []
    assert column.count() == 0
