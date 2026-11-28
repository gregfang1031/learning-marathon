import sqlite3

import pytest
from examples import BASICS

from learning_marathon.storage.feedback import SavedFeedback, add_feedback, get_feedback
from learning_marathon.storage.marathons import add_marathon


def test_feedback_is_kept_in_order(connection: sqlite3.Connection) -> None:
    marathon_id = add_marathon(connection, BASICS)
    review = SavedFeedback(1, "review", "too_hard", "more", "liked", " Slow down ")
    advice = SavedFeedback(1, "regenerate", note="More painting")
    add_feedback(connection, marathon_id, review)
    add_feedback(connection, marathon_id, advice)
    assert get_feedback(connection, marathon_id) == [
        SavedFeedback(1, "review", "too_hard", "more", "liked", "Slow down"),
        advice,
    ]


def test_only_known_answers_are_stored(connection: sqlite3.Connection) -> None:
    marathon_id = add_marathon(connection, BASICS)
    with pytest.raises(sqlite3.IntegrityError):
        add_feedback(connection, marathon_id, SavedFeedback(1, "review", "awful"))  # type: ignore[arg-type]


def test_deleting_a_marathon_deletes_its_feedback(
    connection: sqlite3.Connection,
) -> None:
    marathon_id = add_marathon(connection, BASICS)
    add_feedback(connection, marathon_id, SavedFeedback(1, "review", note="Fine"))
    with connection:
        connection.execute("DELETE FROM marathons WHERE id = ?", (marathon_id,))
    assert get_feedback(connection, marathon_id) == []
