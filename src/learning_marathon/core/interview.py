"""The interview: the AI asks questions in rounds, then summarizes what it learned.

This module only decides what to ask the AI and what to do with its replies. It never calls a
channel itself, so the screen can run each call in the background and tests can feed it
scripted replies.
"""

import re
import sqlite3
from dataclasses import dataclass, field
from typing import Literal, get_args

from pydantic import BaseModel, Field

from learning_marathon.ai.channel import AiRequest, Tier
from learning_marathon.storage.interviews import (
    SavedFinding,
    SavedInterview,
    SavedTurn,
    save_interview,
)
from learning_marathon.storage.marathons import MarathonBasics

DEFAULT_QUESTION_LIMIT = 12
MAX_QUESTIONS_PER_ROUND = 4

ChecklistItem = Literal[
    "finish_line",
    "scope",
    "starting_point",
    "why",
    "learning_style",
    "feedback_style",
    "constraints",
    "session_length",
]
# A question either fills a checklist item or asks something only this topic needs.
QuestionTarget = Literal[ChecklistItem, "topic"]

# What each checklist item means: the AI reads these, and the review card shows the labels.
CHECKLIST: dict[ChecklistItem, tuple[str, str]] = {
    "finish_line": (
        "Finish line",
        "what the learner will be able to make or do at the end, and how they'll know",
    ),
    "scope": ("Scope", "exactly what is in and what is out"),
    "starting_point": ("Starting point", "what they already know or have tried"),
    "why": ("Why", "why they are learning it: a trip, a job, a class, fun, and so on"),
    "learning_style": (
        "How you learn",
        "whether they like to build things, read, watch, or practise with others",
    ),
    "feedback_style": (
        "Feedback",
        "how they want feedback: blunt or gentle, quizzes or reflection",
    ),
    "constraints": (
        "Constraints and resources",
        "budget (free sources only?), equipment and software they have",
    ),
    "session_length": (
        "Session length",
        "whether they prefer longer sessions or shorter, more frequent ones",
    ),
}

ROUND_INSTRUCTIONS = f"""\
You interview a learner before a personal study plan is written for them.

Find out what the plan needs that the learner's basics form doesn't already say. The checklist
lists what every plan needs. Also ask about anything specific to this topic that would change
the plan; give those questions the item "topic".

Rules:
- Ask in rounds. Choose how many questions a round has, from 1 to {MAX_QUESTIONS_PER_ROUND}, and
  never more than the task allows. Put questions in the same round only when they don't depend on
  each other's answers, and give each checklist question a different item.
- Each question asks one clear thing, in plain words, in one or two sentences.
- Never ask about something the basics form or an earlier answer already settles.
- If the goal doesn't fit the hours and dates, say so in a question and ask the learner to narrow
  the goal or change the dates.
- Reply with done set to true and no questions as soon as a good plan could be written.
"""

SUMMARY_INSTRUCTIONS = """\
You summarize a learner's interview for the person who will write their study plan.

For each checklist item the interview covered, write one short line saying what the learner
wants, in the second person ("You want to..."). Then copy, word for word, the part of the
learner's own answer or basics form that shows it, as evidence. Use only what the learner said;
never guess. Leave out any item the interview didn't cover.

Also suggest a short title for this learning plan, at most six words.
"""


class PlannedQuestion(BaseModel):
    item: QuestionTarget
    question: str


class RoundReply(BaseModel):
    done: bool
    questions: list[PlannedQuestion] = Field(max_length=MAX_QUESTIONS_PER_ROUND)


class Finding(BaseModel):
    item: ChecklistItem
    summary: str
    evidence: str


class InterviewSummary(BaseModel):
    title: str
    findings: list[Finding]


@dataclass
class Turn:
    item: QuestionTarget
    question: str
    answer: str | None = None


@dataclass(frozen=True)
class ReviewedFinding:
    """One line of the review card. `evidence` is None when the AI's quote isn't really in
    anything the learner wrote."""

    item: ChecklistItem
    summary: str
    evidence: str | None


