import sqlite3
from collections.abc import Iterator
from datetime import date

import pytest
from fakes import ScriptedChannel

from learning_marathon.ai.channel import Tier
from learning_marathon.core.interview import (
    CHECKLIST,
    ROUND_INSTRUCTIONS,
    SUMMARY_INSTRUCTIONS,
    Finding,
    Interview,
    InterviewSummary,
    PlannedQuestion,
    QuestionTarget,
    ReviewedFinding,
    RoundReply,
    save_reviewed,
)
from learning_marathon.storage.database import open_database
from learning_marathon.storage.interviews import get_interview
from learning_marathon.storage.marathons import MarathonBasics, add_marathon

BASICS = MarathonBasics(
    topic="Watercolor painting",
    goal="Paint a landscape to hang at home",
    hours_per_week=2.5,
    start_date=date(2026, 12, 1),
    end_date=date(2027, 2, 28),
    preferred_media="videos",
)


def ask(*items: QuestionTarget, done: bool = False) -> RoundReply:
    """A round reply asking one question per item."""
    return RoundReply(
        done=done,
        questions=[
            PlannedQuestion(item=item, question=f"About {item}?") for item in items
        ],
    )


def answer_all(interview: Interview, text: str = "An answer") -> None:
    while interview.current is not None:
        interview.answer(text)


def run_interview(channel: ScriptedChannel, interview: Interview) -> None:
    """Drive the interview the way the screen does: a round whenever one is needed."""
    while interview.needs_round:
        interview.take_round(channel.run(interview.round_request()))
        answer_all(interview)


def test_first_round_request_gives_the_ai_the_basics_and_checklist() -> None:
    request = Interview(BASICS).round_request()

    assert request.instructions == ROUND_INSTRUCTIONS
    assert request.reply_type is RoundReply
    assert request.tier is Tier.STANDARD
    assert "Watercolor painting" in request.task
    assert "Paint a landscape to hang at home" in request.task
    assert all(item in request.task for item in CHECKLIST)
    assert "0 of up to 12" in request.task
    assert "at most 4 questions" in request.task
    assert "nothing asked yet" in request.task


def test_questions_are_answered_one_at_a_time() -> None:
    interview = Interview(BASICS)
    interview.take_round(ask("finish_line", "starting_point"))

    assert interview.current is not None
    assert interview.current.question == "About finish_line?"
    assert not interview.needs_round
    interview.answer("  A painting for the hallway  ")
    assert interview.turns[0].answer == "A painting for the hallway"
    assert interview.current.question == "About starting_point?"
    interview.answer("Never painted")
    assert interview.needs_round


def test_later_rounds_see_every_earlier_answer() -> None:
    interview = Interview(BASICS)
    interview.take_round(ask("finish_line"))
    interview.answer("A painting for the hallway")

    task = interview.round_request().task
    assert "Q1 [finish_line]: About finish_line?" in task
    assert "A1: A painting for the hallway" in task
    assert "1 of up to 12" in task


def test_one_question_per_checklist_item_in_a_round() -> None:
    interview = Interview(BASICS)
    interview.take_round(ask("scope", "scope", "topic", "topic"))
    assert [turn.item for turn in interview.turns] == ["scope", "topic", "topic"]


def test_the_ai_may_choose_a_smaller_round() -> None:
    interview = Interview(BASICS)
    interview.take_round(ask("why"))
    assert interview.asked == 1


def test_the_limit_holds_even_if_the_ai_never_stops() -> None:
    interview = Interview(BASICS, limit=6)
    never_done = [ask("finish_line", "scope", "why", "topic") for _ in range(5)]
    channel = ScriptedChannel(never_done)

    run_interview(channel, interview)

    assert interview.asked == 6
    assert interview.finished
    assert "at most 2 questions" in channel.requests[1].task  # 4 asked, 2 left


def test_a_limit_reached_mid_round_cuts_the_round() -> None:
    interview = Interview(BASICS, limit=3)
    interview.take_round(ask("finish_line", "scope", "why", "topic"))
    assert interview.asked == 3
    answer_all(interview)
    assert interview.finished


