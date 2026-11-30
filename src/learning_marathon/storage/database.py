"""Opening the SQLite database and upgrading its schema."""

import sqlite3
from pathlib import Path

# Each entry upgrades the schema by one version: MIGRATIONS[0] takes an empty
# database to version 1, MIGRATIONS[1] takes version 1 to version 2, and so on.
# A migration that has shipped is never edited; a change gets a new migration.
MIGRATIONS: list[str] = [
    """
    CREATE TABLE marathons (
        id INTEGER PRIMARY KEY,
        topic TEXT NOT NULL CHECK (topic <> ''),
        goal TEXT NOT NULL CHECK (goal <> ''),
        hours_per_week REAL NOT NULL CHECK (hours_per_week > 0),
        start_date TEXT NOT NULL CHECK (date(start_date) IS start_date),
        end_date TEXT NOT NULL CHECK (date(end_date) IS end_date AND end_date >= start_date),
        preferred_media TEXT,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    ) STRICT;
    """,
    # 2: the interview. Its questions and answers, the reviewed summary, and the title.
    """
    ALTER TABLE marathons ADD COLUMN title TEXT;
    CREATE TABLE interview_turns (
        id INTEGER PRIMARY KEY,
        marathon_id INTEGER NOT NULL REFERENCES marathons (id) ON DELETE CASCADE,
        position INTEGER NOT NULL CHECK (position > 0),
        item TEXT NOT NULL,
        question TEXT NOT NULL CHECK (question <> ''),
        answer TEXT CHECK (answer IS NULL OR answer <> ''),  -- NULL: skipped
        UNIQUE (marathon_id, position)
    ) STRICT;
    CREATE TABLE interview_findings (
        id INTEGER PRIMARY KEY,
        marathon_id INTEGER NOT NULL REFERENCES marathons (id) ON DELETE CASCADE,
        position INTEGER NOT NULL CHECK (position > 0),
        item TEXT NOT NULL,
        summary TEXT NOT NULL CHECK (summary <> ''),
        evidence TEXT,
        lead_in TEXT,  -- the AI's own lead-in, for topic parts
        UNIQUE (marathon_id, position)
    ) STRICT;
    """,
    # 3: the plan. Its overview, the outline of every module, and the tracks and sources of
    # the modules written in full so far. Weeks aren't stored: the app works them out.
    """
    ALTER TABLE marathons ADD COLUMN plan_overview TEXT;
    CREATE TABLE plan_modules (
        id INTEGER PRIMARY KEY,
        marathon_id INTEGER NOT NULL REFERENCES marathons (id) ON DELETE CASCADE,
        position INTEGER NOT NULL CHECK (position > 0),
        title TEXT NOT NULL CHECK (title <> ''),
        focus TEXT NOT NULL,
        builds_on TEXT NOT NULL,
        outcome TEXT NOT NULL,
        minutes INTEGER NOT NULL CHECK (minutes > 0),
        UNIQUE (marathon_id, position)
    ) STRICT;
    CREATE TABLE plan_tracks (
        id INTEGER PRIMARY KEY,
        module_id INTEGER NOT NULL REFERENCES plan_modules (id) ON DELETE CASCADE,
        position INTEGER NOT NULL CHECK (position > 0),
        title TEXT NOT NULL CHECK (title <> ''),
        instructions TEXT NOT NULL,
        minutes INTEGER NOT NULL CHECK (minutes > 0),
        UNIQUE (module_id, position)
    ) STRICT;
    CREATE TABLE track_sources (
        id INTEGER PRIMARY KEY,
        track_id INTEGER NOT NULL REFERENCES plan_tracks (id) ON DELETE CASCADE,
        position INTEGER NOT NULL CHECK (position > 0),
        title TEXT NOT NULL,
        url TEXT NOT NULL CHECK (url LIKE 'http://%' OR url LIKE 'https://%'),
        kind TEXT NOT NULL,
        why TEXT NOT NULL,
        UNIQUE (track_id, position)
    ) STRICT;
    """,
    # 4: each track holds some knowledge and a list of steps, in place of one block of
    # instructions. Each module counts the links left out because no search returned them,
    # and notes whether its search results couldn't be read at all.
    """
    ALTER TABLE plan_modules ADD COLUMN dropped_sources INTEGER NOT NULL DEFAULT 0
        CHECK (dropped_sources >= 0);
    ALTER TABLE plan_modules ADD COLUMN results_unreadable INTEGER NOT NULL DEFAULT 0
        CHECK (results_unreadable IN (0, 1));
    ALTER TABLE plan_tracks ADD COLUMN knowledge TEXT NOT NULL DEFAULT '';
    CREATE TABLE track_steps (
        id INTEGER PRIMARY KEY,
        track_id INTEGER NOT NULL REFERENCES plan_tracks (id) ON DELETE CASCADE,
        position INTEGER NOT NULL CHECK (position > 0),
        text TEXT NOT NULL CHECK (text <> ''),
        UNIQUE (track_id, position)
    ) STRICT;
    -- A track saved before this keeps its instructions, as its one step.
    INSERT INTO track_steps (track_id, position, text)
        SELECT id, 1, instructions FROM plan_tracks WHERE instructions <> '';
    ALTER TABLE plan_tracks DROP COLUMN instructions;
    """,
    # 5: the learner ticks a track off when they finish it, or skips it.
    """
    ALTER TABLE plan_tracks ADD COLUMN state TEXT NOT NULL DEFAULT 'open'
        CHECK (state IN ('open', 'done', 'skipped'));
    """,
    # 6: the learner's feedback on each module, and their advice when they ask for a module
    # to be written again. Tied to the module's number, not its tracks, so it outlives a
    # rewrite; every entry is kept.
    """
    CREATE TABLE module_feedback (
        id INTEGER PRIMARY KEY,
        marathon_id INTEGER NOT NULL REFERENCES marathons (id) ON DELETE CASCADE,
        module_position INTEGER NOT NULL CHECK (module_position > 0),
        kind TEXT NOT NULL CHECK (kind IN ('review', 'regenerate')),
        difficulty TEXT CHECK (difficulty IN ('too_easy', 'about_right', 'too_hard')),
        time_taken TEXT CHECK (time_taken IN ('less', 'about', 'more')),
        fit TEXT CHECK (fit IN ('liked', 'ok', 'not_for_me')),
        note TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    ) STRICT;
    """,
    # 7: a few words on what each source costs and takes beyond a web browser. Sources
    # saved before this have none, which is shown as nothing rather than guessed.
    """
    ALTER TABLE track_sources ADD COLUMN needs TEXT NOT NULL DEFAULT '';
    """,
    # 8: the sites one marathon leaves out of its links. The sites every marathon leaves out
    # are an app setting instead.
    """
    CREATE TABLE avoided_sites (
        id INTEGER PRIMARY KEY,
        marathon_id INTEGER NOT NULL REFERENCES marathons (id) ON DELETE CASCADE,
        site TEXT NOT NULL CHECK (site <> ''),
        UNIQUE (marathon_id, site)
    ) STRICT;
    """,
    # 9: checks. A checked track's badge (its worst finding) and findings, and a module's
    # learnability check with the gaps it found. Deleting a track or a module deletes them.
    """
    CREATE TABLE track_checks (
        track_id INTEGER PRIMARY KEY REFERENCES plan_tracks (id) ON DELETE CASCADE,
        outcome TEXT NOT NULL CHECK (outcome IN ('verified', 'unverified', 'problem')),
        checked_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    ) STRICT;
    CREATE TABLE check_findings (
        id INTEGER PRIMARY KEY,
        track_id INTEGER NOT NULL REFERENCES track_checks (track_id) ON DELETE CASCADE,
        position INTEGER NOT NULL CHECK (position > 0),
        about TEXT NOT NULL CHECK (about IN ('knowledge', 'link')),
        url TEXT NOT NULL DEFAULT '',
        outcome TEXT NOT NULL CHECK (outcome IN ('verified', 'unverified', 'problem')),
        note TEXT NOT NULL CHECK (note <> ''),
        UNIQUE (track_id, position)
    ) STRICT;
    CREATE TABLE module_checks (
        module_id INTEGER PRIMARY KEY REFERENCES plan_modules (id) ON DELETE CASCADE,
        outcome TEXT NOT NULL CHECK (outcome IN ('verified', 'unverified', 'problem')),
        note TEXT NOT NULL,
        checked_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    ) STRICT;
    CREATE TABLE module_gaps (
        id INTEGER PRIMARY KEY,
        module_id INTEGER NOT NULL REFERENCES module_checks (module_id) ON DELETE CASCADE,
        position INTEGER NOT NULL CHECK (position > 0),
        text TEXT NOT NULL CHECK (text <> ''),
        UNIQUE (module_id, position)
    ) STRICT;
    """,
    # 10: chats. A marathon's chat sessions, each with its AI-written name and summary, and
    # their messages, the learner's and the AI's in turn. `folded` counts the exchanges (a
    # message and its reply) the summary covers. A message keeps what it was about: a
    # module, one of its tracks, or (both NULL) the whole marathon, with that part's title
    # as it was then, since a module can be written again.
    """
    CREATE TABLE chat_sessions (
        -- AUTOINCREMENT: a deleted chat's id is never given to a new one, so a summary
        -- still being written for it can't land in another chat.
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        marathon_id INTEGER NOT NULL REFERENCES marathons (id) ON DELETE CASCADE,
        title TEXT NOT NULL DEFAULT '',
        summary TEXT NOT NULL DEFAULT '',
        folded INTEGER NOT NULL DEFAULT 0 CHECK (folded >= 0),
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    ) STRICT;
    CREATE TABLE chat_messages (
        id INTEGER PRIMARY KEY,
        session_id INTEGER NOT NULL REFERENCES chat_sessions (id) ON DELETE CASCADE,
        role TEXT NOT NULL CHECK (role IN ('learner', 'ai')),
        text TEXT NOT NULL CHECK (text <> ''),
        about_module INTEGER CHECK (about_module IS NULL OR about_module > 0),
        about_track INTEGER CHECK (about_track IS NULL OR about_track > 0),
        about_title TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        CHECK (about_track IS NULL OR about_module IS NOT NULL)
    ) STRICT;
    """,
    # 11: files attached to chat messages, kept as copies in the attachments folder beside
    # the database (`stored` is the copy's file name there); whether a reply was saved as
    # feedback; and feedback saved from the chat, a third kind. SQLite can't change a
    # CHECK, so module_feedback is copied into a new table with the wider one.
    """
    CREATE TABLE chat_files (
        id INTEGER PRIMARY KEY,
        message_id INTEGER NOT NULL REFERENCES chat_messages (id) ON DELETE CASCADE,
        position INTEGER NOT NULL CHECK (position > 0),
        kind TEXT NOT NULL CHECK (kind IN ('photo', 'pdf', 'text')),
        name TEXT NOT NULL CHECK (name <> ''),
        stored TEXT NOT NULL CHECK (stored <> ''),
        UNIQUE (message_id, position)
    ) STRICT;
    ALTER TABLE chat_messages ADD COLUMN saved_as_feedback INTEGER NOT NULL DEFAULT 0
        CHECK (saved_as_feedback IN (0, 1));
    CREATE TABLE module_feedback_new (
        id INTEGER PRIMARY KEY,
        marathon_id INTEGER NOT NULL REFERENCES marathons (id) ON DELETE CASCADE,
        module_position INTEGER NOT NULL CHECK (module_position > 0),
        kind TEXT NOT NULL CHECK (kind IN ('review', 'regenerate', 'chat')),
        difficulty TEXT CHECK (difficulty IN ('too_easy', 'about_right', 'too_hard')),
        time_taken TEXT CHECK (time_taken IN ('less', 'about', 'more')),
        fit TEXT CHECK (fit IN ('liked', 'ok', 'not_for_me')),
        note TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    ) STRICT;
    INSERT INTO module_feedback_new SELECT * FROM module_feedback;
    DROP TABLE module_feedback;
    ALTER TABLE module_feedback_new RENAME TO module_feedback;
    """,
    # 12: what the learner writes about themselves for one marathon, in its Settings (their
    # notes for every marathon are an app setting), and whether a chat reads both.
    """
    ALTER TABLE marathons ADD COLUMN about_you TEXT NOT NULL DEFAULT '';
    ALTER TABLE chat_sessions ADD COLUMN use_profile INTEGER NOT NULL DEFAULT 1
        CHECK (use_profile IN (0, 1));
    """,
    # 13: how many findings of a check's list a module was written again from, and not
    # checked since; 0 when it wasn't (ADR-0011, ADR-0012).
    """
    ALTER TABLE plan_modules ADD COLUMN revised_from_check INTEGER NOT NULL DEFAULT 0
        CHECK (revised_from_check >= 0);
    """,
    # 14: whether advice for writing a module again was the check's list of fixes, sent by
    # the learner, rather than their own words (ADR-0012). Lists saved before this, by the
    # automatic rewrite or by Write again with these fixes, are known by how they start.
    """
    ALTER TABLE module_feedback ADD COLUMN from_check INTEGER NOT NULL DEFAULT 0
        CHECK (from_check IN (0, 1));
    UPDATE module_feedback SET from_check = 1
        WHERE kind = 'regenerate'
        AND (note LIKE 'The check found these problems;%'
            OR note LIKE 'The check found these issues;%');
    """,
]


