import sqlite3
from pathlib import Path

import pytest
from examples import BASICS

from learning_marathon.storage.chats import (
    About,
    ChatFile,
    ChatMessage,
    add_exchange,
    delete_session,
    get_messages,
    get_session,
    list_sessions,
    rename_session,
    save_chat_feedback,
    save_summary,
    set_use_profile,
    start_session,
    store_file,
)
from learning_marathon.storage.database import MIGRATIONS, migrate
from learning_marathon.storage.feedback import SavedFeedback, add_feedback, get_feedback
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
    delete_session(connection, session, Path("unused"))
    assert get_session(connection, session) is None
    assert connection.execute("SELECT COUNT(*) FROM chat_messages").fetchone() == (0,)


def test_a_deleted_sessions_id_is_never_given_to_a_new_one(
    connection: sqlite3.Connection,
) -> None:
    marathon = add_marathon(connection, BASICS)
    session = new_session(connection, marathon)
    delete_session(connection, session, Path("unused"))
    assert new_session(connection, marathon) != session


def test_a_reply_to_a_deleted_session_is_not_saved(
    connection: sqlite3.Connection,
) -> None:
    marathon = add_marathon(connection, BASICS)
    session = new_session(connection, marathon)
    delete_session(connection, session, Path("unused"))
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


def test_files_are_kept_with_their_message_and_go_when_the_chat_goes(
    connection: sqlite3.Connection, tmp_path: Path
) -> None:
    marathon = add_marathon(connection, BASICS)
    folder = tmp_path / "attachments"
    stored = store_file(folder, "Lake.PNG", b"png bytes")
    assert stored.endswith(".png") and stored != "Lake.PNG"
    assert (folder / stored).read_bytes() == b"png bytes"
    assert not list(folder.glob("*.part"))
    photo = ChatFile("photo", "Lake.PNG", stored)
    session = start_session(
        connection,
        marathon,
        ChatMessage("learner", "My lake", WHOLE, (photo,)),
        ChatMessage("ai", "Nice."),
    )
    message, reply = get_messages(connection, session)
    assert message.files == (photo,) and reply.files == ()
    assert delete_session(connection, session, folder) == []
    assert not (folder / stored).exists()


def test_a_copy_that_cannot_be_removed_is_named_and_the_chat_still_goes(
    connection: sqlite3.Connection, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    marathon = add_marathon(connection, BASICS)
    stored = store_file(tmp_path, "notes.pdf", b"%PDF-")
    session = start_session(
        connection,
        marathon,
        ChatMessage("learner", "Notes", WHOLE, (ChatFile("pdf", "notes.pdf", stored),)),
        ChatMessage("ai", "Read."),
    )

    def locked(self: Path, missing_ok: bool = False) -> None:
        raise PermissionError("in use")

    monkeypatch.setattr(Path, "unlink", locked)
    assert delete_session(connection, session, tmp_path) == [stored]
    assert list_sessions(connection, marathon) == []


def test_a_failed_copy_leaves_nothing_half_written(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def full_disk(self: Path, data: bytes) -> int:
        self.touch()
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(Path, "write_bytes", full_disk)
    with pytest.raises(OSError, match="No space"):
        store_file(tmp_path, "lake.png", b"png")
    assert list(tmp_path.iterdir()) == []


def test_a_note_from_a_reply_is_saved_once_and_marks_the_reply(
    connection: sqlite3.Connection,
) -> None:
    marathon = add_marathon(connection, BASICS)
    session = new_session(connection, marathon)
    message, reply = get_messages(connection, session)
    assert not reply.saved_as_feedback and reply.id is not None
    note = SavedFeedback(1, "chat", note="Wet more")
    assert save_chat_feedback(connection, marathon, reply.id, note)
    assert get_messages(connection, session)[1].saved_as_feedback
    assert not save_chat_feedback(connection, marathon, reply.id, note)  # once only
    assert message.id is not None
    assert not save_chat_feedback(
        connection, marathon, message.id, note
    )  # not the learner's
    assert get_feedback(connection, marathon) == [note]


def test_feedback_from_before_chats_survives_the_upgrade_and_chat_notes_fit() -> None:
    connection = sqlite3.connect(":memory:", autocommit=True)
    connection.execute("PRAGMA foreign_keys = ON")
    connection.autocommit = False
    for number, script in enumerate(MIGRATIONS[:10], start=1):
        with connection:
            connection.executescript(script)
            connection.execute(f"PRAGMA user_version = {number}")
    marathon = add_marathon(connection, BASICS)
    with connection:  # a row as that version of the app saved it
        connection.execute(
            "INSERT INTO module_feedback (marathon_id, module_position, kind, difficulty)"
            " VALUES (?, 1, 'review', 'too_hard')",
            (marathon,),
        )
    migrate(connection)
    add_feedback(connection, marathon, SavedFeedback(2, "chat", note="Edges bleed"))
    assert get_feedback(connection, marathon) == [
        SavedFeedback(1, "review", "too_hard"),
        SavedFeedback(2, "chat", note="Edges bleed"),
    ]
    connection.close()


def test_a_chat_keeps_whether_it_uses_the_profile(
    connection: sqlite3.Connection,
) -> None:
    marathon = add_marathon(connection, BASICS)
    on = new_session(connection, marathon)
    off = start_session(connection, marathon, *exchange("x"), use_profile=False)
    saved_on, saved_off = get_session(connection, on), get_session(connection, off)
    assert saved_on is not None and saved_on.use_profile
    assert saved_off is not None and not saved_off.use_profile
    set_use_profile(connection, off, True)
    again = get_session(connection, off)
    assert again is not None and again.use_profile