@dataclass
class Interview:
    basics: MarathonBasics
    limit: int = DEFAULT_QUESTION_LIMIT
    turns: list[Turn] = field(default_factory=list)
    finished: bool = False

    @property
    def asked(self) -> int:
        return len(self.turns)

    @property
    def current(self) -> Turn | None:
        """The question waiting for an answer, if any."""
        return next((turn for turn in self.turns if turn.answer is None), None)

    @property
    def needs_round(self) -> bool:
        """True when every question so far is answered and the interview isn't over."""
        return not self.finished and self.current is None

    def round_request(self) -> AiRequest[RoundReply]:
        self.check_needs_round()
        room = min(MAX_QUESTIONS_PER_ROUND, self.limit - self.asked)
        task = (
            f"{describe_basics(self.basics)}\n\n{describe_checklist()}\n\n"
            f"{self.describe_turns()}\n\n"
            f"Questions asked so far: {self.asked} of up to {self.limit}. "
            f"This round may have at most {room} question{'s' if room != 1 else ''}."
        )
        return AiRequest(ROUND_INSTRUCTIONS, task, RoundReply, Tier.STANDARD)

    def take_round(self, reply: RoundReply) -> None:
        """Add the AI's next questions, keeping to the limit and to one question per item."""
        self.check_needs_round()  # a late or repeated reply must not add a second round
        room = self.limit - self.asked
        seen: set[str] = set()
        questions: list[PlannedQuestion] = []
        for planned in reply.questions:
            if not planned.question.strip():
                continue  # a blank question can't be answered or saved
            if planned.item != "topic" and planned.item in seen:
                continue  # the same checklist item twice in one round would overlap
            seen.add(planned.item)
            questions.append(planned)
        questions = questions[:room]
        if reply.done or not questions:
            self.finished = True
            return
        self.turns.extend(Turn(q.item, q.question.strip()) for q in questions)

    def check_needs_round(self) -> None:
        if not self.needs_round:
            raise RuntimeError(
                "The interview isn't waiting for a new round of questions."
            )

    def answer(self, text: str) -> None:
        current = self.current
        if current is None:
            raise RuntimeError("There is no question waiting for an answer.")
        if not text.strip():
            raise ValueError("An answer can't be empty.")
        current.answer = text.strip()
        if self.current is None and self.asked >= self.limit:
            self.finished = True  # the app enforces the limit, whatever the AI would do

    def summary_request(self) -> AiRequest[InterviewSummary]:
        task = f"{describe_basics(self.basics)}\n\n{describe_checklist()}\n\n{self.describe_turns()}"
        return AiRequest(SUMMARY_INSTRUCTIONS, task, InterviewSummary, Tier.STANDARD)

    def review(self, summary: InterviewSummary) -> list[ReviewedFinding]:
        """One line per checklist item the AI covered, in checklist order, with its evidence
        kept only if it really appears in the learner's own words."""
        basics = self.basics
        own_words = [
            basics.topic,
            basics.goal,
            basics.preferred_media or "",
            f"{basics.hours_per_week:g} hours",
            f"{basics.start_date} to {basics.end_date}",
        ] + [turn.answer or "" for turn in self.turns]
        by_item = {finding.item: finding for finding in summary.findings}
        lines: list[ReviewedFinding] = []
        for item in get_args(ChecklistItem):
            if item not in by_item:
                continue
            finding = by_item[item]
            quote = finding.evidence.strip()
            lines.append(
                ReviewedFinding(
                    item=item,
                    summary=finding.summary.strip(),
                    evidence=quote if is_quote_from(quote, own_words) else None,
                )
            )
        return lines

    def describe_turns(self) -> str:
        if not self.turns:
            return "Interview so far: nothing asked yet."
        lines = ["Interview so far:"]
        for number, turn in enumerate(self.turns, start=1):
            lines.append(f"Q{number} [{turn.item}]: {turn.question}")
            lines.append(f"A{number}: {turn.answer or '(not answered yet)'}")
        return "\n".join(lines)


def save_reviewed(
    connection: sqlite3.Connection,
    marathon_id: int,
    interview: Interview,
    title: str,
    findings: list[ReviewedFinding],
) -> None:
    """Save a finished interview with the title and summary lines the learner approved."""
    if not interview.finished or interview.current is not None:
        raise RuntimeError("The interview isn't finished.")
    if not title.strip():
        raise ValueError("The title can't be empty.")
    save_interview(
        connection,
        marathon_id,
        SavedInterview(
            title=title.strip(),
            turns=[
                SavedTurn(turn.item, turn.question, turn.answer or "")
                for turn in interview.turns
            ],
            findings=[
                SavedFinding(finding.item, finding.summary.strip(), finding.evidence)
                for finding in findings
                if finding.summary.strip()
            ],
        ),
    )


def describe_basics(basics: MarathonBasics) -> str:
    days = (basics.end_date - basics.start_date).days + 1
    return (
        "Basics form:\n"
        f"- What they want to learn or do: {basics.topic}\n"
        f"- Goal: {basics.goal}\n"
        f"- Hours per week: {basics.hours_per_week:g}\n"
        f"- Dates: {basics.start_date} to {basics.end_date} ({days} day{'s' if days != 1 else ''})\n"
        f"- Preferred media: {basics.preferred_media or 'not given'}"
    )


def describe_checklist() -> str:
    lines = ["Checklist:"]
    lines += [f"- {item}: {meaning}" for item, (_, meaning) in CHECKLIST.items()]
    return "\n".join(lines)


def is_quote_from(quote: str, texts: list[str]) -> bool:
    """True when the quote's words appear, whole and in order, in one of the texts.

    Case, punctuation and the style of quote marks are ignored, but words must match whole:
    "I can" is not a quote from "I can't draw", and "20 minutes" is not one from "120 minutes".
    """
    wanted = words(quote)
    return bool(wanted) and any(f" {wanted} " in f" {words(text)} " for text in texts)


def words(text: str) -> str:
    # Apostrophes go first, so "can't" stays one word ("cant").
    text = re.sub(r"['‘’]", "", text.lower())
    return " ".join(re.findall(r"\w+", text))
