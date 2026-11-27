import re
from collections.abc import Iterator
from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import (
    QApplication,
    QGraphicsDropShadowEffect,
    QLineEdit,
    QWidget,
)
from pytestqt.qtbot import QtBot

from learning_marathon.ui import theme
from learning_marathon.ui.basics_form import BasicsForm

PACKAGE_FOLDER = Path(theme.__file__).parent.parent
HEX_COLOR = re.compile(r"#[0-9A-Fa-f]{6}\b")
# Every way a color could be written in code: hex codes, QColor, Qt's named colors, rgb(),
# or a style sheet set on a widget directly.
ANY_COLOR = re.compile(
    r"#[0-9A-Fa-f]{3,8}\b|\bQColor\(|\bGlobalColor\b|\brgba?\(|\bsetStyleSheet\("
)


def test_colors_are_written_only_in_the_theme_file() -> None:
    offenders = [
        str(path.relative_to(PACKAGE_FOLDER))
        for path in PACKAGE_FOLDER.rglob("*.py")
        if path.name != "theme.py"
        and ANY_COLOR.search(path.read_text(encoding="utf-8"))
    ]
    assert offenders == []


def test_color_check_catches_each_way_of_writing_a_color() -> None:
    for snippet in (
        '"#F00"',
        '"#80FF0000"',
        "QColor(200, 0, 0)",
        "Qt.GlobalColor.red",
        '"rgb(1, 2, 3)"',
        'label.setStyleSheet("color: red")',
    ):
        assert ANY_COLOR.search(snippet), snippet


@pytest.mark.parametrize(
    ("scheme", "expected"),
    [
        (Qt.ColorScheme.Dark, theme.DARK),
        (Qt.ColorScheme.Light, theme.LIGHT),
        (Qt.ColorScheme.Unknown, theme.LIGHT),
    ],
)
def test_windows_setting_picks_the_palette(
    scheme: Qt.ColorScheme, expected: theme.Palette
) -> None:
    assert theme.palette_for(scheme) is expected


@pytest.mark.parametrize("palette", [theme.LIGHT, theme.DARK])
def test_style_sheet_uses_only_its_palette(palette: theme.Palette) -> None:
    sheet = theme.style_sheet(palette)
    palette_colors = {color.upper() for color in vars(palette).values()}
    used = {color.upper() for color in HEX_COLOR.findall(sheet)}
    assert used <= palette_colors
    assert palette.accent.upper() in used


def test_icons_are_drawn_in_the_given_color() -> None:
    tinted = Path(theme.icon_url("chevron-down", "#123456")).read_text(encoding="utf-8")
    assert "#123456" in tinted
    assert "currentColor" not in tinted


def test_a_broken_cached_icon_is_never_reused() -> None:
    first = Path(theme.icon_url("check", "#654321"))
    first.write_text("", encoding="utf-8")  # as if a crash had left it empty
    first.unlink()
    again = Path(theme.icon_url("check", "#654321"))
    assert again.read_text(encoding="utf-8").count("#654321") == 1
    assert theme.icon_url("check", "#654322") != theme.icon_url("check", "#654321")


def test_every_icon_has_its_license_beside_it() -> None:
    assert (theme.ICONS / "LICENSE-tabler-icons.txt").exists()
    assert list(theme.ICONS.glob("*.svg"))


@pytest.fixture
def themed_app(qapp: QApplication) -> Iterator[QApplication]:
    style, sheet, palette = qapp.style().name(), qapp.styleSheet(), qapp.palette()
    theme.apply_theme(qapp)
    yield qapp
    qapp.styleHints().colorSchemeChanged.disconnect()
    qapp.setStyle(style)
    qapp.setStyleSheet(sheet)
    qapp.setPalette(palette)


def test_apply_theme_styles_the_whole_app(themed_app: QApplication) -> None:
    expected = theme.palette_for(themed_app.styleHints().colorScheme())
    highlight = themed_app.palette().color(QPalette.ColorRole.Highlight).name()
    assert highlight.upper() == expected.accent.upper()
    assert expected.accent in themed_app.styleSheet()


def test_form_card_has_a_shadow_and_one_main_button(qtbot: QtBot) -> None:
    form = BasicsForm()
    qtbot.addWidget(form)
    assert isinstance(form.card.graphicsEffect(), QGraphicsDropShadowEffect)
    primary = [
        button
        for button in form.findChildren(type(form.start_button))
        if button.property("role") == "primary"
    ]
    assert primary == [form.start_button]


def test_text_starts_at_the_same_place_in_every_field(
    themed_app: QApplication, qtbot: QtBot
) -> None:
    form = BasicsForm()
    qtbot.addWidget(form)
    form.show()
    qtbot.waitExposed(form)

    def text_start(field: QWidget) -> int:
        edit = field if isinstance(field, QLineEdit) else field.findChild(QLineEdit)
        assert edit is not None
        return (
            edit.mapTo(form, edit.cursorRect().topLeft()).x()
            - field.mapTo(form, QPoint(0, 0)).x()
        )

    fields = [form.topic, form.hours, form.start_date, form.end_date, form.other_media]
    assert len({text_start(field) for field in fields}) == 1
