import sqlite3
from collections.abc import Iterator

import pytest
from fakes import ScriptedChannel
from PySide6.QtCore import QDate
from pytestqt.qtbot import QtBot

from learning_marathon.core.interview import (
    Finding,
    InterviewSummary,
    PlannedQuestion,
    RoundReply,
)
from learning_marathon.core.plan import (
    ModuleDetail,
    ModuleOutline,
    PlanOutline,
    TrackDraft,
)
from learning_marathon.storage.database import open_database
from learning_marathon.storage.interviews import SavedFinding, get_interview
from learning_marathon.storage.marathons import get_marathon
from learning_marathon.storage.plans import get_plan
from learning_marathon.ui.main_window import MainWindow

CHESS_REPLIES = [
    RoundReply(
        done=False,
        questions=[
            PlannedQuestion(item="starting_point", question="How well do you play?")
        ],
    ),
    RoundReply(done=True, questions=[]),
    RoundReply(done=True, questions=[]),
    RoundReply(done=True, questions=[]),
    InterviewSummary(
        topic_notes=[],
        title="Chess to beat a friend",
        findings=[
            Finding(
                item="starting_point",
                summary="You know the rules.",
                evidence="I know the rules",
            )
        ],
    ),
]


CHESS_OUTLINE = PlanOutline(
    overview="Openings, then tactics.",
    modules=[
        ModuleOutline(
            title="Openings",
            focus="Two openings.",
            builds_on="",
            outcome="Play both.",
            minutes=180,
        )
    ],
)
CHESS_MODULE = ModuleDetail(
    tracks=[
        TrackDraft(
            title="Italian Game",
            knowledge="Both sides fight for the center.",
            steps=["Play the first five moves."],
            minutes=30,
            sources=[],
        )
    ]
)


@pytest.fixture
def connection() -> Iterator[sqlite3.Connection]:
    connection = open_database(":memory:")
    yield connection
    connection.close()


def make_window(
    qtbot: QtBot, connection: sqlite3.Connection, channel: ScriptedChannel
) -> MainWindow:
    window = MainWindow(connection, channel)
    qtbot.addWidget(window)
    return window


def fill_form(window: MainWindow) -> None:
    form = window.basics_form
    form.topic.setText("Chess")
    form.goal.setPlainText("Beat a friend at chess")
    form.start_date.setDate(QDate(2026, 12, 1))
    form.end_date.setDate(QDate(2027, 1, 31))


def test_window_has_app_title(qtbot: QtBot, connection: sqlite3.Connection) -> None:
    window = make_window(qtbot, connection, ScriptedChannel([]))
    assert window.windowTitle() == "Learning Marathon"
    assert window.pages.currentWidget() is window.basics_form


