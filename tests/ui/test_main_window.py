import sqlite3
from collections.abc import Iterator
from datetime import date

import pytest
from fakes import HeldChannel, ScriptedChannel
from folders import attachments
from PySide6.QtCore import QDate
from PySide6.QtWidgets import QLabel, QPushButton, QWidget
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
from learning_marathon.storage.avoided import add_avoided_site
from learning_marathon.storage.database import open_database
from learning_marathon.storage.interviews import (
    SavedFinding,
    SavedInterview,
    get_interview,
    save_interview,
)
from learning_marathon.storage.marathons import (
    MarathonBasics,
    add_marathon,
    get_marathon,
    list_marathon_ids,
)
from learning_marathon.storage.plans import get_plan
from learning_marathon.ui.home_page import CardWidget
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


CHESS_BASICS = MarathonBasics(
    "Chess", "Beat a friend", 3, date(2026, 12, 1), date(2027, 1, 31)
)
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
    window = MainWindow(connection, channel, attachments())
    qtbot.addWidget(window)
    return window


def fill_form(window: MainWindow) -> None:
    window.home_page.new_button.click()  # New marathon gives a fresh form
    form = window.basics_form
    form.topic.setText("Chess")
    form.goal.setPlainText("Beat a friend at chess")
    form.start_date.setDate(QDate(2026, 12, 1))
    form.end_date.setDate(QDate(2027, 1, 31))


def test_window_has_app_title(qtbot: QtBot, connection: sqlite3.Connection) -> None:
    window = make_window(qtbot, connection, ScriptedChannel([]))
    assert window.windowTitle() == "Learning Marathon"
    assert window.pages.currentWidget() is window.home_page  # the app opens on Home


