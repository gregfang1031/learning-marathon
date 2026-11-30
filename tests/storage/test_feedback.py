import sqlite3

import pytest
from examples import BASICS

from learning_marathon.storage.database import MIGRATIONS, migrate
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


def test_the_checks_list_of_fixes_is_kept_apart_from_the_learners_words(
    connection: sqlite3.Connection,
) -> None:
    marathon_id = add_marathon(connection, BASICS)
    fixes = SavedFeedback(1, "regenerate", note="- Paid link", from_check=True)
    add_feedback(connection, marathon_id, fixes)
    add_feedback(connection, marathon_id, SavedFeedback(1, "regenerate", note="Mine"))
    assert [f.from_check for f in get_feedback(connection, marathon_id)] == [
        True,
        False,
    ]


def test_lists_the_check_wrote_before_the_upgrade_are_marked_the_checks() -> None:
    connection = sqlite3.connect(":memory:", autocommit=True)
    connection.execute("PRAGMA foreign_keys = ON")
    connection.autocommit = False
    for number, script in enumerate(MIGRATIONS[:13], start=1):
        with connection:
            connection.executescript(script)
            connection.execute(f"PRAGMA user_version = {number}")
    marathon_id = add_marathon(connection, BASICS)
    notes = [
        "The check found these problems; fix each one:\n- Paid link",  # automatic
        "The check found these issues; fix each one:\n- Gone page",  # the button
        "More painting",  # the learner's own words
    ]
    with connection:  # rows as that version of the app saved them
        for note in notes:
            connection.execute(
                "INSERT INTO module_feedback (marathon_id, module_position, kind, note)"
                " VALUES (?, 1, 'regenerate', ?)",
                (marathon_id, note),
            )
    migrate(connection)
    saved = get_feedback(connection, marathon_id)
    assert [(f.note, f.from_check) for f in saved] == [
        (notes[0], True),
        (notes[1], True),
        (notes[2], False),
    ]
    connection.close()
