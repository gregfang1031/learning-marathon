"""An invented example learner and small builders shared by the interview tests."""

from datetime import date

from learning_marathon.core.interview import PlannedQuestion, QuestionTarget, RoundReply
from learning_marathon.storage.marathons import MarathonBasics

BASICS = MarathonBasics(
    topic="Watercolor painting",
    goal="Paint a landscape to hang at home",
    hours_per_week=2.5,
    start_date=date(2026, 12, 1),
    end_date=date(2027, 2, 28),
    preferred_media="videos",
)


def ask(*items: QuestionTarget, done: bool = False) -> RoundReply:
    """A round reply asking one question per item."""
    return RoundReply(
        done=done,
        questions=[
            PlannedQuestion(item=item, question=f"About {item}?") for item in items
        ],
    )
