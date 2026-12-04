"""The plan page: every module listed on the left, the chosen one in full on the right.

A module shows its focus, what it builds on and its outcome, then its tracks, each in its own
field with Knowledge, Steps and Links as dropdowns. The learner ticks a track off when they
finish it, or skips it; progress is weighted by minutes. Modules after the first are written
when the learner reaches them, so until then they show only their outline.
"""

import html
import sqlite3
from collections.abc import Callable, Generator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QResizeEvent, QTextCursor
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from learning_marathon.ai.channel import Channel
from learning_marathon.ai.progress import Progress, ProgressCallback
from learning_marathon.ai.web_tools import WebTools
from learning_marathon.core.check import (
    ModuleCheckResult,
    PageReader,
    check_module,
    check_track,
    fixes_for,
)
from learning_marathon.core.guardrails import normalize_link
from learning_marathon.core.plan import (
    NO_PERSONAL,
    GroundedModule,
    Schedule,
    can_write,
    current_module,
    module_finished,
    outline_from_plan,
    percent_done,
    save_written_module,
    schedule,
    write_module,
)
from learning_marathon.storage.checks import (
    TrackCheck,
    save_module_check,
    save_track_checks,
)
from learning_marathon.storage.feedback import SavedFeedback, add_feedback, get_feedback
from learning_marathon.storage.interviews import get_interview
from learning_marathon.storage.marathons import MarathonBasics
from learning_marathon.storage.plans import (
    SavedModule,
    SavedPlan,
    SavedSource,
    SavedTrack,
    TrackState,
    get_plan,
    set_track_state,
)
from learning_marathon.ui import theme
from learning_marathon.ui.about_you import personal_for
from learning_marathon.ui.activity import (
    Activity,
    ActivityLog,
    activity_hint,
    count_answers,
    module_based_on,
)
from learning_marathon.ui.avoid_settings import avoided_sites
from learning_marathon.ui.chat_panel import ChatPanel
from learning_marathon.ui.check_view import (
    MODULE_WORDS,
    TRACK_WORDS,
    ModuleCheckView,
    badge,
    findings_body,
)
from learning_marathon.ui.settings import saved_check_while_writing
from learning_marathon.ui.tab_bars import MarathonTabs, marathon_layout
from learning_marathon.ui.tasks import AiTasks
from learning_marathon.ui.widgets import (
    UNREADABLE_NOTICE,
    CircleLabel,
    IconButton,
    IconLabel,
    SearchLines,
    card_layout,
    chip_row,
    clear_layout,
    make_card,
    make_chip,
    make_label,
    make_stat,
    restyle,
)
from learning_marathon.ui.worker import AiWorker, Job, run_in_background

NOT_WRITTEN = "written when you get here"
# A needs line longer than this is cut short in its chip; the whole line is its tooltip.
NEEDS_CHIP_CHARS = 48

KIND_ICONS = {
    "video": "video",
    "article": "file-text",
    "course": "school",
    "book": "book",
    "tool": "tool",
    "exercise": "list-check",
}


@dataclass(frozen=True)
class FeedbackDraft:
    """A feedback form picked and typed in but not saved, kept through a redraw."""

    choices: dict[str, int]  # each question's chosen button, -1 for none
    note: str


@dataclass(frozen=True)
class Place:
    """Where the learner is in a module: kept when the same module is drawn again."""

    scroll: int
    opened: dict[str, dict[str, bool]]  # each track's dropdowns, by track and name
    feedback: FeedbackDraft | None
    feedback_open: bool


