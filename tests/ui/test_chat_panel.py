import re
import sqlite3
from collections.abc import Iterator

import pytest
from examples import BASICS
from fakes import HeldChannel, ScriptedChannel, WithProgress
from PySide6.QtCore import QSettings, Qt
from PySide6.QtWidgets import QLabel, QWidget
from pytestqt.qtbot import QtBot

from learning_marathon.ai.channel import AiError
from learning_marathon.ai.progress import Progress
from learning_marathon.core.chat import ChatReply, SummaryReply
from learning_marathon.storage.chats import (
    About,
    ChatMessage,
    add_exchange,
    get_messages,
    get_session,
    list_sessions,
    start_session,
)
from learning_marathon.storage.database import open_database
from learning_marathon.storage.marathons import add_marathon
from learning_marathon.storage.plans import (
    SavedModule,
    SavedTrack,
    get_plan,
    save_module_tracks,
    save_outline,
)
from learning_marathon.ui.chat_panel import ChatPanel, about_choices, render_markdown
from learning_marathon.ui.plan_page import PlanPage
from learning_marathon.ui.settings import CHAT_FOLD_SETTING, CHAT_KEEP_SETTING
from learning_marathon.ui.tasks import AiTasks

TRACKS = [
    SavedTrack("Flat wash", "Load the brush fully.", ["Tape the paper."], 20),
    SavedTrack("Graded wash", "Add water each stroke.", ["Paint a fade."], 40),
]
MODULES = [
    SavedModule("Kit and washes", "Flat washes.", "", "Six rectangles.", 150),
    SavedModule("Mixing", "Greens.", "The washes.", "A swatch chart.", 300),
]


@pytest.fixture
def connection() -> Iterator[sqlite3.Connection]:
    connection = open_database(":memory:")
    yield connection
    connection.close()


def marathon(connection: sqlite3.Connection) -> int:
    marathon_id = add_marathon(connection, BASICS)
    save_outline(connection, marathon_id, "From washes to a lake.", MODULES)
    save_module_tracks(connection, marathon_id, 1, TRACKS)
    return marathon_id


def make_panel(
    qtbot: QtBot,
    connection: sqlite3.Connection,
    channel: ScriptedChannel,
    tasks: AiTasks | None = None,
) -> tuple[ChatPanel, int]:
    marathon_id = marathon(connection)
    panel = ChatPanel(connection, channel, tasks or AiTasks())  # type: ignore[arg-type]
    qtbot.addWidget(panel)
    panel.show_marathon(marathon_id)
    panel.show()
    return panel, marathon_id


def reply(text: str = "Wet the paper evenly.", title: str = "Wash help") -> ChatReply:
    return ChatReply(reply=text, title=title)


def texts(widget: QWidget) -> list[str]:
    return [
        label.text()
        for label in widget.findChildren(QLabel)
        if label.isVisibleTo(widget) and label.text()
    ]


def send(qtbot: QtBot, panel: ChatPanel, text: str) -> None:
    panel.input.setPlainText(text)
    panel.send_button.click()
    qtbot.waitUntil(lambda: panel.waiting is None, timeout=5000)


def choose_about(panel: ChatPanel, about_title: str) -> None:
    for row in range(panel.about.count()):
        if panel.about_at(row).title == about_title:
            panel.about.setCurrentIndex(row)
            return
    raise AssertionError(f"No {about_title!r} in the About list.")


def test_a_message_can_be_about_the_marathon_a_module_or_a_written_track(
    connection: sqlite3.Connection,
) -> None:
    plan = get_plan(connection, marathon(connection))
    assert about_choices(plan) == [
        About(),
        About(1, None, "Kit and washes"),
        About(1, 1, "Flat wash"),
        About(1, 2, "Graded wash"),
        About(2, None, "Mixing"),  # not written yet, so no tracks
    ]


