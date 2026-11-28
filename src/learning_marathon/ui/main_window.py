"""The main window: one window whose pages are swapped as the user moves through a marathon."""

import sqlite3

from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import QMainWindow, QStackedWidget

from learning_marathon.ai.channel import Channel
from learning_marathon.core.interview import (
    Interview,
    InterviewSummary,
    ReviewedFinding,
    save_reviewed,
)
from learning_marathon.storage.marathons import MarathonBasics, add_marathon
from learning_marathon.ui.basics_form import BasicsForm
from learning_marathon.ui.interview_page import InterviewPage
from learning_marathon.ui.review_page import ReviewPage

APP_NAME = "Learning Marathon"


class MainWindow(QMainWindow):
    def __init__(self, connection: sqlite3.Connection, channel: Channel) -> None:
        super().__init__()
        self.connection = connection
        self.channel = channel
        self.marathon_id: int | None = None
        self.interview: Interview | None = None
        self.setWindowTitle(APP_NAME)
        self.resize(1000, 700)

        self.pages = QStackedWidget()
        self.setCentralWidget(self.pages)
        self.basics_form = BasicsForm()
        self.basics_form.submitted.connect(self.start_interview)
        self.interview_page = InterviewPage(channel)
        self.interview_page.summarized.connect(self.show_review)
        self.review_page = ReviewPage()
        self.review_page.approved.connect(self.save_interview)
        for page in (self.basics_form, self.interview_page, self.review_page):
            self.pages.addWidget(page)

    def closeEvent(self, event: QCloseEvent) -> None:
        # Stop any AI call still running, so nothing keeps working on the user's account.
        self.channel.cancel()
        super().closeEvent(event)

    def start_interview(self, basics: MarathonBasics) -> None:
        try:
            self.marathon_id = add_marathon(self.connection, basics)
        except sqlite3.Error as error:
            # Qt would only print an unhandled error to the terminal, so say it in the window.
            self.statusBar().showMessage(f"Couldn't save the marathon: {error}")
            return
        self.interview = Interview(basics)
        self.pages.setCurrentWidget(self.interview_page)
        self.interview_page.start(self.interview)

    def show_review(self, interview: Interview, summary: InterviewSummary) -> None:
        # The AI's title heads the review card; the topic stands in if it gave none.
        title = summary.title.strip() or interview.basics.topic
        self.review_page.show_findings(title, interview.review(summary))
        self.pages.setCurrentWidget(self.review_page)

    def save_interview(self, title: str, findings: list[ReviewedFinding]) -> None:
        assert self.marathon_id is not None and self.interview is not None
        try:
            save_reviewed(
                self.connection, self.marathon_id, self.interview, title, findings
            )
        except (sqlite3.Error, ValueError) as error:
            self.review_page.show_error(f"Couldn't save the interview: {error}")
            return
        self.review_page.show_saved()
