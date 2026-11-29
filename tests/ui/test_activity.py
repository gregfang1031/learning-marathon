from fakes import HeldChannel, ScriptedChannel, WithProgress
from pydantic import BaseModel
from PySide6.QtCore import QObject
from PySide6.QtWidgets import QLabel, QWidget
from pytestqt.qtbot import QtBot

from learning_marathon.ai.channel import AiError, AiRequest
from learning_marathon.ai.progress import Progress
from learning_marathon.ui.activity import (
    NOTE_CHARS,
    Activity,
    ActivityLog,
    ActivityPage,
    CallCard,
    count_answers,
    module_based_on,
)
from learning_marathon.ui.worker import ask, run_in_background


class Capital(BaseModel):
    city: str


REQUEST = AiRequest("Answer.", "Capital of France?", Capital)
ACTIVITY = Activity("Finding a capital", "the country you named")
STEPS = [
    Progress("ready", "Claude Code (claude-sonnet-5-5)"),
    Progress("note", "I'll search for it."),
    Progress("search", "capital of France"),
    Progress("found", "https://example.com/paris", "Paris", "capital of France"),
    Progress("found", "https://example.com/lyon", "Lyon", "capital of France"),
]


def texts(widget: QWidget) -> list[str]:
    return [
        label.text()
        for label in widget.findChildren(QLabel)
        if label.text() and label.isVisibleTo(widget)
    ]


def run_logged(qtbot: QtBot, channel: ScriptedChannel, log: ActivityLog) -> None:
    done: list[object] = []
    worker = run_in_background(  # kept while it runs, as the screens do
        ask(channel, REQUEST),
        done.append,
        done.append,
        activity=ACTIVITY,
        log=log,
    )
    qtbot.waitUntil(lambda: bool(done))
    assert worker is not None


def test_a_call_and_each_of_its_steps_are_recorded(qtbot: QtBot) -> None:
    log = ActivityLog()
    run_logged(
        qtbot, ScriptedChannel([WithProgress(Capital(city="Paris"), STEPS)]), log
    )

    (call,) = log.calls
    assert call.state == "done" and not log.running
    assert [step.text for step in call.steps] == [
        "Started on Claude Code (claude-sonnet-5-5)",
        "The AI's note: “I'll search for it.”",
        "Searching the web: “capital of France”",
        "Done",
    ]
    assert call.steps[2].results == 2  # both results count under their search


def test_a_failed_call_says_why(qtbot: QtBot) -> None:
    log = ActivityLog()
    run_logged(qtbot, ScriptedChannel([AiError("Claude Code isn't signed in.")]), log)
    (call,) = log.calls
    assert call.state == "failed"
    assert call.steps[-1].text == "Failed: Claude Code isn't signed in."


def test_the_record_ends_even_when_the_screen_that_asked_is_gone(qtbot: QtBot) -> None:
    log = ActivityLog()
    channel = HeldChannel([Capital(city="Paris")])
    owner = QObject()
    worker = run_in_background(
        ask(channel, REQUEST),
        lambda _: None,
        lambda _: None,
        owner=owner,
        activity=ACTIVITY,
        log=log,
    )
    assert log.running
    owner.deleteLater()
    qtbot.wait(10)
    channel.release()
    qtbot.waitUntil(lambda: not log.running)
    assert log.calls[0].state == "done"
    assert worker is not None


def test_a_long_note_is_cut_short() -> None:
    log = ActivityLog()
    call = log.start(ACTIVITY)
    log.record(call, Progress("note", "word " * NOTE_CHARS))
    note = call.steps[-1].text
    assert note.endswith("…”") and len(note) < NOTE_CHARS + 40


def test_the_page_shows_the_newest_call_first_with_what_it_was_based_on(
    qtbot: QtBot,
) -> None:
    log = ActivityLog()
    page = ActivityPage(log)
    qtbot.addWidget(page)
    assert "No AI calls yet since the app opened." in texts(page)

    first = log.start(Activity("Planning the modules", "your basics"))
    second = log.start(Activity("Writing module 1", "its goal"))
    log.record(second, Progress("search", "flat wash"))
    log.record(second, Progress("found", "https://example.com/a", "A", "flat wash"))
    log.finish(first, "failed", "Cancelled.")

    shown = texts(page)
    assert "No AI calls yet since the app opened." not in shown
    item = page.list.itemAt(0)
    newest = item.widget() if item is not None else None
    assert isinstance(newest, CallCard) and newest.call is second
    assert "Based on: its goal" in shown
    assert "Searching the web: “flat wash” · 1 result" in shown
    assert "Failed: Cancelled." in shown
    assert "Failed" in shown and "Running" in shown  # each call's state, as a word


def test_a_module_write_says_what_it_is_based_on() -> None:
    line = module_based_on("Flat washes", 120, 12, ["skillshare.com"], ["note"])
    assert line == (
        "its goal: Flat washes · 120 min · 12 interview answers · 1 feedback notes"
        " · leaving out 1 site"
    )


def test_a_skipped_question_is_not_counted_as_an_answer() -> None:
    assert count_answers(["Never painted", None, "20 minutes"]) == 2


def test_pages_opened_by_the_ai_and_read_by_the_app_are_told_apart() -> None:
    log = ActivityLog()
    call = log.start(Activity("Checking a track", "its links"))
    page = "https://docs.example.org/manual"
    log.record(call, Progress("opened", page, "403"))
    log.record(call, Progress("read", page, "200"))
    log.record(call, Progress("read", "https://other.example/x", "not allowed"))
    assert [step.text for step in call.steps] == [
        f"Opened {page} · didn't load (403)",
        f"Read by the app: {page} · loaded",
        "Read by the app: https://other.example/x · didn't load (not allowed)",
    ]
