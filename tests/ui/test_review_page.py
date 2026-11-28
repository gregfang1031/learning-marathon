from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLineEdit
from pytestqt.qtbot import QtBot

from learning_marathon.core.interview import CHECKLIST, TOPIC_LEAD_IN, ReviewedFinding
from learning_marathon.ui.review_page import GrowingTextEdit, ReviewPage

FINDINGS = [
    ReviewedFinding(
        "starting_point", "a little school painting", "never with watercolor"
    ),
    ReviewedFinding("finish_line", "hang an A4 lake painting", None),
]


def make_page(qtbot: QtBot, findings: list[ReviewedFinding] = FINDINGS) -> ReviewPage:
    page = ReviewPage()
    qtbot.addWidget(page)
    page.resize(1000, 700)  # as wide as the real window, so parts can sit to one side
    page.show()
    page.show_findings("A watercolor lake for the hallway", findings)
    return page


def lead_ins(page: ReviewPage) -> list[str]:
    return [
        label.text()
        for label in page.findChildren(type(page.heading))
        if label.property("role") == "lead"
    ]


def test_the_title_heads_the_card_and_is_not_editable(qtbot: QtBot) -> None:
    page = make_page(qtbot)
    assert page.heading.text() == "A watercolor lake for the hallway"
    assert page.findChildren(QLineEdit) == []  # nothing to type a title into


def test_each_part_starts_with_its_fixed_lead_in(qtbot: QtBot) -> None:
    page = make_page(qtbot)
    assert lead_ins(page) == [entry.lead_in for entry in CHECKLIST.values()]
    assert page.lines["starting_point"].toPlainText() == "a little school painting"
    assert page.lines["why"].toPlainText() == ""
    assert page.lines["why"].hint == "We didn't get to this one. Add it if it matters!"


def test_parts_zig_zag_left_and_right(qtbot: QtBot) -> None:
    page = make_page(qtbot)
    sides = [
        line.document().defaultTextOption().alignment() & Qt.AlignmentFlag.AlignRight
        for line in page.lines.values()
    ]
    assert [bool(side) for side in sides] == [False, True] * 4
    left, right = page.lines["finish_line"], page.lines["scope"]
    card = page.card
    assert (
        left.mapTo(card, left.rect().topLeft()).x()
        < right.mapTo(card, right.rect().topLeft()).x()
    )


def test_evidence_is_shown_or_its_absence_said(qtbot: QtBot) -> None:
    page = make_page(qtbot)
    assert page.evidence_labels["starting_point"].text() == (
        "From your answers: “never with watercolor”"
    )
    assert page.evidence_labels["finish_line"].text() == (
        "No quote from your answers backs this part."
    )
    assert not page.evidence_labels["why"].isVisible()


def test_saving_sends_the_edited_parts(qtbot: QtBot) -> None:
    page = make_page(qtbot)
    page.lines["finish_line"].setPlainText("hang an A4 lake painting in the hallway")
    page.lines["starting_point"].setPlainText(
        "school painting, nothing since"
    )  # edited
    page.lines["why"].setPlainText("it's a gift for my parents")  # added by the learner

    with qtbot.waitSignal(page.approved) as signal:
        page.save_button.click()

    assert signal.args is not None
    title, findings = signal.args
    assert title == "A watercolor lake for the hallway"
    assert findings == [
        ReviewedFinding("finish_line", "hang an A4 lake painting in the hallway", None),
        # An edited part keeps the quote that backs it.
        ReviewedFinding(
            "starting_point", "school painting, nothing since", "never with watercolor"
        ),
        ReviewedFinding("why", "it's a gift for my parents", None),
    ]


def test_a_cleared_part_is_left_out(qtbot: QtBot) -> None:
    page = make_page(qtbot)
    page.lines["starting_point"].setPlainText("  ")
    with qtbot.waitSignal(page.approved) as signal:
        page.save_button.click()
    assert signal.args is not None
    assert [finding.item for finding in signal.args[1]] == ["finish_line"]


def test_a_failed_save_is_shown_as_an_error(qtbot: QtBot) -> None:
    page = make_page(qtbot)
    page.show_error("Couldn't save the interview: disk full")
    assert page.result.text() == "Couldn't save the interview: disk full"
    assert page.result.property("role") == "error"


