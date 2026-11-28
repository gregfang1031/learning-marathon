from dataclasses import replace

from examples import BASICS
from PySide6.QtWidgets import QLabel, QWidget
from pytestqt.qtbot import QtBot

from learning_marathon.storage.plans import (
    SavedModule,
    SavedPlan,
    SavedSource,
    SavedTrack,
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
    SavedTrack("Graded wash", "Add water each stroke.", ["Paint a fade."], 20),
]
PLAN = SavedPlan(
    overview="From washes to a lake.",
    modules=[
        SavedModule(
            "Kit and washes",
            "A kit and flat washes.",
            "",
            "Six rectangles.",
            150,
            TRACKS,
            2,
        ),
        SavedModule(
            "Mixing", "Greens and greys.", "The washes.", "A swatch chart.", 300
        ),
    ],
)


def make_page(qtbot: QtBot, plan: SavedPlan = PLAN) -> PlanPage:
    page = PlanPage()
    qtbot.addWidget(page)
    page.show_plan("A watercolor lake", BASICS, plan)
    page.show()
    return page


def texts(widget: QWidget) -> list[str]:
    return [
        label.text()
        for label in widget.findChildren(QLabel)
        if label.isVisibleTo(widget)
    ]


def test_every_module_is_listed_and_the_first_is_chosen(qtbot: QtBot) -> None:
    page = make_page(qtbot)
    modules = page.module_list
    assert [modules.item(row).text() for row in range(modules.count())] == [
        "1. Kit and washes\nweek 1",
        "2. Mixing\nweeks 2–3\nwritten when you get here",
    ]
    assert modules.currentRow() == 0
    assert page.details.text() == "2.5 hours a week · Dec 1, 2026 to Feb 28, 2027"


def test_a_module_shows_its_description_and_its_tracks(qtbot: QtBot) -> None:
    page = make_page(qtbot)
    shown = texts(page)
    assert "Week 1 · 150 min · 2 tracks" in shown
    assert "Focus" in shown and "Outcome" in shown
    assert "Builds on" not in shown  # module 1 builds on nothing
    assert "2 links were left out because no search returned them." in shown
    fields = page.findChildren(TrackField)
    assert len(fields) == 2


def test_only_the_first_track_starts_open(qtbot: QtBot) -> None:
    page = make_page(qtbot)
    first, second = page.findChildren(TrackField)
    assert all(section.body.isVisible() for section in first.sections)
    assert not any(section.body.isVisible() for section in second.sections)
    assert [section.header.text() for section in first.sections] == [
        "Knowledge",
        "Steps",
        "Links",
    ]


def test_a_dropdown_opens_and_closes(qtbot: QtBot) -> None:
    page = make_page(qtbot)
    steps: Section = page.findChildren(TrackField)[1].sections[1]
    steps.header.click()
    assert steps.body.isVisible()
    assert "1. Paint a fade." in texts(steps.body)
    steps.header.click()
    assert not steps.body.isVisible()


def test_links_are_clickable_and_escaped(qtbot: QtBot) -> None:
    page = make_page(qtbot)
    links = [
        label
        for label in page.findChildren(TrackField)[0].findChildren(QLabel)
        if label.openExternalLinks()
    ]
    assert len(links) == 1
    # Tags in an AI-written title are shown as text, never run as markup.
    assert links[0].text() == (
        '<a href="https://example.com/a?x=1&amp;y=2">Flat &lt;b&gt;washes&lt;/b&gt;</a>'
    )


def test_a_link_that_is_not_a_web_link_is_never_clickable(qtbot: QtBot) -> None:
    bad = SavedTrack(
        "T", "K", ["S"], 20, [SavedSource("Run me", "javascript:alert(1)", "tool", "")]
    )
    plan = replace(PLAN, modules=[replace(PLAN.modules[0], tracks=[bad])])
    page = make_page(qtbot, plan)
    field = page.findChildren(TrackField)[0]
    assert not any(label.openExternalLinks() for label in field.findChildren(QLabel))
    assert "No links for this track." in texts(field)


def test_a_module_not_written_yet_shows_its_outline(qtbot: QtBot) -> None:
    page = make_page(qtbot)
    page.module_list.setCurrentRow(1)
    # Qt shows the new widgets on its next pass through the event loop.
    qtbot.waitUntil(lambda: "Mixing" in texts(page))
    shown = texts(page)
    assert "Mixing" in shown and "The washes." in shown
    assert "Its tracks are written when you get here." in shown
    assert page.findChildren(TrackField) == []


def test_a_plan_that_needs_more_time_than_there_is_says_so(qtbot: QtBot) -> None:
    long_module = replace(PLAN.modules[1], minutes=6000)
    page = make_page(qtbot, replace(PLAN, modules=[PLAN.modules[0], long_module]))
    assert page.too_long.isVisible()
    assert page.too_long.text().startswith("This plan needs 6150 minutes")


def test_a_module_whose_search_results_were_unreadable_says_so(qtbot: QtBot) -> None:
    unreadable = replace(PLAN.modules[0], results_unreadable=True)
    page = make_page(qtbot, replace(PLAN, modules=[unreadable, PLAN.modules[1]]))
    shown = texts(page)
    assert UNREADABLE_NOTICE in shown
    assert not any("left out" in line for line in shown)  # not the AI's fault
