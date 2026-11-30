"""The AI activity tab: every AI call since the app opened, as it runs.

Each call shows what it is doing, what it was based on, each step it took (the model it started
on, each web search with how many results came back, and the AI's own notes, marked as its
words), and how it ended. The record is kept in memory only, so it clears when the app closes.
"""

import time
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from learning_marathon.ai.progress import Progress
from learning_marathon.ui import theme
from learning_marathon.ui.widgets import (
    card_layout,
    clear_layout,
    make_card,
    make_chip,
    make_label,
)

# A note longer than this is cut short; the AI sometimes repeats its whole answer in one.
NOTE_CHARS = 400

CallState = Literal["running", "done", "failed"]
STATE_CHIPS: dict[CallState, tuple[str, str]] = {
    "running": ("clock", "Running"),
    "done": ("check", "Done"),
    "failed": ("link-off", "Failed"),
}


@dataclass(frozen=True)
class Activity:
    """What a call is, for the activity tab: a title, and a short line on what it used."""

    title: str
    based_on: str


@dataclass
class Step:
    seconds: float
    text: str
    # For a search: its query and how many results have come back for it.
    query: str | None = None
    results: int = 0


@dataclass
class Call:
    activity: Activity
    started: float = field(default_factory=time.monotonic)
    started_at: datetime = field(default_factory=datetime.now)
    steps: list[Step] = field(default_factory=list)
    state: CallState = "running"
    ended: float | None = None

    def add(self, text: str, query: str | None = None) -> Step:
        step = Step(time.monotonic() - self.started, text, query)
        self.steps.append(step)
        return step

    def record(self, progress: Progress) -> None:
        if progress.kind == "ready":
            self.add(f"Started on {progress.text}")
        elif progress.kind == "search":
            self.add(f"Searching the web: “{progress.text}”", query=progress.text)
        elif progress.kind == "found":
            self.count_result(progress)
        elif progress.kind == "opened":
            how = (
                "loaded"
                if progress.title == "200"
                else f"didn't load ({progress.title})"
            )
            self.add(f"Opened {progress.text} · {how}")
        elif progress.kind == "read":
            how = (
                "loaded"
                if progress.title == "200"
                else f"didn't load ({progress.title})"
            )
            self.add(f"Read by the app: {progress.text} · {how}")
        elif progress.kind == "note":
            note = " ".join(progress.text.split())
            if len(note) > NOTE_CHARS:
                note = note[: NOTE_CHARS - 1].rstrip() + "…"
            self.add(f"The AI's note: “{note}”")

    def count_result(self, progress: Progress) -> None:
        # Searches can run at once, so a result counts under the search it answers.
        searches = [step for step in self.steps if step.query is not None]
        matching = [s for s in searches if progress.query and s.query == progress.query]
        target = (matching or searches or [self.add("Search results", query="")])[-1]
        target.results += 1

    def finish(self, state: CallState, reason: str = "") -> None:
        self.state = state
        self.ended = time.monotonic()
        self.add("Done" if state == "done" else f"Failed: {reason}")


class ActivityLog(QObject):
    """The record of every AI call since the app opened."""

    # A call started, took a step or ended.
    changed = Signal(object)
    # A hint line asked for the AI activity tab.
    open_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.calls: list[Call] = []

    def start(self, activity: Activity) -> Call:
        call = Call(activity)
        self.calls.append(call)
        self.changed.emit(call)
        return call

    def record(self, call: Call, progress: Progress) -> None:
        call.record(progress)
        self.changed.emit(call)

    def finish(self, call: Call, state: CallState, reason: str = "") -> None:
        call.finish(state, reason)
        self.changed.emit(call)

    @property
    def running(self) -> bool:
        return any(call.state == "running" for call in self.calls)


def count_answers(answers: Iterable[str | None]) -> int:
    """How many questions were answered; a skipped one has no answer."""
    return sum(1 for answer in answers if answer is not None)


def module_based_on(
    focus: str,
    minutes: int,
    answers: int,
    avoided: Sequence[str],
    feedback: Sequence[object] = (),
    profile: bool = False,
) -> str:
    """What a module write is based on, in one short line."""
    parts = [f"its goal: {focus}", f"{minutes} min", f"{answers} interview answers"]
    if profile:
        parts.append("your profile")
    if feedback:
        parts.append(f"{len(feedback)} feedback notes")
    if avoided:
        parts.append(
            f"leaving out {len(avoided)} site{'' if len(avoided) == 1 else 's'}"
        )
    return " · ".join(parts)


