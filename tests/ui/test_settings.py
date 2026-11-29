from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from learning_marathon.ui import theme
from learning_marathon.ui.settings import (
    QUESTION_LIMIT_SETTING,
    SettingsPanel,
    saved_question_limit,
)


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


def test_the_question_limit_starts_at_20_and_is_remembered(qtbot: QtBot) -> None:
    panel = SettingsPanel()
    qtbot.addWidget(panel)
    assert panel.question_limit.value() == 20
    assert QSettings().value(QUESTION_LIMIT_SETTING) is None  # showing it saves nothing

    panel.question_limit.setValue(12)
    assert saved_question_limit() == 12
    second = SettingsPanel()
    qtbot.addWidget(second)
    assert second.question_limit.value() == 12


def test_the_question_limit_stays_between_11_and_40(qtbot: QtBot) -> None:
    panel = SettingsPanel()
    qtbot.addWidget(panel)
    panel.question_limit.setValue(3)
    # Room for the eight checklist items and up to three topic questions.
    assert panel.question_limit.value() == 11
    panel.question_limit.setValue(99)
    assert panel.question_limit.value() == 40


def test_a_broken_saved_limit_falls_back_safely() -> None:
    QSettings().setValue(QUESTION_LIMIT_SETTING, "lots")
    assert saved_question_limit() == 20
    QSettings().setValue(QUESTION_LIMIT_SETTING, 500)
    assert saved_question_limit() == 40
    QSettings().setValue(QUESTION_LIMIT_SETTING, 3)
    assert saved_question_limit() == 11
