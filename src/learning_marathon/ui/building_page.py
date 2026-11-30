"""The screen shown while the plan is written: progress on the left, the outline on the right.

Step 1 writes the outline and saves it. Step 2 writes module 1 with web search, showing each
search with the titles of the results it found. If module 1 fails, the outline stays and only
module 1 is tried again.
"""

import sqlite3
from collections.abc import Callable
from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from learning_marathon.ai.channel import Channel
from learning_marathon.ai.progress import Progress, ProgressCallback
from learning_marathon.core.plan import (
    GroundedModule,
    PlanOutline,
    planned_minutes,
    save_plan_outline,
    save_written_module,
    schedule,
    write_module,
    write_outline,
)
from learning_marathon.storage.interviews import SavedInterview
from learning_marathon.storage.marathons import MarathonBasics
from learning_marathon.ui import theme
from learning_marathon.ui.about_you import personal_for
from learning_marathon.ui.activity import Activity, count_answers, module_based_on
from learning_marathon.ui.avoid_settings import avoided_sites
from learning_marathon.ui.tab_bars import MarathonTabs, marathon_layout
from learning_marathon.ui.tasks import AiTasks
from learning_marathon.ui.widgets import (
    UNREADABLE_NOTICE,
    CircleLabel,
    SearchLines,
    card_layout,
    clear_layout,
    make_card,
    make_label,
    restyle,
)
from learning_marathon.ui.worker import AiWorker, Job, run_in_background


