"""Check while writing on the plan page (ADR-0011, ADR-0012): a first write goes to the
checker once; writing it again with the fixes is the learner's call, and that rewrite sees the
module as it was."""

import sqlite3
import threading
from collections.abc import Iterator
from typing import Any

import pytest
from examples import BASICS
from fakes import ScriptedChannel, WithProgress
from folders import attachments
from pydantic import BaseModel
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QLabel, QPushButton, QWidget
from pytestqt.qtbot import QtBot

from learning_marathon.ai.channel import AiError, AiRequest
from learning_marathon.ai.progress import Progress, ProgressCallback, ignore_progress
from learning_marathon.core.check import FindingDraft, ModuleCheckReply, TrackCheckReply
from learning_marathon.core.plan import ModuleDetail, SourceDraft, TrackDraft
from learning_marathon.storage.database import open_database
from learning_marathon.storage.feedback import get_feedback
from learning_marathon.storage.interviews import SavedInterview, save_interview
from learning_marathon.storage.marathons import add_marathon
from learning_marathon.storage.plans import (
    SavedModule,
    SavedTrack,
    get_plan,
    save_module_tracks,
    save_outline,
)
from learning_marathon.ui.plan_page import PlanPage, RegenerateBox, TrackField
from learning_marathon.ui.settings import CHECK_WHILE_WRITING_SETTING, SettingsPanel
from learning_marathon.ui.tasks import AiTasks

FINISHED = [SavedTrack("Flat wash", "Load the brush.", ["Paint."], 20, state="done")]
MODULES = [
    SavedModule("Kit and washes", "Washes.", "", "Six rectangles.", 60),
    SavedModule("Mixing", "Greens.", "The washes.", "A swatch chart.", 60),
]
SEARCHED = [
    Progress("search", "mixing greens"),
    Progress("found", "https://example.com/greens", "Mixing greens", "mixing greens"),
]


def detail(title: str) -> ModuleDetail:
    return ModuleDetail(
        tracks=[
            TrackDraft(
                title=title,
                knowledge="Yellow and blue make green.",
                steps=["Mix three greens."],
                minutes=20,
                sources=[
                    SourceDraft(
                        title="Mixing greens",
                        url="https://example.com/greens",
                        kind="video",
                        why="Short.",
                        needs="Free",
                    )
                ],
            )
        ]
    )


DRAFT = WithProgress(detail("Mix greens"), SEARCHED)
REVISED = WithProgress(detail("Mix greens, corrected"), SEARCHED)
FOUND_PROBLEM = ModuleCheckReply(
    tracks=[
        TrackCheckReply(
            findings=[
                FindingDraft(about="knowledge", outcome="problem", note="Red mutes it.")
            ]
        )
    ],
    learnable="verified",
    learnable_note="Fine.",
)


@pytest.fixture
def connection() -> Iterator[sqlite3.Connection]:
    connection = open_database(":memory:")
    yield connection
    connection.close()


@pytest.fixture(autouse=True)
def checking_on() -> None:
    QSettings().setValue(CHECK_WHILE_WRITING_SETTING, "true")


def ready_for_module_2(
    qtbot: QtBot, connection: sqlite3.Connection, channel: ScriptedChannel
) -> PlanPage:
    marathon_id = add_marathon(connection, BASICS)
    save_outline(connection, marathon_id, "From washes to a lake.", MODULES)
    save_module_tracks(connection, marathon_id, 1, FINISHED)
    save_interview(connection, marathon_id, SavedInterview("Watercolor", [], []))
    page = PlanPage(connection, channel, AiTasks(), attachments())  # type: ignore[arg-type]
    qtbot.addWidget(page)
    plan = get_plan(connection, marathon_id)
    assert plan is not None
    page.show_plan(marathon_id, "A watercolor lake", BASICS, plan)
    page.show()
    page.module_list.setCurrentRow(1)
    return page


def press(widget: QWidget, word: str) -> None:
    next(b for b in widget.findChildren(QPushButton) if b.text() == word).click()


def texts(widget: QWidget) -> str:
    return " ".join(
        label.text()
        for label in widget.findChildren(QLabel)
        if label.isVisibleTo(widget) and label.text()
    )


def module_2(page: PlanPage) -> SavedModule:
    plan = get_plan(page.connection, page.marathon_id)
    assert plan is not None
    return plan.modules[1]


def visible(page: PlanPage, word: str) -> bool:
    return any(
        b.text() == word and b.isVisibleTo(page) for b in page.findChildren(QPushButton)
    )


