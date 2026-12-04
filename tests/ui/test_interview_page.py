from examples import BASICS, ask
from fakes import ScriptedChannel
from PySide6.QtCore import Qt
from pytestqt.qtbot import QtBot

from learning_marathon.ai.channel import AiError, BadReplyError
from learning_marathon.core.interview import (
    Interview,
    InterviewSummary,
    RoundReply,
)
from learning_marathon.ui.interview_page import InterviewPage
from learning_marathon.ui.tasks import AiTasks

SUMMARY = InterviewSummary(topic_notes=[], title="Watercolor lake", findings=[])


DONE = RoundReply(done=True, questions=[])


def make_page(
    qtbot: QtBot, replies: list[object]
) -> tuple[InterviewPage, ScriptedChannel]:
    channel = ScriptedChannel(replies)  # type: ignore[arg-type]
    page = InterviewPage(channel, AiTasks())
    qtbot.addWidget(page)
    page.show()
    return page, channel


def filled_dots(page: InterviewPage) -> list[bool]:
    return [
        bool(page.dots.itemAt(i).widget().property("filled"))  # type: ignore[union-attr]
        for i in range(page.dots.count())
    ]


def answer(page: InterviewPage, text: str) -> None:
    page.answer_box.setPlainText(text)
    page.next_button.click()


def test_shows_thinking_then_the_first_question(qtbot: QtBot) -> None:
    page, _ = make_page(qtbot, [ask("why", "scope")])
    page.start(Interview(BASICS, limit=5), 1)

    assert page.status.isVisible()
    assert page.status.text() == "Lining up your next questions…"
    qtbot.waitUntil(lambda: page.question.text() == "About why?")
    assert not page.status.isVisible()
    assert filled_dots(page) == [True, False]  # just this round, not all five allowed


def test_questions_in_a_round_need_no_waiting(qtbot: QtBot) -> None:
    page, channel = make_page(qtbot, [ask("why", "scope")])
    page.start(Interview(BASICS, limit=5), 1)
    qtbot.waitUntil(lambda: page.question.text() == "About why?")

    answer(page, "For a trip")

    assert page.question.text() == "About scope?"  # shown at once, no AI call
    assert len(channel.requests) == 1
    assert filled_dots(page) == [True, True]


def test_an_empty_answer_is_refused(qtbot: QtBot) -> None:
    page, _ = make_page(qtbot, [ask("why")])
    page.start(Interview(BASICS), 1)
    qtbot.waitUntil(lambda: page.question.text() == "About why?")

    answer(page, "   ")

    assert page.error.isVisible()
    assert page.error.text() == "Give it a quick answer first!"
    assert page.question.text() == "About why?"
    assert not page.try_again_button.isVisible()


def test_the_finished_interview_is_summarized(qtbot: QtBot) -> None:
    # With a limit of 1, the one answer ends the interview.
    page, _ = make_page(qtbot, [ask("why"), SUMMARY])
    interview = Interview(BASICS, limit=1)
    page.start(interview, 1)
    qtbot.waitUntil(lambda: page.question.text() == "About why?")

    with qtbot.waitSignal(page.summarized) as signal:
        answer(page, "For a trip")

    assert signal.args == [interview, SUMMARY]
    assert filled_dots(page) == [True]


def test_an_ai_failure_can_be_retried(qtbot: QtBot) -> None:
    page, channel = make_page(qtbot, [AiError("Not logged in"), ask("why")])
    page.start(Interview(BASICS), 1)

    qtbot.waitUntil(lambda: page.try_again_button.isVisible())
    assert "Not logged in" in page.error.text()
    assert not page.status.isVisible()

    page.try_again_button.click()

    qtbot.waitUntil(lambda: page.question.text() == "About why?")
    assert not page.error.isVisible()
    assert len(channel.requests) == 2
    # Try again sends the same request again.
    assert channel.requests[0].task == channel.requests[1].task


def test_a_round_in_the_wrong_shape_is_asked_for_again(qtbot: QtBot) -> None:
    page, channel = make_page(qtbot, [BadReplyError("no shape"), ask("why")])
    page.start(Interview(BASICS), 1)

    qtbot.waitUntil(lambda: page.question.text() == "About why?")
    assert len(channel.requests) == 2  # the guardrails' one retry, with no error shown


def test_only_topic_questions_can_be_skipped(qtbot: QtBot) -> None:
    page, _ = make_page(qtbot, [ask("topic", "why")])
    interview = Interview(BASICS)
    page.start(interview, 1)
    qtbot.waitUntil(lambda: page.question.text() == "About topic?")
    assert page.skip_button.isVisible()
    assert page.almost_there.isVisible()
    assert page.almost_there.text() == "You're almost there!"

    page.skip_button.click()

    assert interview.turns[0].skipped
    assert page.question.text() == "About why?"
    assert not page.skip_button.isVisible()
    assert not page.almost_there.isVisible()


def test_enter_answers_and_shift_enter_starts_a_new_line(qtbot: QtBot) -> None:
    page, channel = make_page(qtbot, [ask("why", "scope")])
    page.start(Interview(BASICS, limit=5), 1)
    qtbot.waitUntil(lambda: page.question.text() == "About why?")

    qtbot.keyClicks(page.answer_box, "For a trip")
    qtbot.keyClick(
        page.answer_box, Qt.Key.Key_Return, Qt.KeyboardModifier.ShiftModifier
    )
    qtbot.keyClicks(page.answer_box, "in May")
    assert page.answer_box.toPlainText() == "For a trip\nin May"
    qtbot.keyClick(page.answer_box, Qt.Key.Key_Return)

    assert page.question.text() == "About scope?"
    assert page.answer_box.toPlainText() == ""
    assert len(channel.requests) == 1


def test_a_new_interview_starts_with_an_empty_answer_box(qtbot: QtBot) -> None:
    page, _ = make_page(qtbot, [ask("why", "scope"), ask("constraints")])
    page.start(Interview(BASICS, limit=5), 1)
    qtbot.waitUntil(lambda: page.question.text() == "About why?")
    page.answer_box.setPlainText("Half an answer for the first one")

    page.start(Interview(BASICS, limit=5), 2)  # another marathon's interview

    qtbot.waitUntil(lambda: page.question.text() == "About constraints?")
    assert page.answer_box.toPlainText() == ""
