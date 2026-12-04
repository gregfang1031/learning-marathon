"""The interview screen: one question at a time on a card, with dots for progress."""

from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from learning_marathon.ai.channel import Channel
from learning_marathon.core.interview import (
    Interview,
    InterviewSummary,
    RoundReply,
    Turn,
)
from learning_marathon.ui import theme
from learning_marathon.ui.activity import Activity, activity_hint, count_answers
from learning_marathon.ui.tasks import AiTasks
from learning_marathon.ui.widgets import SendOnEnter
from learning_marathon.ui.worker import AiWorker, ask, run_in_background


class InterviewPage(QWidget):
    # Sent with (interview, summary) once the AI has summarized the finished interview.
    summarized = Signal(object, object)

    def __init__(self, channel: Channel, tasks: AiTasks) -> None:
        super().__init__()
        self.channel = channel
        self.tasks = tasks
        self.marathon_id = 0
        self.interview: Interview | None = None
        self.worker: AiWorker | None = None
        self.retry = self.advance

        self.dots = QHBoxLayout()
        self.dots.setSpacing(theme.DOT_SPACING)
        self.question = QLabel()
        self.question.setProperty("role", "question")
        self.question.setWordWrap(True)
        # Questions come from the AI, so tags in them ("<table>") stay as written.
        self.question.setTextFormat(Qt.TextFormat.PlainText)
        self.status = QLabel()
        self.status.setProperty("role", "hint")
        self.answer_box = QPlainTextEdit()
        self.answer_box.setPlaceholderText("Type your answer…")
        self.answer_box.setFixedHeight(theme.ANSWER_HEIGHT)
        self.error = QLabel()
        self.error.setProperty("role", "error")
        self.error.setWordWrap(True)
        self.error.setVisible(False)
        self.next_button = QPushButton("Next")
        self.next_button.setProperty("role", "primary")
        self.next_button.clicked.connect(self.submit_answer)
        # Enter answers, as in the chat; Shift+Enter starts a new line.
        SendOnEnter(self.answer_box, self.next_button)
        # Only topic questions can be skipped; checklist questions need an answer.
        self.skip_button = QPushButton("Skip")
        self.skip_button.setProperty("role", "secondary")
        self.skip_button.clicked.connect(self.skip_question)
        self.try_again_button = QPushButton("Try again")
        self.try_again_button.setProperty("role", "secondary")
        self.try_again_button.clicked.connect(lambda: self.retry())

        # Topic questions come last, so they get a little cheer.
        self.almost_there = QLabel("You're almost there!")
        self.almost_there.setProperty("role", "cheer")
        self.almost_there.setVisible(False)

        buttons = QHBoxLayout()
        buttons.addWidget(self.almost_there)
        buttons.addStretch()
        buttons.addWidget(self.skip_button)
        buttons.addWidget(self.try_again_button)
        buttons.addWidget(self.next_button)

        self.card = QFrame()
        self.card.setProperty("role", "card")
        self.card.setMaximumWidth(theme.CARD_MAX_WIDTH)
        theme.add_card_shadow(self.card)
        inside = QVBoxLayout(self.card)
        inside.setContentsMargins(*[theme.CARD_PADDING] * 4)
        inside.setSpacing(theme.CARD_PADDING // 2)
        inside.addWidget(self.question)
        inside.addWidget(self.status)
        self.activity_hint = activity_hint(tasks.activity)
        self.activity_hint.setVisible(False)
        inside.addWidget(self.activity_hint)
        inside.addWidget(self.answer_box)
        inside.addWidget(self.error)
        inside.addLayout(buttons)

        dots_row = QHBoxLayout()
        dots_row.addStretch()
        dots_row.addLayout(self.dots)
        dots_row.addStretch()
        centered = QHBoxLayout()
        centered.addStretch()
        centered.addWidget(self.card, stretch=1)
        centered.addStretch()
        page = QVBoxLayout(self)
        page.setContentsMargins(*[theme.PAGE_MARGIN] * 4)
        # Equal space above and below keeps the card in the middle of the page.
        page.addStretch(1)
        page.addLayout(dots_row)
        page.addSpacing(theme.FIELD_SPACING)
        page.addLayout(centered)
        page.addStretch(1)

    def start(self, interview: Interview, marathon_id: int) -> None:
        self.interview = interview
        self.marathon_id = marathon_id
        self.answer_box.clear()  # nothing typed for an earlier interview carries over
        self.advance()

    def advance(self) -> None:
        """Show the next question, or ask the AI for more, or for the summary."""
        interview = self.require_interview()
        self.update_dots()
        if interview.current is not None:
            self.show_question(interview.current)
        elif interview.needs_round:
            self.call_ai(
                interview.round_request(),
                self.take_round,
                "Lining up your next questions…",
                Activity(
                    f"Choosing your next questions: {interview.basics.topic}",
                    f"your basics · {count_answers(t.answer for t in interview.turns)} answers so far",
                ),
            )
        else:
            self.call_ai(
                interview.summary_request(),
                self.take_summary,
                "Putting it all together…",
                Activity(
                    f"Summing up your interview: {interview.basics.topic}",
                    f"your basics · {count_answers(t.answer for t in interview.turns)} answers",
                ),
            )

    def submit_answer(self) -> None:
        try:
            self.require_interview().answer(self.answer_box.toPlainText())
        except ValueError:
            self.show_error("Give it a quick answer first!", can_retry=False)
            return
        self.answer_box.clear()
        self.advance()

    def skip_question(self) -> None:
        self.require_interview().skip()
        self.answer_box.clear()
        self.advance()

    def take_round(self, reply: RoundReply) -> None:
        self.require_interview().take_round(reply)
        self.advance()

    def take_summary(self, summary: InterviewSummary) -> None:
        self.summarized.emit(self.require_interview(), summary)

    def call_ai(
        self, request: Any, on_success: Any, waiting: str, activity: Activity
    ) -> None:
        self.set_state(thinking=True)
        self.status.setText(waiting)
        self.retry = lambda: self.call_ai(request, on_success, waiting, activity)
        if self.tasks.busy_for_another(self.marathon_id):
            # Try again asks once that's done.
            self.show_error(self.tasks.wait_note(), can_retry=True)
            return
        # The reply belongs to this interview, even if the page has moved on by then.
        interview, marathon_id = self.require_interview(), self.marathon_id
        self.tasks.start(marathon_id, interview.basics.topic)

        def answered(reply: Any) -> None:
            self.tasks.finish(marathon_id)
            if interview is self.interview:
                on_success(reply)

        def failed(message: str) -> None:
            self.tasks.finish(marathon_id)
            if interview is self.interview:
                self.ai_failed(message)

        self.worker = run_in_background(
            ask(self.channel, request),
            answered,
            failed,
            owner=self,
            activity=activity,
            log=self.tasks.activity,
        )

    def ai_failed(self, message: str) -> None:
        self.show_error(f"Hit a snag reaching the AI: {message}", can_retry=True)

    def show_question(self, turn: Turn) -> None:
        self.set_state(thinking=False)
        self.question.setText(turn.question)
        self.skip_button.setVisible(turn.item == "topic")
        self.almost_there.setVisible(turn.item == "topic")
        self.answer_box.setFocus()

    def show_error(self, message: str, *, can_retry: bool) -> None:
        self.error.setText(message)
        self.error.setVisible(True)
        if can_retry:
            self.status.setVisible(False)
            self.activity_hint.setVisible(False)
            self.try_again_button.setVisible(True)

    def set_state(self, *, thinking: bool) -> None:
        self.error.setVisible(False)
        self.try_again_button.setVisible(False)
        self.skip_button.setVisible(False)
        self.almost_there.setVisible(False)
        self.status.setVisible(thinking)
        self.activity_hint.setVisible(thinking)
        self.question.setVisible(not thinking)
        self.answer_box.setVisible(not thinking)
        self.next_button.setVisible(not thinking)

    def update_dots(self) -> None:
        """One dot per question asked so far, including the rest of the current round, filled
        up to the current one. There are no dots for questions that may never come."""
        interview = self.require_interview()
        total = interview.asked
        filled = sum(1 for turn in interview.turns if turn.answer or turn.skipped)
        filled += 1 if interview.current is not None else 0
        while self.dots.count():
            item = self.dots.takeAt(0)
            if item is not None and (widget := item.widget()) is not None:
                widget.deleteLater()
        for index in range(total):
            dot = QFrame()
            dot.setProperty("role", "dot")
            dot.setProperty("filled", index < filled)
            dot.setFixedSize(theme.DOT_SIZE, theme.DOT_SIZE)
            self.dots.addWidget(dot, alignment=Qt.AlignmentFlag.AlignVCenter)

    def require_interview(self) -> Interview:
        if self.interview is None:
            raise RuntimeError("The interview page has no interview yet.")
        return self.interview
