import sqlite3
from collections.abc import Iterator

import pytest
from examples import BASICS
from fakes import ScriptedChannel, WithProgress
from PySide6.QtWidgets import QLabel
from pytestqt.qtbot import QtBot

from learning_marathon.ai.channel import AiError
from learning_marathon.ai.progress import Progress
from learning_marathon.core.plan import (
    ModuleDetail,
    ModuleOutline,
    PlanOutline,
    SourceDraft,
    TrackDraft,
)
from learning_marathon.storage.database import open_database
from learning_marathon.storage.interviews import SavedInterview
from learning_marathon.storage.marathons import add_marathon
from learning_marathon.storage.plans import get_plan
from learning_marathon.ui.building_page import BuildingPage
from learning_marathon.ui.tasks import AiTasks
from learning_marathon.ui.widgets import UNREADABLE_NOTICE

INTERVIEW = SavedInterview(title="A watercolor lake", turns=[], findings=[])
OUTLINE = PlanOutline(
    overview="From first washes to a finished lake.",
    modules=[
        ModuleOutline(
            title="Kit and first washes",
            focus="A cheap kit and flat washes.",
            builds_on="",
            outcome="Six practice rectangles.",
            minutes=150,
        ),
        ModuleOutline(
            title="Mixing colors",
            focus="Greens and greys.",
            builds_on="The washes.",
            outcome="A swatch chart.",
            minutes=300,
        ),
    ],
)
DETAIL = ModuleDetail(
    tracks=[
        TrackDraft(
            title="Flat wash",
            knowledge="Load the brush fully and keep the paper tilted.",
            steps=["Paint five even rectangles."],
            minutes=20,
            sources=[
                SourceDraft(
                    title="Flat washes",
                    url="https://example.com/flat",
                    kind="video",
                    why="Short.",
                    needs="Free",
                )
            ],
        )
    ]
)
SEARCHED = [
    Progress("search", "flat wash tutorial"),
    Progress("found", "https://example.com/flat", "Flat washes"),
]


@pytest.fixture
def connection() -> Iterator[sqlite3.Connection]:
    connection = open_database(":memory:")
    yield connection
    connection.close()


def make_page(
    qtbot: QtBot, connection: sqlite3.Connection, replies: list[object]
) -> tuple[BuildingPage, ScriptedChannel, int]:
    channel = ScriptedChannel(replies)  # type: ignore[arg-type]
    page = BuildingPage(connection, channel, AiTasks())
    qtbot.addWidget(page)
    page.show()
    marathon_id = add_marathon(connection, BASICS)
    return page, channel, marathon_id


def shown_lines(page: BuildingPage) -> list[str]:
    lines = []
    for index in range(page.module_box.count()):
        item = page.module_box.itemAt(index)
        if item is not None and (widget := item.widget()) is not None:
            lines.append(widget.text())  # type: ignore[attr-defined]
    return lines