class PlanPage(QWidget):
    def __init__(
        self,
        connection: sqlite3.Connection,
        channel: Channel,
        tasks: AiTasks,
        attachments: Path,
    ) -> None:
        super().__init__()
        self.connection = connection
        self.channel = channel
        self.tasks = tasks
        self.tasks.changed.connect(self.tasks_changed)
        self.marathon_id = 0
        self.basics: MarathonBasics | None = None
        # The module being written, if any, and its marathon; it keeps writing while
        # another module, or another marathon, is shown.
        self.writer: ModuleWriter | None = None
        self.writing_index: int | None = None
        self.writing_marathon: int | None = None
        self.write_row: QWidget | None = (
            None  # the shown module's Write row, if it has one
        )
        self.regenerating = False
        self.regenerate_advice = ""  # what Write again with these fixes fills in
        # How many findings that list had; 0 when the learner opened Write this module
        # again with their own words (ADR-0012).
        self.regenerate_findings = 0
        # Check mode shows a Check button on each track and on the module. A check runs
        # for one marathon's module (and one track, or None for the whole module).
        self.checking_mode = False
        self.check_run: tuple[int, int, int | None] | None = None
        self.check_error: tuple[int, int, str] | None = None
        self.check_worker: AiWorker | None = None
        # The shown module's buttons that start an AI step (a Check, Write again). They
        # are greyed out while any AI task runs and come back the moment it ends, so a
        # second step is never started on top of the first.
        self.ai_buttons: list[QPushButton] = []
        # Whether the page's error line is a "one at a time" note, which goes away by
        # itself once the task it waited for is done.
        self.wait_shown = False
        # Check while writing (ADR-0011, ADR-0012): the module whose first write is being
        # checked for the learner, by marathon and index.
        self.auto: tuple[int, int] | None = None
        self.plan: SavedPlan | None = None
        self.schedule: Schedule | None = None
        self.module_index = 0
        # The module on screen, by marathon and index, and the parts of it a redraw of
        # the same module keeps: a check finishing, say, leaves the learner where they were.
        self.shown: tuple[int, int] | None = None
        self.track_fields: list[TrackField] = []
        self.feedback_form: FeedbackForm | None = None
        self.feedback_section: Section | None = None

        self.title = make_label("title")
        self.stats = QHBoxLayout()
        self.stats.setSpacing(theme.SPACE_S)
        self.dates = QHBoxLayout()
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setRange(0, 100)
        self.overview = make_label("reading")
        self.too_long = make_label("error")
        self.too_long.setVisible(False)
        self.error = make_label("error")
        self.error.setVisible(False)
        self.module_list = ModuleList()
        self.module_list.currentRowChanged.connect(self.show_module)
        list_card = make_card()
        list_card.setFixedWidth(theme.MODULE_LIST_WIDTH)
        inside = card_layout(list_card)
        inside.setSpacing(theme.SPACE_M)
        inside.addWidget(self.title)
        inside.addLayout(self.stats)
        inside.addLayout(self.dates)
        inside.addWidget(self.progress)
        for widget in (self.overview, self.too_long, self.error):
            inside.addWidget(widget)
        inside.addSpacing(theme.SPACE_S)
        inside.addWidget(self.module_list)

        # Rebuilt each time a module is chosen.
        self.detail = QVBoxLayout()
        self.detail.setSpacing(theme.SPACE_L)
        detail_card = make_card()
        card_layout(detail_card).addLayout(self.detail)
        self.detail_card = detail_card

        cards = QWidget()
        row = QHBoxLayout(cards)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(theme.PAGE_MARGIN // 2)
        row.addWidget(list_card, alignment=Qt.AlignmentFlag.AlignTop)
        row.addWidget(detail_card, stretch=1, alignment=Qt.AlignmentFlag.AlignTop)

        # The chat sits on the right, beside both the tabs and the plan, and stays in
        # place while the plan scrolls. It starts hidden.
        self.chat = ChatPanel(connection, channel, tasks, attachments)
        self.chat.hide()
        self.chat.closed.connect(lambda: self.chat_button.setChecked(False))
        self.chat_button = IconButton("message-circle", "Chat")
        self.chat_button.setCheckable(True)
        self.chat_button.toggled.connect(self.toggle_chat)

        # The marathon's tabs stay at the top; the overview and the module scroll below.
        self.tabs = MarathonTabs("plan")
        plan_side = QWidget()
        self.scroll_area = marathon_layout(
            plan_side, self.tabs, cards, trailing=self.chat_button
        )
        beside = QHBoxLayout(self)
        beside.setContentsMargins(0, 0, 0, 0)
        beside.setSpacing(0)
        beside.addWidget(plan_side, stretch=1)
        beside.addWidget(self.chat)

    def toggle_chat(self, shown: bool) -> None:
        self.chat.setVisible(shown)
        self.chat_button.setText("Hide chat" if shown else "Chat")
        if shown:
            self.chat.input.setFocus()

    def show_plan(
        self, marathon_id: int, title: str, basics: MarathonBasics, plan: SavedPlan
    ) -> None:
        if marathon_id != self.marathon_id:
            self.regenerating = False
        self.marathon_id = marathon_id
        self.chat.show_marathon(marathon_id)
        self.basics = basics
        self.plan = plan
        paced = schedule([module.minutes for module in plan.modules], basics)
        self.schedule = paced
        self.title.setText(title)
        weeks = round(((basics.end_date - basics.start_date).days + 1) / 7)
        clear_layout(self.stats)
        self.percent = make_stat("0%", "done")
        for tile in (
            make_stat(str(weeks), "weeks"),
            make_stat(f"{basics.hours_per_week:g} h", "a week"),
            self.percent,
        ):
            self.stats.addWidget(tile, stretch=1)
        clear_layout(self.dates)
        self.dates.addLayout(
            chip_row(
                [
                    make_chip(
                        "calendar",
                        f"{show_date(basics.start_date)} to {show_date(basics.end_date)}",
                    )
                ]
            )
        )
        self.overview.setText(plan.overview)
        self.overview.setVisible(bool(plan.overview.strip()))
        self.too_long.setText(
            f"This plan needs {paced.total_minutes} minutes, more than the "
            f"{paced.available_minutes} you have."
        )
        self.too_long.setVisible(not paced.fits)
        self.error.setVisible(False)
        self.shown = None  # opened afresh: its module starts at the top

        # Filled, and the current module chosen, without signals, so it is drawn once, below.
        start = current_module(plan) or 0
        self.module_list.blockSignals(True)
        self.module_list.clear()
        for index, module in enumerate(plan.modules):
            self.module_list.add_row(
                ModuleRow(index, module, self.weeks_line(index, module))
            )
        if plan.modules:
            self.module_list.setCurrentRow(start)
        self.module_list.blockSignals(False)
        self.module_list.fit_height()
        self.show_progress()
        if plan.modules:
            self.show_module(start)

    def show_module(self, index: int, *, to_top: bool = False) -> None:
        """Draw a module. Drawn again while it is on screen, it keeps the learner's place:
        how far down they were, the feedback they were typing and the dropdowns they
        opened. Another module, or `to_top`, starts at the top."""
        plan, plan_schedule = self.require_plan()
        if not 0 <= index < len(plan.modules):
            return  # the list was cleared
        kept = (
            self.place()
            if not to_top and self.shown == (self.marathon_id, index)
            else None
        )
        if index != self.module_index:
            self.regenerating = False
        self.module_index = index
        module = plan.modules[index]
        if self.writer is not None:
            # Kept, not deleted, while it writes; hidden first so that, without a parent,
            # it doesn't flash on screen as a window of its own (see `clear_layout`).
            self.writer.hide()
            self.writer.setParent(None)
        writing = (
            self.writing_index if self.writing_marathon == self.marathon_id else None
        )
        typing = (
            kept is not None
            and self.feedback_form is not None
            and self.feedback_form.note.hasFocus()
        )
        focused = QApplication.focusWidget()
        if focused is not None and self.detail_card.isAncestorOf(focused):
            # Let go of it first: a focused widget taken away hands focus to the next one,
            # and the scroll area would jump to show that one.
            focused.clearFocus()
        if kept is not None:
            # Held at its height while the new widgets are laid out, so the page never
            # shrinks for a moment and loses how far down it was.
            self.detail_card.setMinimumHeight(self.detail_card.height())
        clear_layout(self.detail)
        self.write_row = None
        self.ai_buttons = []
        self.track_fields = []
        self.feedback_form = None
        self.feedback_section = None

        heading = QVBoxLayout()
        heading.setSpacing(theme.SPACE_S)
        title_row = QHBoxLayout()
        title_row.addWidget(make_label("heading", module.title), stretch=1)
        checking_here = self.check_run is not None and self.check_run[:2] == (
            self.marathon_id,
            index,
        )
        rounding = self.auto_here(index)
        if (
            module.tracks
            and writing is None
            and not self.regenerating
            and not checking_here
            and not rounding
        ):
            check = IconButton("shield-check", "Check")
            check.setCheckable(True)
            check.setChecked(self.checking_mode)
            check.setToolTip("Show a Check button on each track and on the module")
            check.toggled.connect(self.toggle_checking)
            self.check_toggle = check
            title_row.addWidget(check, alignment=Qt.AlignmentFlag.AlignTop)
            title_row.addWidget(self.more_menu(), alignment=Qt.AlignmentFlag.AlignTop)
        heading.addLayout(title_row)
        first, last = plan_schedule.weeks[index]
        weeks = f"Week {first}" if first == last else f"Weeks {first}–{last}"
        chips = [
            make_chip("calendar", weeks),
            make_chip("clock", f"{module.minutes} min"),
        ]
        if module.tracks:
            count = len(module.tracks)
            chips.append(
                make_chip("list-check", f"{count} track{'' if count == 1 else 's'}")
            )
        if module.dropped_sources and not module.results_unreadable:
            chips.append(make_chip("link-off", dropped_note(module.dropped_sources)))
        if module.check is not None:
            chips.append(badge(module.check.outcome, MODULE_WORDS))
        heading.addLayout(chip_row(chips))
        self.detail.addLayout(heading)
        if module.results_unreadable:
            # Every link was left out, but not because the searches came back empty.
            self.detail.addWidget(make_label("error", UNREADABLE_NOTICE))

        if rounding:
            self.detail.addWidget(
                make_label(
                    "cheer",
                    "Checking… A separate, stronger checker is checking this new module "
                    "for you. What it finds shows here, and you decide whether to write "
                    "the module again with its fixes.",
                )
            )
            self.detail.addWidget(activity_hint(self.tasks.activity))
        elif (
            module.revised_from_check
            and module.check is None
            and all(track.check is None for track in module.tracks)
        ):
            self.detail.addWidget(
                make_label(
                    "hint",
                    "Written again with the check's fixes; not checked again. Check it "
                    "to see how this version holds up.",
                )
            )
        if module.tracks and writing is None and not self.regenerating and not rounding:
            self.add_check_row(index)
        self.add_field("Focus", module.focus)
        if module.builds_on.strip():
            self.add_field("Builds on", module.builds_on)
        self.detail.addWidget(outcome_box(module.outcome))

        if writing == index and self.writer is not None:
            self.detail.addWidget(self.writer)
            self.writer.show()
        elif self.regenerating:
            regenerate = RegenerateBox(
                on_write=lambda advice: self.start_write(
                    index, advice, from_check=self.regenerate_findings
                ),
                on_cancel=self.cancel_regenerate,
                advice=self.regenerate_advice,
            )
            self.ai_buttons.append(regenerate.write_button)
            self.detail.addWidget(regenerate)
        elif not module.tracks:
            self.detail.addWidget(make_label("hint", f"Its tracks are {NOT_WRITTEN}."))
            self.write_row = QWidget()
            row = QHBoxLayout(self.write_row)
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(theme.SPACE_M)
            self.detail.addWidget(self.write_row)
            self.fill_write_row(index)
        for track_index, track in enumerate(module.tracks):
            field = TrackField(
                track,
                opened=track_index == 0,
                on_state=lambda state, at=track_index: self.set_state(at, state),
                on_check=(
                    (lambda at=track_index: self.start_check(index, at))
                    if self.checking_mode and writing is None and not rounding
                    else None
                ),
            )
            if field.check_button is not None:
                self.ai_buttons.append(field.check_button)
            if kept is not None and track.title in kept.opened:
                field.open_as(kept.opened[track.title])
            self.track_fields.append(field)
            self.detail.addWidget(field)
        if module.check is not None:
            fixes = "" if checking_here else fixes_for(module)
            view = ModuleCheckView(module.check, fixes, self.write_with_fixes)
            self.detail.addWidget(Section("Learnability check", view, opened=True))
        if module.tracks:
            form = FeedbackForm(
                lambda answers, note: self.save_feedback(index, answers, note)
            )
            section = Section(
                "Feedback", form, opened=kept is not None and kept.feedback_open
            )
            if kept is not None and kept.feedback is not None:
                form.restore(kept.feedback)
            if typing:
                form.note.setFocus()
            self.feedback_form = form
            self.feedback_section = section
            self.detail.addWidget(section)
        self.shown = (self.marathon_id, index)
        self.lock_ai_buttons()
        if kept is None:
            self.scroll_area.verticalScrollBar().setValue(0)
        else:
            self.keep_scroll(kept.scroll)

    def place(self) -> Place:
        """Where the learner is in the module on screen, to keep through a redraw."""
        return Place(
            self.scroll_area.verticalScrollBar().value(),
            {field.title: field.open_sections() for field in self.track_fields},
            self.feedback_form.draft() if self.feedback_form is not None else None,
            self.feedback_section is not None
            and self.feedback_section.header.isChecked(),
        )

    def keep_scroll(self, value: int) -> None:
        """Scroll the redrawn module back to `value`, now and again once it has its new
        height, which Qt lays out a moment later; then let the card take that height."""
        self.scroll_area.verticalScrollBar().setValue(value)
        shown = self.shown
        QTimer.singleShot(0, self, lambda: self.settle(value, shown))

    def settle(self, value: int, shown: tuple[int, int] | None) -> None:
        if self.shown == shown:  # not if another module was chosen meanwhile
            self.scroll_area.verticalScrollBar().setValue(value)
        self.detail_card.setMinimumHeight(0)

    def lock_ai_buttons(self) -> None:
        """Grey out the shown module's AI buttons while any AI task runs, saying in the
        tooltip what it waits for, and bring them back once it's done."""
        busy = self.tasks.busy
        note = self.tasks.wait_note() if busy else ""
        for button in self.ai_buttons:
            if button.property("idle_tip") is None:
                button.setProperty("idle_tip", button.toolTip())
            button.setEnabled(not busy)
            button.setToolTip(note if busy else str(button.property("idle_tip")))

    def more_menu(self) -> QToolButton:
        """The module's small "more" menu: writing a module again clears its ticks."""
        button = QToolButton()
        button.setProperty("role", "section")
        button.setText("\u22ef")
        button.setToolTip("More for this module")
        button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu = QMenu(button)
        menu.addAction("Write this module again\u2026", self.open_regenerate)
        button.setMenu(menu)
        return button

    def open_regenerate(self) -> None:
        self.regenerating = True
        self.regenerate_advice = ""
        self.regenerate_findings = 0
        self.show_module(self.module_index, to_top=True)

    def write_with_fixes(self, fixes: str) -> None:
        """Open Write again with what the checks found, for the learner to edit or send.
        Sent, it is saved as the check's list, not as the learner's own words."""
        self.regenerating = True
        self.regenerate_advice = fixes
        self.regenerate_findings = max(
            1, sum(line.startswith("- ") for line in fixes.splitlines())
        )
        self.checking_mode = False
        self.show_module(self.module_index, to_top=True)

    def toggle_checking(self, on: bool) -> None:
        self.checking_mode = on
        self.show_module(self.module_index)

    def add_check_row(self, index: int) -> None:
        """In check mode, Check the whole module; and while a check of this module runs,
        or after one failed, what is happening."""
        running = self.check_run is not None and self.check_run[:2] == (
            self.marathon_id,
            index,
        )
        failed = self.check_error is not None and self.check_error[:2] == (
            self.marathon_id,
            index,
        )
        if not (self.checking_mode or running or failed):
            return
        box = QVBoxLayout()
        box.setSpacing(theme.SPACE_S)
        if self.checking_mode and not running:
            row = QHBoxLayout()
            whole = IconButton("shield-check", "Check the whole module", role="primary")
            whole.clicked.connect(lambda: self.start_check(index, None))
            self.ai_buttons.append(whole)
            row.addWidget(whole)
            row.addStretch()
            box.addLayout(row)
            box.addWidget(
                make_label(
                    "hint",
                    "Checks every track's knowledge and links, and whether you can learn "
                    "this module from where you start. A track's own Check checks just it.",
                )
            )
        if running:
            assert self.check_run is not None
            what = "this module" if self.check_run[2] is None else "a track"
            box.addWidget(make_label("hint", f"Checking {what}, opening its pages…"))
            box.addWidget(activity_hint(self.tasks.activity))
        if failed:
            assert self.check_error is not None
            box.addWidget(make_label("error", self.check_error[2]))
        self.detail.addLayout(box)

    def start_check(
        self, index: int, track_index: int | None, show: bool = True
    ) -> None:
        """Check the whole module, or one of its tracks. One AI task at a time."""
        plan, _ = self.require_plan()
        module = plan.modules[index]
        marathon_id = self.marathon_id
        self.check_error = None
        if self.tasks.busy:
            # On the page's error line, not the module's check row, so it goes away by
            # itself when the task it waits for is done (see `tasks_changed`).
            self.show_wait()
            return
        try:
            interview = get_interview(self.connection, marathon_id)
            personal = personal_for(self.connection, marathon_id)
        except sqlite3.Error as error:
            interview, personal = None, NO_PERSONAL
            reason = (
                f"Couldn't read the interview or your notes about yourself: {error}"
            )
        else:
            reason = "Couldn't read the interview this plan came from."
        if interview is None or self.basics is None:
            self.check_error = (marathon_id, index, reason)
            self.show_if(show, index)
            return
        basics = self.basics
        if track_index is None:
            label = f"Checking module {index + 1}"
            activity = Activity(
                f"Checking module {index + 1}: “{module.title}”",
                f"{len(module.tracks)} tracks · their links · your interview answers"
                f"{' · your profile' if personal.written else ''}",
            )

            def job(progress: ProgressCallback) -> object:
                with app_reader() as read_page:
                    return check_module(
                        self.channel,
                        basics,
                        interview,
                        module,
                        progress,
                        read_page,
                        personal,
                    )

        else:
            track = module.tracks[track_index]
            label = f"Checking {track.title}"
            activity = Activity(
                f"Checking a track: “{track.title}”",
                f"its knowledge · {len(track.sources)} links · your interview answers"
                f"{' · your profile' if personal.written else ''}",
            )

            def job(progress: ProgressCallback) -> object:
                with app_reader() as read_page:
                    return check_track(
                        self.channel,
                        basics,
                        interview,
                        module,
                        track,
                        progress,
                        read_page,
                        personal,
                    )

        self.tasks.start(marathon_id, label)
        self.check_run = (marathon_id, index, track_index)
        judged = [track.title for track in module.tracks]

        def done(result: object) -> None:
            self.tasks.finish(marathon_id)
            self.check_done(marathon_id, index, track_index, result, judged)

        def failed(message: str) -> None:
            self.tasks.finish(marathon_id)
            self.check_run = None
            self.check_worker = None
            # The draft stays, with Check there for it.
            self.end_auto(marathon_id, index)
            self.check_error = (
                marathon_id,
                index,
                f"The check didn't finish: {message}",
            )
            if marathon_id == self.marathon_id and self.module_index == index:
                self.show_if(show, index)

        self.check_worker = run_in_background(
            job, done, failed, owner=self, activity=activity, log=self.tasks.activity
        )
        self.show_if(show, index)

    def check_done(
        self,
        marathon_id: int,
        index: int,
        track_index: int | None,
        result: object,
        judged: list[str],
    ) -> None:
        """Save the check to the marathon that asked for it, wherever the page is now,
        but only onto the tracks it judged: a module written again meanwhile keeps none."""
        self.check_run = None
        self.check_worker = None
        try:
            now = get_plan(self.connection, marathon_id)
            tracks = [t.title for t in now.modules[index].tracks] if now else []
            if tracks != judged:
                raise ValueError("the module was written again while it was checked")
            if isinstance(result, ModuleCheckResult):
                save_track_checks(
                    self.connection, marathon_id, index + 1, result.tracks
                )
                save_module_check(
                    self.connection, marathon_id, index + 1, result.module
                )
            elif isinstance(result, TrackCheck) and track_index is not None:
                save_track_checks(
                    self.connection, marathon_id, index + 1, {track_index + 1: result}
                )
            plan = get_plan(self.connection, marathon_id)
        except (sqlite3.Error, ValueError) as error:
            self.check_error = (marathon_id, index, f"Couldn't save the check: {error}")
            plan = None
        if plan is not None and marathon_id == self.marathon_id:
            self.plan = plan
        if track_index is None:
            self.end_auto(marathon_id, index)  # checked; the learner takes it from here
        if marathon_id != self.marathon_id:
            return  # saved; this page now shows another marathon
        if plan is not None:
            self.plan = plan
        if self.module_index == index:
            self.show_module(index)

    def cancel_regenerate(self) -> None:
        self.regenerating = False
        self.show_module(self.module_index)

    def fill_write_row(self, index: int) -> None:
        """The Write this module button, which opens once the module before is finished
        and no other AI task is running."""
        assert self.write_row is not None
        plan, _ = self.require_plan()
        row = self.write_row.layout()
        assert isinstance(row, QHBoxLayout)
        clear_layout(row)
        button = QPushButton("Write this module")
        button.setProperty("role", "primary")
        button.clicked.connect(lambda: self.start_write(index))
        mine = self.writer is not None and self.writing_marathon == self.marathon_id
        # Any other AI task blocks a write, a check of this same marathon included.
        waiting = self.tasks.busy and not mine
        button.setEnabled(can_write(plan, index) and not waiting and not mine)
        row.addWidget(button)
        if waiting:
            hint = self.tasks.wait_note()
        elif not can_write(plan, index):
            hint = f"Finish or skip module {index}'s tracks first."
        elif mine:
            hint = f"Module {(self.writing_index or 0) + 1} is being written; one at a time."
        else:
            hint = ""
        if hint:
            row.addWidget(make_label("hint", hint), stretch=1)
        row.addStretch()

    def start_write(
        self, index: int, advice: str | None = None, from_check: int = 0
    ) -> None:
        """Write a module in full, from the outline, the learner's answers and all their
        feedback. With advice, the learner asked for it to be written again, and the writer
        sees the module as it is; `from_check` is how many findings that advice listed when
        it was the check's list of fixes (ADR-0012)."""
        plan, _ = self.require_plan()
        if advice is not None and not advice.strip():
            from_check = 0  # the check's list was emptied: nothing of it is sent
        if self.writer is not None and self.writing_marathon == self.marathon_id:
            return  # this marathon is already writing one
        if self.tasks.busy:
            self.show_wait()
            return
        if self.writer is not None:
            # Another marathon's write that failed and was left; it stays unwritten, and
            # its check while writing, if this was one, ends with it.
            self.end_auto(self.writing_marathon, self.writing_index)
            self.writer.deleteLater()
            self.writer = None
            self.writing_index = None
            self.writing_marathon = None
        try:
            interview = get_interview(self.connection, self.marathon_id)
            if interview is not None and advice is not None:
                add_feedback(
                    self.connection,
                    self.marathon_id,
                    SavedFeedback(
                        index + 1, "regenerate", note=advice, from_check=from_check > 0
                    ),
                )
            feedback = get_feedback(self.connection, self.marathon_id)
            avoided = avoided_sites(self.connection, self.marathon_id)
            personal = personal_for(self.connection, self.marathon_id)
        except sqlite3.Error as error:
            self.show_error(f"Couldn't read the plan's details: {error}")
            return
        if interview is None or self.basics is None:
            self.show_error("Couldn't read the interview this plan came from.")
            return
        basics, outline = self.basics, outline_from_plan(plan)
        current = plan.modules[index].tracks if advice is not None else []

        module = outline.modules[index]
        activity = Activity(
            f"{'Rewriting' if advice is not None else 'Writing'} module {index + 1}: "
            f"“{module.title}”",
            module_based_on(
                module.focus,
                module.minutes,
                count_answers(t.answer for t in interview.turns),
                avoided,
                feedback,
                profile=personal.written,
            ),
        )

        def job(progress: ProgressCallback) -> GroundedModule:
            return write_module(
                self.channel,
                basics,
                interview,
                outline,
                index + 1,
                progress,
                feedback,
                avoided,
                personal,
                current,
            )

        self.regenerating = False
        marathon_id = self.marathon_id
        self.writing_index = index
        self.writing_marathon = marathon_id
        title = self.title.text()
        self.writer = ModuleWriter(
            job,
            lambda module: self.module_written(
                marathon_id, index, module, first=advice is None, from_check=from_check
            ),
            self.cancel_write,
            on_start=lambda: self.claim_ai(marathon_id, title),
            on_stop=lambda: self.tasks.finish(marathon_id),
            activity=activity,
            log=self.tasks.activity,
        )
        self.show_module(index)
        self.writer.start()

    def claim_ai(self, marathon_id: int, label: str) -> str | None:
        if self.tasks.busy:
            return self.tasks.wait_note()
        self.tasks.start(marathon_id, label)
        return None

    def cancel_write(self) -> None:
        """Give up on a write that failed; the module stays as it was."""
        self.end_auto(self.writing_marathon, self.writing_index)
        self.writing_index = None
        self.writing_marathon = None
        self.writer = None
        self.show_module(self.module_index)

    def module_written(
        self,
        marathon_id: int,
        index: int,
        module: GroundedModule,
        first: bool = False,
        from_check: int = 0,
    ) -> bool:
        """Save the module to the marathon that asked for it, wherever the page is now. A
        first write is then checked for the learner, if check while writing is on."""
        try:
            save_written_module(
                self.connection,
                marathon_id,
                index + 1,
                module,
                revised_from_check=from_check,
            )
            plan = (
                get_plan(self.connection, marathon_id)
                if marathon_id == self.marathon_id
                else None
            )
        except (sqlite3.Error, ValueError):
            return False
        self.writing_index = None
        self.writing_marathon = None
        self.writer = None
        if marathon_id != self.marathon_id:
            return True  # saved; this page now shows another marathon
        if plan is not None:
            self.plan = plan
        self.show_progress()
        self.module_list.fit_height()
        if self.module_index == index:
            self.show_module(index)
        if first:
            # The writer hands its first draft to the checker (ADR-0011), once the page
            # has the draft to check.
            self.auto_check(marathon_id, index)
        return True

    # Check while writing (ADR-0011, ADR-0012): a module's first write presses "Check the
    # whole module" for the learner, the button's own step. Writing it again with the
    # fixes stays the learner's call.

    def show_if(self, show: bool, index: int) -> None:
        """Draw this module: when the learner asked for it, or when it is already the one
        in view, so a step the app takes for them never moves the page."""
        if show or self.module_index == index:
            self.show_module(index)

    def end_auto(self, marathon_id: int | None, index: int | None) -> None:
        if self.auto == (marathon_id, index):
            self.auto = None

    def auto_here(self, index: int) -> bool:
        return self.auto == (self.marathon_id, index)

    def auto_check(self, marathon_id: int, index: int) -> None:
        """Check a module just written for the first time, if the setting is on and its
        marathon is the one shown; otherwise the draft stays, with Check there for it."""
        if (
            not saved_check_while_writing()
            or marathon_id != self.marathon_id
            or self.plan is None
            or not 0 <= index < len(self.plan.modules)
        ):
            return
        module = self.plan.modules[index]
        if not module.tracks or module.check is not None or module.revised_from_check:
            return  # already checked, or written again from a check
        self.auto = (marathon_id, index)
        self.start_check(index, None, show=False)
        if self.check_run is None:
            self.auto = None  # it couldn't start; the check row says why
            self.show_if(False, index)

    def tasks_changed(self) -> None:
        # A task elsewhere starting or finishing changes whether Write this module works.
        # Only that row is redrawn, so feedback being typed below it stays.
        if self.write_row is not None:
            self.fill_write_row(self.module_index)
        self.lock_ai_buttons()
        if self.wait_shown and not self.tasks.busy:
            self.error.setVisible(False)  # what it waited for is done
            self.wait_shown = False

    def save_feedback(
        self, index: int, answers: dict[str, str | None], note: str
    ) -> bool:
        try:
            add_feedback(
                self.connection,
                self.marathon_id,
                SavedFeedback(
                    index + 1,
                    "review",
                    answers.get("difficulty"),  # type: ignore[arg-type]
                    answers.get("time_taken"),  # type: ignore[arg-type]
                    answers.get("fit"),  # type: ignore[arg-type]
                    note,
                ),
            )
        except sqlite3.Error as error:
            self.show_error(f"Couldn't save that: {error}")
            return False
        self.error.setVisible(False)
        return True

    def show_error(self, message: str) -> None:
        self.error.setText(message)
        self.error.setVisible(True)
        self.wait_shown = False

    def show_wait(self) -> None:
        """Say that another AI task runs first; the note clears once it's done."""
        self.show_error(self.tasks.wait_note())
        self.wait_shown = True

    def set_state(self, track_index: int, state: TrackState) -> bool:
        """Save a tick or a skip, then show the progress it makes. False if it didn't save."""
        try:
            set_track_state(
                self.connection,
                self.marathon_id,
                self.module_index + 1,
                track_index + 1,
                state,
            )
            plan = get_plan(self.connection, self.marathon_id)
        except (sqlite3.Error, ValueError) as error:
            self.error.setText(f"Couldn't save that: {error}")
            self.error.setVisible(True)
            return False
        self.error.setVisible(False)
        if plan is not None:
            self.plan = plan
            self.show_progress()
        return True

    def show_progress(self) -> None:
        plan, _ = self.require_plan()
        percent = percent_done(plan)
        value = self.percent.findChildren(QLabel)[0]
        value.setText(f"{percent}%")
        self.progress.setValue(percent)
        current = current_module(plan)
        for index, module in enumerate(plan.modules):
            if module_finished(module):
                state = "done"
            elif index == current:
                state = "current"
            else:
                state = "upcoming"
            row = self.module_list.row_at(index)
            row.set_state(state)
            row.weeks.setText(self.weeks_line(index, module))

    def add_field(self, name: str, text: str) -> None:
        field = QVBoxLayout()
        field.setSpacing(theme.SPACE_S)
        field.addWidget(make_label("label", name.upper()))
        field.addWidget(make_label("reading", text))
        self.detail.addLayout(field)

    def weeks_line(self, index: int, module: SavedModule) -> str:
        _, plan_schedule = self.require_plan()
        first, last = plan_schedule.weeks[index]
        weeks = f"Weeks {first}–{last}" if first != last else f"Week {first}"
        return weeks if module.tracks else f"{weeks}\n{NOT_WRITTEN}"

    def require_plan(self) -> tuple[SavedPlan, Schedule]:
        if self.plan is None or self.schedule is None:
            raise RuntimeError("The plan page has no plan yet.")
        return self.plan, self.schedule


class ModuleRow(QWidget):
    """One module in the list: its number circle, its title and its weeks."""

    def __init__(self, index: int, module: SavedModule, weeks: str) -> None:
        super().__init__()
        self.circle = CircleLabel(index + 1)
        self.name = make_label("", module.title)
        self.weeks = make_label("meta", weeks)
        text = QVBoxLayout()
        text.setSpacing(2)
        text.addWidget(self.name)
        text.addWidget(self.weeks)
        row = QHBoxLayout(self)
        row.setContentsMargins(
            theme.MODULE_ROW_PADDING_X,
            theme.MODULE_ROW_PADDING_Y,
            theme.MODULE_ROW_PADDING_X,
            theme.MODULE_ROW_PADDING_Y,
        )
        row.setSpacing(theme.SPACE_M)
        row.addWidget(self.circle, alignment=Qt.AlignmentFlag.AlignTop)
        row.addLayout(text, stretch=1)

    def set_state(self, state: str) -> None:
        self.circle.set_state(state)


class ModuleList(QListWidget):
    """The plan's modules, one row each, chosen with the mouse or the arrow keys.

    It is as tall as all its rows, so the whole page scrolls rather than the list.
    """

    def __init__(self) -> None:
        super().__init__()
        self.rows: list[ModuleRow] = []
        self.setProperty("role", "modules")
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

    def clear(self) -> None:
        super().clear()
        self.rows = []

    def add_row(self, row: ModuleRow) -> None:
        item = QListWidgetItem()
        self.addItem(item)
        self.setItemWidget(item, row)
        self.rows.append(row)

    def row_at(self, index: int) -> ModuleRow:
        return self.rows[index]

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self.fit_height()  # a new width changes how many lines each row wraps into

    def fit_height(self) -> None:
        """Give each row the height its wrapped text needs, and the list their total."""
        width = self.viewport().width()
        total = 0
        for index, row in enumerate(self.rows):
            height = row.heightForWidth(width)
            if height < 0:
                height = row.sizeHint().height()
            height += theme.MODULE_ROW_GAP
            self.item(index).setSizeHint(QSize(width, height))
            total += height
        self.setFixedHeight(total + 2 * self.frameWidth())


class TrackField(QFrame):
    """One track in its own field: a tick box, its title and facts, then three dropdowns."""

    def __init__(
        self,
        track: SavedTrack,
        *,
        opened: bool,
        on_state: Callable[[TrackState], bool] = lambda state: True,
        on_check: Callable[[], None] | None = None,
    ) -> None:
        super().__init__()
        self.on_state = on_state
        self.title = track.title
        self.check_button: QPushButton | None = None
        self.state: TrackState = track.state
        self.setProperty("role", "track")
        column = QVBoxLayout(self)
        pad = theme.CARD_PADDING // 2
        column.setContentsMargins(pad, pad, pad, pad)
        column.setSpacing(theme.SPACE_S)

        self.tick = QCheckBox()
        self.tick.setAccessibleName(f"Done: {track.title}")
        self.tick.setToolTip("Tick it off when you finish this track")
        self.tick.toggled.connect(self.ticked)
        self.skip_button = QPushButton()
        self.skip_button.setProperty("role", "secondary")
        self.skip_button.clicked.connect(self.skip_clicked)
        # The title gets the whole line beside the tick and Skip; its facts go on the
        # line below, so a narrow window never squeezes the title into a column.
        heading = QHBoxLayout()
        heading.setSpacing(theme.SPACE_M)
        heading.addWidget(self.tick)
        heading.addWidget(make_label("track_title", track.title), stretch=1)
        if on_check is not None:
            check_button = IconButton("shield-check", "Check")
            check_button.setToolTip("Check this track's knowledge and links")
            check_button.clicked.connect(on_check)
            heading.addWidget(check_button, alignment=Qt.AlignmentFlag.AlignTop)
            self.check_button = check_button
        heading.addWidget(self.skip_button, alignment=Qt.AlignmentFlag.AlignTop)
        column.addLayout(heading)
        links = sum(1 for s in track.sources if normalize_link(s.url) is not None)
        facts = [make_chip("clock", f"{track.minutes} min")]
        if links:
            facts.append(
                make_chip("link", f"{links} {'link' if links == 1 else 'links'}")
            )
        under_title = QHBoxLayout()
        under_title.setContentsMargins(
            self.tick.sizeHint().width() + theme.SPACE_M, 0, 0, 0
        )
        if track.check is not None:
            facts.insert(0, badge(track.check.outcome, TRACK_WORDS))
        under_title.addLayout(chip_row(facts))
        column.addLayout(under_title)

        steps = "\n".join(
            f"{number}. {step}" for number, step in enumerate(track.steps, start=1)
        )
        self.sections = [
            Section("Knowledge", text_body(track.knowledge, "reading"), opened=opened),
            Section("Steps", text_body(steps, ""), opened=opened),
            Section("Links", links_body(track.sources), opened=opened),
        ]
        if track.check is not None:
            # Open when something wasn't verified, so the learner sees it at once.
            self.sections.append(
                Section(
                    "Check",
                    findings_body(track.check, track.sources),
                    opened=track.check.outcome != "verified",
                )
            )
        for section in self.sections:
            column.addWidget(section)
        self.show_state(track.state)

    def open_sections(self) -> dict[str, bool]:
        """Which dropdowns are open, by name. Not Check: new findings open it themselves."""
        return {
            s.header.text(): s.header.isChecked()
            for s in self.sections
            if s.header.text() != "Check"
        }

    def open_as(self, opened: dict[str, bool]) -> None:
        """Open or close the dropdowns as they were; one new since keeps its own state."""
        for section in self.sections:
            if section.header.text() in opened:
                section.header.setChecked(opened[section.header.text()])

    def ticked(self, checked: bool) -> None:
        self.change_to("done" if checked else "open")

    def skip_clicked(self) -> None:
        self.change_to("open" if self.state == "skipped" else "skipped")

    def change_to(self, state: TrackState) -> None:
        """Show the new state only if it was saved; otherwise put the old one back."""
        previous = self.state
        self.show_state(state)
        if not self.on_state(state):
            self.show_state(previous)

    def show_state(self, state: TrackState) -> None:
        self.state = state
        self.tick.blockSignals(True)
        self.tick.setChecked(state == "done")
        self.tick.blockSignals(False)
        self.tick.setEnabled(state != "skipped")
        self.skip_button.setText("Unskip" if state == "skipped" else "Skip")
        self.setProperty("state", state)
        restyle(self)
        for label in self.findChildren(QLabel):
            restyle(label)


class Section(QWidget):
    """A dropdown: a header that shows or hides what is under it."""

    def __init__(self, name: str, body: QWidget, *, opened: bool) -> None:
        super().__init__()
        self.body = body
        self.header = QToolButton()
        self.header.setProperty("role", "section")
        self.header.setText(name)
        self.header.setCheckable(True)
        self.header.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.header.toggled.connect(self.set_open)
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(theme.SPACE_S)
        column.addWidget(self.header)
        column.addWidget(body)
        self.header.setChecked(opened)
        self.set_open(opened)

    def set_open(self, opened: bool) -> None:
        arrow = Qt.ArrowType.DownArrow if opened else Qt.ArrowType.RightArrow
        self.header.setArrowType(arrow)
        self.body.setVisible(opened)


def outcome_box(text: str) -> QFrame:
    """The module's outcome, set apart: it is what the learner works toward."""
    box = QFrame()
    box.setProperty("role", "outcome")
    row = QHBoxLayout(box)
    row.setContentsMargins(theme.SPACE_M, theme.SPACE_M, theme.SPACE_M, theme.SPACE_M)
    row.setSpacing(theme.SPACE_M)
    row.addWidget(IconLabel("target", "accent"), alignment=Qt.AlignmentFlag.AlignTop)
    column = QVBoxLayout()
    column.setSpacing(theme.SPACE_S)
    column.addWidget(make_label("label", "OUTCOME"))
    column.addWidget(make_label("outcome", text))
    row.addLayout(column, stretch=1)
    return box


def text_body(text: str, role: str) -> QWidget:
    body = QWidget()
    column = QVBoxLayout(body)
    column.setContentsMargins(theme.SECTION_INDENT, 0, 0, 0)
    column.addWidget(make_label(role, text))
    return body


def links_body(sources: list[SavedSource]) -> QWidget:
    body = QWidget()
    column = QVBoxLayout(body)
    column.setContentsMargins(theme.SECTION_INDENT, 0, 0, 0)
    column.setSpacing(theme.SPACE_S)
    shown = 0
    for source in sources:
        # Only web links become clickable; the database already refuses anything else.
        if normalize_link(source.url) is None:
            continue
        row = QHBoxLayout()
        row.setSpacing(theme.SPACE_S)
        row.addWidget(
            IconLabel(KIND_ICONS.get(source.kind, "link")),
            alignment=Qt.AlignmentFlag.AlignTop,
        )
        text = QVBoxLayout()
        text.setSpacing(0)
        text.addWidget(link_label(source.title or source.url, source.url))
        text.addWidget(make_label("meta", f"{source.kind.upper()} · {source.why}"))
        if source.needs.strip():
            text.addSpacing(theme.SPACE_S)
            text.addLayout(chip_row([needs_chip(source.needs)]))
        row.addLayout(text, stretch=1)
        column.addLayout(row)
        shown += 1
    if not shown:
        column.addWidget(make_label("hint", "No links for this track."))
    return body


def needs_chip(needs: str) -> QFrame:
    """What a source costs and takes beyond a browser, as the AI wrote it. A source saved
    before this was recorded has none, and shows no chip rather than a guess."""
    needs = needs.strip()
    short = (
        needs
        if len(needs) <= NEEDS_CHIP_CHARS
        else needs[: NEEDS_CHIP_CHARS - 1].rstrip() + "…"
    )
    chip = make_chip("coin", short)
    chip.setToolTip(needs)
    return chip


def link_label(text: str, url: str) -> QLabel:
    """A clickable link. Both parts are escaped, since they come from the AI and the web."""
    label = QLabel(f'<a href="{html.escape(url, quote=True)}">{html.escape(text)}</a>')
    label.setTextFormat(Qt.TextFormat.RichText)
    label.setWordWrap(True)
    label.setOpenExternalLinks(True)
    label.setTextInteractionFlags(Qt.TextInteractionFlag.LinksAccessibleByMouse)
    # A tooltip guesses whether its text is rich text; <qt> settles it, so the escaped link
    # always shows exactly as written.
    label.setToolTip(f"<qt>{html.escape(url)}</qt>")
    return label


def dropped_note(count: int) -> str:
    if count == 1:
        return "1 link was left out because no search returned it."
    return f"{count} links were left out because no search returned them."


def show_date(day: date) -> str:
    return f"{day:%b} {day.day}, {day.year}"


class ModuleWriter(QWidget):
    """Writes one module in full on the plan page, showing each search as it happens.

    A failed write can be tried again; so can a failed save, without asking the AI again.
    """

    def __init__(
        self,
        job: Job,
        on_written: Callable[[GroundedModule], bool],
        on_cancel: Callable[[], None],
        *,
        on_start: Callable[[], str | None] = lambda: None,
        on_stop: Callable[[], None] = lambda: None,
        activity: Activity | None = None,
        log: ActivityLog | None = None,
    ) -> None:
        """`on_start` claims the AI before each try, or says why it has to wait."""
        super().__init__()
        self.job = job
        self.activity = activity
        self.log = log
        self.on_written = on_written
        self.on_start = on_start
        self.on_stop = on_stop
        self.worker: AiWorker | None = None
        self.searches: list[SearchLines] = []
        self.retry: Callable[[], None] = self.start
        self.status = make_label("meta")
        self.search_box = QVBoxLayout()
        self.search_box.setSpacing(theme.SPACE_S)
        self.error = make_label("error")
        self.error.setVisible(False)
        self.try_again_button = QPushButton("Try again")
        self.try_again_button.setProperty("role", "secondary")
        self.try_again_button.setVisible(False)
        self.try_again_button.clicked.connect(lambda: self.retry())
        # Shown only after a failure, so a write that can't succeed doesn't block the page.
        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.setProperty("role", "secondary")
        self.cancel_button.setVisible(False)
        self.cancel_button.clicked.connect(on_cancel)
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(theme.SPACE_S)
        column.addWidget(self.status)
        column.addLayout(self.search_box)
        column.addWidget(self.error)
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(self.cancel_button)
        row.addWidget(self.try_again_button)
        column.addLayout(row)

    def start(self) -> None:
        self.error.setVisible(False)
        self.try_again_button.setVisible(False)
        self.cancel_button.setVisible(False)
        self.status.setText("Writing this module, with web search…")
        self.searches = []
        clear_layout(self.search_box)
        waiting = self.on_start()
        if waiting is not None:
            self.show_error(waiting)  # Try again starts it once that's done
            return
        self.worker = run_in_background(
            self.job,
            self.landed,
            self.failed,
            self.show_progress,
            activity=self.activity,
            log=self.log,
        )

    def landed(self, module: GroundedModule) -> None:
        self.on_stop()
        self.written(module)

    def show_progress(self, progress: Progress) -> None:
        if progress.kind not in ("search", "found"):
            return  # the start and the AI's notes show in AI activity
        if progress.kind == "search":
            lines = SearchLines(progress.text)
            self.searches.append(lines)
            self.search_box.addWidget(lines)
            return
        # Searches can run at once, so a result goes under the search it answers.
        matching = [
            s for s in self.searches if progress.query and s.text == progress.query
        ]
        if not matching and not self.searches:
            self.show_progress(Progress("search", ""))
        target = matching[-1] if matching else self.searches[-1]
        target.add_result(progress.title or progress.text)

    def written(self, module: GroundedModule) -> None:
        if not self.on_written(module):
            # The save failed: Try again saves this module again, without a new AI call.
            self.retry = lambda: self.written(module)
            self.show_error("Couldn't save this module. Try again to save it.")

    def failed(self, message: str) -> None:
        self.on_stop()
        self.retry = self.start
        self.show_error(f"Hit a snag reaching the AI: {message}")

    def show_error(self, message: str) -> None:
        self.status.setText("")
        self.error.setText(message)
        self.error.setVisible(True)
        self.try_again_button.setVisible(True)
        self.cancel_button.setVisible(True)


FEEDBACK_FIELDS: list[tuple[str, str, list[tuple[str, str]]]] = [
    (
        "difficulty",
        "DIFFICULTY",
        [
            ("too_easy", "Too easy"),
            ("about_right", "About right"),
            ("too_hard", "Too hard"),
        ],
    ),
    (
        "time_taken",
        "TIME IT TOOK",
        [
            ("less", "Less than planned"),
            ("about", "About as planned"),
            ("more", "More than planned"),
        ],
    ),
    (
        "fit",
        "FIT",
        [("liked", "Liked it"), ("ok", "It was OK"), ("not_for_me", "Not for me")],
    ),
]


class FeedbackForm(QWidget):
    """How a module went: a few quick choices and the learner's own words."""

    def __init__(self, on_save: Callable[[dict[str, str | None], str], bool]) -> None:
        super().__init__()
        self.on_save = on_save
        self.groups: dict[str, QButtonGroup] = {}
        self.values: dict[str, dict[int, str]] = {}
        column = QVBoxLayout(self)
        column.setContentsMargins(theme.SECTION_INDENT, 0, 0, 0)
        column.setSpacing(theme.SPACE_M)
        for name, label, choices in FEEDBACK_FIELDS:
            column.addWidget(make_label("label", label))
            group = QButtonGroup(self)
            group.setExclusive(True)
            segments = QFrame()
            segments.setProperty("role", "segments")
            segment_row = QHBoxLayout(segments)
            segment_row.setContentsMargins(2, 2, 2, 2)
            segment_row.setSpacing(2)
            self.values[name] = {}
            for index, (value, text) in enumerate(choices):
                button = QPushButton(text)
                button.setProperty("role", "segment")
                button.setCheckable(True)
                group.addButton(button, index)
                segment_row.addWidget(button)
                self.values[name][index] = value
            self.groups[name] = group
            line = QHBoxLayout()
            line.addWidget(segments)
            line.addStretch()
            column.addLayout(line)
        self.note = QPlainTextEdit()
        self.note.setPlaceholderText("Anything else?")
        self.note.setFixedHeight(theme.ANSWER_HEIGHT // 2 + theme.SPACE_L)
        column.addWidget(self.note)
        self.result = make_label("hint")
        self.save_button = QPushButton("Save feedback")
        self.save_button.setProperty("role", "secondary")
        self.save_button.clicked.connect(self.save)
        row = QHBoxLayout()
        row.addWidget(self.result, stretch=1)
        row.addWidget(self.save_button)
        column.addLayout(row)

    def save(self) -> None:
        answers: dict[str, str | None] = {
            name: self.values[name].get(group.checkedId())
            for name, group in self.groups.items()
        }
        note = self.note.toPlainText().strip()
        if not note and not any(answers.values()):
            self.show_result("Pick an answer or write a note first!")
            return
        if not self.on_save(answers, note):
            return
        for group in self.groups.values():
            group.setExclusive(False)
            for button in group.buttons():
                button.setChecked(False)
            group.setExclusive(True)
        self.note.clear()
        self.show_result("Saved! It shapes the modules still to come.")

    def show_result(self, text: str) -> None:
        self.result.setText(text)

    def draft(self) -> FeedbackDraft:
        """What has been picked and typed so far, not saved yet."""
        return FeedbackDraft(
            {name: group.checkedId() for name, group in self.groups.items()},
            self.note.toPlainText(),
        )

    def restore(self, draft: FeedbackDraft) -> None:
        for name, checked in draft.choices.items():
            button = self.groups[name].button(checked)
            if button is not None:
                button.setChecked(True)
        self.note.setPlainText(draft.note)
        self.note.moveCursor(QTextCursor.MoveOperation.End)


class RegenerateBox(QFrame):
    """Asks what was wrong before a module is written again, and warns about its ticks."""

    def __init__(
        self,
        on_write: Callable[[str], None],
        on_cancel: Callable[[], None],
        advice: str = "",
    ) -> None:
        super().__init__()
        self.setProperty("role", "track")
        column = QVBoxLayout(self)
        pad = theme.CARD_PADDING // 2
        column.setContentsMargins(pad, pad, pad, pad)
        column.setSpacing(theme.SPACE_M)
        column.addWidget(make_label("track_title", "Write this module again?"))
        column.addWidget(
            make_label("hint", "What should change? The AI will fix what you say here.")
        )
        self.advice = QPlainTextEdit()
        self.advice.setPlaceholderText("Too much reading, I'd rather paint more")
        self.advice.setFixedHeight(theme.ANSWER_HEIGHT // 2 + theme.SPACE_L)
        if advice:
            self.advice.setPlainText(advice)
            self.advice.setFixedHeight(theme.ANSWER_HEIGHT + theme.SPACE_L)
        column.addWidget(self.advice)
        column.addWidget(make_label("error", "This clears this module's ticks."))
        self.write_button = QPushButton("Write again")
        self.write_button.setProperty("role", "primary")
        self.write_button.clicked.connect(lambda: on_write(self.advice.toPlainText()))
        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.setProperty("role", "secondary")
        self.cancel_button.clicked.connect(on_cancel)
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(self.cancel_button)
        row.addWidget(self.write_button)
        column.addLayout(row)


@contextmanager
def app_reader() -> Generator[PageReader]:
    """The app's own page reader, for pages a check's AI reader was refused (ADR-0008)."""
    web = WebTools("")  # pages only, no search
    try:
        yield web.open_page
    finally:
        web.close()
