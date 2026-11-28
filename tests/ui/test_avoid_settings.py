import sqlite3
from collections.abc import Iterator

import pytest
from examples import BASICS
from fakes import HeldChannel, ScriptedChannel, WithProgress
from PySide6.QtWidgets import QLabel, QPushButton, QWidget
from pytestqt.qtbot import QtBot

from learning_marathon.ai.channel import AiError
from learning_marathon.ai.progress import Progress
from learning_marathon.core.avoid import SiteAddresses
from learning_marathon.storage.avoided import get_avoided_sites
from learning_marathon.storage.database import open_database
from learning_marathon.storage.marathons import add_marathon
from learning_marathon.ui.avoid_settings import (
    SiteList,
    app_avoided_sites,
    avoided_sites,
    save_app_avoided_sites,
)
from learning_marathon.ui.settings import GlobalSettingsPage, MarathonSettingsPage
from learning_marathon.ui.tasks import AiTasks


@pytest.fixture
def connection() -> Iterator[sqlite3.Connection]:
    connection = open_database(":memory:")
    yield connection
    connection.close()


def found(*sites: str) -> WithProgress:
    """A lookup reply whose search really linked to each of the sites."""
    return WithProgress(
        SiteAddresses(addresses=list(sites)),
        [Progress("found", f"https://www.{site}/", site) for site in sites],
    )


class Lists:
    """Both lists, on their pages: every marathon's in Global settings, and one
    marathon's in its own Settings."""

    def __init__(
        self, connection: sqlite3.Connection, channel: ScriptedChannel, tasks: AiTasks
    ) -> None:
        self.global_page = GlobalSettingsPage(channel, tasks)
        self.marathon_page = MarathonSettingsPage(connection, channel, tasks)
        self.every: SiteList = self.global_page.sites
        self.this: SiteList = self.marathon_page.sites

    def show_marathon(self, marathon_id: int) -> None:
        self.marathon_page.show_marathon(marathon_id, "Watercolor")


def make_lists(
    qtbot: QtBot,
    connection: sqlite3.Connection,
    channel: ScriptedChannel,
    tasks: AiTasks | None = None,
) -> tuple[Lists, int]:
    marathon_id = add_marathon(connection, BASICS)
    lists = Lists(connection, channel, tasks or AiTasks())
    qtbot.addWidget(lists.global_page)
    qtbot.addWidget(lists.marathon_page)
    lists.show_marathon(marathon_id)
    return lists, marathon_id


def texts(widget: QWidget) -> list[str]:
    return [label.text() for label in widget.findChildren(QLabel) if label.text()]


def press(site_list: SiteList, word: str) -> None:
    """Press the first row button with this word (not the field's own Add button)."""
    buttons = [
        button
        for button in site_list.findChildren(QPushButton)
        if button.text() == word and button is not site_list.add_button
    ]
    buttons[0].click()


def type_in(site_list: SiteList, text: str) -> None:
    site_list.field.setText(text)
    site_list.add_button.click()


def test_a_typed_address_is_added_to_its_list_at_once(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    lists, marathon_id = make_lists(qtbot, connection, ScriptedChannel([]))
    type_in(lists.every, "https://www.Skillshare.com/en/browse")
    type_in(lists.this, "domestika.org")

    assert app_avoided_sites() == ["skillshare.com"]
    assert get_avoided_sites(connection, marathon_id) == ["domestika.org"]
    assert avoided_sites(connection, marathon_id) == ["skillshare.com", "domestika.org"]
    assert "skillshare.com" in texts(lists.every)
    assert lists.every.field.text() == ""


def test_a_site_can_be_removed(qtbot: QtBot, connection: sqlite3.Connection) -> None:
    save_app_avoided_sites(["skillshare.com", "udemy.com"])
    lists, _ = make_lists(qtbot, connection, ScriptedChannel([]))
    press(lists.every, "Remove")
    assert app_avoided_sites() == ["udemy.com"]
    assert "skillshare.com" not in texts(lists.every)


def test_a_typed_name_is_looked_up_and_its_addresses_suggested(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    channel = ScriptedChannel([found("domestika.org", "domestika.com")])
    lists, marathon_id = make_lists(qtbot, connection, channel)
    type_in(lists.this, "Domestika")

    qtbot.waitUntil(lambda: "Found: domestika.org" in texts(lists.this))
    assert get_avoided_sites(connection, marathon_id) == []  # nothing added unasked
    (call,) = lists.this.tasks.activity.calls  # the lookup shows in AI activity
    assert call.activity.title == "Looking up “Domestika”" and call.state == "done"
    assert "<site_name>\nDomestika\n</site_name>" in channel.requests[0].task
    press(lists.this, "Add")  # the first suggestion
    press(lists.this, "Dismiss")  # the second
    assert get_avoided_sites(connection, marathon_id) == ["domestika.org"]
    assert not any(text.startswith("Found:") for text in texts(lists.this))


def test_a_name_with_no_address_found_says_so(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    lists, _ = make_lists(qtbot, connection, ScriptedChannel([found()]))
    type_in(lists.every, "Nowhere Academy")
    qtbot.waitUntil(lambda: not lists.every.tasks.busy)
    assert lists.every.note.text().startswith("No address found for “Nowhere Academy”")


def test_a_failed_lookup_says_why(qtbot: QtBot, connection: sqlite3.Connection) -> None:
    channel = ScriptedChannel([AiError("Claude Code isn't signed in.")])
    tasks = AiTasks()
    lists, _ = make_lists(qtbot, connection, channel, tasks)
    type_in(lists.every, "Domestika")
    qtbot.waitUntil(lambda: "signed in" in lists.every.note.text())
    assert not tasks.busy  # the failed lookup no longer holds up other AI steps


def test_a_lookup_waits_for_another_ai_task(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    tasks = AiTasks()
    channel = ScriptedChannel([])
    lists, marathon_id = make_lists(qtbot, connection, channel, tasks)
    tasks.start(marathon_id, "Module 2")
    type_in(lists.this, "Domestika")
    assert lists.this.note.text() == tasks.wait_note()
    assert channel.requests == []


def test_a_lookup_finishing_in_another_marathon_lands_in_its_own_list(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    channel = HeldChannel([found("domestika.org")])
    tasks = AiTasks()
    lists, first = make_lists(qtbot, connection, channel, tasks)
    type_in(lists.this, "Domestika")
    assert tasks.busy_for_another(first)  # even this marathon's own steps wait for it
    assert not lists.this.activity_hint.isHidden()  # points to its steps
    second = add_marathon(connection, BASICS)
    lists.show_marathon(second)
    channel.release()

    qtbot.waitUntil(lambda: not tasks.busy)
    assert not any(text.startswith("Found:") for text in texts(lists.this))
    lists.show_marathon(first)
    assert "Found: domestika.org" in texts(lists.this)


def test_a_lookup_in_global_settings_needs_no_open_marathon(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    tasks = AiTasks()
    channel = HeldChannel([found("domestika.org")])
    lists, _ = make_lists(qtbot, connection, channel, tasks)
    type_in(lists.every, "Domestika")
    assert tasks.busy and tasks.busy_for_another(None)  # every other AI step waits
    channel.release()
    qtbot.waitUntil(lambda: not tasks.busy)
    assert "Found: domestika.org" in texts(lists.every)