def test_the_outline_then_module_1_are_written_and_saved(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    page, _, marathon_id = make_page(
        qtbot, connection, [OUTLINE, WithProgress(DETAIL, SEARCHED)]
    )

    with qtbot.waitSignal(page.built) as built:
        page.start(marathon_id, BASICS, INTERVIEW)

    assert built.args == [marathon_id]
    # 2.5 hours a week is 150 minutes, so the 300-minute module takes weeks 2 and 3.
    assert shown_lines(page) == [
        "1. Kit and first washes · week 1",
        "2. Mixing colors · weeks 2–3",
    ]
    assert [c.state for c in page.stepper.circles] == ["done", "done"]
    assert page.status.text() == "Outline and module 1 are ready."
    assert page.heading.text() == "Your plan is ready!"
    assert [s.query.text() for s in page.searches] == ["“flat wash tutorial”"]
    plan = get_plan(connection, marathon_id)
    assert plan is not None
    assert plan.modules[0].tracks[0].sources[0].url == "https://example.com/flat"


def test_each_search_lists_a_few_titles_and_counts_the_rest(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    found = [
        Progress("found", f"https://example.com/{n}", f"Title {n}") for n in range(5)
    ]
    replies = [OUTLINE, WithProgress(DETAIL, [SEARCHED[0], *found])]
    page, _, marathon_id = make_page(qtbot, connection, replies)

    with qtbot.waitSignal(page.built):
        page.start(marathon_id, BASICS, INTERVIEW)

    search = page.searches[0]
    titles = [
        search.titles.itemAt(i).widget().text()  # type: ignore[union-attr]
        for i in range(search.titles.count())
    ]
    assert titles == ["Title 0", "Title 1", "Title 2", "and 2 more"]


def test_a_failed_module_keeps_the_outline_and_tries_only_the_module_again(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    replies = [OUTLINE, AiError("Not logged in"), WithProgress(DETAIL, SEARCHED)]
    page, channel, marathon_id = make_page(qtbot, connection, replies)
    page.start(marathon_id, BASICS, INTERVIEW)

    qtbot.waitUntil(lambda: page.try_again_button.isVisible())
    assert "Not logged in" in page.error.text()
    assert len(shown_lines(page)) == 2  # the outline stays on screen
    assert get_plan(connection, marathon_id) is not None  # and saved

    with qtbot.waitSignal(page.built):
        page.try_again_button.click()

    assert len(channel.requests) == 3  # the outline once, module 1 twice
    assert channel.requests[1].web_search and channel.requests[2].web_search
    assert not page.error.isVisible()


def test_a_failed_outline_is_tried_again(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    replies = [AiError("Not logged in"), OUTLINE, DETAIL]
    page, channel, marathon_id = make_page(qtbot, connection, replies)
    page.start(marathon_id, BASICS, INTERVIEW)

    qtbot.waitUntil(lambda: page.try_again_button.isVisible())
    assert shown_lines(page) == []
    with qtbot.waitSignal(page.built):
        page.try_again_button.click()
    assert not channel.requests[1].web_search  # the outline again, then the module


def test_unreadable_search_results_are_explained(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    searched_only = WithProgress(DETAIL, [SEARCHED[0]])
    page, _, marathon_id = make_page(qtbot, connection, [OUTLINE, searched_only])

    page.start(marathon_id, BASICS, INTERVIEW)

    # The page waits, so the learner can read the notice before seeing the plan.
    qtbot.waitUntil(lambda: page.see_plan_button.isVisible())
    assert page.notice.isVisible()
    assert page.notice.text() == UNREADABLE_NOTICE
    plan = get_plan(connection, marathon_id)
    assert plan is not None and plan.modules[0].tracks[0].sources == []
    assert plan.modules[0].results_unreadable  # so the plan page explains it too
    with qtbot.waitSignal(page.built) as built:
        page.see_plan_button.click()
    assert built.args == [marathon_id]


def test_nothing_is_wrong_before_the_build_starts(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    page, _, _ = make_page(qtbot, connection, [])
    assert not page.notice.isVisible()
    assert not page.error.isVisible()
    assert not page.try_again_button.isVisible()


def test_try_again_after_a_failed_save_saves_again_without_asking_the_ai(
    qtbot: QtBot, connection: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    from learning_marathon.ui import building_page

    real_save = building_page.save_written_module
    calls: list[int] = []

    def save_once_failing(*args: object) -> None:
        calls.append(1)
        if len(calls) == 1:
            raise sqlite3.OperationalError("database is locked")
        real_save(*args)  # type: ignore[arg-type]

    monkeypatch.setattr(building_page, "save_written_module", save_once_failing)
    page, channel, marathon_id = make_page(
        qtbot, connection, [OUTLINE, WithProgress(DETAIL, SEARCHED)]
    )
    page.start(marathon_id, BASICS, INTERVIEW)
    qtbot.waitUntil(lambda: page.try_again_button.isVisible())
    assert "Couldn't save module 1: database is locked" in page.error.text()

    with qtbot.waitSignal(page.built):
        page.try_again_button.click()

    assert len(channel.requests) == 2  # the outline and module 1, each asked for once
    assert not page.error.isVisible()


def test_a_plan_that_cannot_be_opened_can_be_tried_again(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    page, _, marathon_id = make_page(qtbot, connection, [])
    page.marathon_id = marathon_id
    page.show_load_error("Couldn't open the plan: the plan isn't saved")

    assert page.error.isVisible() and page.see_plan_button.isVisible()
    with qtbot.waitSignal(page.built) as built:
        page.see_plan_button.click()
    assert built.args == [marathon_id]


def test_results_are_listed_under_their_own_search(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    # Claude Code runs searches at once, so both queries come before any results.
    events = [
        Progress("search", "flat wash tutorial"),
        Progress("search", "graded wash tutorial"),
        Progress(
            "found", "https://example.com/flat", "Flat washes", "flat wash tutorial"
        ),
        Progress(
            "found", "https://example.com/g", "Graded washes", "graded wash tutorial"
        ),
    ]
    page, _, marathon_id = make_page(
        qtbot, connection, [OUTLINE, WithProgress(DETAIL, events)]
    )

    with qtbot.waitSignal(page.built):
        page.start(marathon_id, BASICS, INTERVIEW)

    first, second = page.searches
    assert [first.found, second.found] == [1, 1]


def test_the_stepper_shows_which_step_is_running(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    page, _, marathon_id = make_page(qtbot, connection, [OUTLINE, AiError("x")])
    page.start(marathon_id, BASICS, INTERVIEW)
    qtbot.waitUntil(lambda: page.try_again_button.isVisible())
    # The outline is done; module 1 was running when it failed.
    assert [c.state for c in page.stepper.circles] == ["done", "current"]


def test_each_search_shows_how_many_results_it_found(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    page, _, marathon_id = make_page(
        qtbot, connection, [OUTLINE, WithProgress(DETAIL, SEARCHED)]
    )
    with qtbot.waitSignal(page.built):
        page.start(marathon_id, BASICS, INTERVIEW)
    assert not page.searches[0].count.isHidden()
    assert "1 result" in [
        label.text() for label in page.searches[0].count.findChildren(QLabel)
    ]