def test_a_new_interview_keeps_the_limit_it_started_with(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    window = make_window(qtbot, connection, ScriptedChannel(CHESS_REPLIES))
    limit = window.global_settings_page.panel.question_limit
    limit.setValue(12)
    fill_form(window)
    window.basics_form.start_button.click()
    assert window.interview is not None and window.interview.limit == 12

    limit.setValue(30)  # changed while the interview runs
    assert window.interview.limit == 12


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


def test_a_marathons_settings_open_from_its_tabs_and_plan_returns(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    planned = add_chess(connection)
    save_plan_for(connection, planned)
    window = open_home(qtbot, connection, ScriptedChannel([]))
    card(window, planned).clicked.emit(planned)
    tabs = window.plan_page.tabs
    assert tabs.plan_button.isChecked()

    tabs.settings_button.click()
    settings = window.marathon_settings_page
    assert window.pages.currentWidget() is settings
    assert settings.tabs.settings_button.isChecked()
    assert settings.marathon_id == planned
    # The plan card names the marathon; Settings says whose settings they are.
    assert settings.only_for.text() == "Only for Chess to beat a friend."

    settings.tabs.plan_button.click()
    assert window.pages.currentWidget() is window.plan_page


def test_the_marathons_tabs_come_with_the_build(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    channel = ScriptedChannel([*CHESS_REPLIES, CHESS_OUTLINE, CHESS_MODULE])
    window = run_to_review(qtbot, connection, channel)
    # The form, the interview and the review have no marathon tabs.
    for page in (window.basics_form, window.interview_page, window.review_page):
        assert not hasattr(page, "tabs")

    window.review_page.save_button.click()  # the build starts
    assert window.pages.currentWidget() is window.building_page
    assert not window.building_page.tabs.isHidden()
    window.building_page.tabs.settings_button.click()
    assert window.pages.currentWidget() is window.marathon_settings_page


def test_a_step_that_finishes_while_settings_are_open_waits_for_plan(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    planned = add_chess(connection)
    save_plan_for(connection, planned)
    window = open_home(qtbot, connection, ScriptedChannel([]))
    card(window, planned).clicked.emit(planned)
    window.plan_page.tabs.settings_button.click()

    window.show_page(window.review_page, planned)  # as when a step finishes

    assert window.pages.currentWidget() is window.marathon_settings_page
    window.marathon_settings_page.tabs.plan_button.click()
    assert window.pages.currentWidget() is window.review_page


@pytest.mark.parametrize("tab", ["activity", "settings"])
def test_a_step_that_finishes_under_a_global_tab_is_where_its_tab_goes_back_to(
    qtbot: QtBot, connection: sqlite3.Connection, tab: str
) -> None:
    planned = add_chess(connection)
    save_plan_for(connection, planned)
    window = open_home(qtbot, connection, ScriptedChannel([]))
    card(window, planned).clicked.emit(planned)
    button = getattr(window.top_bar, f"{tab}_button")
    button.click()

    window.show_page(window.review_page, planned)  # as when a step finishes

    assert window.pages.currentWidget() is not window.review_page  # not pulled away
    button.click()  # back to where you were, which has moved on
    assert window.pages.currentWidget() is window.review_page


def test_home_has_only_the_global_tabs_and_the_home_button_returns_to_it(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    window = make_window(qtbot, connection, ScriptedChannel([]))
    window.show()
    bar = window.top_bar
    assert bar.activity_button.isVisible() and bar.settings_button.isVisible()
    assert window.home_page.empty.isVisible()  # nothing yet: the empty state shows

    window.home_page.new_button.click()
    assert window.pages.currentWidget() is window.basics_form

    bar.home_button.click()
    assert window.pages.currentWidget() is window.home_page


def test_global_settings_open_from_home_and_from_inside_a_marathon(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    planned = add_chess(connection)
    save_plan_for(connection, planned)
    window = open_home(qtbot, connection, ScriptedChannel([]))
    bar = window.top_bar
    bar.settings_button.click()
    assert window.pages.currentWidget() is window.global_settings_page
    assert bar.settings_button.isChecked()

    window.go_home()
    card(window, planned).clicked.emit(planned)
    bar.settings_button.click()
    assert window.pages.currentWidget() is window.global_settings_page
    bar.settings_button.click()  # clicked again, it goes back to the plan
    assert window.pages.currentWidget() is window.plan_page
    assert not bar.settings_button.isChecked()


def save_plan_for(connection: sqlite3.Connection, marathon_id: int) -> None:
    from learning_marathon.storage.interviews import SavedInterview, save_interview
    from learning_marathon.storage.plans import SavedModule, save_outline

    save_interview(
        connection, marathon_id, SavedInterview("Chess to beat a friend", [], [])
    )
    save_outline(
        connection,
        marathon_id,
        "Openings, then tactics.",
        [SavedModule("Openings", "Two openings.", "", "Play both.", 180)],
    )


def test_each_marathon_opens_at_the_step_it_is_at(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    from learning_marathon.storage.interviews import SavedInterview, save_interview
    from learning_marathon.storage.marathons import MarathonBasics, add_marathon

    basics = MarathonBasics(
        "Chess", "Beat a friend", 3, date(2026, 12, 1), date(2027, 1, 31)
    )
    unfinished = add_marathon(connection, basics)
    interviewed = add_marathon(connection, basics)
    save_interview(
        connection, interviewed, SavedInterview("Chess, interviewed", [], [])
    )
    planned = add_marathon(connection, basics)
    save_plan_for(connection, planned)
    window = make_window(qtbot, connection, ScriptedChannel([CHESS_REPLIES[0]]))
    window.go_home()

    cards = window.home_page.cards
    assert [c.card.stage for c in cards] == [
        "plan",
        "building",
        "interview",
    ]  # newest first

    cards[0].clicked.emit(planned)
    assert window.pages.currentWidget() is window.plan_page
    window.top_bar.home_button.click()
    window.home_page.cards[2].clicked.emit(unfinished)
    # The answers weren't saved, so the interview starts again from the basics.
    assert window.pages.currentWidget() is window.interview_page
    assert window.interview is not None and window.interview.basics == basics


def test_the_marathon_just_left_resumes_where_it_was(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    window = run_to_review(qtbot, connection, ScriptedChannel(CHESS_REPLIES))
    window.top_bar.home_button.click()
    assert window.home_page.cards[0].card.stage == "interview"  # not saved yet

    window.home_page.cards[0].clicked.emit(1)

    assert window.pages.currentWidget() is window.review_page  # not a new interview


def test_a_step_that_finishes_while_on_home_waits_there(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    planned = add_chess(connection)
    save_plan_for(connection, planned)
    window = open_home(qtbot, connection, ScriptedChannel([]))
    card(window, planned).clicked.emit(planned)
    window.top_bar.home_button.click()

    window.show_page(window.review_page, planned)  # as when a step finishes

    assert window.pages.currentWidget() is window.home_page
    card(window, planned).clicked.emit(planned)
    assert window.pages.currentWidget() is window.review_page


def add_chess(connection: sqlite3.Connection) -> int:
    return add_marathon(connection, CHESS_BASICS)


def add_interviewed(connection: sqlite3.Connection) -> int:
    marathon_id = add_chess(connection)
    save_interview(
        connection, marathon_id, SavedInterview("Chess, interviewed", [], [])
    )
    return marathon_id


def open_home(
    qtbot: QtBot, connection: sqlite3.Connection, channel: ScriptedChannel
) -> MainWindow:
    window = make_window(qtbot, connection, channel)
    window.go_home()  # the cards, for marathons saved before the window opened
    return window


def card(window: MainWindow, marathon_id: int) -> CardWidget:
    return next(c for c in window.home_page.cards if c.card.marathon_id == marathon_id)


def write_button(window: MainWindow) -> QPushButton:
    row = window.plan_page.write_row
    assert row is not None
    button = row.findChild(QPushButton)
    assert button is not None
    return button


def labels_in(widget: QWidget | None) -> str:
    assert widget is not None
    return " ".join(label.text() for label in widget.findChildren(QLabel))


def test_a_build_left_running_lands_in_its_own_marathon(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    building = add_interviewed(connection)
    planned = add_chess(connection)
    save_plan_for(connection, planned)
    channel = HeldChannel([CHESS_OUTLINE, CHESS_MODULE])
    window = open_home(qtbot, connection, channel)

    card(window, building).clicked.emit(building)  # an interviewed marathon builds
    assert window.pages.currentWidget() is window.building_page
    window.top_bar.home_button.click()
    card(window, planned).clicked.emit(planned)

    # Reading another plan works meanwhile, but writing in it waits its turn.
    assert window.plan_page.marathon_id == planned
    write_row = window.plan_page.write_row
    assert write_row is not None
    assert not write_button(window).isEnabled()
    assert "“Chess, interviewed” is still running" in labels_in(write_row)

    channel.release()
    qtbot.waitUntil(lambda: not window.tasks.busy)

    assert window.pages.currentWidget() is window.plan_page  # not pulled away
    assert window.plan_page.marathon_id == planned
    built = get_plan(connection, building)
    assert built is not None and built.modules[0].tracks  # saved to its own marathon
    untouched = get_plan(connection, planned)
    assert untouched is not None and untouched.overview == "Openings, then tactics."
    assert not untouched.modules[0].tracks
    assert write_button(window).isEnabled()  # its turn now

    window.top_bar.home_button.click()
    card(window, building).clicked.emit(building)
    assert window.pages.currentWidget() is window.plan_page
    assert window.plan_page.marathon_id == building
    assert len(channel.requests) == 2  # the outline and module 1, not a second build


def test_another_marathons_ai_step_waits_and_home_catches_up(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    unfinished = add_chess(connection)
    building = add_interviewed(connection)
    channel = HeldChannel([CHESS_OUTLINE, CHESS_MODULE, CHESS_REPLIES[0]])
    window = open_home(qtbot, connection, channel)
    card(window, building).clicked.emit(building)
    window.top_bar.home_button.click()

    card(window, unfinished).clicked.emit(unfinished)  # its interview needs the AI

    assert window.pages.currentWidget() is window.home_page
    assert "is still running" in window.statusBar().currentMessage()
    window.home_page.new_button.click()
    fill_form(window)
    window.basics_form.start_button.click()  # so does a new marathon's
    assert window.pages.currentWidget() is window.basics_form
    assert len(list_marathon_ids(connection)) == 2  # nothing saved yet

    window.top_bar.home_button.click()
    channel.release()
    qtbot.waitUntil(lambda: not window.tasks.busy)
    assert (
        window.statusBar().currentMessage() == ""
    )  # the wait is over, and so is its note
    assert (
        card(window, building).card.stage == "plan"
    )  # the cards refreshed by themselves

    card(window, unfinished).clicked.emit(unfinished)
    assert window.pages.currentWidget() is window.interview_page
    qtbot.waitUntil(
        lambda: window.interview_page.question.text() == "How well do you play?"
    )


def test_an_interview_reply_waits_for_its_own_marathon(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    planned = add_chess(connection)
    save_plan_for(connection, planned)
    channel = HeldChannel([CHESS_REPLIES[0]])
    window = open_home(qtbot, connection, channel)
    fill_form(window)
    window.basics_form.start_button.click()
    asking = window.marathon_id
    assert asking is not None
    window.top_bar.home_button.click()
    card(window, planned).clicked.emit(planned)

    channel.release()
    qtbot.waitUntil(lambda: not window.tasks.busy)

    assert window.pages.currentWidget() is window.plan_page
    window.top_bar.home_button.click()
    card(window, asking).clicked.emit(asking)
    assert (
        window.pages.currentWidget() is window.interview_page
    )  # resumed, not restarted
    assert window.interview_page.question.text() == "How well do you play?"
    assert len(channel.requests) == 1


def test_a_plan_that_fails_to_open_from_its_card_stays_on_home(
    qtbot: QtBot, connection: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    planned = add_chess(connection)
    save_plan_for(connection, planned)
    window = open_home(qtbot, connection, ScriptedChannel([]))

    def broken(*args: object) -> None:
        raise RuntimeError("a bug in the plan page")

    monkeypatch.setattr(window.plan_page, "show_plan", broken)
    card(window, planned).clicked.emit(planned)

    assert window.pages.currentWidget() is window.home_page  # its card opens it again
    message = window.statusBar().currentMessage()
    assert message == "Couldn't open the plan: a bug in the plan page"


def test_a_module_write_left_running_is_saved_to_its_own_marathon(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    writing = add_chess(connection)
    save_plan_for(connection, writing)
    other = add_chess(connection)
    save_plan_for(connection, other)
    channel = HeldChannel([CHESS_MODULE])
    window = open_home(qtbot, connection, channel)
    card(window, writing).clicked.emit(writing)
    write_button(window).click()
    window.top_bar.home_button.click()
    card(window, other).clicked.emit(other)

    channel.release()
    qtbot.waitUntil(lambda: not window.tasks.busy)

    written = get_plan(connection, writing)
    assert written is not None and written.modules[0].tracks
    untouched = get_plan(connection, other)
    assert untouched is not None and not untouched.modules[0].tracks
    assert window.plan_page.marathon_id == other
    assert write_button(window).isEnabled()  # the other plan's turn now


def test_settings_show_the_open_marathons_sites_to_leave_out(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    marathon_id = add_marathon(connection, CHESS_BASICS)
    add_avoided_site(connection, marathon_id, "domestika.org")
    window = make_window(qtbot, connection, ScriptedChannel([]))
    window.marathon_id = marathon_id  # as when its card is opened

    window.open_marathon_settings()
    sites = window.marathon_settings_page.sites
    assert sites.marathon_id == marathon_id
    assert any(label.text() == "domestika.org" for label in sites.findChildren(QLabel))
    # The sites every marathon leaves out are in Global settings instead.
    assert not any(
        label.text() == "domestika.org"
        for label in window.global_settings_page.sites.findChildren(QLabel)
    )


def test_every_ai_call_of_a_new_marathon_shows_in_ai_activity(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    channel = ScriptedChannel([*CHESS_REPLIES, CHESS_OUTLINE, CHESS_MODULE])
    window = run_to_review(qtbot, connection, channel)
    with qtbot.waitSignal(window.building_page.built):
        window.review_page.save_button.click()

    calls = window.tasks.activity.calls
    titles = [call.activity.title for call in calls]
    # Each interview round, then the summary, the outline and the first module.
    rounds = len(calls) - 3
    assert titles[:rounds] == ["Choosing your next questions: Chess"] * rounds
    assert titles[rounds:] == [
        "Summing up your interview: Chess",
        "Planning the modules: Chess to beat a friend",
        f"Writing module 1: “{CHESS_OUTLINE.modules[0].title}”",
    ]
    assert all(call.state == "done" for call in calls)
    assert "8 interview answers" in calls[-1].activity.based_on


def test_ai_activity_opens_from_home_and_from_a_hint_line(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    channel = HeldChannel(CHESS_REPLIES)
    window = make_window(qtbot, connection, channel)
    bar = window.top_bar
    assert not bar.activity_button.isHidden()  # on Home too
    bar.activity_button.click()
    assert window.pages.currentWidget() is window.activity_page

    fill_form(window)
    window.basics_form.start_button.click()  # the first round waits on the held call
    assert not bar.running_dot.isHidden()
    hint = window.interview_page.activity_hint
    assert not hint.isHidden()
    hint.linkActivated.emit("activity")
    assert window.pages.currentWidget() is window.activity_page

    bar.activity_button.click()  # clicked again, it goes back
    assert window.pages.currentWidget() is window.interview_page
    channel.release()
    qtbot.waitUntil(lambda: bar.running_dot.isHidden())


def test_a_global_tab_clicked_again_goes_back_to_where_you_were(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    planned = add_chess(connection)
    save_plan_for(connection, planned)
    window = open_home(qtbot, connection, ScriptedChannel([]))
    bar = window.top_bar

    bar.activity_button.click()
    bar.activity_button.click()
    assert window.pages.currentWidget() is window.home_page

    card(window, planned).clicked.emit(planned)
    bar.activity_button.click()
    assert bar.activity_button.toolTip() == "Back to where you were"
    bar.activity_button.click()
    assert window.pages.currentWidget() is window.plan_page

    window.plan_page.tabs.settings_button.click()
    bar.settings_button.click()
    bar.activity_button.click()  # from one Global screen to the other
    bar.activity_button.click()
    assert window.pages.currentWidget() is window.marathon_settings_page
    assert not bar.activity_button.isChecked() and not bar.settings_button.isChecked()


def test_switching_a_marathons_tabs_back_and_forth_keeps_each_highlight_right(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    planned = add_chess(connection)
    save_plan_for(connection, planned)
    window = open_home(qtbot, connection, ScriptedChannel([]))
    card(window, planned).clicked.emit(planned)
    plan_tabs = window.plan_page.tabs
    settings_tabs = window.marathon_settings_page.tabs

    for _ in range(3):
        plan_tabs.settings_button.click()
        assert window.pages.currentWidget() is window.marathon_settings_page
        settings_tabs.plan_button.click()
        assert window.pages.currentWidget() is window.plan_page
        # Each screen's tabs still highlight that screen's own tab.
        assert plan_tabs.plan_button.isChecked()
        assert not plan_tabs.settings_button.isChecked()
        assert settings_tabs.settings_button.isChecked()
        assert not settings_tabs.plan_button.isChecked()
