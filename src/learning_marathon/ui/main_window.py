"""The main window: one window whose pages are swapped as the user moves through a marathon."""

import sqlite3

from PySide6.QtWidgets import QMainWindow, QStackedWidget

from learning_marathon.storage.marathons import MarathonBasics, add_marathon
from learning_marathon.ui.basics_form import BasicsForm

APP_NAME = "Learning Marathon"


class MainWindow(QMainWindow):
    def __init__(self, connection: sqlite3.Connection) -> None:
        super().__init__()
        self.connection = connection
        self.setWindowTitle(APP_NAME)
        self.resize(1000, 700)

        self.pages = QStackedWidget()
        self.setCentralWidget(self.pages)
        self.basics_form = BasicsForm()
        self.basics_form.submitted.connect(self.save_basics)
        self.pages.addWidget(self.basics_form)

    def save_basics(self, basics: MarathonBasics) -> None:
        try:
            add_marathon(self.connection, basics)
        except sqlite3.Error as error:
            # Qt would only print an unhandled error to the terminal, so say it in the window.
            self.statusBar().showMessage(f"Couldn't save the marathon: {error}")
            return
        self.statusBar().showMessage("Marathon saved.")
