"""The v0.1 gate's end-to-end test: one learner's whole path through the app on the scripted
channel, then the app closed and opened again on the same database file."""

from pathlib import Path

from fakes import ScriptedChannel, WithProgress
from folders import attachments
from PySide6.QtCore import QDate
from PySide6.QtWidgets import QPushButton, QWidget
from pytestqt.qtbot import QtBot

from learning_marathon.ai.progress import Progress
from learning_marathon.core.check import FindingDraft, TrackCheckReply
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
    SourceDraft,
    TrackDraft,
)
from learning_marathon.storage.database import open_database
from learning_marathon.storage.plans import get_plan
from learning_marathon.ui.main_window import MainWindow
from learning_marathon.ui.plan_page import TrackField

GUIDE = "https://docs.blender.org/manual/en/latest/interface/index.html"
SEARCH = "Blender interface beginner guide"
INTERVIEW = [
    RoundReply(
        done=False,
        questions=[PlannedQuestion(item="starting_point", question="Used 3D before?")],
    ),
    # The AI wants to stop, so the app asks the seven missing checklist items itself,
    # in rounds of up to four; each round ends with the AI saying it is done again.
    *[RoundReply(done=True, questions=[]) for _ in range(3)],
    InterviewSummary(
        title="Blender from zero",
        topic_notes=[],
        findings=[
            Finding(
                item="starting_point",
                summary="You're new to 3D.",
                evidence="Never opened Blender",
            )
        ],
    ),
]
OUTLINE = PlanOutline(
    overview="Find your way around, then model a room.",
    modules=[
        ModuleOutline(
            title="Find your way around",
            focus="The interface.",
            builds_on="",
            outcome="Move around a scene.",
            minutes=60,
        ),
        ModuleOutline(
            title="A first room",
            focus="Simple shapes.",
            builds_on="Module 1.",
            outcome="A tiled room.",
            minutes=90,
        ),
    ],
)


def track(title: str, sources: list[SourceDraft] | None = None) -> TrackDraft:
    return TrackDraft(
        title=title,
        knowledge=f"What {title.lower()} is about.",
        steps=["Do the first step."],
        minutes=30,
        sources=sources or [],
    )


MODULE_1 = WithProgress(
    ModuleDetail(
        tracks=[
            track(
                "The Blender window",
                [
                    SourceDraft(
                        title="Interface",
                        url=GUIDE,
                        kind="article",
                        why="The official manual.",
                        needs="Free, Blender on a computer",
                    )
                ],
            )
        ]
    ),
    [Progress("search", SEARCH), Progress("found", GUIDE, "Interface", SEARCH)],
)
MODULE_2 = ModuleDetail(tracks=[track("Walls and a floor")])
CHECK = WithProgress(
    TrackCheckReply(
        findings=[
            FindingDraft(
                about="knowledge", outcome="verified", note="Right.", evidence=GUIDE
            ),
            FindingDraft(about="link", url=GUIDE, outcome="verified", note="Free."),
        ]
    ),
    [Progress("opened", GUIDE, "200")],
)


def button(widget: QWidget, word: str) -> QPushButton:
    return next(b for b in widget.findChildren(QPushButton) if b.text() == word)


def interview(qtbot: QtBot, window: MainWindow) -> None:
    window.home_page.new_button.click()
    form = window.basics_form
    form.topic.setText("3D modeling in Blender")
    form.goal.setPlainText("Make a poolcore scene, starting from nothing")
    form.start_date.setDate(QDate(2026, 12, 1))
    form.end_date.setDate(QDate(2027, 2, 28))
    form.start_button.click()
    page = window.interview_page
    qtbot.waitUntil(lambda: page.question.text() == "Used 3D before?")
    page.answer_box.setPlainText("Never opened Blender")
    page.next_button.click()
    while window.pages.currentWidget() is not window.review_page:
        qtbot.waitUntil(
            lambda: (
                not page.next_button.isHidden()
                or window.pages.currentWidget() is window.review_page
            )
        )
        if window.pages.currentWidget() is window.review_page:
            break
        page.answer_box.setPlainText("An answer")
        page.next_button.click()


def test_a_learner_goes_from_nothing_to_a_checked_plan_that_is_still_there_later(
    qtbot: QtBot, tmp_path: Path
) -> None:
    database = tmp_path / "learning-marathon.db"
    connection = open_database(database)
    channel = ScriptedChannel(
        [*INTERVIEW, OUTLINE, MODULE_1, MODULE_2, CHECK]  # type: ignore[list-item]
    )
    window = MainWindow(connection, channel, attachments())
    qtbot.addWidget(window)

    # Basics, interview, review card, then the plan is built.
    interview(qtbot, window)
    assert window.review_page.heading.text() == "Blender from zero"
    with qtbot.waitSignal(window.building_page.built, timeout=10_000):
        window.review_page.save_button.click()
    page = window.plan_page
    assert window.pages.currentWidget() is page

    # Tick module 1's track, then write module 2.
    page.findChildren(TrackField)[0].tick.click()
    page.module_list.setCurrentRow(1)
    button(page, "Write this module").click()
    qtbot.waitUntil(lambda: page.writing_index is None)

    # Check module 1's track against the page it links to.
    page.module_list.setCurrentRow(0)
    page.check_toggle.click()
    check_button = page.findChildren(TrackField)[0].check_button
    assert check_button is not None
    check_button.click()
    qtbot.waitUntil(lambda: page.check_run is None)
    window.close()
    connection.close()

    # The app opens again on the same file, and everything is where it was.
    reopened = open_database(database)
    again = MainWindow(reopened, ScriptedChannel([]), attachments())
    qtbot.addWidget(again)
    (card,) = again.home_page.cards
    assert card.card.title == "Blender from zero"
    again.open_marathon(card.card.marathon_id)
    assert again.pages.currentWidget() is again.plan_page
    plan = get_plan(reopened, card.card.marathon_id)
    assert plan is not None
    first, second = plan.modules
    assert first.tracks[0].state == "done"
    assert first.tracks[0].sources[0].url == GUIDE  # a link its own search returned
    assert first.tracks[0].check is not None
    assert first.tracks[0].check.outcome == "verified"
    assert [t.title for t in second.tracks] == ["Walls and a floor"]
    assert again.plan_page.progress.value() > 0
    reopened.close()
