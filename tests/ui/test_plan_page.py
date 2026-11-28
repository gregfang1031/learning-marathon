import sqlite3
from collections.abc import Iterator
from dataclasses import replace

import pytest
from examples import BASICS
from PySide6.QtWidgets import QLabel, QWidget
from pytestqt.qtbot import QtBot

from learning_marathon.storage.database import open_database
from learning_marathon.storage.marathons import add_marathon
from learning_marathon.storage.plans import (
    SavedModule,
    SavedPlan,
    SavedSource,
    SavedTrack,
    get_plan,
    save_module_tracks,
    save_outline,
)
from learning_marathon.ui.plan_page import PlanPage, Section, TrackField
from learning_marathon.ui.widgets import UNREADABLE_NOTICE

TRACKS = [
    SavedTrack(
        "Flat wash",
        "Load the brush fully.",
        ["Tape the paper.", "Paint five rectangles."],
        20,
        [
            SavedSource(
                "Flat <b>washes</b>", "https://example.com/a?x=1&y=2", "video", "Short."
            )
        ],
    ),
    SavedTrack("Graded wash", "Add water each stroke.", ["Paint a fade."], 40),
]
MODULES = [
    SavedModule("Kit and washes", "A kit and flat washes.", "", "Six rectangles.", 150),
    SavedModule("Mixing", "Greens and greys.", "The washes.", "A swatch chart.", 300),
]


@pytest.fixture
def connection() -> Iterator[sqlite3.Connection]:
    connection = open_database(":memory:")
    yield connection
    connection.close()


def saved_plan(
    connection: sqlite3.Connection, dropped: int = 2
) -> tuple[int, SavedPlan]:
    marathon_id = add_marathon(connection, BASICS)
    save_outline(connection, marathon_id, "From washes to a lake.", MODULES)
    save_module_tracks(connection, marathon_id, 1, TRACKS, dropped)
    plan = get_plan(connection, marathon_id)
    assert plan is not None
    return marathon_id, plan


def make_page(
    qtbot: QtBot,
    connection: sqlite3.Connection,
    plan: SavedPlan | None = None,
    marathon_id: int | None = None,
) -> PlanPage:
    if plan is None or marathon_id is None:
        marathon_id, plan = saved_plan(connection)
    page = PlanPage(connection)
    qtbot.addWidget(page)
    page.show_plan(marathon_id, "A watercolor lake", BASICS, plan)
    page.show()
    return page


def texts(widget: QWidget) -> list[str]:
    return [
        label.text()
        for label in widget.findChildren(QLabel)
        if label.isVisibleTo(widget) and label.text()
    ]


