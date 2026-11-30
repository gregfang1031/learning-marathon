from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from learning_marathon.ui import theme
from learning_marathon.ui.settings import (
    CHAT_FOLD_SETTING,
    CHAT_KEEP_SETTING,
    QUESTION_LIMIT_SETTING,
    SettingsPanel,
    saved_chat_memory,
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


def test_chat_memory_starts_at_10_and_5_and_is_remembered(qtbot: QtBot) -> None:
    panel = SettingsPanel()
    qtbot.addWidget(panel)
    assert (panel.chat_keep.value(), panel.chat_fold.value()) == (10, 5)
    panel.chat_keep.setValue(20)
    panel.chat_fold.setValue(15)
    assert saved_chat_memory() == (20, 15)
    second = SettingsPanel()
    qtbot.addWidget(second)
    assert (second.chat_keep.value(), second.chat_fold.value()) == (20, 15)


def test_no_more_exchanges_are_folded_than_are_kept(qtbot: QtBot) -> None:
    panel = SettingsPanel()
    qtbot.addWidget(panel)
    panel.chat_keep.setValue(8)
    panel.chat_fold.setValue(30)
    assert panel.chat_fold.value() == 8
    panel.chat_keep.setValue(6)  # lowering the kept number lowers the folded one
    assert saved_chat_memory() == (6, 6)
    panel.chat_keep.setValue(2)
    assert panel.chat_keep.value() == 5  # at least five of each


def test_broken_saved_chat_memory_falls_back_safely() -> None:
    QSettings().setValue(CHAT_KEEP_SETTING, "many")
    QSettings().setValue(CHAT_FOLD_SETTING, 99)
    assert saved_chat_memory() == (10, 10)
    QSettings().setValue(CHAT_KEEP_SETTING, 1)
    QSettings().setValue(CHAT_FOLD_SETTING, 1)
    assert saved_chat_memory() == (5, 5)
