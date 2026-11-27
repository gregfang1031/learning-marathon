"""The interview prompts on a real model (headless Claude Code); skipped when it isn't signed in."""

from datetime import date

from real_ai import requires_claude_code

from learning_marathon.ai.claude_code import ClaudeCodeChannel
from learning_marathon.core.interview import Interview, PlannedQuestion, RoundReply
from learning_marathon.storage.marathons import MarathonBasics

pytestmark = requires_claude_code

BASICS = MarathonBasics(
    topic="Watercolor painting",
    goal="Paint a landscape to hang at home",
    hours_per_week=2.5,
    start_date=date(2026, 12, 1),
    end_date=date(2027, 2, 28),
    preferred_media="videos",
)


def test_a_real_first_round_follows_the_rules() -> None:
    interview = Interview(BASICS)
    reply = ClaudeCodeChannel().run(interview.round_request())

    assert not reply.done
    assert 1 <= len(reply.questions) <= 4
    checklist_items = [q.item for q in reply.questions if q.item != "topic"]
    assert len(checklist_items) == len(set(checklist_items))  # no overlap in a round


def test_a_real_summary_quotes_the_learners_own_words() -> None:
    interview = Interview(BASICS)
    interview.take_round(
        RoundReply(
            done=False,
            questions=[
                PlannedQuestion(
                    item="starting_point", question="Have you painted before?"
                ),
                PlannedQuestion(
                    item="session_length", question="Long or short sessions?"
                ),
                PlannedQuestion(
                    item="constraints", question="What supplies do you have?"
                ),
            ],
        )
    )
    interview.answer(
        "I painted with acrylics as a teenager but never tried watercolor."
    )
    interview.answer("Short sessions of about twenty minutes, most evenings.")
    interview.answer("Nothing yet, and I want to spend less than 40 dollars.")
    interview.take_round(RoundReply(done=True, questions=[]))

    summary = ClaudeCodeChannel().run(interview.summary_request())
    reviewed = interview.review(summary)

    assert summary.title.strip()
    assert len(summary.title.split()) <= 8
    covered = {finding.item for finding in reviewed}
    assert {"starting_point", "session_length", "constraints"} <= covered
    backed = [finding for finding in reviewed if finding.evidence is not None]
    assert len(backed) >= 3  # the quotes really are the learner's words
