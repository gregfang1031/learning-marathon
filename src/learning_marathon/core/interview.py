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
from learning_marathon.core.guardrails import fence, with_ground_rules
from learning_marathon.storage.interviews import (
    SavedFinding,
    SavedInterview,
    SavedTurn,
    save_interview,
)
from learning_marathon.storage.marathons import MarathonBasics

DEFAULT_QUESTION_LIMIT = 20
# The learner sets the limit in Global settings. The lowest leaves room for one question on each
# of the eight checklist items plus the one to three topic questions the AI is told to ask.
MIN_QUESTION_LIMIT = 11
MAX_QUESTION_LIMIT = 40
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


@dataclass(frozen=True)
class ChecklistEntry:
    meaning: str  # what the item is about, for the AI
    lead_in: str  # starts the item's sentence on the review card
    fallback_question: (
        str  # asked by the app if the AI tries to finish without the item
    )


CHECKLIST: dict[ChecklistItem, ChecklistEntry] = {
    "finish_line": ChecklistEntry(
        "what the learner will be able to make or do at the end, and how they'll know",
        "By the end, you want to",
        "When this marathon ends, what do you want to be able to make or do, and how will "
        "you know you've got there?",
    ),
    "scope": ChecklistEntry(
        "exactly what is in and what is out",
        "You'll focus on",
        "What exactly should this cover, and is there anything you want left out?",
    ),
    "starting_point": ChecklistEntry(
        "what they already know or have tried",
        "You're starting from",
        "What do you already know about this, or what have you tried so far?",
    ),
    "why": ChecklistEntry(
        "why they are learning it: a trip, a job, a class, fun, and so on",
        "You're doing this because",
        "Why do you want to learn this: for a trip, a job, a class, fun, or something else?",
    ),
    "learning_style": ChecklistEntry(
        "whether they like to build things, read, watch, or practise with others",
        "You learn best by",
        "How do you like to learn: by building things, reading, watching, or practising "
        "with others?",
    ),
    "feedback_style": ChecklistEntry(
        "how they want feedback: blunt or gentle, quizzes or reflection",
        "You prefer feedback that's",
        "How should feedback on your work feel: blunt or gentle, and through quizzes or "
        "reflection?",
    ),
    "constraints": ChecklistEntry(
        "budget (free sources only?), equipment and software they have",
        "You'll work with",
        "What tools or materials do you have, and do you need free sources only?",
    ),
    "session_length": ChecklistEntry(
        "whether they prefer longer sessions or shorter, more frequent ones",
        "You like sessions that are",
        "Do you prefer longer sessions, or shorter ones more often?",
    ),
}
# Starts a topic-specific sentence on the review card when the AI gives no lead-in of its own.
TOPIC_LEAD_IN = "Also,"

ROUND_INSTRUCTIONS = f"""\
You interview a learner before a personal study plan is written for them.

Find out what the plan needs that the learner's basics form doesn't already say. The checklist
lists what every plan needs. Also ask questions that only this topic needs: ones whose answers
change what the plan teaches or how, such as which tools, which style, or what they will make
first. Give those questions the item "topic".

Rules:
- Ask in rounds. Choose how many questions a round has, from 1 to {MAX_QUESTIONS_PER_ROUND}, and
  never more than the task allows. Put questions in the same round only when they don't depend on
  each other's answers, and give each checklist question a different item.
- Each question asks one clear thing, in plain words, in one or two sentences.
- Never ask about something the basics form or an earlier answer already settles.
- Read every answer closely. If it is vague, leaves out part of what you asked, or raises
  something new, ask a follow-up about it in a later round.
- If the goal doesn't fit the hours and dates, say so in a question and ask the learner to narrow
  the goal or change the dates.
- Ask 1 to 3 topic questions before you finish. The learner may skip topic questions.
- Finish (done set to true, no questions) only when every checklist item has a clear answer and
  you have asked your topic questions, or when no questions are left. Don't finish early to keep
  the interview short: the learner chose how many questions they are willing to answer.
- You can't finish while a checklist item has no answer at all; the task lists any such items.
"""