def test_every_module_is_listed_and_the_one_you_are_on_is_chosen(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    page = make_page(qtbot, connection)
    rows = page.module_list.rows
    assert [(row.name.text(), row.weeks.text()) for row in rows] == [
        ("Kit and washes", "Week 1"),
        ("Mixing", "Weeks 2–3\nwritten when you get here"),
    ]
    assert page.module_list.currentRow() == 0
    assert [row.circle.state for row in rows] == ["current", "upcoming"]
    assert "Dec 1, 2026 to Feb 28, 2027" in texts(page)


def test_the_plan_shows_its_numbers_as_tiles(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    shown = texts(make_page(qtbot, connection))
    assert "13" in shown and "weeks" in shown
    assert "2.5 h" in shown and "a week" in shown
    assert "0%" in shown and "done" in shown


def test_a_module_shows_its_facts_description_and_tracks(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    page = make_page(qtbot, connection)
    shown = texts(page)
    for fact in (
        "Week 1",
        "150 min",
        "2 tracks",
        "FOCUS",
        "OUTCOME",
        "Six rectangles.",
    ):
        assert fact in shown
    assert "BUILDS ON" not in shown  # module 1 builds on nothing
    assert "2 links were left out because no search returned them." in shown
    assert len(page.findChildren(TrackField)) == 2


def test_only_the_first_track_starts_open(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    first, second = make_page(qtbot, connection).findChildren(TrackField)
    assert all(section.body.isVisible() for section in first.sections)
    assert not any(section.body.isVisible() for section in second.sections)
    assert [section.header.text() for section in first.sections] == [
        "Knowledge",
        "Steps",
        "Links",
    ]


def test_a_dropdown_opens_and_closes(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    steps: Section = (
        make_page(qtbot, connection).findChildren(TrackField)[1].sections[1]
    )
    steps.header.click()
    assert steps.body.isVisible()
    assert "1. Paint a fade." in texts(steps.body)
    steps.header.click()
    assert not steps.body.isVisible()


def test_ticking_a_track_saves_it_and_shows_the_progress_by_minutes(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    page = make_page(qtbot, connection)
    first = page.findChildren(TrackField)[0]

    first.tick.click()

    plan = get_plan(connection, page.marathon_id)
    assert plan is not None and plan.modules[0].tracks[0].state == "done"
    # 20 of 20 + 40 + 300 minutes (module 2 counts by its outline minutes).
    assert page.progress.value() == 6
    assert "6%" in texts(page)


def test_skipping_leaves_a_track_out_of_progress_and_finishes_a_module(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    page = make_page(qtbot, connection)
    first, second = page.findChildren(TrackField)
    first.tick.click()
    second.skip_button.click()

    assert not second.tick.isEnabled()
    assert second.skip_button.text() == "Unskip"
    assert (
        page.progress.value() == 6
    )  # 20 of 320: the skipped 40 minutes left the total
    # Every track ticked or skipped: module 1 is finished, module 2 is the one you're on.
    assert [row.circle.state for row in page.module_list.rows] == ["done", "current"]

    second.skip_button.click()
    assert second.tick.isEnabled() and second.skip_button.text() == "Skip"


def test_links_are_clickable_and_escaped(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    field = make_page(qtbot, connection).findChildren(TrackField)[0]
    links = [label for label in field.findChildren(QLabel) if label.openExternalLinks()]
    assert len(links) == 1
    # Tags in an AI-written title are shown as text, never run as markup.
    assert links[0].text() == (
        '<a href="https://example.com/a?x=1&amp;y=2">Flat &lt;b&gt;washes&lt;/b&gt;</a>'
    )
    assert "VIDEO · Short." in texts(field)


def test_a_link_that_is_not_a_web_link_is_never_clickable(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    marathon_id, saved = saved_plan(connection)
    bad = SavedTrack(
        "T", "K", ["S"], 20, [SavedSource("Run me", "javascript:alert(1)", "tool", "")]
    )
    plan = replace(
        saved, modules=[replace(saved.modules[0], tracks=[bad]), saved.modules[1]]
    )
    field = make_page(qtbot, connection, plan, marathon_id).findChildren(TrackField)[0]
    assert not any(label.openExternalLinks() for label in field.findChildren(QLabel))
    assert "No links for this track." in texts(field)


def test_a_module_not_written_yet_shows_its_outline(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    page = make_page(qtbot, connection)
    page.module_list.setCurrentRow(1)
    # Qt shows the new widgets on its next pass through the event loop.
    qtbot.waitUntil(lambda: "The washes." in texts(page))
    shown = texts(page)
    assert "BUILDS ON" in shown and "The washes." in shown
    assert "Its tracks are written when you get here." in shown
    assert page.findChildren(TrackField) == []


def test_a_plan_that_needs_more_time_than_there_is_says_so(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    marathon_id, saved = saved_plan(connection)
    long_module = replace(saved.modules[1], minutes=6000)
    page = make_page(
        qtbot,
        connection,
        replace(saved, modules=[saved.modules[0], long_module]),
        marathon_id,
    )
    assert page.too_long.isVisible()
    assert page.too_long.text().startswith("This plan needs 6150 minutes")


def test_a_module_whose_search_results_were_unreadable_says_so(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    marathon_id, saved = saved_plan(connection)
    unreadable = replace(saved.modules[0], results_unreadable=True)
    page = make_page(
        qtbot,
        connection,
        replace(saved, modules=[unreadable, saved.modules[1]]),
        marathon_id,
    )
    shown = texts(page)
    assert UNREADABLE_NOTICE in shown
    assert not any("left out" in line for line in shown)  # not the AI's fault


def test_a_tick_that_fails_to_save_is_taken_back(
    qtbot: QtBot, connection: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    from learning_marathon.ui import plan_page

    def locked(*args: object) -> None:
        raise sqlite3.OperationalError("database is locked")

    page = make_page(qtbot, connection)
    monkeypatch.setattr(plan_page, "set_track_state", locked)
    first = page.findChildren(TrackField)[0]

    first.tick.click()

    assert not first.tick.isChecked()  # the screen never shows what wasn't saved
    assert page.error.text() == "Couldn't save that: database is locked"
    first.skip_button.click()
    assert first.skip_button.text() == "Skip"


def test_rows_get_all_the_height_their_text_needs(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    page = make_page(qtbot, connection)
    qtbot.waitUntil(lambda: page.module_list.rows[1].height() > 0)
    for row in page.module_list.rows:
        assert row.height() >= row.heightForWidth(row.width())
