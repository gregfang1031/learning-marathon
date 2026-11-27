from collections.abc import Iterator

import pytest
from PySide6.QtCore import QStandardPaths
from pytestqt.qtbot import QtBot

from learning_marathon.app import create_main_window, database_path, set_app_names


@pytest.fixture
def test_paths() -> Iterator[None]:
    # Test mode points Qt's standard folders at a separate "qttest" folder, so
    # tests never touch the real app data.
    QStandardPaths.setTestModeEnabled(True)
    yield
    QStandardPaths.setTestModeEnabled(False)


def test_main_window_has_app_title(qtbot: QtBot) -> None:
    window = create_main_window()
    qtbot.addWidget(window)
    assert window.windowTitle() == "Learning Marathon"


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