class BuildingPage(QWidget):
    # Sent with the marathon's id once its outline and module 1 are saved.
    built = Signal(int)

    def __init__(
        self, connection: sqlite3.Connection, channel: Channel, tasks: AiTasks
    ) -> None:
        super().__init__()
        self.connection = connection
        self.channel = channel
        self.tasks = tasks
        self.marathon_id = 0
        self.basics: MarathonBasics | None = None
        self.interview: SavedInterview | None = None
        self.outline: PlanOutline | None = None
        self.worker: AiWorker | None = None
        self.retry: Callable[[], None] = self.write_outline
        self.searches: list[SearchLines] = []

        self.heading = make_label("heading", "Building your plan!")
        self.stepper = Stepper()
        self.status = make_label("meta")
        self.search_box = QVBoxLayout()
        self.search_box.setSpacing(theme.FIELD_SPACING // 2)
        self.notice = make_label("error", UNREADABLE_NOTICE)
        self.error = make_label("error")
        self.try_again_button = QPushButton("Try again")
        self.try_again_button.setProperty("role", "secondary")
        self.try_again_button.clicked.connect(lambda: self.retry())
        # Shown only with the notice, so the learner can read it before moving on.
        self.see_plan_button = QPushButton("See my plan")
        self.see_plan_button.setProperty("role", "primary")
        self.see_plan_button.clicked.connect(lambda: self.built.emit(self.marathon_id))
        for hidden in (
            self.notice,
            self.error,
            self.try_again_button,
            self.see_plan_button,
        ):
            hidden.setVisible(False)

        progress_card = make_card()
        inside = card_layout(progress_card)
        inside.addWidget(self.heading)
        inside.addWidget(self.stepper)
        inside.addWidget(self.status)
        inside.addSpacing(theme.FIELD_SPACING)
        inside.addLayout(self.search_box)
        inside.addWidget(self.notice)
        inside.addWidget(self.error)
        retry_row = QHBoxLayout()
        retry_row.addStretch()
        retry_row.addWidget(self.try_again_button)
        retry_row.addWidget(self.see_plan_button)
        inside.addLayout(retry_row)
        inside.addStretch()

        self.outline_hint = make_label(
            "hint", "Your outline shows up here as soon as it's ready!"
        )
        self.overview = make_label("hint")
        self.module_box = QVBoxLayout()
        self.module_box.setSpacing(theme.FIELD_SPACING // 2)
        outline_card = make_card()
        inside = card_layout(outline_card)
        inside.addWidget(make_label("heading", "Your outline"))
        inside.addWidget(self.outline_hint)
        inside.addWidget(self.overview)
        inside.addLayout(self.module_box)
        inside.addStretch()

        cards = QWidget()
        row = QHBoxLayout(cards)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(theme.PAGE_MARGIN // 2)
        row.addWidget(progress_card, stretch=2, alignment=Qt.AlignmentFlag.AlignTop)
        row.addWidget(outline_card, stretch=3, alignment=Qt.AlignmentFlag.AlignTop)

        # The marathon's tabs stay at the top; the searches and the outline scroll below.
        self.tabs = MarathonTabs("plan")
        marathon_layout(self, self.tabs, cards)

    def start(
        self, marathon_id: int, basics: MarathonBasics, interview: SavedInterview
    ) -> None:
        self.marathon_id = marathon_id
        self.basics = basics
        self.interview = interview
        self.outline = None
        self.notice.setVisible(False)
        self.see_plan_button.setVisible(False)
        self.outline_hint.setVisible(True)
        self.overview.setVisible(False)
        clear_layout(self.module_box)
        self.write_outline()

    def write_outline(self) -> None:
        basics, interview = self.require_learner()
        self.set_steps("running", "waiting")
        self.clear_searches()
        try:
            personal = personal_for(self.connection, self.marathon_id)
        except sqlite3.Error as error:
            self.retry = self.write_outline
            self.show_error(f"Couldn't read your notes about yourself: {error}")
            return
        self.run(
            lambda progress: write_outline(
                self.channel, basics, interview, progress, personal
            ),
            self.take_outline,
            retry=self.write_outline,
            activity=Activity(
                f"Planning the modules: {interview.title}",
                f"your basics · {count_answers(t.answer for t in interview.turns)} interview answers · "
                f"{'your profile · ' if personal.written else ''}"
                f"{planned_minutes(basics)} planned minutes",
            ),
        )

    def take_outline(self, outline: PlanOutline) -> None:
        self.hide_error()
        try:
            save_plan_outline(self.connection, self.marathon_id, outline)
        except (sqlite3.Error, ValueError) as error:
            # Try again saves this outline again; asking the AI for a new one would waste it.
            self.retry = lambda: self.take_outline(outline)
            self.show_error(f"Couldn't save the outline: {error}")
            return
        self.outline = outline
        self.show_outline(outline)
        self.write_module()

    def write_module(self) -> None:
        basics, interview = self.require_learner()
        outline = self.outline
        assert outline is not None
        self.set_steps("done", "running")
        self.clear_searches()
        self.notice.setVisible(False)
        self.see_plan_button.setVisible(False)
        try:
            avoided = avoided_sites(self.connection, self.marathon_id)
            personal = personal_for(self.connection, self.marathon_id)
        except sqlite3.Error as error:
            self.retry = self.write_module
            self.show_error(
                f"Couldn't read the sites to leave out or your notes about yourself: {error}"
            )
            return

        def job(progress: ProgressCallback) -> GroundedModule:
            return write_module(
                self.channel,
                basics,
                interview,
                outline,
                1,
                progress,
                avoided=avoided,
                personal=personal,
            )

        first = outline.modules[0]
        self.run(
            job,
            self.take_module,
            retry=self.write_module,
            activity=Activity(
                f"Writing module 1: “{first.title}”",
                module_based_on(
                    first.focus,
                    first.minutes,
                    count_answers(t.answer for t in interview.turns),
                    avoided,
                    profile=personal.written,
                ),
            ),
        )

    def take_module(self, module: GroundedModule) -> None:
        self.hide_error()
        try:
            save_written_module(self.connection, self.marathon_id, 1, module)
        except (sqlite3.Error, ValueError) as error:
            # Try again saves this module again, rather than paying for another AI call.
            self.retry = lambda: self.take_module(module)
            self.show_error(f"Couldn't save module 1: {error}")
            return
        self.set_steps("done", "done")
        self.heading.setText("Your plan is ready!")
        if module.results_unreadable:
            self.notice.setVisible(True)
            self.see_plan_button.setVisible(True)
            return
        self.built.emit(self.marathon_id)

    def run(
        self,
        job: Job,
        on_success: Callable[[Any], None],
        *,
        retry: Callable[[], None],
        activity: Activity,
    ) -> None:
        self.hide_error()
        self.retry = retry
        self.heading.setText("Building your plan!")
        if self.tasks.busy_for_another(self.marathon_id):
            self.show_error(
                self.tasks.wait_note()
            )  # Try again starts it once that's done
            return
        # The result belongs to this marathon, even if the page has moved on by then.
        marathon_id = self.marathon_id
        _, interview = self.require_learner()
        self.tasks.start(marathon_id, interview.title)

        def landed(result: Any) -> None:
            self.tasks.finish(marathon_id)
            if marathon_id == self.marathon_id:
                on_success(result)

        def failed(message: str) -> None:
            self.tasks.finish(marathon_id)
            if marathon_id == self.marathon_id:
                self.ai_failed(message)

        def progressed(progress: Progress) -> None:
            if marathon_id == self.marathon_id:
                self.show_progress(progress)

        self.worker = run_in_background(
            job,
            landed,
            failed,
            progressed,
            owner=self,
            activity=activity,
            log=self.tasks.activity,
        )

    def ai_failed(self, message: str) -> None:
        self.show_error(f"Hit a snag reaching the AI: {message}")

    def show_error(self, message: str) -> None:
        self.error.setText(message)
        self.error.setVisible(True)
        self.try_again_button.setVisible(True)

    def hide_error(self) -> None:
        self.error.setVisible(False)
        self.try_again_button.setVisible(False)

    def show_load_error(self, message: str) -> None:
        """The plan is saved but couldn't be shown; See my plan tries to open it again."""
        self.error.setText(message)
        self.error.setVisible(True)
        self.see_plan_button.setVisible(True)

    def set_steps(self, outline_state: str, module_state: str) -> None:
        self.stepper.set_states(outline_state, module_state)
        if outline_state == "running":
            self.status.setText("Writing your outline…")
        elif module_state == "running":
            self.status.setText("Writing module 1, with web search…")
        elif module_state == "done":
            self.status.setText("Outline and module 1 are ready.")
        else:
            self.status.setText("")

    def show_progress(self, progress: Progress) -> None:
        if progress.kind == "search":
            self.add_search(progress.text)
        elif progress.kind == "found":
            self.search_for(progress.query).add_result(progress.title or progress.text)

    def search_for(self, query: str) -> "SearchLines":
        """The search a result answers. Searches can run at once, so it isn't always the
        latest one; a result that names no known search goes under the latest."""
        for lines in reversed(self.searches):
            if query and lines.text == query:
                return lines
        if not self.searches:
            self.add_search("")  # results with no search before them still show
        return self.searches[-1]

    def add_search(self, query: str) -> None:
        lines = SearchLines(query)
        self.searches.append(lines)
        self.search_box.addWidget(lines)

    def clear_searches(self) -> None:
        self.searches = []
        clear_layout(self.search_box)

    def show_outline(self, outline: PlanOutline) -> None:
        basics, _ = self.require_learner()
        plan = schedule([module.minutes for module in outline.modules], basics)
        self.outline_hint.setVisible(False)
        self.overview.setText(outline.overview)
        self.overview.setVisible(bool(outline.overview.strip()))
        clear_layout(self.module_box)
        for number, ((first, last), module) in enumerate(
            zip(plan.weeks, outline.modules, strict=True), start=1
        ):
            weeks = f"week {first}" if first == last else f"weeks {first}–{last}"
            self.module_box.addWidget(
                make_label("", f"{number}. {module.title} · {weeks}")
            )

    def require_learner(self) -> tuple[MarathonBasics, SavedInterview]:
        if self.basics is None or self.interview is None:
            raise RuntimeError("The building page has no learner yet.")
        return self.basics, self.interview


class Stepper(QWidget):
    """The two steps of writing a plan, as circles joined by a line."""

    def __init__(self) -> None:
        super().__init__()
        self.circles = [CircleLabel(1), CircleLabel(2)]
        self.line = QFrame()
        self.line.setProperty("role", "line")
        self.line.setFixedHeight(2)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, theme.SPACE_S, 0, theme.SPACE_S)
        row.setSpacing(theme.SPACE_S)
        row.addWidget(self.circles[0])
        row.addWidget(make_label("", "Outline"))
        row.addWidget(self.line, stretch=1)
        row.addWidget(self.circles[1])
        row.addWidget(make_label("", "Module 1"))

    def set_states(self, outline_state: str, module_state: str) -> None:
        circle_state = {"waiting": "upcoming", "running": "current", "done": "done"}
        self.circles[0].set_state(circle_state[outline_state])
        self.circles[1].set_state(circle_state[module_state])
        self.line.setProperty("state", "done" if outline_state == "done" else "")
        restyle(self.line)
