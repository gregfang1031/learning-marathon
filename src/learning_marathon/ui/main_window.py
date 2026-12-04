"""The main window: one window whose pages are swapped as the user moves through a marathon."""

import sqlite3
import traceback
from pathlib import Path

from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import QMainWindow, QStackedWidget, QVBoxLayout, QWidget

from learning_marathon.ai.channel import Channel
from learning_marathon.ai.chosen import ChosenChannel
from learning_marathon.core.home import marathon_card, marathon_cards
from learning_marathon.core.interview import (
    Interview,
    InterviewSummary,
    ReviewedFinding,
    save_reviewed,
)
from learning_marathon.storage.interviews import get_interview
from learning_marathon.storage.marathons import (
    MarathonBasics,
    add_marathon,
    get_marathon,
)
from learning_marathon.storage.plans import get_plan
from learning_marathon.ui.activity import ActivityPage
from learning_marathon.ui.basics_form import BasicsForm
from learning_marathon.ui.building_page import BuildingPage
from learning_marathon.ui.home_page import HomePage
from learning_marathon.ui.interview_page import InterviewPage
from learning_marathon.ui.plan_page import PlanPage
from learning_marathon.ui.review_page import ReviewPage
from learning_marathon.ui.settings import (
    GlobalSettingsPage,
    MarathonSettingsPage,
    saved_question_limit,
)
from learning_marathon.ui.setup_page import SetupPage, setup_done
from learning_marathon.ui.tab_bars import TopBar
from learning_marathon.ui.tasks import AiTasks

APP_NAME = "Learning Marathon"
# How long a "one at a time" note stays in the status bar, if the task it waits for
# hasn't finished first.
WAIT_NOTE_MS = 10_000


