import sqlite3
from pathlib import Path

import pytest

from learning_marathon.storage import database
from learning_marathon.storage.database import (
    MIGRATIONS,
    NewerDatabaseError,
    open_database,
    schema_version,
)


def table_names(connection: sqlite3.Connection) -> set[str]:
    rows = connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
    return {name for (name,) in rows}


def test_new_database_is_upgraded_to_the_latest_version(
    connection: sqlite3.Connection,
) -> None:
    assert schema_version(connection) == len(MIGRATIONS)
    assert "marathons" in table_names(connection)


def test_foreign_keys_are_checked(connection: sqlite3.Connection) -> None:
    assert connection.execute("PRAGMA foreign_keys").fetchone() == (1,)


def test_reopening_keeps_data_and_runs_no_migration_twice(tmp_path: Path) -> None:
    path = tmp_path / "test.db"
    connection = open_database(path)
    with connection:
        connection.execute(
            "INSERT INTO marathons (topic, goal, hours_per_week, start_date, end_date)"
            " VALUES ('Chess', 'Beat a friend', 3, '2026-12-01', '2027-01-31')"
        )
    connection.close()

    reopened = open_database(path)
    assert schema_version(reopened) == len(MIGRATIONS)
    assert reopened.execute("SELECT topic FROM marathons").fetchall() == [("Chess",)]
    reopened.close()


def test_failed_migration_leaves_data_and_version_unchanged(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "test.db"
    open_database(path).close()

    # A migration that creates a table and then fails on its second statement.
    broken = "CREATE TABLE half_done (x INTEGER); INSERT INTO no_such_table VALUES (1);"
    monkeypatch.setattr(database, "MIGRATIONS", [*MIGRATIONS, broken])
    with pytest.raises(sqlite3.OperationalError):
        open_database(path)

    monkeypatch.undo()
    connection = open_database(path)
    assert schema_version(connection) == len(MIGRATIONS)
    assert "half_done" not in table_names(connection)
    connection.close()


def test_database_from_a_newer_app_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "test.db"
    connection = sqlite3.connect(path)
    connection.execute(f"PRAGMA user_version = {len(MIGRATIONS) + 1}")
    connection.close()

    with pytest.raises(NewerDatabaseError):
        open_database(path)
