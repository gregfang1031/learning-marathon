import sqlite3
from datetime import date

from learning_marathon.storage.interviews import (
    SavedFinding,
    SavedInterview,
    SavedTurn,
    get_interview,
    save_interview,
)
from learning_marathon.storage.marathons import MarathonBasics, add_marathon

BASICS = MarathonBasics(
    topic="Chess",
    goal="Beat a friend at chess",
    hours_per_week=3,
    start_date=date(2026, 12, 1),
    end_date=date(2027, 1, 31),
)

INTERVIEW = SavedInterview(
    title="Chess to beat a friend",
    turns=[
        SavedTurn("starting_point", "How well do you play now?", "I know the rules"),
        SavedTurn("topic", "Online or over the board?", "Over the board"),
        SavedTurn("topic", "Which openings do you know?", None),  # skipped
    ],
    findings=[
        SavedFinding("starting_point", "You know the rules.", "I know the rules"),
        SavedFinding("finish_line", "You want to beat your friend.", None),
        SavedFinding(
            "topic", "play over the board", "Over the board", "At the board, you"
        ),
        SavedFinding("topic", "You want to learn one opening.", None),
    ],
)


def test_interview_saves_and_loads_back(connection: sqlite3.Connection) -> None:
    marathon_id = add_marathon(connection, BASICS)
    save_interview(connection, marathon_id, INTERVIEW)
    assert get_interview(connection, marathon_id) == INTERVIEW


def test_no_interview_yet_is_none(connection: sqlite3.Connection) -> None:
    marathon_id = add_marathon(connection, BASICS)
    assert get_interview(connection, marathon_id) is None
    assert get_interview(connection, 999) is None


def test_saving_again_replaces_the_interview(connection: sqlite3.Connection) -> None:
    marathon_id = add_marathon(connection, BASICS)
    save_interview(connection, marathon_id, INTERVIEW)
    shorter = SavedInterview(title="Chess", turns=INTERVIEW.turns[:1], findings=[])
    save_interview(connection, marathon_id, shorter)
    assert get_interview(connection, marathon_id) == shorter


def test_deleting_a_marathon_deletes_its_interview(
    connection: sqlite3.Connection,
) -> None:
    marathon_id = add_marathon(connection, BASICS)
    save_interview(connection, marathon_id, INTERVIEW)
    with connection:
        connection.execute("DELETE FROM marathons WHERE id = ?", (marathon_id,))
    for table in ("interview_turns", "interview_findings"):
        assert connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone() == (0,)
