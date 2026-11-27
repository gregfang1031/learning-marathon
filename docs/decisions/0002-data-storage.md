# 2. Store app data in SQLite through Python's sqlite3

Status: Accepted, 2026-11-26

## Context

Learning Marathon keeps several kinds of data on the user's computer:

- **User content:** marathons, their modules and tracks, progress through them, and the profile
  built from the interview.
- **History:** feedback, skipped modules, time spent, and check reports.
- **Settings,** such as the window size.
- **Caches,** such as web pages fetched for a fact check.
- **Secrets,** such as API keys.

User content and history are linked records (a module belongs to a marathon, a log entry to a
module), and they are the data that must not be lost. Storing them has to handle three things:

- A crash or power cut in the middle of a save must not leave the data half-written or
  inconsistent.
- The shape of the data will change between versions of the app, so data saved by an older
  version has to be upgraded (migrated).
- The app needs answers that span all marathons, such as the time spent this week.

Options considered:

- **Plain JSON and Markdown files,** for example one folder per marathon. Any text editor opens
  them, git shows line-by-line changes, and export needs no extra work. Safe saves across several
  files, checks for files edited by hand, and questions that span all marathons would all be
  written by the app itself. An earlier product design draft favored this option so that the data
  could be inspected, diffed with git and exported.
- **SQLite through Python's built-in `sqlite3` module.** SQLite is a database stored in a single
  file, with no server, read and written with SQL. It provides transactions, a built-in slot for a
  schema version, and fast queries across all the data. The SQL is written by hand, and the file
  is binary.
- **SQLite through an ORM** (object-relational mapper) such as SQLAlchemy with Alembic, Peewee or
  SQLModel. Python classes stand for tables, the library writes the SQL, and migration scripts can
  be generated. It adds a large dependency to learn on top of SQL, and the SQL that runs is hidden
  from the code that calls it.
- **SQLite for structured data plus Markdown files for long text,** the way calibre keeps its
  library. Long text stays readable and diffable, but the database and the files can drift apart,
  and a crash between the two writes has to be handled. A variant keeps the files as the real data
  and SQLite as an index rebuilt from them.

SQLite is the most common store for structured data in desktop apps. The SQLite project lists
desktop applications as one of its main uses, and Anki and calibre, both built with Python and Qt,
keep their data in SQLite.

Settings, the data folder and caches are smaller choices, recorded in the
[decisions log](log.md). Secrets are decided together with the AI channel.

## Decision

Store user content and history, long text included, in one SQLite database, read and written
through Python's built-in `sqlite3` module.

## Consequences

- Each save runs in a transaction: either all of its changes are written or none are, so a crash
  cannot leave the data half-written.
- The database holds its schema version (`PRAGMA user_version`). Migrations are written by hand,
  run when the app starts, and each one runs in a transaction, so a failed migration leaves the
  old data as it was.
- Questions that span all marathons are SQL queries, answered without loading all the data.
- `sqlite3` ships with Python, so there is no new dependency, and the storage code and its tests
  do not need Qt. Tests can use an in-memory database instead of a file on disk.
- The SQL, and the code that turns rows into Python objects, are written by hand.
- The database file is binary. Git cannot show what changed inside it, and looking inside needs a
  viewer such as DB Browser for SQLite. It is also hard to break by accident with a hand edit.
- A backup is a copy of one file. While the app is running, the copy is made with SQLite's backup
  function rather than a plain file copy.
- Exporting the data to readable files, if it is wanted, is a feature to build on its own.
- SQLite allows one writer at a time, which fits a single-user desktop app.
