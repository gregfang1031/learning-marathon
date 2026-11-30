"""Saving and loading marathons."""

import sqlite3
from dataclasses import dataclass
from datetime import UTC, date, datetime


@dataclass(frozen=True)
class MarathonBasics:
    """What the user enters in the basics form before the interview."""

    topic: str
    goal: str
    hours_per_week: float
    start_date: date
    end_date: date
    preferred_media: str | None = None


@dataclass(frozen=True)
class Marathon:
    id: int
    basics: MarathonBasics
    created_at: datetime


def add_marathon(connection: sqlite3.Connection, basics: MarathonBasics) -> int:
    """Save a new marathon and return its id."""
    with connection:
        cursor = connection.execute(
            """
            INSERT INTO marathons
                (topic, goal, hours_per_week, start_date, end_date, preferred_media)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                basics.topic,
                basics.goal,
                basics.hours_per_week,
                basics.start_date.isoformat(),
                basics.end_date.isoformat(),
                basics.preferred_media,
            ),
        )
    marathon_id = cursor.lastrowid
    assert marathon_id is not None
    return marathon_id


def get_marathon(connection: sqlite3.Connection, marathon_id: int) -> Marathon | None:
    """Load one marathon, or return None if there is no marathon with that id."""
    row = connection.execute(
        """
        SELECT id, topic, goal, hours_per_week, start_date, end_date, preferred_media,
               created_at
        FROM marathons
        WHERE id = ?
        """,
        (marathon_id,),
    ).fetchone()
    if row is None:
        return None
    id_, topic, goal, hours, start, end, media, created = row
    basics = MarathonBasics(
        topic=topic,
        goal=goal,
        hours_per_week=hours,
        start_date=date.fromisoformat(start),
        end_date=date.fromisoformat(end),
        preferred_media=media,
    )
    # SQLite's CURRENT_TIMESTAMP is in UTC, written as "YYYY-MM-DD HH:MM:SS".
    created_at = datetime.fromisoformat(created).replace(tzinfo=UTC)
    return Marathon(id=id_, basics=basics, created_at=created_at)


def get_about_you(connection: sqlite3.Connection, marathon_id: int) -> str:
    """What the learner wrote about themselves for this marathon, "" if nothing."""
    row = connection.execute(
        "SELECT about_you FROM marathons WHERE id = ?", (marathon_id,)
    ).fetchone()
    return row[0] if row is not None else ""


def set_about_you(connection: sqlite3.Connection, marathon_id: int, text: str) -> None:
    with connection:
        connection.execute(
            "UPDATE marathons SET about_you = ? WHERE id = ?",
            (text.strip(), marathon_id),
        )


def list_marathon_ids(connection: sqlite3.Connection) -> list[int]:
    """Every marathon's id, the newest first."""
    return [
        row[0]
        for row in connection.execute("SELECT id FROM marathons ORDER BY id DESC")
    ]
