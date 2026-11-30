"""Saving and loading the learner's feedback on modules."""

import sqlite3
from dataclasses import dataclass
from typing import Literal

# review: the module form; regenerate: advice for writing it again; chat: a note the
# learner saved from a chat reply, in words they edited. A regenerate row with from_check
# is the check's list of fixes, which the learner sent (and may have edited).
FeedbackKind = Literal["review", "regenerate", "chat"]
Difficulty = Literal["too_easy", "about_right", "too_hard"]
TimeTaken = Literal["less", "about", "more"]
Fit = Literal["liked", "ok", "not_for_me"]


@dataclass(frozen=True)
class SavedFeedback:
    module_position: int
    kind: FeedbackKind
    difficulty: Difficulty | None = None
    time_taken: TimeTaken | None = None
    fit: Fit | None = None
    note: str = ""
    from_check: bool = False


def add_feedback(
    connection: sqlite3.Connection, marathon_id: int, feedback: SavedFeedback
) -> None:
    with connection:
        insert_feedback(connection, marathon_id, feedback)


def insert_feedback(
    connection: sqlite3.Connection, marathon_id: int, feedback: SavedFeedback
) -> None:
    """Add the row inside a transaction the caller holds."""
    connection.execute(
        "INSERT INTO module_feedback"
        " (marathon_id, module_position, kind, difficulty, time_taken, fit, note,"
        " from_check) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            marathon_id,
            feedback.module_position,
            feedback.kind,
            feedback.difficulty,
            feedback.time_taken,
            feedback.fit,
            feedback.note.strip(),
            int(feedback.from_check),
        ),
    )


def get_feedback(
    connection: sqlite3.Connection, marathon_id: int
) -> list[SavedFeedback]:
    """All of a marathon's feedback, oldest first."""
    return [
        SavedFeedback(*row[:6], from_check=bool(row[6]))
        for row in connection.execute(
            "SELECT module_position, kind, difficulty, time_taken, fit, note, from_check"
            " FROM module_feedback WHERE marathon_id = ? ORDER BY id",
            (marathon_id,),
        )
    ]
