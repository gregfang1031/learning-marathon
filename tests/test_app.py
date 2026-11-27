from collections.abc import Iterator

import pytest
from PySide6.QtCore import QStandardPaths

from learning_marathon.app import database_path, set_app_names


@pytest.fixture
def test_paths() -> Iterator[None]:
    # Test mode points Qt's standard folders at a separate "qttest" folder, so
    # tests never touch the real app data.
    QStandardPaths.setTestModeEnabled(True)
    yield
    QStandardPaths.setTestModeEnabled(False)


@pytest.mark.usefixtures("qapp", "test_paths")
def test_database_lives_in_the_app_data_folder() -> None:
    set_app_names()
    path = database_path()
    assert path.parts[-3:] == (
        "Learning Marathon",
        "Learning Marathon",
        "learning-marathon.db",
    )
    assert path.parent.is_dir()
