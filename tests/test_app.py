from pytestqt.qtbot import QtBot

from learning_marathon.app import create_main_window


def test_main_window_has_app_title(qtbot: QtBot) -> None:
    window = create_main_window()
    qtbot.addWidget(window)
    assert window.windowTitle() == "Learning Marathon"
