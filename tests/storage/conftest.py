import sqlite3
from collections.abc import Iterator

import pytest

from learning_marathon.storage.database import open_database


@pytest.fixture
def connection() -> Iterator[sqlite3.Connection]:
    """A fresh in-memory database, closed when the test ends."""
    connection = open_database(":memory:")
    yield connection
    connection.close()
