from datetime import date, timedelta

import pytest
from PySide6.QtCore import QDate
from pytestqt.qtbot import QtBot

from learning_marathon.storage.marathons import MarathonBasics
from learning_marathon.ui.basics_form import BasicsForm, check_basics, join_media


@pytest.fixture
def form(qtbot: QtBot) -> BasicsForm:
    form = BasicsForm()
    qtbot.addWidget(form)
    return form


def fill_in(form: BasicsForm) -> None:
    form.topic.setText("  Watercolor painting ")
    form.goal.setPlainText("Paint a landscape to hang at home\n")
    form.hours.setValue(2.5)
    form.start_date.setDate(QDate(2026, 12, 1))
    form.end_date.setDate(QDate(2027, 2, 28))


def test_starts_with_today_and_four_weeks(form: BasicsForm) -> None:
    start = form.start_date.date().toPython()
    end = form.end_date.date().toPython()
    assert start == date.today()
    assert end == date.today() + timedelta(days=28)
    assert form.hours.value() == 3.0


def test_valid_form_sends_the_basics(form: BasicsForm, qtbot: QtBot) -> None:
    fill_in(form)
    form.media_boxes[0].setChecked(True)  # videos
    form.other_media.setText("museum visits")

    with qtbot.waitSignal(form.submitted) as signal:
        form.start_button.click()

    assert signal.args == [
        MarathonBasics(
            topic="Watercolor painting",
            goal="Paint a landscape to hang at home",
            hours_per_week=2.5,
            start_date=date(2026, 12, 1),
            end_date=date(2027, 2, 28),
            preferred_media="videos, museum visits",
        )
    ]


def test_typed_hours_are_rounded_to_half_hours(form: BasicsForm, qtbot: QtBot) -> None:
    fill_in(form)
    form.hours.setValue(1.37)
    with qtbot.waitSignal(form.submitted) as signal:
        form.start_button.click()
    assert signal.args is not None
    assert signal.args[0].hours_per_week == 1.5


def test_past_start_date_is_allowed(form: BasicsForm, qtbot: QtBot) -> None:
    fill_in(form)
    form.start_date.setDate(QDate(2020, 1, 1))
    with qtbot.waitSignal(form.submitted):
        form.start_button.click()


def test_problems_are_shown_and_nothing_is_sent(form: BasicsForm, qtbot: QtBot) -> None:
    fill_in(form)
    form.topic.setText("   ")
    form.end_date.setDate(QDate(2026, 11, 1))

    with qtbot.assertNotEmitted(form.submitted):
        form.start_button.click()

    assert not form.errors["topic"].isHidden()
    assert not form.errors["end_date"].isHidden()
    assert form.errors["goal"].isHidden()


def test_fixed_problems_disappear(form: BasicsForm, qtbot: QtBot) -> None:
    form.start_button.click()
    assert not form.errors["topic"].isHidden()

    fill_in(form)
    with qtbot.waitSignal(form.submitted):
        form.start_button.click()
    assert all(label.isHidden() for label in form.errors.values())


def test_check_basics_finds_each_problem() -> None:
    day = date(2026, 12, 1)
    assert check_basics("Chess", "Beat a friend", day, day) == {}
    assert set(check_basics("", " ", day, day - timedelta(days=1))) == {
        "topic",
        "goal",
        "end_date",
    }


@pytest.mark.parametrize(
    ("chosen", "other", "expected"),
    [
        ([], "", None),
        ([], "  ", None),
        (["videos", "books"], "", "videos, books"),
        ([], "forums", "forums"),
        (["podcasts"], " forums ", "podcasts, forums"),
    ],
)
def test_join_media(chosen: list[str], other: str, expected: str | None) -> None:
    assert join_media(chosen, other) == expected
