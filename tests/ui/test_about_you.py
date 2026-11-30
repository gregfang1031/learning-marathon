"""The learner's notes about themselves in Settings, and the calls that read them."""

import sqlite3
from collections.abc import Iterator

import pytest
from examples import BASICS
from fakes import ScriptedChannel
from folders import attachments
from pytestqt.qtbot import QtBot

from learning_marathon.core.chat import ChatReply
from learning_marathon.storage.database import open_database
from learning_marathon.storage.interviews import SavedInterview, save_interview
from learning_marathon.storage.marathons import add_marathon, get_about_you
from learning_marathon.storage.plans import (
    SavedModule,
    SavedTrack,
    save_module_tracks,
    save_outline,
)
from learning_marathon.ui.about_you import (
    MAX_ABOUT_CHARS,
    personal_for,
    saved_about_you,
)
from learning_marathon.ui.chat_panel import ChatPanel
from learning_marathon.ui.main_window import MainWindow
from learning_marathon.ui.settings import GlobalSettingsPage, MarathonSettingsPage
from learning_marathon.ui.tasks import AiTasks


@pytest.fixture
def connection() -> Iterator[sqlite3.Connection]:
    connection = open_database(":memory:")
    yield connection
    connection.close()


def test_the_note_for_every_marathon_is_saved_in_global_settings(qtbot: QtBot) -> None:
    page = GlobalSettingsPage(ScriptedChannel([]), AiTasks())  # type: ignore[arg-type]
    qtbot.addWidget(page)
    box = page.about_you
    assert not box.save_button.isEnabled()
    box.box.setPlainText("I learn by making things.")
    box.save_button.click()
    assert saved_about_you() == "I learn by making things."
    assert "Saved" in box.note.text()
    box.box.setPlainText("x" * (MAX_ABOUT_CHARS + 1))
    assert not box.save_button.isEnabled()
    assert box.count.text() == f"{MAX_ABOUT_CHARS + 1} / {MAX_ABOUT_CHARS}"


