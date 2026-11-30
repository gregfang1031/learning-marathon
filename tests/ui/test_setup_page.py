import sqlite3
import threading
from collections.abc import Iterator

import pytest
from fakes import ScriptedChannel
from folders import attachments
from pytestqt.qtbot import QtBot

from learning_marathon.ai.channel import ChannelUnavailableError
from learning_marathon.ai.chosen import ChosenChannel
from learning_marathon.storage.database import open_database
from learning_marathon.ui import channel_settings
from learning_marathon.ui.main_window import MainWindow
from learning_marathon.ui.setup_page import setup_done


class Works:
    def test(self) -> str:
        return "It works."

    def cancel(self) -> None:
        pass  # closing the window cancels the channel in use


@pytest.fixture
def connection() -> Iterator[sqlite3.Connection]:
    connection = open_database(":memory:")
    yield connection
    connection.close()


@pytest.fixture(autouse=True)
def every_channel_works(monkeypatch: pytest.MonkeyPatch) -> None:
    # The Test button asks a channel that always works, so no real Claude Code runs.
    monkeypatch.setattr(channel_settings, "build_channel", lambda _: Works())


def window_for(qtbot: QtBot, connection: sqlite3.Connection) -> MainWindow:
    window = MainWindow(connection, ChosenChannel(ScriptedChannel([])), attachments())
    qtbot.addWidget(window)
    return window


def test_the_first_run_asks_for_a_channel_before_anything_else(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    window = window_for(qtbot, connection)
    setup = window.setup_page
    assert setup is not None
    assert window.pages.currentWidget() is setup
    assert window.top_bar.isHidden()  # no Home, Settings or AI activity yet
    assert not setup.continue_button.isEnabled()


def test_continue_opens_only_after_the_test_passes(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    window = window_for(qtbot, connection)
    setup = window.setup_page
    assert setup is not None
    setup.channels.test_button.click()
    qtbot.waitUntil(setup.continue_button.isEnabled)

    setup.channels.choices["anthropic"].click()  # another channel: test it again
    assert not setup.continue_button.isEnabled()
    setup.channels.test_button.click()
    qtbot.waitUntil(setup.continue_button.isEnabled)

    setup.continue_button.click()
    assert setup_done()
    assert window.pages.currentWidget() is window.home_page
    assert not window.top_bar.isHidden()


def test_once_set_up_the_app_opens_on_home(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    first = window_for(qtbot, connection)
    assert first.setup_page is not None
    first.setup_page.finish()
    again = window_for(qtbot, connection)
    assert again.setup_page is None
    assert again.pages.currentWidget() is again.home_page


def test_global_settings_show_the_channel_picked_in_setup(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    window = window_for(qtbot, connection)
    assert window.setup_page is not None
    window.setup_page.channels.choices["openai_compatible"].click()
    window.setup_page.finish()
    window.show()
    window.open_global_settings()
    section = window.global_settings_page.channels
    assert section is not None
    qtbot.waitUntil(lambda: section.choices["openai_compatible"].isChecked())


class Slow:
    """A channel whose test waits until the test lets it finish."""

    def __init__(self, gate: threading.Event, worked: bool = True) -> None:
        self.gate = gate
        self.worked = worked

    def test(self) -> str:
        self.gate.wait(5)
        if not self.worked:
            raise ChannelUnavailableError("Not signed in.")
        return "It works."

    def cancel(self) -> None:
        self.gate.set()


def test_a_result_for_settings_changed_meanwhile_doesnt_open_continue(
    qtbot: QtBot, connection: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    gate = threading.Event()
    monkeypatch.setattr(channel_settings, "build_channel", lambda _: Slow(gate))
    window = window_for(qtbot, connection)
    setup = window.setup_page
    assert setup is not None
    setup.channels.choices["openai_compatible"].click()
    setup.channels.test_button.click()
    address = setup.channels.forms["openai_compatible"].findChildren(
        channel_settings.SettingField
    )[0]
    address.field.setText("http://localhost:1234/v1")
    address.save()  # changed while the test runs
    gate.set()
    qtbot.waitUntil(setup.channels.test_button.isEnabled)
    assert not setup.continue_button.isEnabled()
    assert "Test again" in setup.channels.result.text()


def test_a_failed_retest_closes_continue_again(
    qtbot: QtBot, connection: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    window = window_for(qtbot, connection)
    setup = window.setup_page
    assert setup is not None
    setup.channels.test_button.click()
    qtbot.waitUntil(setup.continue_button.isEnabled)

    gate = threading.Event()
    gate.set()
    monkeypatch.setattr(
        channel_settings, "build_channel", lambda _: Slow(gate, worked=False)
    )
    setup.channels.test_button.click()
    assert not setup.continue_button.isEnabled()  # closed while it tests
    qtbot.waitUntil(setup.channels.test_button.isEnabled)
    assert not setup.continue_button.isEnabled()
    assert setup.channels.result.text() == "Not signed in."
