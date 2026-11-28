"""Saving and loading the learner's feedback on modules."""

import sqlite3
from dataclasses import dataclass
from typing import Literal

FeedbackKind = Literal["review", "regenerate"]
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


def add_feedback(
    connection: sqlite3.Connection, marathon_id: int, feedback: SavedFeedback
) -> None:
    with connection:
        connection.execute(
            "INSERT INTO module_feedback"
            " (marathon_id, module_position, kind, difficulty, time_taken, fit, note)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                marathon_id,
                feedback.module_position,
                feedback.kind,
                feedback.difficulty,
                feedback.time_taken,
                feedback.fit,
                feedback.note.strip(),
            ),
        )


def get_feedback(
    connection: sqlite3.Connection, marathon_id: int
) -> list[SavedFeedback]:
    """All of a marathon's feedback, oldest first."""
    return [
        SavedFeedback(*row)
        for row in connection.execute(
            "SELECT module_position, kind, difficulty, time_taken, fit, note"
            " FROM module_feedback WHERE marathon_id = ? ORDER BY id",
            (marathon_id,),
        )
    ]
