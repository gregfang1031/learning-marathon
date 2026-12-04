import sys
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QStandardPaths
from PySide6.QtWidgets import QApplication

from learning_marathon.ai.chosen import ChosenChannel
from learning_marathon.storage.database import open_database
from learning_marathon.ui.app_icon import app_icon
from learning_marathon.ui.channel_settings import saved_channel
from learning_marathon.ui.main_window import APP_NAME, MainWindow
from learning_marathon.ui.theme import apply_theme, choose_theme, saved_theme

DATABASE_FILE_NAME = "learning-marathon.db"
# Copies of files attached to chat messages, beside the database.
ATTACHMENTS_FOLDER_NAME = "attachments"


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


def main() -> None:
    app = QApplication(sys.argv)
    set_app_names()
    app.setWindowIcon(app_icon())
    choose_theme(app, saved_theme())  # System, Light or Dark, as last chosen
    apply_theme(app)
    database = database_path()
    connection = open_database(database)
    # The channel picked in Global settings; Claude Code until another is picked.
    window = MainWindow(
        connection,
        ChosenChannel(saved_channel()),
        database.parent / ATTACHMENTS_FOLDER_NAME,
    )
    window.show()
    exit_code = app.exec()
    connection.close()
    sys.exit(exit_code)
