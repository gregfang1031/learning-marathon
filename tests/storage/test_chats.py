import sqlite3

import pytest
from examples import BASICS

from learning_marathon.storage.chats import (
    About,
    ChatMessage,
    add_exchange,
    delete_session,
    get_messages,
    get_session,
    list_sessions,
    rename_session,
    save_summary,
    start_session,
)
from learning_marathon.storage.marathons import add_marathon

WHOLE = About()


def exchange(text: str, about: About = WHOLE) -> tuple[ChatMessage, ChatMessage]:
    return ChatMessage("learner", text, about), ChatMessage("ai", f"Re: {text}", about)


def new_session(connection: sqlite3.Connection, marathon: int, title: str = "") -> int:
    return start_session(connection, marathon, *exchange("first"), title=title)


def test_a_new_session_holds_its_first_exchange_and_name(
    connection: sqlite3.Connection,
) -> None:
    marathon = add_marathon(connection, BASICS)
    about = About(2, 3, "Wet-on-wet skies")
    session = start_session(
        connection, marathon, *exchange("Why blooms?", about), title=" Blooms "
    )
    saved = get_session(connection, session)
    assert saved is not None
    assert (saved.title, saved.summary, saved.folded) == ("Blooms", "", 0)
    assert get_messages(connection, session) == [
        ChatMessage("learner", "Why blooms?", about),
        ChatMessage("ai", "Re: Why blooms?", about),
    ]


def test_a_session_that_fails_to_save_leaves_nothing_behind(
    connection: sqlite3.Connection,
) -> None:
    marathon = add_marathon(connection, BASICS)
    with pytest.raises(sqlite3.IntegrityError):
        start_session(
            connection, marathon, ChatMessage("learner", "Hi"), ChatMessage("ai", "")
        )
    assert list_sessions(connection, marathon) == []


def test_a_session_not_named_yet_takes_the_next_name_and_keeps_it(
    connection: sqlite3.Connection,
) -> None:
    marathon = add_marathon(connection, BASICS)
    session = new_session(connection, marathon)
    add_exchange(connection, session, *exchange("one"), title="Paper questions")
    add_exchange(connection, session, *exchange("two"), title="Something else")
    saved = get_session(connection, session)
    assert saved is not None and saved.title == "Paper questions"


def test_a_renamed_session_keeps_its_name(connection: sqlite3.Connection) -> None:
    marathon = add_marathon(connection, BASICS)
    session = new_session(connection, marathon, "AI name")
    rename_session(connection, session, "  My brushes  ")
    add_exchange(connection, session, *exchange("one"), title="Other name")
    saved = get_session(connection, session)
    assert saved is not None and saved.title == "My brushes"


def test_sessions_list_the_one_used_last_first(connection: sqlite3.Connection) -> None:
    marathon = add_marathon(connection, BASICS)
    other = add_marathon(connection, BASICS)
    first = new_session(connection, marathon)
    second = new_session(connection, marathon)
    new_session(connection, other)
    # Both in the same second: the newer session comes first.
    assert [s.id for s in list_sessions(connection, marathon)] == [second, first]
    connection.execute(
        "UPDATE chat_sessions SET updated_at = '2099-01-01 00:00:00' WHERE id = ?",
        (first,),
    )
    assert [s.id for s in list_sessions(connection, marathon)] == [first, second]


def test_deleting_a_session_deletes_its_messages(
    connection: sqlite3.Connection,
) -> None:
    marathon = add_marathon(connection, BASICS)
    session = new_session(connection, marathon)
    delete_session(connection, session)
    assert get_session(connection, session) is None
    assert connection.execute("SELECT COUNT(*) FROM chat_messages").fetchone() == (0,)


def test_a_deleted_sessions_id_is_never_given_to_a_new_one(
    connection: sqlite3.Connection,
) -> None:
    marathon = add_marathon(connection, BASICS)
    session = new_session(connection, marathon)
    delete_session(connection, session)
    assert new_session(connection, marathon) != session


def test_a_reply_to_a_deleted_session_is_not_saved(
    connection: sqlite3.Connection,
) -> None:
    marathon = add_marathon(connection, BASICS)
    session = new_session(connection, marathon)
    delete_session(connection, session)
    assert not add_exchange(connection, session, *exchange("late"))
    assert connection.execute("SELECT COUNT(*) FROM chat_messages").fetchone() == (0,)


def test_the_summary_records_how_many_exchanges_it_covers(
    connection: sqlite3.Connection,
) -> None:
    marathon = add_marathon(connection, BASICS)
    session = new_session(connection, marathon)
    assert save_summary(connection, session, " They asked about paper. ", 5, 0)
    saved = get_session(connection, session)
    assert saved is not None and (saved.summary, saved.folded) == (
        "They asked about paper.",
        5,
    )


def test_a_summary_written_from_an_older_state_is_not_saved(
    connection: sqlite3.Connection,
) -> None:
    marathon = add_marathon(connection, BASICS)
    session = new_session(connection, marathon)
    assert save_summary(connection, session, "First fold.", 5, 0)
    assert not save_summary(connection, session, "Stale fold.", 5, 0)
    saved = get_session(connection, session)
    assert saved is not None and saved.summary == "First fold."


def test_a_track_must_belong_to_a_module() -> None:
    with pytest.raises(ValueError, match="belongs to a module"):
        About(track=1)


def test_the_database_refuses_an_empty_message(connection: sqlite3.Connection) -> None:
    marathon = add_marathon(connection, BASICS)
    session = new_session(connection, marathon)
    with pytest.raises(sqlite3.IntegrityError):
        add_exchange(
            connection, session, ChatMessage("learner", ""), ChatMessage("ai", "x")
        )
