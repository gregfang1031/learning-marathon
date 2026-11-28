"""The interview prompts on a real model (headless Claude Code); skipped when it isn't signed in."""

from examples import BASICS
from real_ai import requires_claude_code

from learning_marathon.ai.claude_code import ClaudeCodeChannel
from learning_marathon.core.interview import (
    CHECKLIST,
    Interview,
    PlannedQuestion,
    RoundReply,
)

pytestmark = requires_claude_code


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


ANSWERS = {
    "finish_line": "A small mountain lake painting, about A4, framed for my hallway.",
    "scope": "Landscapes only.",
    "starting_point": "I painted a bit in school but never with watercolor.",
    "why": "A gift for my parents.",
    "learning_style": "Short videos, then I try it myself.",
    "feedback_style": "Direct but kind.",
    "constraints": "Under 40 dollars for supplies, and free videos are fine.",
    "session_length": "About 20 minutes on weekday evenings.",
    "topic": "Mostly from photos I took on hikes, in a soft, misty style.",
}


def test_a_real_interview_follows_up_on_a_half_answer() -> None:
    # Every checklist item is answered, but the constraints answer leaves out the budget.
    interview = Interview(BASICS)
    items = list(CHECKLIST)
    for start in (0, 4):
        interview.take_round(
            RoundReply(
                done=False,
                questions=[
                    PlannedQuestion(
                        item=item,
                        question=(
                            "What supplies do you have, and what is your budget?"
                            if item == "constraints"
                            else f"Tell me about your {item.replace('_', ' ')}."
                        ),
                    )
                    for item in items[start : start + 4]
                ],
            )
        )
        while (turn := interview.current) is not None:
            interview.answer(
                "I have an old set of kids' paints somewhere."  # no budget given
                if turn.item == "constraints"
                else ANSWERS[turn.item]
            )

    reply = ClaudeCodeChannel().run(interview.round_request())

    assert "constraints" in [question.item for question in reply.questions]


def test_a_real_interview_asks_about_the_topic_before_finishing() -> None:
    interview = Interview(BASICS, limit=12)
    channel = ClaudeCodeChannel()
    while interview.needs_round:
        interview.take_round(channel.run(interview.round_request()))
        while interview.current is not None:
            interview.answer(ANSWERS[interview.current.item])

    assert interview.topic_questions >= 1