def test_the_button_builds_the_plan(qtbot: QtBot) -> None:
    assert make_page(qtbot).save_button.text() == "Build my plan"


def test_topic_notes_continue_the_card(qtbot: QtBot) -> None:
    page = make_page(
        qtbot,
        [
            *FINDINGS,
            ReviewedFinding(
                "topic",
                "work from hike photos",
                "photos from hikes",
                "For your paintings, you'll",
            ),
            ReviewedFinding("topic", "you want oils", None, TOPIC_LEAD_IN),
        ],
    )
    assert lead_ins(page)[-2:] == ["For your paintings, you'll", TOPIC_LEAD_IN]
    # Eight checklist parts came first, so the first topic part is on the left.
    first, second = page.topic_lines[0][0], page.topic_lines[1][0]
    assert (
        not first.document().defaultTextOption().alignment()
        & Qt.AlignmentFlag.AlignRight
    )
    assert (
        second.document().defaultTextOption().alignment() & Qt.AlignmentFlag.AlignRight
    )
    second.setPlainText("you want watercolor only")

    with qtbot.waitSignal(page.approved) as signal:
        page.save_button.click()

    assert signal.args is not None
    topic = [finding for finding in signal.args[1] if finding.item == "topic"]
    assert topic == [
        ReviewedFinding(
            "topic",
            "work from hike photos",
            "photos from hikes",
            "For your paintings, you'll",
        ),
        ReviewedFinding("topic", "you want watercolor only", None, TOPIC_LEAD_IN),
    ]


def test_showing_new_findings_replaces_old_topic_parts(qtbot: QtBot) -> None:
    page = make_page(qtbot, [*FINDINGS, ReviewedFinding("topic", "old", None)])
    page.show_findings("Again", FINDINGS)
    assert page.topic_lines == []
    assert TOPIC_LEAD_IN not in lead_ins(page)


def test_a_long_part_grows_instead_of_scrolling(qtbot: QtBot) -> None:
    page = make_page(qtbot)
    line = page.lines["finish_line"]
    short_height = line.height()

    line.setPlainText(
        "make one finished map art for a platformer mod: some decal, tile and "
        "background assets, and an ending screen, all simple enough to finish soon"
    )

    assert line.height() > short_height
    assert line.verticalScrollBar().maximum() == 0  # all of it is visible


def drawn_columns(line: GrowingTextEdit) -> list[int]:
    """The x positions where something is drawn inside the box."""
    image = line.viewport().grab().toImage()
    background = image.pixelColor(1, 1)
    return [
        x
        for x in range(image.width())
        for y in range(image.height())
        if image.pixelColor(x, y) != background
    ]


def test_the_not_covered_hint_sits_on_the_parts_side(qtbot: QtBot) -> None:
    # Neither part is covered by the findings, so both show the hint.
    page = make_page(qtbot)
    right, left = page.lines["scope"], page.lines["learning_style"]
    right_columns, left_columns = drawn_columns(right), drawn_columns(left)
    assert right_columns and left_columns, "the hint should be drawn"
    # Text widths differ between fonts, so check which edge the hint is tied to.
    edge = 2 * int(right.document().documentMargin()) + 8
    assert max(right_columns) >= right.viewport().width() - edge
    assert min(left_columns) <= edge
    assert max(right_columns) > max(left_columns) or min(right_columns) > min(
        left_columns
    )


def test_tags_in_answers_are_shown_as_written(qtbot: QtBot) -> None:
    page = make_page(
        qtbot,
        [ReviewedFinding("starting_point", "basic HTML", "I've used <div> and <span>")],
    )
    label = page.evidence_labels["starting_point"]
    assert label.textFormat() == Qt.TextFormat.PlainText
    assert "<div>" in label.text()


def test_boxes_have_a_sensible_height_before_the_page_is_shown(qtbot: QtBot) -> None:
    page = ReviewPage()
    qtbot.addWidget(page)
    page.show_findings(
        "T", [*FINDINGS, ReviewedFinding("topic", "a note", None, "And")]
    )
    for line in [*page.lines.values(), *(line for line, _, _ in page.topic_lines)]:
        assert line.height() > 0