def test_each_marathon_keeps_its_own_note(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    first, second = add_marathon(connection, BASICS), add_marathon(connection, BASICS)
    page = MarathonSettingsPage(connection, ScriptedChannel([]), AiTasks())  # type: ignore[arg-type]
    qtbot.addWidget(page)
    page.show_marathon(first, "Watercolor")
    page.about_you.box.setPlainText("Weekends only.")
    page.about_you.save_button.click()
    page.show_marathon(second, "Other")
    assert page.about_you.box.toPlainText() == ""
    assert get_about_you(connection, first) == "Weekends only."


def chat_on_a_plan(
    qtbot: QtBot, connection: sqlite3.Connection, channel: ScriptedChannel
) -> tuple[ChatPanel, int]:
    marathon_id = add_marathon(connection, BASICS)
    save_interview(connection, marathon_id, SavedInterview("Watercolor", [], []))
    save_outline(
        connection, marathon_id, "o", [SavedModule("Washes", "f", "", "o", 60)]
    )
    save_module_tracks(connection, marathon_id, 1, [SavedTrack("Flat", "k", ["s"], 20)])
    panel = ChatPanel(connection, channel, AiTasks(), attachments())  # type: ignore[arg-type]
    qtbot.addWidget(panel)
    panel.show_marathon(marathon_id)
    return panel, marathon_id


def send(qtbot: QtBot, panel: ChatPanel, text: str) -> None:
    panel.input.setPlainText(text)
    panel.send_button.click()
    qtbot.waitUntil(lambda: panel.waiting is None, timeout=5000)


def test_a_chat_reads_both_notes_unless_its_box_is_unticked(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    from learning_marathon.storage.marathons import set_about_you
    from learning_marathon.ui.about_you import save_about_you

    reply = ChatReply(reply="Sure.", title="Help")
    channel = ScriptedChannel([reply, reply, reply])
    panel, marathon_id = chat_on_a_plan(qtbot, connection, channel)
    save_about_you("No budget.")
    set_about_you(connection, marathon_id, "Weekends only.")
    send(qtbot, panel, "Hi")
    assert "<learner_profile>\nNo budget." in channel.requests[0].task
    assert "<marathon_profile>\nWeekends only." in channel.requests[0].task

    panel.use_profile.setChecked(False)  # kept with this chat
    send(qtbot, panel, "Again")
    assert "<learner_profile>" not in channel.requests[1].task
    panel.new_chat()
    assert panel.use_profile.isChecked()  # a new chat starts with it on
    panel.use_profile.setChecked(False)
    send(qtbot, panel, "New chat, no profile")
    assert "<learner_profile>" not in channel.requests[2].task
    sessions = [panel.sessions.itemData(row) for row in range(panel.sessions.count())]
    assert len(sessions) == 2
    panel.pick_session(0)
    assert not panel.use_profile.isChecked()


def test_the_memory_view_shows_the_notes_when_they_are_used(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    from learning_marathon.ui.about_you import save_about_you

    panel, _ = chat_on_a_plan(qtbot, connection, ScriptedChannel([]))
    save_about_you("No budget.")
    panel.memory_button.click()
    assert "No budget." in panel.memory_view.toPlainText()
    panel.use_profile.setChecked(False)
    assert "No budget." not in panel.memory_view.toPlainText()


def test_edit_profile_in_the_chat_opens_global_settings(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    window = MainWindow(connection, ScriptedChannel([]), attachments())  # type: ignore[arg-type]
    qtbot.addWidget(window)
    window.plan_page.chat.edit_profile.emit()
    assert window.pages.currentWidget() is window.global_settings_page


def test_personal_for_reads_both_notes(connection: sqlite3.Connection) -> None:
    from learning_marathon.storage.marathons import set_about_you
    from learning_marathon.ui.about_you import save_about_you

    marathon_id = add_marathon(connection, BASICS)
    save_about_you("Everywhere.")
    set_about_you(connection, marathon_id, "Here.")
    personal = personal_for(connection, marathon_id)
    assert (personal.everywhere, personal.this_marathon) == ("Everywhere.", "Here.")


def test_the_outline_and_module_1_are_written_with_the_notes(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    from learning_marathon.ai.channel import AiError
    from learning_marathon.core.plan import PlanOutline
    from learning_marathon.ui.about_you import save_about_you
    from learning_marathon.ui.building_page import BuildingPage

    outline = PlanOutline.model_validate(
        {
            "overview": "o",
            "modules": [
                {
                    "title": "W",
                    "focus": "f",
                    "builds_on": "",
                    "outcome": "o",
                    "minutes": 60,
                }
            ],
        }
    )
    channel = ScriptedChannel([outline, AiError("Stop here.")])
    page = BuildingPage(connection, channel, AiTasks())  # type: ignore[arg-type]
    qtbot.addWidget(page)
    marathon_id = add_marathon(connection, BASICS)
    save_about_you("No budget.")
    page.start(marathon_id, BASICS, SavedInterview("Watercolor", [], []))
    qtbot.waitUntil(lambda: len(channel.requests) == 2, timeout=5000)
    assert all("<learner_profile>\nNo budget." in r.task for r in channel.requests)


def test_a_module_check_is_sent_the_notes(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    from learning_marathon.ai.channel import AiError
    from learning_marathon.storage.plans import get_plan
    from learning_marathon.ui.about_you import save_about_you
    from learning_marathon.ui.plan_page import PlanPage

    channel = ScriptedChannel([AiError("Stop here.")])
    marathon_id = add_marathon(connection, BASICS)
    save_interview(connection, marathon_id, SavedInterview("Watercolor", [], []))
    save_outline(
        connection, marathon_id, "o", [SavedModule("Washes", "f", "", "o", 60)]
    )
    save_module_tracks(connection, marathon_id, 1, [SavedTrack("Flat", "k", ["s"], 20)])
    save_about_you("No budget.")
    page = PlanPage(connection, channel, AiTasks(), attachments())  # type: ignore[arg-type]
    qtbot.addWidget(page)
    plan = get_plan(connection, marathon_id)
    assert plan is not None
    page.show_plan(marathon_id, "Watercolor", BASICS, plan)
    page.start_check(0, None)
    qtbot.waitUntil(lambda: page.check_run is None, timeout=5000)
    assert "<learner_profile>\nNo budget." in channel.requests[0].task


def test_use_my_profile_starts_on_in_another_marathons_new_chat(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    panel, _ = chat_on_a_plan(qtbot, connection, ScriptedChannel([]))
    panel.use_profile.setChecked(False)
    other = add_marathon(connection, BASICS)
    panel.show_marathon(other)
    assert panel.session_id is None and panel.use_profile.isChecked()


def test_use_my_profile_changed_during_the_first_reply_is_kept(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    from fakes import HeldChannel

    from learning_marathon.storage.chats import list_sessions

    channel = HeldChannel([ChatReply(reply="Sure.", title="Help")])
    panel, marathon_id = chat_on_a_plan(qtbot, connection, channel)
    panel.input.setPlainText("Hi")
    panel.send_button.click()
    panel.use_profile.setChecked(False)  # while "Writing a reply…"
    channel.release()
    qtbot.waitUntil(lambda: panel.waiting is None, timeout=5000)
    (session,) = list_sessions(connection, marathon_id)
    assert not session.use_profile and not panel.use_profile.isChecked()


def test_notes_typed_but_not_saved_stay_when_the_page_is_shown_again(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    page = GlobalSettingsPage(ScriptedChannel([]), AiTasks())  # type: ignore[arg-type]
    qtbot.addWidget(page)
    page.show()
    page.about_you.box.setPlainText("Half written")
    page.hide()
    page.show()
    assert page.about_you.box.toPlainText() == "Half written"
    assert page.about_you.save_button.isEnabled()

    first, second = add_marathon(connection, BASICS), add_marathon(connection, BASICS)
    settings = MarathonSettingsPage(connection, ScriptedChannel([]), AiTasks())  # type: ignore[arg-type]
    qtbot.addWidget(settings)
    settings.show_marathon(first, "Watercolor")
    settings.about_you.box.setPlainText("Not saved yet")
    settings.show_marathon(first, "Watercolor")  # back from the Plan tab
    assert settings.about_you.box.toPlainText() == "Not saved yet"
    settings.show_marathon(second, "Other")  # another marathon shows its own
    assert settings.about_you.box.toPlainText() == ""


def test_save_is_on_only_for_a_change_that_fits(qtbot: QtBot) -> None:
    page = GlobalSettingsPage(ScriptedChannel([]), AiTasks())  # type: ignore[arg-type]
    qtbot.addWidget(page)
    box = page.about_you
    box.box.setPlainText("Same")
    box.save_button.click()
    box.box.setPlainText("Same  \n")  # nothing new once trimmed
    assert not box.save_button.isEnabled()
    box.box.setPlainText("x" * MAX_ABOUT_CHARS + "   ")  # fits once trimmed
    assert box.save_button.isEnabled()


def test_the_activity_tab_says_when_the_notes_go_with_a_call() -> None:
    from learning_marathon.ui.activity import module_based_on

    assert "your profile" in module_based_on("Washes", 60, 8, [], profile=True)
    assert "your profile" not in module_based_on("Washes", 60, 8, [])
