"""Check while writing on the plan page (ADR-0011): a first write goes to the checker once,
and the writer writes the module again from what it found."""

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
from learning_marathon.storage.interviews import SavedInterview, save_interview
from learning_marathon.storage.marathons import add_marathon
from learning_marathon.storage.plans import (
    SavedModule,
    SavedTrack,
    get_plan,
    save_module_tracks,
    save_outline,
)
from learning_marathon.ui.plan_page import PlanPage, TrackField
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


def test_a_first_write_is_checked_then_written_again_with_the_fixes(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    channel = ScriptedChannel([DRAFT, FOUND_PROBLEM, REVISED])
    page = ready_for_module_2(qtbot, connection, channel)
    press(page, "Write this module")
    qtbot.waitUntil(
        lambda: page.auto is None and len(channel.requests) == 3, timeout=5000
    )

    write, check, rewrite = channel.requests
    assert not write.open_pages
    assert check.open_pages  # the stronger checker opens pages
    assert check.tier.value == "strong" and write.tier.value == "standard"
    # The button's own path: the fixes go in as advice for writing it again.
    assert "asked to write it again: The check found these problems" in rewrite.task
    assert "Red mutes it." in rewrite.task
    module = module_2(page)
    assert [t.title for t in module.tracks] == ["Mix greens, corrected"]
    # Only the problem counts; the link the checker didn't open stays a badge.
    assert module.revised_from_check == 1 and module.check is None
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
        if request.open_pages and not self.released.wait(timeout=10):
            raise AiError("Never released.")
        return super().run(request, on_progress)


def test_the_draft_shows_as_checking_and_cannot_be_ticked(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    channel = HoldsChecks([DRAFT, FOUND_PROBLEM, REVISED])
    page = ready_for_module_2(qtbot, connection, channel)
    press(page, "Write this module")
    qtbot.waitUntil(lambda: page.auto is not None, timeout=5000)
    qtbot.waitUntil(lambda: "Checking… The stronger checker" in texts(page))
    (field,) = page.findChildren(TrackField)
    assert not field.tick.isEnabled() and not field.skip_button.isEnabled()
    assert not page.set_state(0, "done")  # nothing ticks a track about to change
    channel.released.set()
    qtbot.waitUntil(lambda: page.auto is None, timeout=5000)
    (field,) = page.findChildren(TrackField)
    assert field.tick.isEnabled()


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


def test_a_failed_rewrite_keeps_the_draft_with_what_the_check_found(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    channel = ScriptedChannel([DRAFT, FOUND_PROBLEM, AiError("Timed out.")])
    page = ready_for_module_2(qtbot, connection, channel)
    press(page, "Write this module")
    qtbot.waitUntil(lambda: len(channel.requests) == 3, timeout=5000)
    module = module_2(page)
    assert [t.title for t in module.tracks] == ["Mix greens"]
    assert module.tracks[0].check is not None
    assert module.tracks[0].check.outcome == "problem"
    qtbot.waitUntil(lambda: "Hit a snag reaching the AI" in texts(page))
    assert page.auto is not None  # ticking waits until it's written or given up
    press(page, "Cancel")
    assert page.auto is None


def test_switched_off_a_write_is_as_before(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    QSettings().setValue(CHECK_WHILE_WRITING_SETTING, "false")
    channel = ScriptedChannel([DRAFT])
    page = ready_for_module_2(qtbot, connection, channel)
    press(page, "Write this module")
    qtbot.waitUntil(lambda: page.writing_index is None, timeout=5000)
    assert len(channel.requests) == 1 and page.auto is None


def test_the_learners_own_rewrite_gets_no_round(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    channel = ScriptedChannel([DRAFT])
    page = ready_for_module_2(qtbot, connection, channel)
    page.start_write(1, advice="More hands-on, please.")
    qtbot.waitUntil(lambda: page.writing_index is None, timeout=5000)
    assert len(channel.requests) == 1 and page.auto is None


def test_module_1_of_a_new_plan_gets_the_round_but_only_once(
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


class HoldsRewrites(ScriptedChannel):
    """Answers at once, but holds a second write (the rewrite) until `release()`."""

    def __init__(self, replies: list[Any]) -> None:
        super().__init__(replies)
        self.released = threading.Event()
        self.writes = 0

    def run[ReplyT: BaseModel](
        self,
        request: AiRequest[ReplyT],
        on_progress: ProgressCallback = ignore_progress,
    ) -> ReplyT:
        if request.web_search and not request.open_pages:
            self.writes += 1
            if self.writes == 2 and not self.released.wait(timeout=10):
                raise AiError("Never released.")
        return super().run(request, on_progress)


def test_the_rewrite_never_offers_its_own_fixes_again(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    channel = HoldsRewrites([DRAFT, FOUND_PROBLEM, REVISED])
    page = ready_for_module_2(qtbot, connection, channel)
    press(page, "Write this module")
    qtbot.waitUntil(lambda: page.auto is not None and page.auto[2] > 0, timeout=5000)
    qtbot.waitUntil(lambda: "Writing it again with the check's" in texts(page))
    assert not any(
        b.text() == "Write again with these fixes" and b.isVisibleTo(page)
        for b in page.findChildren(QPushButton)
    )
    channel.released.set()
    qtbot.waitUntil(lambda: page.auto is None, timeout=5000)


def test_the_app_checking_for_you_never_moves_the_page(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    channel = HoldsChecks([DRAFT, FOUND_PROBLEM, REVISED])
    page = ready_for_module_2(qtbot, connection, channel)
    press(page, "Write this module")
    page.module_list.setCurrentRow(0)  # the learner goes back to read module 1
    qtbot.waitUntil(lambda: page.auto is not None, timeout=5000)
    assert page.module_index == 0
    channel.released.set()
    qtbot.waitUntil(lambda: page.auto is None, timeout=5000)
    assert page.module_index == 0


def test_cancel_in_one_marathon_leaves_another_marathons_round(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    page = ready_for_module_2(qtbot, connection, ScriptedChannel([]))
    page.auto = (page.marathon_id + 7, 0, 0)  # a round running for another marathon
    page.writing_marathon, page.writing_index = page.marathon_id, 1
    page.cancel_write()
    assert page.auto == (page.marathon_id + 7, 0, 0)
    page.writing_marathon, page.writing_index = page.marathon_id + 7, 0
    page.cancel_write()
    assert page.auto is None


def test_a_failed_rewrite_left_behind_ends_its_round_when_another_write_starts(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    channel = ScriptedChannel([DRAFT, FOUND_PROBLEM, AiError("Timed out.")])
    page = ready_for_module_2(qtbot, connection, channel)
    first = page.marathon_id
    press(page, "Write this module")
    qtbot.waitUntil(lambda: len(channel.requests) == 3, timeout=5000)
    qtbot.waitUntil(lambda: "Hit a snag reaching the AI" in texts(page))
    assert page.auto is not None and page.auto[0] == first
    # The learner opens another marathon and writes a module there.
    other = add_marathon(connection, BASICS)
    save_outline(connection, other, "o", MODULES)
    save_interview(connection, other, SavedInterview("Other", [], []))
    plan = get_plan(connection, other)
    assert plan is not None
    page.show_plan(other, "Other", BASICS, plan)
    channel.replies.append(DRAFT)
    QSettings().setValue(CHECK_WHILE_WRITING_SETTING, "false")
    page.start_write(0)
    qtbot.waitUntil(lambda: page.writing_index is None, timeout=5000)
    assert page.auto is None
