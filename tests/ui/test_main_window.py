import sqlite3
from collections.abc import Iterator

import pytest
from PySide6.QtCore import QDate
from pytestqt.qtbot import QtBot

from learning_marathon.storage.database import open_database
from learning_marathon.storage.marathons import get_marathon
from learning_marathon.ui.main_window import MainWindow


@pytest.fixture
def connection() -> Iterator[sqlite3.Connection]:
    connection = open_database(":memory:")
    yield connection
    connection.close()


@pytest.fixture
def window(qtbot: QtBot, connection: sqlite3.Connection) -> MainWindow:
    window = MainWindow(connection)
    qtbot.addWidget(window)
    return window


def test_window_has_app_title(window: MainWindow) -> None:
    assert window.windowTitle() == "Learning Marathon"


def test_window_opens_on_the_basics_form(window: MainWindow) -> None:
    assert window.pages.currentWidget() is window.basics_form


def test_submitting_the_form_saves_a_marathon(
    window: MainWindow, connection: sqlite3.Connection
) -> None:
    form = window.basics_form
    form.topic.setText("Chess")
    form.goal.setPlainText("Beat a friend at chess")
    form.start_date.setDate(QDate(2026, 12, 1))
    form.end_date.setDate(QDate(2027, 1, 31))

    form.start_button.click()

    marathon = get_marathon(connection, 1)
    assert marathon is not None
    assert marathon.basics.topic == "Chess"
    assert window.statusBar().currentMessage() == "Marathon saved."


def test_a_failed_save_is_shown_in_the_window(
    window: MainWindow, connection: sqlite3.Connection
) -> None:
    form = window.basics_form
    form.topic.setText("Chess")
    form.goal.setPlainText("Beat a friend at chess")
    connection.close()  # any database error will do

    form.start_button.click()

    message = window.statusBar().currentMessage()
    assert message.startswith("Couldn't save the marathon")
