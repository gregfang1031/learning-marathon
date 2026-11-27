import sys
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QStandardPaths
from PySide6.QtWidgets import QApplication, QMainWindow

from learning_marathon.storage.database import open_database

APP_NAME = "Learning Marathon"
DATABASE_FILE_NAME = "learning-marathon.db"


def set_app_names() -> None:
    # Qt builds the data folder and the settings location from these two names.
    QCoreApplication.setOrganizationName(APP_NAME)
    QCoreApplication.setApplicationName(APP_NAME)


def database_path() -> Path:
    """Where the database file lives, creating its folder if needed."""
    location = QStandardPaths.StandardLocation.AppLocalDataLocation
    folder = Path(QStandardPaths.writableLocation(location))
    folder.mkdir(parents=True, exist_ok=True)
    return folder / DATABASE_FILE_NAME


def create_main_window() -> QMainWindow:
    window = QMainWindow()
    window.setWindowTitle(APP_NAME)
    window.resize(1000, 700)
    return window


def main() -> None:
    app = QApplication(sys.argv)
    set_app_names()
    connection = open_database(database_path())
    window = create_main_window()
    window.show()
    exit_code = app.exec()
    connection.close()
    sys.exit(exit_code)