def test_a_first_write_is_checked_and_the_rewrite_waits_for_the_learner(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    channel = ScriptedChannel([DRAFT, FOUND_PROBLEM, REVISED])
    page = ready_for_module_2(qtbot, connection, channel)
    press(page, "Write this module")
    qtbot.waitUntil(
        lambda: page.auto is None and len(channel.requests) == 2, timeout=5000
    )
    write, check = channel.requests
    assert write.open_pages and check.open_pages  # both read the pages
    assert check.tier.value == "strong" and write.tier.value == "standard"
    qtbot.wait(100)
    assert len(channel.requests) == 2  # no rewrite unless the learner asks
    module = module_2(page)
    assert module.tracks[0].check is not None
    assert module.tracks[0].check.outcome == "problem"
    assert visible(page, "Write again with these fixes")

    # The learner sends the check's list: the writer sees the draft, and the list is
    # said to be the check's, not the learner's words.
    press(page, "Write again with these fixes")
    press(page, "Write again")
    qtbot.waitUntil(lambda: page.writing_index is None and len(channel.requests) == 3)
    rewrite = channel.requests[2]
    assert "<current_module>\nTrack 1\nTitle: Mix greens (20 min)" in rewrite.task
    assert "the app's check found these and the learner sent them" in rewrite.task
    assert "Red mutes it." in rewrite.task
    assert [f.from_check for f in get_feedback(connection, page.marathon_id)] == [True]
    module = module_2(page)
    assert [t.title for t in module.tracks] == ["Mix greens, corrected"]
    # The button's list: the problem, and the link the checker didn't open.
    assert module.revised_from_check == 2 and module.check is None
    qtbot.waitUntil(lambda: "not checked again" in texts(page))
    titles = [call.activity.title for call in page.tasks.activity.calls]
    assert titles == [
        "Writing module 2: “Mixing”",
        "Checking module 2: “Mixing”",
        "Rewriting module 2: “Mixing”",
    ]


class HoldsChecks(ScriptedChannel):
    """Writes at once, but holds a check until `release()`."""

    def __init__(self, replies: list[Any]) -> None:
        super().__init__(replies)
        self.released = threading.Event()

    def run[ReplyT: BaseModel](
        self,
        request: AiRequest[ReplyT],
        on_progress: ProgressCallback = ignore_progress,
    ) -> ReplyT:
        is_check = request.tier.value == "strong"
        if is_check and not self.released.wait(timeout=10):
            raise AiError("Never released.")
        return super().run(request, on_progress)


def test_the_draft_shows_as_checking_and_can_still_be_ticked(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    channel = HoldsChecks([DRAFT, FOUND_PROBLEM])
    page = ready_for_module_2(qtbot, connection, channel)
    press(page, "Write this module")
    qtbot.waitUntil(lambda: page.auto is not None, timeout=5000)
    qtbot.waitUntil(lambda: "Checking… A separate, stronger checker" in texts(page))
    (field,) = page.findChildren(TrackField)
    assert field.tick.isEnabled()  # nothing rewrites it behind the learner's back
    assert page.set_state(0, "done")
    assert not visible(page, "Write again with these fixes")  # nothing found yet
    channel.released.set()
    qtbot.waitUntil(lambda: page.auto is None, timeout=5000)
    assert "Checking… A separate" not in texts(page)


def test_a_draft_the_check_passes_keeps_its_badges(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    proof = "https://example.com/greens"
    passed = ModuleCheckReply(
        tracks=[
            TrackCheckReply(
                findings=[
                    FindingDraft(
                        about="knowledge",
                        outcome="verified",
                        note="Right.",
                        evidence=proof,
                    ),
                    FindingDraft(
                        about="link", url=proof, outcome="verified", note="Free."
                    ),
                ]
            )
        ],
        learnable="verified",
        learnable_note="Learnable.",
    )
    channel = ScriptedChannel(
        [DRAFT, WithProgress(passed, [Progress("opened", proof, "200")])]
    )
    page = ready_for_module_2(qtbot, connection, channel)
    press(page, "Write this module")
    qtbot.waitUntil(
        lambda: page.auto is None and len(channel.requests) == 2, timeout=5000
    )
    module = module_2(page)
    assert module.revised_from_check == 0
    assert module.tracks[0].check is not None
    assert module.tracks[0].check.outcome == "verified"


def test_a_failed_check_leaves_the_draft_and_says_so(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    channel = ScriptedChannel([DRAFT, AiError("Timed out.")])
    page = ready_for_module_2(qtbot, connection, channel)
    press(page, "Write this module")
    qtbot.waitUntil(
        lambda: page.auto is None and len(channel.requests) == 2, timeout=5000
    )
    assert [t.title for t in module_2(page).tracks] == ["Mix greens"]
    qtbot.waitUntil(lambda: "The check didn't finish" in texts(page))


def test_switched_off_a_write_is_as_before(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    QSettings().setValue(CHECK_WHILE_WRITING_SETTING, "false")
    channel = ScriptedChannel([DRAFT])
    page = ready_for_module_2(qtbot, connection, channel)
    press(page, "Write this module")
    qtbot.waitUntil(lambda: page.writing_index is None, timeout=5000)
    assert len(channel.requests) == 1 and page.auto is None


def test_the_learners_own_rewrite_is_theirs_and_gets_no_check(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    channel = ScriptedChannel([DRAFT])
    page = ready_for_module_2(qtbot, connection, channel)
    page.start_write(1, advice="More hands-on, please.")
    qtbot.waitUntil(lambda: page.writing_index is None, timeout=5000)
    assert len(channel.requests) == 1 and page.auto is None
    assert "asked to write it again: More hands-on, please." in channel.requests[0].task
    assert [f.from_check for f in get_feedback(connection, page.marathon_id)] == [False]


def test_module_1_of_a_new_plan_is_checked_but_only_once(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    channel = ScriptedChannel([AiError("Stop here.")])
    page = ready_for_module_2(qtbot, connection, channel)
    # Module 1 here was ticked, never checked: the window checks it once the plan shows.
    page.auto_check(page.marathon_id, 0)
    qtbot.waitUntil(
        lambda: page.auto is None and len(channel.requests) == 1, timeout=5000
    )
    assert channel.requests[0].open_pages
    save_module_tracks(connection, page.marathon_id, 1, FINISHED, revised_from_check=2)
    page.plan = get_plan(connection, page.marathon_id)
    page.auto_check(page.marathon_id, 0)  # already written again from a check
    assert len(channel.requests) == 1


def test_the_switch_in_global_settings_starts_on_and_is_remembered(
    qtbot: QtBot,
) -> None:
    QSettings().remove(CHECK_WHILE_WRITING_SETTING)
    panel = SettingsPanel()
    qtbot.addWidget(panel)
    assert panel.check_while_writing.isChecked()
    panel.check_while_writing.setChecked(False)
    assert QSettings().value(CHECK_WHILE_WRITING_SETTING) == "false"


def test_the_app_checking_for_you_never_moves_the_page(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    channel = HoldsChecks([DRAFT, FOUND_PROBLEM])
    page = ready_for_module_2(qtbot, connection, channel)
    press(page, "Write this module")
    page.module_list.setCurrentRow(0)  # the learner goes back to read module 1
    qtbot.waitUntil(lambda: page.auto is not None, timeout=5000)
    assert page.module_index == 0
    channel.released.set()
    qtbot.waitUntil(lambda: page.auto is None, timeout=5000)
    assert page.module_index == 0


def test_cancel_in_one_marathon_leaves_another_marathons_check(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    page = ready_for_module_2(qtbot, connection, ScriptedChannel([]))
    page.auto = (page.marathon_id + 7, 0)  # a check running for another marathon
    page.writing_marathon, page.writing_index = page.marathon_id, 1
    page.cancel_write()
    assert page.auto == (page.marathon_id + 7, 0)
    page.writing_marathon, page.writing_index = page.marathon_id + 7, 0
    page.cancel_write()
    assert page.auto is None


def checked_with_a_problem(
    qtbot: QtBot, connection: sqlite3.Connection, channel: ScriptedChannel
) -> PlanPage:
    page = ready_for_module_2(qtbot, connection, channel)
    press(page, "Write this module")
    qtbot.waitUntil(
        lambda: page.auto is None and len(channel.requests) == 2, timeout=5000
    )
    qtbot.waitUntil(lambda: visible(page, "Write again with these fixes"))
    return page


def test_own_words_after_closing_the_fixes_box_are_the_learners(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    channel = ScriptedChannel([DRAFT, FOUND_PROBLEM, REVISED])
    page = checked_with_a_problem(qtbot, connection, channel)
    press(page, "Write again with these fixes")
    press(page, "Cancel")
    page.open_regenerate()  # "Write this module again…" from the menu
    (box,) = page.findChildren(RegenerateBox)
    box.advice.setPlainText("Shorter tracks, please.")
    box.write_button.click()
    qtbot.waitUntil(lambda: page.writing_index is None and len(channel.requests) == 3)
    (saved,) = get_feedback(connection, page.marathon_id)
    assert saved.note == "Shorter tracks, please." and not saved.from_check
    assert module_2(page).revised_from_check == 0
    task = channel.requests[2].task
    assert "asked to write it again: Shorter tracks, please." in task
    assert "the app's check found these" not in task
    assert "not checked again" not in texts(page)


def test_an_edited_list_is_sent_as_edited_and_still_marked_the_checks(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    channel = ScriptedChannel([DRAFT, FOUND_PROBLEM, REVISED])
    page = checked_with_a_problem(qtbot, connection, channel)
    press(page, "Write again with these fixes")
    (box,) = page.findChildren(RegenerateBox)
    box.advice.setPlainText("- Red mutes it; use a cooler yellow.")
    box.write_button.click()
    qtbot.waitUntil(lambda: page.writing_index is None and len(channel.requests) == 3)
    (saved,) = get_feedback(connection, page.marathon_id)
    assert saved.note == "- Red mutes it; use a cooler yellow." and saved.from_check
    assert "use a cooler yellow" in channel.requests[2].task


def test_an_emptied_list_is_not_saved_as_the_checks(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    channel = ScriptedChannel([DRAFT, FOUND_PROBLEM, REVISED])
    page = checked_with_a_problem(qtbot, connection, channel)
    press(page, "Write again with these fixes")
    (box,) = page.findChildren(RegenerateBox)
    box.advice.setPlainText("   ")
    box.write_button.click()
    qtbot.waitUntil(lambda: page.writing_index is None and len(channel.requests) == 3)
    (saved,) = get_feedback(connection, page.marathon_id)
    assert not saved.from_check
    assert module_2(page).revised_from_check == 0
