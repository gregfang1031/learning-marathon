from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from learning_marathon.ui import theme
from learning_marathon.ui.settings import SettingsPanel


def test_choosing_a_theme_recolors_the_app_and_is_remembered(qtbot: QtBot) -> None:
    app = QApplication.instance()
    assert isinstance(app, QApplication)
    theme.apply_theme(app)
    panel = SettingsPanel()
    qtbot.addWidget(panel)
    assert panel.choices["system"].isChecked()  # the default

    try:
        panel.choices["dark"].click()
        assert theme.current_palette is theme.DARK
        assert theme.saved_theme() == "dark"
        panel.choices["light"].click()
        assert theme.current_palette is theme.LIGHT
        second = SettingsPanel()
        qtbot.addWidget(second)  # closed with the test, before Qt shuts down
        assert second.choices["light"].isChecked()  # a second copy agrees
    finally:
        panel.choices["system"].click()
    assert theme.saved_theme() == "system"