def test_a_reply_is_saved_with_its_message_and_names_the_chat(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    channel = ScriptedChannel([reply()])
    panel, marathon_id = make_panel(qtbot, connection, channel)
    choose_about(panel, "Graded wash")
    send(qtbot, panel, "Why does my fade stripe?")

    (session,) = list_sessions(connection, marathon_id)
    assert session.title == "Wash help"
    about = About(1, 2, "Graded wash")
    assert get_messages(connection, session.id) == [
        ChatMessage("learner", "Why does my fade stripe?", about),
        ChatMessage("ai", "Wet the paper evenly.", about),
    ]
    assert panel.sessions.currentText() == "Wash help"
    qtbot.waitUntil(lambda: "Wet the paper evenly." in " ".join(texts(panel)))
    # The call was sent the track in full and the learner's plan, and could search.
    request = channel.requests[0]
    assert request.web_search
    assert "Track 2 of module 1." in request.task
    assert "Add water each stroke." in request.task
    assert "Module 2: Mixing (not written yet)" in request.task


def test_the_latest_exchanges_are_sent_word_for_word(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    channel = ScriptedChannel([reply("First answer."), reply("Second answer.")])
    panel, _ = make_panel(qtbot, connection, channel)
    send(qtbot, panel, "First question")
    send(qtbot, panel, "Second question")
    task = channel.requests[1].task
    assert "Learner (about the whole marathon): First question" in task
    assert "You: First answer." in task


def test_enter_sends_and_shift_enter_starts_a_new_line(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    channel = ScriptedChannel([reply()])
    panel, marathon_id = make_panel(qtbot, connection, channel)
    panel.input.setPlainText("Line one")
    panel.input.moveCursor(panel.input.textCursor().MoveOperation.End)
    qtbot.keyClick(panel.input, Qt.Key.Key_Return, Qt.KeyboardModifier.ShiftModifier)
    assert panel.waiting is None and panel.input.toPlainText() == "Line one\n"
    qtbot.keyClick(panel.input, Qt.Key.Key_Return)
    qtbot.waitUntil(lambda: bool(list_sessions(connection, marathon_id)))


def test_a_failed_first_message_keeps_no_chat_and_gives_the_text_back(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    channel = ScriptedChannel([AiError("Claude Code isn't signed in.")])
    panel, marathon_id = make_panel(qtbot, connection, channel)
    send(qtbot, panel, "Hello?")
    assert list_sessions(connection, marathon_id) == []
    assert panel.session_id is None
    assert panel.input.toPlainText() == "Hello?"
    assert "Claude Code isn't signed in." in panel.error.text()
    assert panel.error.isVisibleTo(panel)


def test_only_links_from_the_replys_own_searches_can_be_clicked(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    channel = ScriptedChannel(
        [
            WithProgress(
                reply(
                    "See [this](https://example.org/a) and [that](https://made.up/b)"
                ),
                [Progress("found", "https://example.org/a", "A")],
            )
        ]
    )
    panel, marathon_id = make_panel(qtbot, connection, channel)
    send(qtbot, panel, "A good lesson?")
    (session,) = list_sessions(connection, marathon_id)
    saved = get_messages(connection, session.id)[1].text
    assert "https://made.up/b" not in saved
    assert "1 link was left out" in saved


def test_html_in_a_reply_shows_as_text_and_www_names_are_not_links() -> None:
    html = render_markdown(
        "**Bold** <a href='https://x.y'>raw</a> www.made.up [ok](https://example.org)"
    )
    assert re.findall(r'href="([^"]*)"', html) == ["https://example.org"]
    assert "&lt;a href" in html


def test_once_enough_exchanges_pile_up_the_oldest_are_folded_into_the_summary(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    QSettings().setValue(CHAT_KEEP_SETTING, 6)
    QSettings().setValue(CHAT_FOLD_SETTING, 5)
    panel, marathon_id = make_panel(qtbot, connection, ScriptedChannel([]))
    session_id = start_session(
        connection,
        marathon_id,
        ChatMessage("learner", "Q1"),
        ChatMessage("ai", "A1"),
    )
    for number in range(2, 6):
        add_exchange(
            connection,
            session_id,
            ChatMessage("learner", f"Q{number}"),
            ChatMessage("ai", f"A{number}"),
        )
    panel.channel = channel = ScriptedChannel(
        [reply("A6"), SummaryReply(summary="Asked five things."), reply("A7")]
    )
    panel.session_id = session_id
    panel.redraw()
    send(qtbot, panel, "Q6")  # the sixth exchange: the oldest five are folded
    qtbot.waitUntil(lambda: not panel.folding, timeout=5000)
    session = get_session(connection, session_id)
    assert session is not None
    assert (session.summary, session.folded) == ("Asked five things.", 5)
    summary_task = channel.requests[1].task
    assert "Q5" in summary_task and "Q6" not in summary_task

    send(qtbot, panel, "Q7")
    task = channel.requests[2].task
    assert "Asked five things." in task
    assert "Q5" not in task and "Learner (about the whole marathon): Q6" in task


def test_a_failed_summary_loses_nothing(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    QSettings().setValue(CHAT_KEEP_SETTING, 5)
    QSettings().setValue(CHAT_FOLD_SETTING, 5)
    channel = ScriptedChannel(
        [reply("A1"), reply("A2"), reply("A3"), reply("A4"), reply("A5")]
        + [AiError("Timed out."), reply("A6")]
    )
    panel, marathon_id = make_panel(qtbot, connection, channel)
    for number in range(1, 6):
        send(qtbot, panel, f"Q{number}")
    qtbot.waitUntil(lambda: not panel.folding, timeout=5000)
    assert "summary couldn't be updated" in panel.error.text()
    (session,) = list_sessions(connection, marathon_id)
    assert session.folded == 0
    channel.replies.insert(1, SummaryReply(summary="All five."))
    send(qtbot, panel, "Q6")
    assert "Q1" in channel.requests[6].task  # still sent word for word
    qtbot.waitUntil(lambda: not panel.folding, timeout=5000)
    saved = get_session(connection, session.id)
    assert saved is not None and saved.folded == 5


def test_the_memory_view_shows_what_the_next_message_is_sent_with(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    panel, _ = make_panel(qtbot, connection, ScriptedChannel([]))
    choose_about(panel, "Flat wash")
    panel.memory_button.click()
    shown = panel.memory_view.toPlainText()
    assert "Track 1 of module 1." in shown
    assert "Load the brush fully." in shown
    assert shown.endswith("Then your new message.")
    assert not panel.message_scroll.isVisibleTo(panel)


def test_a_chat_can_be_renamed_and_deleted(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    panel, marathon_id = make_panel(qtbot, connection, ScriptedChannel([reply()]))
    send(qtbot, panel, "Hi")
    panel.start_rename()
    panel.rename_box.setText("My washes")
    panel.finish_rename()
    assert list_sessions(connection, marathon_id)[0].title == "My washes"
    assert panel.sessions.currentText() == "My washes"

    panel.delete_button.click()
    assert panel.confirm.isVisibleTo(panel)
    assert list_sessions(connection, marathon_id)  # nothing gone before the yes
    panel.confirm_yes.click()
    assert list_sessions(connection, marathon_id) == []
    assert panel.sessions.currentText() == "New chat"


def test_past_chats_reopen_and_new_starts_an_empty_one(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    panel, marathon_id = make_panel(qtbot, connection, ScriptedChannel([reply()]))
    send(qtbot, panel, "Hi")
    panel.new_chat()
    assert panel.session_id is None
    assert "Wet the paper evenly." not in " ".join(texts(panel))
    panel.pick_session(panel.sessions.findText("Wash help"))
    qtbot.waitUntil(lambda: "Wet the paper evenly." in " ".join(texts(panel)))
    # The last-used chat opens when the marathon is shown again.
    other = ChatPanel(connection, ScriptedChannel([]), AiTasks())  # type: ignore[arg-type]
    qtbot.addWidget(other)
    other.show_marathon(marathon_id)
    assert other.session_id == list_sessions(connection, marathon_id)[0].id


def test_the_chat_runs_beside_other_ai_work_and_channel_switches_wait(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    tasks = AiTasks()
    tasks.start(1, "Kit and washes")  # a module is being written
    channel = HeldChannel([reply()])
    panel, _ = make_panel(qtbot, connection, channel, tasks)
    panel.input.setPlainText("Can I ask while it writes?")
    panel.send_button.click()
    assert panel.waiting is not None
    assert not panel.send_button.isEnabled()  # one reply at a time
    tasks.finish(1)
    assert tasks.channel_in_use  # the chat still runs on the channel
    channel.release()
    qtbot.waitUntil(lambda: panel.waiting is None, timeout=5000)
    assert not tasks.channel_in_use


def test_the_chat_button_opens_and_closes_the_panel(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    marathon_id = marathon(connection)
    plan = get_plan(connection, marathon_id)
    assert plan is not None
    page = PlanPage(connection, ScriptedChannel([]), AiTasks())  # type: ignore[arg-type]
    qtbot.addWidget(page)
    page.show_plan(marathon_id, "A watercolor lake", BASICS, plan)
    page.show()
    assert not page.chat.isVisible()
    page.chat_button.click()
    assert page.chat.isVisible() and page.chat_button.text() == "Hide chat"
    page.chat.closed.emit()  # the panel's own close button
    assert not page.chat.isVisible() and page.chat_button.text() == "Chat"


def chat_with(connection: sqlite3.Connection, marathon_id: int, title: str) -> int:
    return start_session(
        connection,
        marathon_id,
        ChatMessage("learner", "Earlier question"),
        ChatMessage("ai", "Earlier answer"),
        title,
    )


def open_chat(panel: ChatPanel, chat: int) -> None:
    panel.redraw()  # a chat saved behind the panel's back joins the list
    panel.pick_session(panel.sessions.findData(chat))
    assert panel.session_id == chat


def test_a_failed_reply_in_a_chat_left_meanwhile_waits_for_it_there(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    channel = HeldChannel([AiError("Timed out.")])
    tasks = AiTasks()
    panel, marathon_id = make_panel(qtbot, connection, channel, tasks)
    other = chat_with(connection, marathon_id, "Older chat")
    panel.new_chat()
    panel.input.setPlainText("A question for the new chat")
    panel.send_button.click()
    open_chat(panel, other)  # leave while it runs
    channel.release()
    qtbot.waitUntil(lambda: panel.waiting is None, timeout=5000)
    assert "A reply in \u201cNew chat\u201d couldn't be written" in panel.error.text()
    assert panel.input.toPlainText() == ""  # not put into another chat's box
    assert tasks.chats == 0

    panel.new_chat()  # back to the new chat: its message and the reason return
    assert panel.input.toPlainText() == "A question for the new chat"
    assert "Timed out." in panel.error.text()
    assert [s.id for s in list_sessions(connection, marathon_id)] == [other]


def test_a_failed_reply_in_an_existing_chat_keeps_the_chat(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    channel = ScriptedChannel([AiError("Timed out.")])
    panel, marathon_id = make_panel(qtbot, connection, channel)
    chat = chat_with(connection, marathon_id, "Older chat")
    open_chat(panel, chat)
    send(qtbot, panel, "Another question")
    assert [s.id for s in list_sessions(connection, marathon_id)] == [chat]
    assert len(get_messages(connection, chat)) == 2
    assert panel.input.toPlainText() == "Another question"
    assert "Timed out." in panel.error.text()


def test_a_chat_whose_reply_is_being_written_cannot_be_deleted(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    channel = HeldChannel([reply()])
    panel, marathon_id = make_panel(qtbot, connection, channel)
    chat = chat_with(connection, marathon_id, "Older chat")
    open_chat(panel, chat)
    panel.input.setPlainText("Question")
    panel.send_button.click()
    assert not panel.delete_button.isEnabled()
    channel.release()
    qtbot.waitUntil(lambda: panel.waiting is None, timeout=5000)
    assert panel.delete_button.isEnabled()
    assert len(get_messages(connection, chat)) == 4


def test_a_reply_that_lands_after_switching_marathons_goes_to_its_own_chat(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    channel = HeldChannel([reply()])
    panel, first = make_panel(qtbot, connection, channel)
    second = marathon(connection)
    panel.input.setPlainText("About the first marathon")
    panel.send_button.click()
    panel.show_marathon(second)
    channel.release()
    qtbot.waitUntil(lambda: panel.waiting is None, timeout=5000)
    (saved,) = list_sessions(connection, first)
    assert get_messages(connection, saved.id)[0].text == "About the first marathon"
    assert list_sessions(connection, second) == []
    assert panel.session_id is None  # the second marathon's screen is unchanged


def test_a_blank_summary_moves_nothing_out_of_view(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    QSettings().setValue(CHAT_KEEP_SETTING, 5)
    QSettings().setValue(CHAT_FOLD_SETTING, 5)
    tasks = AiTasks()
    blank = SummaryReply.model_construct(summary="  ")  # past the shape check
    channel = ScriptedChannel([reply(f"A{n}") for n in range(1, 6)] + [blank])
    panel, marathon_id = make_panel(qtbot, connection, channel, tasks)
    for number in range(1, 6):
        send(qtbot, panel, f"Q{number}")
    qtbot.waitUntil(lambda: not panel.folding, timeout=5000)
    (session,) = list_sessions(connection, marathon_id)
    assert (session.summary, session.folded) == ("", 0)
    assert "summary couldn't be updated" in panel.error.text()
    assert tasks.chats == 0
