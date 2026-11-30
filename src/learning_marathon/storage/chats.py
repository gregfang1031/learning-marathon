"""Saving and loading a marathon's chat sessions and their messages."""

import sqlite3
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from learning_marathon.storage.feedback import SavedFeedback, insert_feedback

Role = Literal["learner", "ai"]
ChatFileKind = Literal["photo", "pdf", "text"]


@dataclass(frozen=True)
class About:
    """What a message is about: a module (1-based), one of its tracks, or with neither the
    whole marathon. `title` is that part's title when the message was sent."""

    module: int | None = None
    track: int | None = None
    title: str = ""

    def __post_init__(self) -> None:
        if self.track is not None and self.module is None:
            raise ValueError("A track belongs to a module.")


@dataclass(frozen=True)
class ChatFile:
    """A file attached to a learner's message. `stored` is its copy's name in the
    attachments folder beside the database (see `store_file`)."""

    kind: ChatFileKind
    name: str
    stored: str


@dataclass(frozen=True)
class ChatMessage:
    role: Role
    text: str
    about: About = About()
    files: tuple[ChatFile, ...] = ()
    saved_as_feedback: bool = False
    id: int | None = field(default=None, compare=False)  # None until saved


@dataclass(frozen=True)
class ChatSession:
    id: int
    title: str  # "" until the AI names it
    summary: str  # "" until the first exchanges are folded into it
    folded: int  # how many of its exchanges the summary covers
    use_profile: bool = (
        True  # whether its replies read the learner's notes from Settings
    )


def start_session(
    connection: sqlite3.Connection,
    marathon_id: int,
    message: ChatMessage,
    reply: ChatMessage,
    title: str = "",
    use_profile: bool = True,
) -> int:
    """Save a new session with its first message and reply, all at once, so no session is
    ever left without them. Returns its id."""
    with connection:
        cursor = connection.execute(
            "INSERT INTO chat_sessions (marathon_id, title, use_profile) VALUES (?, ?, ?)",
            (marathon_id, title.strip(), int(use_profile)),
        )
        assert cursor.lastrowid is not None
        insert_messages(connection, cursor.lastrowid, message, reply)
    return cursor.lastrowid


def list_sessions(
    connection: sqlite3.Connection, marathon_id: int
) -> list[ChatSession]:
    """A marathon's sessions, the one used last first."""
    return [
        session_from(row)
        for row in connection.execute(
            "SELECT id, title, summary, folded, use_profile FROM chat_sessions"
            " WHERE marathon_id = ? ORDER BY updated_at DESC, id DESC",
            (marathon_id,),
        )
    ]


def session_from(row: tuple[int, str, str, int, int]) -> ChatSession:
    session_id, title, summary, folded, use_profile = row
    return ChatSession(session_id, title, summary, folded, bool(use_profile))


def get_session(connection: sqlite3.Connection, session_id: int) -> ChatSession | None:
    row = connection.execute(
        "SELECT id, title, summary, folded, use_profile FROM chat_sessions WHERE id = ?",
        (session_id,),
    ).fetchone()
    return session_from(row) if row is not None else None


def set_use_profile(
    connection: sqlite3.Connection, session_id: int, use_profile: bool
) -> None:
    with connection:
        connection.execute(
            "UPDATE chat_sessions SET use_profile = ? WHERE id = ?",
            (int(use_profile), session_id),
        )


def rename_session(connection: sqlite3.Connection, session_id: int, title: str) -> None:
    with connection:
        connection.execute(
            "UPDATE chat_sessions SET title = ? WHERE id = ?",
            (title.strip(), session_id),
        )


def delete_session(
    connection: sqlite3.Connection, session_id: int, folder: Path
) -> list[str]:
    """Delete the session, every message in it and its attached files' copies in
    `folder`. Returns the names of copies that couldn't be removed (say, one open in
    another program); the chat is gone either way."""
    stored = [
        name
        for (name,) in connection.execute(
            "SELECT stored FROM chat_files JOIN chat_messages"
            " ON chat_messages.id = chat_files.message_id WHERE session_id = ?",
            (session_id,),
        )
    ]
    with connection:
        connection.execute("DELETE FROM chat_sessions WHERE id = ?", (session_id,))
    return remove_stored(folder, stored)


