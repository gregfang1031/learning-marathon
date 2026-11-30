"""Saving and loading a marathon's chat sessions and their messages."""

import sqlite3
from dataclasses import dataclass
from typing import Literal

Role = Literal["learner", "ai"]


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
class ChatMessage:
    role: Role
    text: str
    about: About = About()


@dataclass(frozen=True)
class ChatSession:
    id: int
    title: str  # "" until the AI names it
    summary: str  # "" until the first exchanges are folded into it
    folded: int  # how many of its exchanges the summary covers


def start_session(
    connection: sqlite3.Connection,
    marathon_id: int,
    message: ChatMessage,
    reply: ChatMessage,
    title: str = "",
) -> int:
    """Save a new session with its first message and reply, all at once, so no session is
    ever left without them. Returns its id."""
    with connection:
        cursor = connection.execute(
            "INSERT INTO chat_sessions (marathon_id, title) VALUES (?, ?)",
            (marathon_id, title.strip()),
        )
        assert cursor.lastrowid is not None
        insert_messages(connection, cursor.lastrowid, message, reply)
    return cursor.lastrowid


def list_sessions(
    connection: sqlite3.Connection, marathon_id: int
) -> list[ChatSession]:
    """A marathon's sessions, the one used last first."""
    return [
        ChatSession(*row)
        for row in connection.execute(
            "SELECT id, title, summary, folded FROM chat_sessions"
            " WHERE marathon_id = ? ORDER BY updated_at DESC, id DESC",
            (marathon_id,),
        )
    ]


def get_session(connection: sqlite3.Connection, session_id: int) -> ChatSession | None:
    row = connection.execute(
        "SELECT id, title, summary, folded FROM chat_sessions WHERE id = ?",
        (session_id,),
    ).fetchone()
    return ChatSession(*row) if row is not None else None


def rename_session(connection: sqlite3.Connection, session_id: int, title: str) -> None:
    with connection:
        connection.execute(
            "UPDATE chat_sessions SET title = ? WHERE id = ?",
            (title.strip(), session_id),
        )


def delete_session(connection: sqlite3.Connection, session_id: int) -> None:
    """Delete the session and every message in it."""
    with connection:
        connection.execute("DELETE FROM chat_sessions WHERE id = ?", (session_id,))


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
    connection.executemany(
        "INSERT INTO chat_messages"
        " (session_id, role, text, about_module, about_track, about_title)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        [
            (
                session_id,
                entry.role,
                entry.text,
                entry.about.module,
                entry.about.track,
                entry.about.title,
            )
            for entry in (message, reply)
        ],
    )


def get_messages(connection: sqlite3.Connection, session_id: int) -> list[ChatMessage]:
    """The session's messages, oldest first."""
    return [
        ChatMessage(role, text, About(module, track, title))
        for role, text, module, track, title in connection.execute(
            "SELECT role, text, about_module, about_track, about_title"
            " FROM chat_messages WHERE session_id = ? ORDER BY id",
            (session_id,),
        )
    ]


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