class NewerDatabaseError(Exception):
    """The database was upgraded by a newer version of the app than this one."""


def open_database(path: Path | str) -> sqlite3.Connection:
    """Open the database at `path`, creating it if needed, and upgrade its schema.

    Pass ":memory:" for a database that lives only in memory, as tests do.
    """
    connection = sqlite3.connect(path, autocommit=True)
    # SQLite checks foreign keys only when asked, once per connection, and only
    # outside a transaction, so this runs before transactions are switched on.
    connection.execute("PRAGMA foreign_keys = ON")
    # From here on every change happens inside a transaction: `with connection:`
    # commits it if the block succeeds and rolls it back if the block fails.
    connection.autocommit = False
    try:
        migrate(connection)
    except Exception:
        connection.close()
        raise
    return connection


def schema_version(connection: sqlite3.Connection) -> int:
    return connection.execute("PRAGMA user_version").fetchone()[0]


def migrate(connection: sqlite3.Connection) -> None:
    """Run every migration the database has not had yet, each in its own transaction."""
    version = schema_version(connection)
    if version > len(MIGRATIONS):
        raise NewerDatabaseError(
            f"The database is at schema version {version}, but this version of the app "
            f"only knows up to {len(MIGRATIONS)}."
        )
    for number, script in enumerate(MIGRATIONS[version:], start=version + 1):
        with connection:
            connection.executescript(script)
            # The version is saved in the same transaction as the migration, so a
            # failed migration leaves both the data and the version as they were.
            connection.execute(f"PRAGMA user_version = {number}")
