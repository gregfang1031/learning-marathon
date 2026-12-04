import sqlite3
from collections.abc import Iterator
from dataclasses import replace

import pytest
from examples import BASICS
from fakes import HeldChannel, ScriptedChannel, WithProgress
from folders import attachments
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QPushButton, QWidget
from pytestqt.qtbot import QtBot

from learning_marathon.ai.channel import AiError
from learning_marathon.ai.progress import Progress
from learning_marathon.core.check import (
    FindingDraft,
    ModuleCheckReply,
    TrackCheckReply,
)
from learning_marathon.core.plan import ModuleDetail, SourceDraft, TrackDraft
from learning_marathon.storage.avoided import add_avoided_site
from learning_marathon.storage.database import open_database
from learning_marathon.storage.feedback import get_feedback
from learning_marathon.storage.interviews import SavedInterview, save_interview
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
from learning_marathon.ui.avoid_settings import save_app_avoided_sites
from learning_marathon.ui.plan_page import (
    FeedbackForm,
    ModuleWriter,
    PlanPage,
    RegenerateBox,
    Section,
    TrackField,
    needs_chip,
)
from learning_marathon.ui.tasks import AiTasks
from learning_marathon.ui.widgets import UNREADABLE_NOTICE, IconLabel

TRACKS = [
    SavedTrack(
        "Flat wash",
        "Load the brush fully.",
        ["Tape the paper.", "Paint five rectangles."],
        20,
        [
            SavedSource(
                "Flat <b>washes</b>",
                "https://example.com/a?x=1&y=2",
                "video",
                "Short.",
                "Free trial, needs Procreate on an iPad",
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
    channel: ScriptedChannel | None = None,
) -> PlanPage:
    if plan is None or marathon_id is None:
        marathon_id, plan = saved_plan(connection)
    page = PlanPage(
        connection, channel or ScriptedChannel([]), AiTasks(), attachments()
    )  # type: ignore[arg-type]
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


MODULE_2 = ModuleDetail(
    tracks=[
        TrackDraft(
            title="Mix three greens",
            knowledge="Yellow and blue make green; a touch of red mutes it.",
            steps=["Mix three greens.", "Paint a swatch of each."],
            minutes=20,
            sources=[
                SourceDraft(
                    title="Mixing greens",
                    url="https://example.com/greens",
                    kind="video",
                    why="Short.",
                    needs="Paid, needs Procreate on an iPad",
                )
            ],
        )
    ]
)
SEARCHED = [
    Progress("search", "mixing greens watercolor"),
    Progress(
        "found",
        "https://example.com/greens",
        "Mixing greens",
        "mixing greens watercolor",
    ),
]


def page_with_interview(
    qtbot: QtBot, connection: sqlite3.Connection, replies: list[object]
) -> tuple[PlanPage, ScriptedChannel]:
    marathon_id, plan = saved_plan(connection)
    save_interview(connection, marathon_id, SavedInterview("A watercolor lake", [], []))
    channel = ScriptedChannel(replies)  # type: ignore[arg-type]
    return make_page(qtbot, connection, plan, marathon_id, channel), channel


def finish_module_1(page: PlanPage) -> None:
    first, second = page.findChildren(TrackField)
    first.tick.click()
    second.skip_button.click()


def write_button(page: PlanPage):  # type: ignore[no-untyped-def]
    from PySide6.QtWidgets import QPushButton

    return next(
        b for b in page.findChildren(QPushButton) if b.text() == "Write this module"
    )


def test_a_later_module_can_be_written_once_the_one_before_is_finished(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    page, channel = page_with_interview(
        qtbot, connection, [WithProgress(MODULE_2, SEARCHED)]
    )
    page.module_list.setCurrentRow(1)
    assert not write_button(page).isEnabled()
    qtbot.waitUntil(lambda: "Finish or skip module 1's tracks first." in texts(page))

    page.module_list.setCurrentRow(0)
    finish_module_1(page)
    page.module_list.setCurrentRow(1)
    assert write_button(page).isEnabled()

    write_button(page).click()
    qtbot.waitUntil(lambda: page.writing_index is None)

    plan = get_plan(connection, page.marathon_id)
    assert plan is not None
    assert [t.title for t in plan.modules[1].tracks] == ["Mix three greens"]
    assert channel.requests[0].task.endswith(
        "Write module 2 of the outline in full (300 minutes)."
    )
    qtbot.waitUntil(lambda: len(page.findChildren(TrackField)) == 1)
    assert (
        page.module_list.rows[1].weeks.text() == "Weeks 2–3"
    )  # no longer "not written"


def test_saved_feedback_goes_into_the_next_module_prompt(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    page, channel = page_with_interview(qtbot, connection, [MODULE_2])
    form = page.findChildren(FeedbackForm)[0]
    form.groups["difficulty"].button(2).click()  # Too hard
    form.note.setPlainText("Too much reading, I'd rather paint more")
    form.save_button.click()
    assert form.result.text() == "Saved! It shapes the modules still to come."
    feedback = get_feedback(connection, page.marathon_id)
    assert [(f.kind, f.difficulty) for f in feedback] == [("review", "too_hard")]

    finish_module_1(page)
    page.module_list.setCurrentRow(1)
    write_button(page).click()
    qtbot.waitUntil(lambda: page.writing_index is None)

    task = channel.requests[0].task
    assert "<learner_feedback>" in task
    assert (
        "Module 1 (Kit and washes): difficulty too hard; in their words: Too much reading"
        in task
    )


def test_empty_feedback_is_not_saved(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    page, _ = page_with_interview(qtbot, connection, [])
    form = page.findChildren(FeedbackForm)[0]
    form.save_button.click()
    assert form.result.text() == "Pick an answer or write a note first!"
    assert get_feedback(connection, page.marathon_id) == []


def test_writing_a_module_again_uses_the_advice_and_clears_its_ticks(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    page, channel = page_with_interview(qtbot, connection, [MODULE_2])
    page.findChildren(TrackField)[0].tick.click()

    page.open_regenerate()
    box = page.findChildren(RegenerateBox)[0]
    box.advice.setPlainText("More painting, less reading")
    box.write_button.click()
    qtbot.waitUntil(lambda: page.writing_index is None)

    plan = get_plan(connection, page.marathon_id)
    assert plan is not None
    assert [t.title for t in plan.modules[0].tracks] == ["Mix three greens"]
    assert all(t.state == "open" for t in plan.modules[0].tracks)
    assert [f.kind for f in get_feedback(connection, page.marathon_id)] == [
        "regenerate"
    ]
    assert (
        "asked to write it again: More painting, less reading"
        in channel.requests[0].task
    )
    # The writer revises the module as it was (ADR-0012).
    assert "<current_module>" in channel.requests[0].task


def test_a_failed_write_can_be_tried_again(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    page, channel = page_with_interview(
        qtbot, connection, [AiError("Not logged in"), MODULE_2]
    )
    finish_module_1(page)
    page.module_list.setCurrentRow(1)
    write_button(page).click()
    writer = page.writer
    assert writer is not None
    qtbot.waitUntil(lambda: writer.try_again_button.isVisibleTo(page))
    assert "Not logged in" in writer.error.text()

    writer.try_again_button.click()
    qtbot.waitUntil(lambda: page.writing_index is None)
    assert len(channel.requests) == 2


def test_trying_a_write_again_waits_for_another_marathons_ai_task(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    page, channel = page_with_interview(
        qtbot, connection, [AiError("Not logged in"), MODULE_2]
    )
    finish_module_1(page)
    page.module_list.setCurrentRow(1)
    write_button(page).click()
    writer = page.writer
    assert writer is not None
    qtbot.waitUntil(lambda: writer.try_again_button.isVisibleTo(page))
    page.tasks.start(999, "Spanish for ordering food")  # another marathon's build

    writer.try_again_button.click()

    assert "“Spanish for ordering food” is still running" in writer.error.text()
    assert len(channel.requests) == 1  # not asked again yet
    page.tasks.finish(999)
    writer.try_again_button.click()
    qtbot.waitUntil(lambda: page.writing_index is None)
    assert len(channel.requests) == 2


def test_a_failed_write_can_be_cancelled_and_frees_the_page(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    page, _ = page_with_interview(qtbot, connection, [AiError("Not logged in")])
    finish_module_1(page)
    page.module_list.setCurrentRow(1)
    write_button(page).click()
    writer = page.writer
    assert writer is not None
    qtbot.waitUntil(lambda: writer.cancel_button.isVisibleTo(page))

    writer.cancel_button.click()

    assert page.writing_index is None and page.writer is None
    qtbot.waitUntil(lambda: write_button(page).isEnabled())


def test_a_write_finishing_elsewhere_keeps_what_you_are_typing(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    page, _ = page_with_interview(qtbot, connection, [MODULE_2])
    finish_module_1(page)
    page.module_list.setCurrentRow(1)
    write_button(page).click()
    page.module_list.setCurrentRow(0)  # back to module 1 while module 2 is written
    form = page.findChildren(FeedbackForm)[0]
    form.note.setPlainText("Half-written thought")

    qtbot.waitUntil(lambda: page.writing_index is None)

    assert form.note.toPlainText() == "Half-written thought"
    plan = get_plan(connection, page.marathon_id)
    assert plan is not None and plan.modules[1].tracks


def test_a_failed_save_saves_again_without_asking_the_ai(
    qtbot: QtBot, connection: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    from learning_marathon.ui import plan_page

    real_save = plan_page.save_written_module
    calls: list[int] = []

    def save_once_failing(*args: object, **kwargs: object) -> None:
        calls.append(1)
        if len(calls) == 1:
            raise sqlite3.OperationalError("database is locked")
        real_save(*args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(plan_page, "save_written_module", save_once_failing)
    page, channel = page_with_interview(qtbot, connection, [MODULE_2])
    finish_module_1(page)
    page.module_list.setCurrentRow(1)
    write_button(page).click()
    writer = page.writer
    assert writer is not None
    qtbot.waitUntil(lambda: writer.try_again_button.isVisibleTo(page))

    writer.try_again_button.click()

    assert page.writing_index is None
    assert len(channel.requests) == 1  # saved again, not asked again


def test_the_more_menu_opens_the_box_to_write_again(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    from PySide6.QtWidgets import QToolButton

    page, _ = page_with_interview(qtbot, connection, [])
    more = next(
        b
        for b in page.findChildren(QToolButton)
        if b.toolTip() == "More for this module"
    )
    menu = more.menu()
    assert menu is not None
    menu.actions()[0].trigger()
    qtbot.waitUntil(lambda: bool(page.findChildren(RegenerateBox)))
    page.findChildren(RegenerateBox)[0].cancel_button.click()
    qtbot.waitUntil(lambda: not page.findChildren(RegenerateBox))


def test_each_link_shows_its_cost_and_what_it_needs(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    field = make_page(qtbot, connection).findChildren(TrackField)[0]
    assert "Free trial, needs Procreate on an iPad" in texts(field)
    assert any(icon.name == "coin" for icon in field.findChildren(IconLabel))


def test_a_link_saved_before_needs_lines_existed_shows_none(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    marathon_id, saved = saved_plan(connection)
    old = SavedTrack(
        "T", "K", ["S"], 20, [SavedSource("Old", "https://example.com/o", "video", "")]
    )
    plan = replace(
        saved, modules=[replace(saved.modules[0], tracks=[old]), saved.modules[1]]
    )
    page = make_page(qtbot, connection, plan, marathon_id)
    icons = page.findChildren(TrackField)[0].findChildren(IconLabel)
    assert not any(icon.name == "coin" for icon in icons)
    assert "1 track" in texts(page)  # one track, not "1 tracks"


def test_a_long_needs_text_is_cut_short_with_all_of_it_on_hover() -> None:
    needs = (
        "A drawing tablet with pressure support and a paid Clip Studio Paint licence"
    )
    chip = needs_chip(needs)
    shown = chip.findChildren(QLabel)[-1].text()
    assert shown.endswith("…") and len(shown) < len(needs)
    assert chip.toolTip() == needs


def test_a_module_is_written_without_the_sites_left_out(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    page, channel = page_with_interview(
        qtbot, connection, [WithProgress(MODULE_2, SEARCHED)]
    )
    save_app_avoided_sites(["skillshare.com"])
    add_avoided_site(connection, page.marathon_id, "domestika.org")
    finish_module_1(page)
    page.module_list.setCurrentRow(1)
    write_button(page).click()
    qtbot.waitUntil(lambda: page.writing_index is None)

    task = channel.requests[0].task
    assert (
        "<avoided_sites>\n- skillshare.com\n- domestika.org\n</avoided_sites>" in task
    )


def test_the_ai_s_notes_show_in_ai_activity_not_among_the_searches(
    qtbot: QtBot,
) -> None:
    writer = ModuleWriter(lambda _: None, lambda _: True, lambda: None)
    qtbot.addWidget(writer)
    writer.show_progress(Progress("ready", "Claude Code (claude-sonnet-5-5)"))
    writer.show_progress(Progress("note", "Looking for washes."))
    assert writer.searches == []


def test_a_tracks_title_keeps_its_line_in_a_narrow_window(qtbot: QtBot) -> None:
    track = SavedTrack("Install Krita and find your way around", "K", ["S"], 30, [])
    field = TrackField(track, opened=False)
    qtbot.addWidget(field)
    field.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    field.resize(460, 300)
    field.show()
    title = next(
        label
        for label in field.findChildren(QLabel)
        if label.text() == "Install Krita and find your way around"
    )
    minutes = next(
        label for label in field.findChildren(QLabel) if label.text() == "30 min"
    )
    # The minutes go under the title, so the title isn't squeezed into a narrow column.
    assert minutes.mapTo(field, minutes.rect().topLeft()).y() > title.y()
    assert title.width() > field.width() // 2


def module_check_reply() -> ModuleCheckReply:
    proof = "https://example.com/proof"
    first = TrackCheckReply(
        findings=[
            FindingDraft(
                about="knowledge", outcome="verified", note="Right.", evidence=proof
            ),
            FindingDraft(
                about="link",
                url=TRACKS[0].sources[0].url,
                outcome="problem",
                note="It needs a paid app.",
            ),
        ]
    )
    second = TrackCheckReply(
        findings=[FindingDraft(about="knowledge", outcome="unverified", note="Unsure.")]
    )
    return ModuleCheckReply(
        tracks=[first, second],
        learnable="problem",
        learnable_note="You'd need watercolor paper.",
        gaps=["Watercolor paper, which you didn't say you have."],
    )


def button(widget: QWidget, word: str) -> QPushButton:
    return next(b for b in widget.findChildren(QPushButton) if b.text() == word)


def test_check_mode_shows_a_check_button_on_each_track_and_the_module(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    page, _ = page_with_interview(qtbot, connection, [])
    assert all(field.check_button is None for field in page.findChildren(TrackField))
    page.check_toggle.click()
    assert all(field.check_button for field in page.findChildren(TrackField))
    qtbot.waitUntil(lambda: button(page, "Check the whole module").isVisibleTo(page))
    page.check_toggle.click()  # off again
    assert all(field.check_button is None for field in page.findChildren(TrackField))


def test_checking_the_whole_module_shows_badges_and_what_to_fix(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    opened = [Progress("opened", "https://example.com/proof", "200")]
    page, channel = page_with_interview(
        qtbot, connection, [WithProgress(module_check_reply(), opened)]
    )
    page.check_toggle.click()
    button(page, "Check the whole module").click()
    qtbot.waitUntil(lambda: page.check_run is None and "Gaps found" in texts(page))

    assert channel.requests[0].open_pages
    shown = texts(page)
    assert "Gaps found" in shown  # the module's learnability badge
    assert "Problem found" in shown and "Unverified" in shown  # one badge per track
    assert "Watercolor paper, which you didn't say you have." in shown
    (call,) = page.tasks.activity.calls
    assert call.activity.title == "Checking module 1: “Kit and washes”"
    plan = get_plan(connection, page.marathon_id)
    assert plan is not None and plan.modules[0].check is not None  # kept for next time

    button(page, "Write again with these fixes").click()
    box = page.findChildren(RegenerateBox)[0]
    advice = box.advice.toPlainText()
    assert "Watercolor paper, which you didn't say you have." in advice
    assert "Flat wash: It needs a paid app." in advice


def test_checking_one_track_badges_only_that_track(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    reply = TrackCheckReply(
        findings=[FindingDraft(about="knowledge", outcome="unverified", note="Unsure.")]
    )
    page, _ = page_with_interview(qtbot, connection, [reply])
    page.check_toggle.click()
    first = page.findChildren(TrackField)[0]
    assert first.check_button is not None
    first.check_button.click()
    qtbot.waitUntil(
        lambda: (
            page.check_run is None
            and "Unverified" in texts(page.findChildren(TrackField)[0])
        )
    )

    first, second = page.findChildren(TrackField)
    assert "Unverified" in texts(first)
    assert "Unverified" not in texts(second)
    assert "Gaps found" not in texts(page)  # no learnability check from a track check


def test_a_check_waits_for_another_ai_task(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    page, channel = page_with_interview(qtbot, connection, [])
    page.tasks.start(page.marathon_id + 1, "Module 2")
    page.check_toggle.click()
    whole = button(page, "Check the whole module")
    # Greyed out, saying what it waits for, rather than clicked and turned away.
    assert not whole.isEnabled()
    assert whole.toolTip() == page.tasks.wait_note()
    whole.click()
    assert channel.requests == []

    page.tasks.finish(page.marathon_id + 1)
    assert whole.isEnabled()
    assert whole.toolTip() == ""


def test_a_running_check_greys_out_every_other_check_until_it_finishes(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    marathon_id, plan = saved_plan(connection)
    save_interview(connection, marathon_id, SavedInterview("A watercolor lake", [], []))
    channel = HeldChannel([module_check_reply()])
    page = make_page(qtbot, connection, plan, marathon_id, channel)
    page.check_toggle.click()
    button(page, "Check the whole module").click()

    # Clicking a track's Check as well, or three of them, starts nothing more.
    fields = page.findChildren(TrackField)
    for field in fields:
        assert field.check_button is not None
        assert not field.check_button.isEnabled()
        assert "is still running" in field.check_button.toolTip()
        field.check_button.click()
    channel.release()
    qtbot.waitUntil(lambda: page.check_run is None)

    assert len(channel.requests) == 1  # only the module check ran
    assert not page.tasks.busy
    fields = page.findChildren(TrackField)
    assert all(f.check_button and f.check_button.isEnabled() for f in fields)
    assert not any("is still running" in text for text in texts(page))


def test_a_one_at_a_time_note_goes_away_when_the_task_it_waited_for_ends(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    page, channel = page_with_interview(qtbot, connection, [])
    page.tasks.start(page.marathon_id + 1, "Module 2")
    page.start_write(1)  # as when a write is asked for some other way
    assert page.tasks.wait_note() in texts(page)

    page.tasks.finish(page.marathon_id + 1)

    assert not any("is still running" in text for text in texts(page))
    assert channel.requests == []


def test_a_module_being_checked_cant_be_written_again(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    marathon_id, plan = saved_plan(connection)
    save_interview(connection, marathon_id, SavedInterview("A watercolor lake", [], []))
    channel = HeldChannel([module_check_reply()])
    page = make_page(qtbot, connection, plan, marathon_id, channel)
    page.check_toggle.click()
    button(page, "Check the whole module").click()

    # No Check toggle and no "more" menu while it runs, and a write waits its turn.
    assert not any(
        b.text() == "Check" and b.isCheckable() for b in page.findChildren(QPushButton)
    )
    page.start_write(0, "Shorter, please")
    qtbot.waitUntil(lambda: page.tasks.wait_note() in texts(page))
    assert len(channel.requests) == 0  # the held check hasn't even been sent yet
    channel.release()
    qtbot.waitUntil(lambda: page.check_run is None)
    assert len(channel.requests) == 1  # only the check ran
    assert not any("is still running" in text for text in texts(page))


def test_a_check_finishing_keeps_your_place_feedback_and_open_dropdowns(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    marathon_id, plan = saved_plan(connection)
    save_interview(connection, marathon_id, SavedInterview("A watercolor lake", [], []))
    channel = HeldChannel([module_check_reply()])
    page = make_page(qtbot, connection, plan, marathon_id, channel)
    page.resize(900, 500)
    page.check_toggle.click()
    page.findChildren(TrackField)[1].sections[1].header.click()  # Graded wash: Steps
    assert page.feedback_section is not None and page.feedback_form is not None
    page.feedback_section.header.click()
    page.feedback_form.groups["difficulty"].buttons()[0].click()
    page.feedback_form.note.setPlainText("Half-written thought")
    bar = page.scroll_area.verticalScrollBar()
    qtbot.waitUntil(lambda: bar.maximum() > 200)
    bar.setValue(200)

    button(page, "Check the whole module").click()
    channel.release()
    qtbot.waitUntil(lambda: page.check_run is None and "Gaps found" in texts(page))
    qtbot.wait(10)  # the redrawn module gets its height

    assert bar.value() == 200
    assert page.findChildren(TrackField)[1].sections[1].body.isVisible()
    form = page.feedback_form
    assert form is not None and page.feedback_section is not None
    assert page.feedback_section.body.isVisible()
    assert form.note.toPlainText() == "Half-written thought"
    assert form.groups["difficulty"].checkedId() == 0
    assert get_feedback(connection, marathon_id) == []  # kept on screen, not saved


def test_another_module_and_write_again_start_at_the_top(
    qtbot: QtBot, connection: sqlite3.Connection
) -> None:
    page = make_page(qtbot, connection)
    page.resize(900, 500)
    bar = page.scroll_area.verticalScrollBar()
    qtbot.waitUntil(lambda: bar.maximum() > 200)
    bar.setValue(200)
    page.module_list.setCurrentRow(1)
    assert bar.value() == 0

    page.module_list.setCurrentRow(0)
    qtbot.waitUntil(lambda: bar.maximum() > 200)
    bar.setValue(200)
    page.open_regenerate()
    qtbot.wait(10)
    assert bar.value() == 0