@pytest.mark.parametrize("reply", [ask(done=True), ask("scope", done=True), ask()])
def test_the_ai_can_end_the_interview(reply: RoundReply) -> None:
    interview = Interview(BASICS)
    interview.take_round(reply)
    assert interview.finished
    assert interview.asked == 0


def test_empty_answers_are_refused() -> None:
    interview = Interview(BASICS)
    interview.take_round(ask("why"))
    with pytest.raises(ValueError):
        interview.answer("   ")
    assert interview.turns[0].answer is None


def test_answering_with_no_question_is_an_error() -> None:
    with pytest.raises(RuntimeError):
        Interview(BASICS).answer("Hello")


def finished_interview() -> Interview:
    interview = Interview(BASICS)
    interview.take_round(ask("finish_line", "starting_point"))
    interview.answer("A small mountain lake, about A4 size, for my hallway")
    interview.answer("I painted a bit in school but never with watercolor")
    interview.take_round(ask(done=True))
    return interview


def test_summary_request_has_every_question_and_answer() -> None:
    request = finished_interview().summary_request()
    assert request.instructions == SUMMARY_INSTRUCTIONS
    assert request.reply_type is InterviewSummary
    assert "A small mountain lake, about A4 size, for my hallway" in request.task
    assert "never with watercolor" in request.task


def test_review_keeps_only_evidence_the_learner_really_wrote() -> None:
    summary = InterviewSummary(
        title="Watercolor lake",
        findings=[
            Finding(
                item="starting_point",
                summary="You're new to watercolor.",
                evidence="painted a bit in school but  NEVER with watercolor.",
            ),
            Finding(
                item="finish_line",
                summary="You want an A4 lake painting.",
                evidence="I want to sell paintings",  # never said
            ),
        ],
    )

    reviewed = finished_interview().review(summary)

    assert reviewed == [
        ReviewedFinding("finish_line", "You want an A4 lake painting.", None),
        ReviewedFinding(
            "starting_point",
            "You're new to watercolor.",
            "painted a bit in school but  NEVER with watercolor.",
        ),
    ]


def test_evidence_may_come_from_the_basics_form() -> None:
    summary = InterviewSummary(
        title="Watercolor lake",
        findings=[
            Finding(
                item="learning_style", summary="You like videos.", evidence="videos"
            )
        ],
    )
    assert finished_interview().review(summary)[0].evidence == "videos"


@pytest.fixture
def connection() -> Iterator[sqlite3.Connection]:
    connection = open_database(":memory:")
    yield connection
    connection.close()


def test_reviewed_interview_is_saved(connection: sqlite3.Connection) -> None:
    marathon_id = add_marathon(connection, BASICS)
    interview = finished_interview()
    findings = [
        ReviewedFinding("finish_line", " An A4 lake painting ", None),
        ReviewedFinding(
            "starting_point", "  ", "never with watercolor"
        ),  # cleared by learner
    ]

    save_reviewed(connection, marathon_id, interview, "  Watercolor lake ", findings)

    saved = get_interview(connection, marathon_id)
    assert saved is not None
    assert saved.title == "Watercolor lake"
    assert [turn.item for turn in saved.turns] == ["finish_line", "starting_point"]
    assert [(f.item, f.summary) for f in saved.findings] == [
        ("finish_line", "An A4 lake painting")
    ]


def test_unfinished_interview_or_empty_title_is_not_saved(
    connection: sqlite3.Connection,
) -> None:
    marathon_id = add_marathon(connection, BASICS)
    unfinished = Interview(BASICS)
    unfinished.take_round(ask("why"))
    with pytest.raises(RuntimeError):
        save_reviewed(connection, marathon_id, unfinished, "Title", [])
    with pytest.raises(ValueError):
        save_reviewed(connection, marathon_id, finished_interview(), "  ", [])
    assert get_interview(connection, marathon_id) is None


