import sys

from PySide6.QtWidgets import QApplication, QMainWindow


def create_main_window() -> QMainWindow:
    window = QMainWindow()
    window.setWindowTitle("Learning Marathon")
    window.resize(1000, 700)
    return window


def main() -> None:
    app = QApplication(sys.argv)
    window = create_main_window()
    window.show()
    sys.exit(app.exec())
