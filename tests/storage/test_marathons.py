import sqlite3
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta

import pytest

from learning_marathon.storage.marathons import (
    MarathonBasics,
    add_marathon,
    get_about_you,
    get_marathon,
    set_about_you,
)

BASICS = MarathonBasics(
    topic="Watercolor painting",
    goal="Paint a landscape to hang at home",
    hours_per_week=2.5,
    start_date=date(2026, 12, 1),
    end_date=date(2027, 2, 28),
    preferred_media="videos, short articles",
)


def test_saved_marathon_loads_back_the_same(connection: sqlite3.Connection) -> None:
    marathon_id = add_marathon(connection, BASICS)
    marathon = get_marathon(connection, marathon_id)

    assert marathon is not None
    assert marathon.id == marathon_id
    assert marathon.basics == BASICS
    assert datetime.now(UTC) - marathon.created_at < timedelta(minutes=1)


def test_preferred_media_is_optional(connection: sqlite3.Connection) -> None:
    basics = replace(BASICS, preferred_media=None)
    marathon = get_marathon(connection, add_marathon(connection, basics))
    assert marathon is not None
    assert marathon.basics.preferred_media is None


def test_missing_marathon_is_none(connection: sqlite3.Connection) -> None:
    assert get_marathon(connection, 999) is None


@pytest.mark.parametrize(
    "bad_basics",
    [
        replace(BASICS, topic=""),
        replace(BASICS, goal=""),
        replace(BASICS, hours_per_week=0),
        replace(BASICS, end_date=date(2026, 11, 30)),
    ],
    ids=["empty topic", "empty goal", "zero hours", "end before start"],
)
def test_database_refuses_invalid_basics(
    connection: sqlite3.Connection, bad_basics: MarathonBasics
) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        add_marathon(connection, bad_basics)
    assert connection.execute("SELECT COUNT(*) FROM marathons").fetchone() == (0,)


def test_a_marathons_own_note_about_the_learner_is_kept(
    connection: sqlite3.Connection,
) -> None:
    marathon_id = add_marathon(connection, BASICS)
    assert get_about_you(connection, marathon_id) == ""
    set_about_you(connection, marathon_id, "  Weekends only.  ")
    assert get_about_you(connection, marathon_id) == "Weekends only."
