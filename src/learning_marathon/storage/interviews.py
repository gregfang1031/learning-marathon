"""Saving and loading a marathon's interview: its questions and answers, and the reviewed
summary the learner approved."""

import sqlite3
from dataclasses import dataclass


@dataclass(frozen=True)
class SavedTurn:
    item: str
    question: str
    answer: str


@dataclass(frozen=True)
class SavedFinding:
    item: str
    summary: str
    evidence: str | None  # None when no quote from the learner's own words backs it


@dataclass(frozen=True)
class SavedInterview:
    title: str
    turns: list[SavedTurn]
    findings: list[SavedFinding]


def save_interview(
    connection: sqlite3.Connection, marathon_id: int, interview: SavedInterview
) -> None:
    """Save the whole interview at once, replacing any earlier one for this marathon."""
    with connection:
        connection.execute(
            "UPDATE marathons SET title = ? WHERE id = ?",
            (interview.title, marathon_id),
        )
        connection.execute(
            "DELETE FROM interview_turns WHERE marathon_id = ?", (marathon_id,)
        )
        connection.execute(
            "DELETE FROM interview_findings WHERE marathon_id = ?", (marathon_id,)
        )
        connection.executemany(
            "INSERT INTO interview_turns (marathon_id, position, item, question, answer)"
            " VALUES (?, ?, ?, ?, ?)",
            [
                (marathon_id, position, turn.item, turn.question, turn.answer)
                for position, turn in enumerate(interview.turns, start=1)
            ],
        )
        connection.executemany(
            "INSERT INTO interview_findings (marathon_id, item, summary, evidence)"
            " VALUES (?, ?, ?, ?)",
            [
                (marathon_id, finding.item, finding.summary, finding.evidence)
                for finding in interview.findings
            ],
        )


def get_interview(
    connection: sqlite3.Connection, marathon_id: int
) -> SavedInterview | None:
    """Load a marathon's interview, or None if it has none yet."""
    row = connection.execute(
        "SELECT title FROM marathons WHERE id = ?", (marathon_id,)
    ).fetchone()
    if row is None or row[0] is None:
        return None
    turns = [
        SavedTurn(*values)
        for values in connection.execute(
            "SELECT item, question, answer FROM interview_turns"
            " WHERE marathon_id = ? ORDER BY position",
            (marathon_id,),
        )
    ]
    findings = [
        SavedFinding(*values)
        for values in connection.execute(
            "SELECT item, summary, evidence FROM interview_findings"
            " WHERE marathon_id = ? ORDER BY id",
            (marathon_id,),
        )
    ]
    return SavedInterview(title=row[0], turns=turns, findings=findings)