def test_the_whole_flow_from_form_to_a_built_plan(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    channel = ScriptedChannel([*CHESS_REPLIES, CHESS_OUTLINE, CHESS_MODULE])
    window = run_to_review(qtbot, connection, channel)
    review = window.review_page
    assert review.heading.text() == "Chess to beat a friend"

    with qtbot.waitSignal(window.building_page.built):
        review.save_button.click()
    assert window.pages.currentWidget() is window.plan_page
    assert window.plan_page.title.text() == "Chess to beat a friend"

    saved = get_interview(connection, 1)
    assert saved is not None
    assert saved.title == "Chess to beat a friend"
    # One question from the AI, then the app's own questions for the 7 missing items.
    assert saved.turns[0].answer == "I know the rules"
    assert len(saved.turns) == 8
    assert saved.findings == [
        SavedFinding("starting_point", "You know the rules.", "I know the rules")
    ]
    plan = get_plan(connection, 1)
    assert plan is not None
    assert [track.title for track in plan.modules[0].tracks] == ["Italian Game"]
    # The plan was written from the interview as saved.
    assert "You know the rules." in channel.requests[-2].task


def test_a_failed_save_of_the_interview_is_shown(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    window = run_to_review(qtbot, connection, ScriptedChannel(CHESS_REPLIES))
    connection.close()  # any database error will do

    window.review_page.save_button.click()

    result = window.review_page.result
    assert result.text().startswith("Couldn't save the interview")
    assert result.property("role") == "error"


def run_to_review(
    qtbot: QtBot, connection: sqlite3.Connection, channel: ScriptedChannel
) -> MainWindow:
    """Fill in the form and answer the one scripted question, up to the review card."""
    window = make_window(qtbot, connection, channel)
    fill_form(window)
    window.basics_form.start_button.click()

    assert window.pages.currentWidget() is window.interview_page
    marathon = get_marathon(connection, 1)
    assert marathon is not None and marathon.basics.topic == "Chess"
    page = window.interview_page
    qtbot.waitUntil(lambda: page.question.text() == "How well do you play?")
    page.answer_box.setPlainText("I know the rules")
    page.next_button.click()
    # Answer the app's own checklist questions until the review card appears.
    while window.pages.currentWidget() is not window.review_page:
        qtbot.waitUntil(
            lambda: (
                not page.next_button.isHidden()  # the window isn't on screen
                or window.pages.currentWidget() is window.review_page
            )
        )
        if window.pages.currentWidget() is window.review_page:
            break
        page.answer_box.setPlainText("An answer")
        page.next_button.click()
    return window


def test_a_failed_save_of_the_basics_is_shown(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    window = make_window(qtbot, connection, ScriptedChannel([]))
    fill_form(window)
    connection.close()  # any database error will do

    window.basics_form.start_button.click()

    assert window.statusBar().currentMessage().startswith("Couldn't save the marathon")
    assert window.pages.currentWidget() is window.basics_form


def test_closing_the_window_cancels_the_ai(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    channel = ScriptedChannel([])
    window = make_window(qtbot, connection, channel)
    window.show()
    window.close()
    assert channel.cancelled


def test_the_topic_stands_in_for_a_missing_title(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    replies = [*CHESS_REPLIES]
    replies[-1] = InterviewSummary(topic_notes=[], title="  ", findings=[])
    window = run_to_review(qtbot, connection, ScriptedChannel(replies))
    assert window.review_page.heading.text() == "Chess"


def test_a_plan_that_fails_to_open_does_not_strand_the_learner(
    qtbot: QtBot, connection: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    channel = ScriptedChannel([*CHESS_REPLIES, CHESS_OUTLINE, CHESS_MODULE])
    window = run_to_review(qtbot, connection, channel)

    def broken(*args: object) -> None:
        raise RuntimeError("a bug in the plan page")

    monkeypatch.setattr(window.plan_page, "show_plan", broken)
    with qtbot.waitSignal(window.building_page.built):
        window.review_page.save_button.click()

    building = window.building_page
    assert window.pages.currentWidget() is building
    assert "Couldn't open the plan: a bug in the plan page" in building.error.text()
    assert not building.see_plan_button.isHidden()  # the way to try again


def test_the_settings_tab_opens_settings_and_plan_returns(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    window = make_window(qtbot, connection, ScriptedChannel([]))
    bar = window.top_bar
    assert bar.plan_button.isChecked()

    bar.settings_button.click()
    assert window.pages.currentWidget() is window.settings_page
    assert bar.settings_button.isChecked() and not bar.plan_button.isChecked()

    bar.plan_button.click()
    assert window.pages.currentWidget() is window.basics_form
    assert bar.plan_button.isChecked()


def test_a_step_that_finishes_while_settings_are_open_waits_for_plan(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    window = make_window(qtbot, connection, ScriptedChannel([]))
    window.top_bar.settings_button.click()

    window.show_page(window.plan_page)  # as when the build finishes

    assert window.pages.currentWidget() is window.settings_page
    window.top_bar.plan_button.click()
    assert window.pages.currentWidget() is window.plan_page