def test_a_whole_interview_on_the_fake_channel(connection: sqlite3.Connection) -> None:
    channel = ScriptedChannel(
        [
            ask("finish_line", "scope", "starting_point"),
            ask("session_length", "topic"),
            ask(done=True),
            InterviewSummary(title="Watercolor lake", findings=[]),
        ]
    )
    interview = Interview(BASICS)

    run_interview(channel, interview)
    summary = channel.run(interview.summary_request())
    save_reviewed(
        connection, add_marathon(connection, BASICS), interview, summary.title, []
    )

    assert interview.asked == 5
    assert [request.reply_type for request in channel.requests] == [
        RoundReply,
        RoundReply,
        RoundReply,
        InterviewSummary,
    ]


def test_blank_questions_from_the_ai_are_skipped() -> None:
    interview = Interview(BASICS)
    interview.take_round(
        RoundReply(
            done=False,
            questions=[
                PlannedQuestion(item="why", question="   "),
                PlannedQuestion(item="scope", question="What is in and out?"),
            ],
        )
    )
    assert [turn.question for turn in interview.turns] == ["What is in and out?"]


def test_a_round_of_only_blank_questions_ends_the_interview() -> None:
    interview = Interview(BASICS)
    interview.take_round(
        RoundReply(done=False, questions=[PlannedQuestion(item="why", question="")])
    )
    assert interview.finished


def test_a_late_or_repeated_round_is_refused() -> None:
    interview = Interview(BASICS)
    interview.take_round(ask("why", "scope"))
    with pytest.raises(RuntimeError):
        interview.take_round(ask("why", "scope"))  # questions still unanswered
    with pytest.raises(RuntimeError):
        interview.round_request()
    assert interview.asked == 2

    finished = Interview(BASICS)
    finished.take_round(ask(done=True))
    with pytest.raises(RuntimeError):
        finished.take_round(ask("why"))
    assert finished.asked == 0


def test_saving_between_rounds_is_refused(connection: sqlite3.Connection) -> None:
    marathon_id = add_marathon(connection, BASICS)
    interview = Interview(BASICS)
    interview.take_round(ask("why"))
    interview.answer("For a trip")  # everything answered, but the AI hasn't ended it
    with pytest.raises(RuntimeError):
        save_reviewed(connection, marathon_id, interview, "Title", [])


@pytest.mark.parametrize(
    ("quote", "said", "kept"),
    [
        ("never with watercolor", "I have NEVER, with watercolor", True),
        ("school but never", "I painted in school, but never since", True),
        ("I can’t draw", "I can't draw well", True),  # curly versus straight apostrophe
        ("I can", "I can't draw well", False),
        ("20 minutes", "For 120 minutes a day", False),
        ("...", "Anything at all", False),
        ('""', "Anything at all", False),
        ("a", "a lake painting", True),
        ("lake", "a lakeside painting", False),
    ],
)
def test_evidence_must_be_whole_words_the_learner_wrote(
    quote: str, said: str, kept: bool
) -> None:
    interview = Interview(BASICS)
    interview.take_round(ask("why"))
    interview.answer(said)
    summary = InterviewSummary(
        title="T", findings=[Finding(item="why", summary="Why.", evidence=quote)]
    )
    assert (interview.review(summary)[0].evidence is not None) is kept


def test_dates_and_hours_count_as_the_learners_words() -> None:
    summary = InterviewSummary(
        title="T",
        findings=[
            Finding(
                item="session_length", summary="2.5 hours a week.", evidence="2.5 hours"
            ),
            Finding(item="finish_line", summary="By February.", evidence="2027-02-28"),
        ],
    )
    reviewed = finished_interview().review(summary)
    assert all(finding.evidence is not None for finding in reviewed)


@pytest.mark.parametrize(
    ("end", "described"),
    [(date(2026, 12, 1), "(1 day)"), (date(2026, 12, 2), "(2 days)")],
)
def test_short_marathons_are_described_in_days(end: date, described: str) -> None:
    basics = MarathonBasics("Chess", "Learn an opening", 3, date(2026, 12, 1), end)
    assert described in Interview(basics).round_request().task