def add_exchange(
    connection: sqlite3.Connection,
    session_id: int,
    message: ChatMessage,
    reply: ChatMessage,
    title: str = "",
) -> bool:
    """Save a message and its reply together, so a session never holds a message without
    its answer. A session not named yet takes `title`. Returns False if the session was
    deleted while the reply was written, so there was nowhere to save it."""
    with connection:
        updated = connection.execute(
            "UPDATE chat_sessions SET updated_at = CURRENT_TIMESTAMP,"
            " title = CASE WHEN title = '' THEN ? ELSE title END WHERE id = ?",
            (title.strip(), session_id),
        )
        if updated.rowcount == 0:
            return False
        insert_messages(connection, session_id, message, reply)
    return True


def insert_messages(
    connection: sqlite3.Connection,
    session_id: int,
    message: ChatMessage,
    reply: ChatMessage,
) -> None:
    for entry in (message, reply):
        cursor = connection.execute(
            "INSERT INTO chat_messages"
            " (session_id, role, text, about_module, about_track, about_title)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (
                session_id,
                entry.role,
                entry.text,
                entry.about.module,
                entry.about.track,
                entry.about.title,
            ),
        )
        connection.executemany(
            "INSERT INTO chat_files (message_id, position, kind, name, stored)"
            " VALUES (?, ?, ?, ?, ?)",
            [
                (cursor.lastrowid, place, file.kind, file.name, file.stored)
                for place, file in enumerate(entry.files, start=1)
            ],
        )


def get_messages(connection: sqlite3.Connection, session_id: int) -> list[ChatMessage]:
    """The session's messages, oldest first, with their files."""
    files: dict[int, list[ChatFile]] = {}
    for message_id, kind, name, stored in connection.execute(
        "SELECT message_id, kind, name, stored FROM chat_files"
        " JOIN chat_messages ON chat_messages.id = chat_files.message_id"
        " WHERE session_id = ? ORDER BY chat_files.position",
        (session_id,),
    ):
        files.setdefault(message_id, []).append(ChatFile(kind, name, stored))
    return [
        ChatMessage(
            role,
            text,
            About(module, track, title),
            tuple(files.get(message_id, [])),
            bool(saved),
            message_id,
        )
        for message_id, role, text, module, track, title, saved in connection.execute(
            "SELECT id, role, text, about_module, about_track, about_title,"
            " saved_as_feedback FROM chat_messages WHERE session_id = ? ORDER BY id",
            (session_id,),
        )
    ]


def save_chat_feedback(
    connection: sqlite3.Connection,
    marathon_id: int,
    message_id: int,
    feedback: SavedFeedback,
) -> bool:
    """Save a note from a reply as feedback and mark the reply saved, both or neither,
    so a retry can never save it twice. Returns False if the reply is gone or was saved
    already."""
    with connection:
        marked = connection.execute(
            "UPDATE chat_messages SET saved_as_feedback = 1"
            " WHERE id = ? AND role = 'ai' AND saved_as_feedback = 0",
            (message_id,),
        )
        if marked.rowcount != 1:
            return False
        insert_feedback(connection, marathon_id, feedback)
    return True


def store_file(folder: Path, name: str, data: bytes) -> str:
    """Keep a copy of a file the learner attached in `folder`, under a new name of its
    own (so two files called photo.png never clash), and return that name. The copy is
    written under a temporary name first, so a failed write leaves nothing half-made."""
    stored = f"{uuid.uuid4().hex}{Path(name).suffix.lower()}"
    folder.mkdir(parents=True, exist_ok=True)
    part = folder / f"{stored}.part"
    try:
        part.write_bytes(data)
        part.replace(folder / stored)
    except OSError:
        part.unlink(missing_ok=True)
        raise
    return stored


def remove_stored(folder: Path, stored: list[str]) -> list[str]:
    """Remove these copies, as far as possible. Returns the names that couldn't be."""
    left: list[str] = []
    for name in stored:
        try:
            (folder / name).unlink(missing_ok=True)
        except OSError:
            left.append(name)
    return left


def save_summary(
    connection: sqlite3.Connection,
    session_id: int,
    summary: str,
    folded: int,
    was_folded: int,
) -> bool:
    """Keep the session's new summary, which covers its first `folded` exchanges, if the
    session still has the summary it was written from (`was_folded` exchanges). Returns
    False when it doesn't, or is gone, and nothing is saved."""
    with connection:
        updated = connection.execute(
            "UPDATE chat_sessions SET summary = ?, folded = ?"
            " WHERE id = ? AND folded = ?",
            (summary.strip(), folded, session_id, was_folded),
        )
    return updated.rowcount == 1