def activity_hint(log: ActivityLog) -> QLabel:
    """A line for screens that show no steps of their own, linking to the AI activity tab."""
    hint = QLabel('<a href="activity">See its steps in AI activity</a>')
    hint.setProperty("role", "hint")
    hint.setTextFormat(Qt.TextFormat.RichText)  # a fixed link, never AI or learner text
    hint.linkActivated.connect(lambda _: log.open_requested.emit())
    return hint


def took(seconds: float) -> str:
    whole = int(seconds)
    return f"{whole // 60}:{whole % 60:02d}"


class CallCard(QFrame):
    """One call: its title, state and times, what it was based on, and its steps."""

    def __init__(self, call: Call) -> None:
        super().__init__()
        self.call = call
        self.card = make_card()
        self.inside = card_layout(self.card)
        self.inside.setSpacing(theme.SPACE_S)
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.addWidget(self.card)
        self.redraw()

    def redraw(self) -> None:
        clear_layout(self.inside)
        call = self.call
        icon, word = STATE_CHIPS[call.state]
        heading = QHBoxLayout()
        heading.setSpacing(theme.SPACE_S)
        heading.addWidget(make_chip(icon, word))
        heading.addWidget(make_label("track_title", call.activity.title), stretch=1)
        when = call.started_at.strftime("%H:%M")
        if call.ended is not None:
            when += f" · took {took(call.ended - call.started)}"
        heading.addWidget(make_label("meta", when), alignment=Qt.AlignmentFlag.AlignTop)
        self.inside.addLayout(heading)
        self.inside.addWidget(make_label("hint", f"Based on: {call.activity.based_on}"))
        for step in call.steps:
            row = QHBoxLayout()
            row.setSpacing(theme.SPACE_M)
            seconds = make_label("meta", f"{int(step.seconds)}s")
            seconds.setFixedWidth(theme.ICON_SIZE * 3)
            row.addWidget(seconds, alignment=Qt.AlignmentFlag.AlignTop)
            text = step.text
            if step.query is not None:
                text += (
                    f" · {step.results} {'result' if step.results == 1 else 'results'}"
                )
            row.addWidget(make_label("", text), stretch=1)
            self.inside.addLayout(row)


class ActivityPage(QWidget):
    """The AI activity tab: the newest call first, each updating as it runs."""

    def __init__(self, log: ActivityLog) -> None:
        super().__init__()
        self.log = log
        self.cards: dict[int, CallCard] = {}
        self.empty = make_label("hint", "No AI calls yet since the app opened.")
        self.list = QVBoxLayout()
        self.list.setSpacing(theme.SPACE_M)
        inner = QWidget()
        column = QVBoxLayout(inner)
        column.setContentsMargins(*[theme.PAGE_MARGIN] * 4)
        column.setSpacing(theme.SPACE_M)
        column.addWidget(make_label("heading", "AI activity"))
        column.addWidget(
            make_label(
                "hint",
                "Every AI call since the app opened: what it was based on, each step it "
                "took, and how it ended. Kept only while the app is open.",
            )
        )
        column.addWidget(self.empty)
        column.addLayout(self.list)
        column.addStretch()
        centered = QWidget()
        around = QHBoxLayout(centered)
        around.setContentsMargins(0, 0, 0, 0)
        around.addStretch()
        inner.setMaximumWidth(theme.CARD_MAX_WIDTH + 2 * theme.PAGE_MARGIN)
        around.addWidget(inner, stretch=1)
        around.addStretch()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(centered)
        page = QVBoxLayout(self)
        page.setContentsMargins(0, 0, 0, 0)
        page.addWidget(scroll)
        for call in log.calls:
            self.show_call(call)
        log.changed.connect(self.show_call)

    def show_call(self, call: Call) -> None:
        self.empty.setVisible(False)
        card = self.cards.get(id(call))
        if card is None:
            card = CallCard(call)
            self.cards[id(call)] = card
            self.list.insertWidget(0, card)  # the newest first
        else:
            card.redraw()