SUMMARY_INSTRUCTIONS = """\
You summarize a learner's interview for the person who will write their study plan.

For each checklist item the interview covered, write the rest of the sentence that begins
with the item's lead-in, so the two read as one warm, natural sentence. For example, after the
lead-in "You prefer feedback that's" write "direct but kind, with honest notes on each try".
Then copy, word for word, the part of the learner's own answer or basics form that shows it, as
evidence. Use only what the learner said; never guess. Leave out any item the interview didn't
cover.

Then do the same in topic_notes for each thing the learner said that only this topic needs, such
as tools, style or what they will make first. Give each note its own short lead-in that fits it,
a few words that start the sentence (for example "For your paintings, you'd like" or "When it
comes to tools,"), then the rest of the sentence and its evidence. Vary the lead-ins.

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


class TopicNote(BaseModel):
    lead_in: str
    summary: str
    evidence: str


class InterviewSummary(BaseModel):
    title: str
    findings: list[Finding]
    topic_notes: list[TopicNote]


@dataclass
class Turn:
    item: QuestionTarget
    question: str
    answer: str | None = None
    skipped: bool = False  # only topic questions can be skipped


@dataclass(frozen=True)
class ReviewedFinding:
    """One line of the review card. `evidence` is None when the AI's quote isn't really in
    anything the learner wrote."""

    item: ChecklistItem | Literal["topic"]
    summary: str
    evidence: str | None
    lead_in: str | None = None  # the AI's own lead-in, for topic parts only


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
    def topic_questions(self) -> int:
        return sum(1 for turn in self.turns if turn.item == "topic")

    @property
    def current(self) -> Turn | None:
        """The question waiting for an answer, if any."""
        return next(
            (turn for turn in self.turns if turn.answer is None and not turn.skipped),
            None,
        )

    def missing_items(self) -> list[ChecklistItem]:
        """Checklist items that no answered question has covered yet."""
        covered = {turn.item for turn in self.turns if turn.answer is not None}
        return [item for item in CHECKLIST if item not in covered]

    @property
    def needs_round(self) -> bool:
        """True when every question so far is answered and the interview isn't over."""
        return not self.finished and self.current is None

    def round_request(self) -> AiRequest[RoundReply]:
        self.check_needs_round()
        room = min(MAX_QUESTIONS_PER_ROUND, self.limit - self.asked)
        task = (
            f"{fence('learner_basics', describe_basics(self.basics))}\n\n"
            f"{describe_checklist()}\n\n"
            f"{fence('learner_answers', self.describe_turns())}\n\n"
            f"Questions asked so far: {self.asked} of up to {self.limit}, "
            f"{self.topic_questions} of them topic questions. "
            f"This round may have at most {room} question{'s' if room != 1 else ''}. "
            f"{describe_missing(self.missing_items())}"
        )
        return AiRequest(
            with_ground_rules(ROUND_INSTRUCTIONS), task, RoundReply, Tier.STANDARD
        )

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
        if questions and not reply.done:
            self.turns.extend(Turn(q.item, q.question.strip()) for q in questions)
            return
        # The AI wants to finish. It may not while a checklist item has no answer, so the app
        # asks about those items itself, as long as the limit leaves room.
        missing = self.missing_items()[: min(room, MAX_QUESTIONS_PER_ROUND)]
        if missing:
            self.turns.extend(
                Turn(item, CHECKLIST[item].fallback_question) for item in missing
            )
            return
        self.finished = True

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
        self.check_limit()

    def skip(self) -> None:
        current = self.current
        if current is None:
            raise RuntimeError("There is no question waiting for an answer.")
        if current.item != "topic":
            raise ValueError("Only topic questions can be skipped.")
        current.skipped = True
        self.check_limit()

    def check_limit(self) -> None:
        if self.current is None and self.asked >= self.limit:
            self.finished = True  # the app enforces the limit, whatever the AI would do

    def summary_request(self) -> AiRequest[InterviewSummary]:
        task = (
            f"{fence('learner_basics', describe_basics(self.basics))}\n\n"
            f"{describe_checklist(lead_ins=True)}\n\n"
            f"{fence('learner_answers', self.describe_turns())}"
        )
        return AiRequest(
            with_ground_rules(SUMMARY_INSTRUCTIONS),
            task,
            InterviewSummary,
            Tier.STANDARD,
        )

    def review(self, summary: InterviewSummary) -> list[ReviewedFinding]:
        """One line per checklist item the AI covered, in checklist order, then the topic notes,
        each with its evidence kept only if it really appears in the learner's own words."""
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
        for note in summary.topic_notes:
            if not note.summary.strip():
                continue
            quote = note.evidence.strip()
            lines.append(
                ReviewedFinding(
                    item="topic",
                    summary=note.summary.strip(),
                    evidence=quote if is_quote_from(quote, own_words) else None,
                    lead_in=note.lead_in.strip() or TOPIC_LEAD_IN,
                )
            )
        return lines

    def describe_turns(self) -> str:
        if not self.turns:
            return "Interview so far: nothing asked yet."
        lines = ["Interview so far:"]
        for number, turn in enumerate(self.turns, start=1):
            lines.append(f"Q{number} [{turn.item}]: {turn.question}")
            shown = "(skipped)" if turn.skipped else turn.answer or "(not answered yet)"
            lines.append(f"A{number}: {shown}")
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
                SavedTurn(turn.item, turn.question, turn.answer)
                for turn in interview.turns
            ],
            findings=[
                SavedFinding(
                    finding.item,
                    finding.summary.strip(),
                    finding.evidence,
                    finding.lead_in,
                )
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


def describe_checklist(*, lead_ins: bool = False) -> str:
    lines = ["Checklist:"]
    for item, entry in CHECKLIST.items():
        lead = f' (lead-in: "{entry.lead_in}")' if lead_ins else ""
        lines.append(f"- {item}: {entry.meaning}{lead}")
    return "\n".join(lines)


def describe_missing(missing: list[ChecklistItem]) -> str:
    if not missing:
        return "Every checklist item has an answer."
    return f"Checklist items with no answer yet: {', '.join(missing)}."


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