class MainWindow(QMainWindow):
    def __init__(
        self, connection: sqlite3.Connection, channel: Channel, attachments: Path
    ) -> None:
        """`attachments` is the folder where copies of chat files are kept."""
        super().__init__()
        self.connection = connection
        self.channel = channel
        # The marathon in view, or last in view before Home; None for a new one's form.
        self.marathon_id: int | None = None
        # The one unsaved interview, on the interview and review pages.
        self.interview: Interview | None = None
        self.tasks = AiTasks()
        self.tasks.changed.connect(self.tasks_changed)
        # The last "one at a time" note put in the status bar, so it can be cleared.
        self.wait_shown = ""
        # The screen each marathon is on, and the marathon each shared screen now holds.
        # A screen taken over by another marathon can't be resumed from where it was.
        self.last_page: dict[int | None, QWidget] = {}
        self.holder: dict[QWidget, int | None] = {}
        # The screen AI activity or Global settings was opened over: if it was one of a
        # marathon's, that marathon's row stays, so Plan leads back to it.
        self.before_global: QWidget | None = None
        self.setWindowTitle(APP_NAME)
        self.resize(1000, 700)

        self.pages = QStackedWidget()
        self.top_bar = TopBar(APP_NAME)
        self.top_bar.home_clicked.connect(self.go_home)
        self.top_bar.activity_clicked.connect(self.open_activity)
        self.top_bar.settings_clicked.connect(self.open_global_settings)
        self.tasks.activity.open_requested.connect(self.open_activity)
        self.tasks.activity.changed.connect(
            lambda _: self.top_bar.show_running(self.tasks.activity.running)
        )
        central = QWidget()
        column = QVBoxLayout(central)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        column.addWidget(self.top_bar)
        column.addWidget(self.pages, stretch=1)
        self.setCentralWidget(central)
        self.home_page = HomePage()
        self.home_page.open_marathon.connect(self.open_marathon)
        self.home_page.new_marathon.connect(self.new_marathon)
        self.basics_form = BasicsForm()
        self.basics_form.submitted.connect(self.start_interview)
        self.interview_page = InterviewPage(channel, self.tasks)
        self.interview_page.summarized.connect(self.show_review)
        self.review_page = ReviewPage()
        self.review_page.approved.connect(self.save_interview)
        self.building_page = BuildingPage(connection, channel, self.tasks)
        self.building_page.built.connect(self.plan_built)
        self.plan_page = PlanPage(connection, channel, self.tasks, attachments)
        # The chat's "edit profile" opens the note in Global settings.
        self.plan_page.chat.edit_profile.connect(self.open_global_settings)
        self.marathon_settings_page = MarathonSettingsPage(
            connection, channel, self.tasks
        )
        self.global_settings_page = GlobalSettingsPage(channel, self.tasks)
        self.activity_page = ActivityPage(self.tasks.activity)
        # Screens for the whole app, which can be opened over any other.
        self.global_pages: tuple[QWidget, ...] = (
            self.activity_page,
            self.global_settings_page,
        )
        for page in (
            self.home_page,
            self.basics_form,
            self.interview_page,
            self.review_page,
            self.building_page,
            self.plan_page,
            self.marathon_settings_page,
            self.global_settings_page,
            self.activity_page,
        ):
            self.pages.addWidget(page)
        # Each marathon screen has its own copy of the marathon's tabs.
        for page in (self.building_page, self.plan_page, self.marathon_settings_page):
            page.tabs.plan_clicked.connect(self.back_to_plan)
            page.tabs.settings_clicked.connect(self.open_marathon_settings)
        self.pages.currentChanged.connect(self.page_changed)
        # The very first time, the app asks for a working AI channel before anything else.
        # (Tests give the window a scripted channel, which needs no setup.)
        self.setup_page: SetupPage | None = None
        if isinstance(channel, ChosenChannel) and not setup_done():
            self.setup_page = SetupPage(channel, self.tasks)
            self.setup_page.finished.connect(self.setup_finished)
            self.pages.addWidget(self.setup_page)
            self.top_bar.hide()  # nothing else opens until the channel works
            self.pages.setCurrentWidget(self.setup_page)
        else:
            self.go_home()  # the app opens on the home screen

    def setup_finished(self) -> None:
        self.top_bar.show()
        self.go_home()

    def closeEvent(self, event: QCloseEvent) -> None:
        # Stop any AI call still running, so nothing keeps working on the user's account.
        self.channel.cancel()
        super().closeEvent(event)

    def start_interview(self, basics: MarathonBasics) -> None:
        if self.tasks.busy_for_another(None):
            self.show_wait()
            return
        try:
            marathon_id = add_marathon(self.connection, basics)
        except sqlite3.Error as error:
            # Qt would only print an unhandled error to the terminal, so say it in the window.
            self.statusBar().showMessage(f"Couldn't save the marathon: {error}")
            return
        self.statusBar().clearMessage()
        self.last_page.pop(None, None)  # the form is done
        self.marathon_id = marathon_id
        self.begin_interview(marathon_id, basics)

    def begin_interview(self, marathon_id: int, basics: MarathonBasics) -> None:
        # One unsaved interview at a time: one left unsaved elsewhere starts again later.
        # The limit is fixed now, so changing it in Global settings affects the next interview.
        self.interview = Interview(basics, limit=saved_question_limit())
        self.holder[self.review_page] = None
        self.enter(self.interview_page, marathon_id)
        self.interview_page.start(self.interview, marathon_id)

    def show_review(self, interview: Interview, summary: InterviewSummary) -> None:
        marathon_id = self.holder.get(self.interview_page)
        if interview is not self.interview or marathon_id is None:
            return  # an interview the learner has since left; it isn't saved
        # The AI's title heads the review card; the topic stands in if it gave none.
        title = summary.title.strip() or interview.basics.topic
        self.review_page.show_findings(title, interview.review(summary))
        self.show_page(self.review_page, marathon_id)

    def save_interview(self, title: str, findings: list[ReviewedFinding]) -> None:
        marathon_id = self.holder.get(self.review_page)
        assert marathon_id is not None and self.interview is not None
        if self.tasks.busy_for_another(marathon_id):
            self.review_page.show_error(self.tasks.wait_note())
            return
        try:
            save_reviewed(self.connection, marathon_id, self.interview, title, findings)
            # The plan is written from the interview as saved, the learner's edits included.
            saved = get_interview(self.connection, marathon_id)
        except (sqlite3.Error, ValueError, RuntimeError) as error:
            self.review_page.show_error(f"Couldn't save the interview: {error}")
            return
        if saved is None:
            self.review_page.show_error(
                "Couldn't read the interview back after saving."
            )
            return
        self.enter(self.building_page, marathon_id)
        self.building_page.start(marathon_id, self.interview.basics, saved)

    def plan_built(self, marathon_id: int) -> None:
        if marathon_id != self.marathon_id:
            # The learner has opened another marathon since; this one's plan is saved and
            # opens from its card.
            self.last_page[marathon_id] = self.plan_page
            return
        error = self.load_plan(marathon_id)
        if error is not None:
            self.building_page.show_load_error(error)  # See my plan tries again
            return
        self.show_page(self.plan_page, marathon_id)
        # Module 1 was just written for the first time: check while writing, if it's on.
        self.plan_page.auto_check(marathon_id, 0)

    def load_plan(self, marathon_id: int) -> str | None:
        """Put the plan as saved on the plan page, so it is the same after the app is
        reopened. Says why if it can't."""
        try:
            marathon = get_marathon(self.connection, marathon_id)
            interview = get_interview(self.connection, marathon_id)
            plan = get_plan(self.connection, marathon_id)
            missing = [
                name
                for name, record in (
                    ("the marathon", marathon),
                    ("the interview", interview),
                    ("the plan", plan),
                )
                if record is None
            ]
            if missing:
                raise LookupError(f"{' and '.join(missing)} isn't saved")
            assert marathon is not None and interview is not None and plan is not None
            self.plan_page.show_plan(
                marathon_id, interview.title, marathon.basics, plan
            )
        except Exception as error:  # noqa: BLE001  the learner must never be left stuck here
            traceback.print_exc()
            return f"Couldn't open the plan: {error}"
        self.holder[self.plan_page] = marathon_id
        return None

    def go_home(self) -> None:
        """Every marathon as a card. Whatever a marathon was doing carries on meanwhile."""
        try:
            cards = marathon_cards(self.connection)
        except sqlite3.Error as error:
            self.statusBar().showMessage(f"Couldn't load your marathons: {error}")
            cards = []
        self.home_page.show_cards(cards)
        self.pages.setCurrentWidget(self.home_page)
        # At startup Home is already the current page, so no change is signalled.
        self.page_changed()

    def tasks_changed(self) -> None:
        # A task finishing can move a marathon to its next step, so the cards catch up.
        if self.pages.currentWidget() is self.home_page:
            self.go_home()
        if not self.tasks.busy and self.statusBar().currentMessage() == self.wait_shown:
            self.statusBar().clearMessage()  # what it waited for is done

    def show_wait(self) -> None:
        """Say in the status bar that another AI task runs first. It clears when that task
        is done, or after a few seconds."""
        self.wait_shown = self.tasks.wait_note()
        self.statusBar().showMessage(self.wait_shown, WAIT_NOTE_MS)

    def new_marathon(self) -> None:
        """A fresh form for a new marathon."""
        self.pages.removeWidget(self.basics_form)
        self.basics_form.deleteLater()
        self.basics_form = BasicsForm()
        self.basics_form.submitted.connect(self.start_interview)
        self.pages.addWidget(self.basics_form)
        self.marathon_id = None
        self.enter(self.basics_form, None)

    def open_marathon(self, marathon_id: int) -> None:
        """Open a marathon where it was left, or else at the step it is at."""
        self.statusBar().clearMessage()
        page = self.last_page.get(marathon_id)
        # The plan page always reloads, below, so ticks and writes made since show.
        if (
            page is not None
            and page is not self.plan_page
            and self.holder.get(page) == marathon_id
        ):
            self.marathon_id = marathon_id
            self.enter(page, marathon_id)
            return
        try:
            card = marathon_card(self.connection, marathon_id)
            saved = get_interview(self.connection, marathon_id)
        except sqlite3.Error as error:
            self.statusBar().showMessage(f"Couldn't open the marathon: {error}")
            return
        if card is None:
            self.statusBar().showMessage("Couldn't open the marathon: it isn't saved.")
            return
        if card.stage != "plan" and self.tasks.busy_for_another(marathon_id):
            # Its next step needs the AI, which is busy with another marathon.
            self.show_wait()
            return
        if card.stage == "interview":
            # The answers weren't saved, so the interview starts again from the basics.
            self.marathon_id = marathon_id
            self.begin_interview(marathon_id, card.basics)
        elif card.stage == "building" and saved is not None:
            self.marathon_id = marathon_id
            self.enter(self.building_page, marathon_id)
            self.building_page.start(marathon_id, card.basics, saved)
        else:
            # The plan page always shows the plan as saved, ticks made elsewhere included.
            error = self.load_plan(marathon_id)
            if error is not None:
                self.statusBar().showMessage(
                    error
                )  # stays on Home; the card opens again
                return
            self.marathon_id = marathon_id
            self.enter(self.plan_page, marathon_id)

    def open_marathon_settings(self) -> None:
        """The open marathon's own Settings, only about this learning plan."""
        if self.marathon_id is not None:
            self.marathon_settings_page.show_marathon(
                self.marathon_id, self.marathon_title()
            )
            self.pages.setCurrentWidget(self.marathon_settings_page)

    def open_activity(self) -> None:
        """The AI activity tab, on any screen."""
        self.open_global(self.activity_page)

    def open_global_settings(self) -> None:
        """Global settings, for the whole app, on any screen."""
        self.open_global(self.global_settings_page)

    def open_global(self, page: QWidget) -> None:
        """Open a Global screen over the one in view. Its tab clicked again while it is
        open goes straight back to that screen, so a quick look costs one click back."""
        current = self.pages.currentWidget()
        if current is page:
            self.pages.setCurrentWidget(self.before_global or self.home_page)
            return
        if current not in self.global_pages:
            self.before_global = current
        self.pages.setCurrentWidget(page)

    def back_to_plan(self) -> None:
        """Plan: back to where the learner is in their marathon."""
        self.pages.setCurrentWidget(
            self.last_page.get(self.marathon_id) or self.home_page
        )

    def enter(self, page: QWidget, marathon_id: int | None) -> None:
        """Show one of the open marathon's screens now."""
        self.last_page[marathon_id] = page
        self.holder[page] = marathon_id
        self.pages.setCurrentWidget(page)

    def show_page(self, page: QWidget, marathon_id: int) -> None:
        """Move a marathon on to `page` when a step finishes. Only the marathon in view
        moves, and on Home or in Settings it waits there, so the learner isn't pulled
        away; Plan or the card opens it."""
        left = self.last_page.get(marathon_id)
        self.last_page[marathon_id] = page
        self.holder[page] = marathon_id
        if (
            left is not None
            and marathon_id == self.marathon_id
            and self.before_global is left
        ):
            # A Global screen is open over this marathon's old screen: going back from it
            # lands on the new one, not on a screen that has moved on.
            self.before_global = page
        if marathon_id == self.marathon_id and self.pages.currentWidget() not in (
            self.marathon_settings_page,
            *self.global_pages,
            self.home_page,
        ):
            self.pages.setCurrentWidget(page)

    def page_changed(self) -> None:
        """The top bar highlights the Global screen in view, if any. A marathon's own tabs
        are part of its screens, each with its own tab highlighted."""
        top = {self.activity_page: "activity", self.global_settings_page: "settings"}
        self.top_bar.show_current(top.get(self.pages.currentWidget()))

    def marathon_title(self) -> str:
        if self.marathon_id is None:
            return ""
        try:
            card = marathon_card(self.connection, self.marathon_id)
        except sqlite3.Error:
            return ""
        return card.title if card is not None else ""
