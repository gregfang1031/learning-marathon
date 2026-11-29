"""Tests for the evaluation's scoring code, with made-up plans (no AI calls)."""

from datetime import date

from learners import LEARNERS
from scoring import (
    JudgeReply,
    LearnerResult,
    Score,
    TrackVerdict,
    fits_time,
    free_where_asked,
    judge_request,
    judged,
    links_load,
    report,
)

from learning_marathon.ai.channel import Tier
from learning_marathon.core.plan import (
    GroundedModule,
    ModuleOutline,
    PlanOutline,
    SourceDraft,
    TrackDraft,
)
from learning_marathon.storage.marathons import MarathonBasics

BASICS = MarathonBasics("Drawing", "A portrait", 2, date(2026, 12, 7), date(2027, 1, 3))


def source(url: str, needs: str) -> SourceDraft:
    return SourceDraft(title=url, url=url, kind="video", why="", needs=needs)


MODULE = GroundedModule(
    tracks=[
        TrackDraft(
            title="Lines",
            knowledge="Steady lines.",
            steps=["Draw ten lines."],
            minutes=20,
            sources=[
                source("https://a.example/free", "Free, in a browser"),
                source("https://a.example/paid", "Paid app, Procreate"),
            ],
        )
    ],
    dropped_sources=1,
)


def test_the_plan_must_fit_the_learners_time() -> None:
    def outline(minutes: int) -> PlanOutline:
        module = ModuleOutline(
            title="M", focus="F", builds_on="", outcome="O", minutes=minutes
        )
        return PlanOutline(overview="", modules=[module])

    assert fits_time(outline(400), BASICS).passed == 1  # 4 weeks x 2 hours = 480
    assert fits_time(outline(600), BASICS).passed == 0


def test_every_source_must_be_free_when_the_learner_said_free_only() -> None:
    score = free_where_asked(MODULE, free_only=True)
    assert (score.passed, score.total) == (1, 2)
    assert score.notes == ("https://a.example/paid: Paid app, Procreate",)
    assert free_where_asked(MODULE, free_only=False).text == "n/a"


def test_links_are_opened_and_must_load() -> None:
    codes = {"https://a.example/free": "200", "https://a.example/paid": "404"}
    score = links_load(MODULE, codes.__getitem__)
    assert (score.passed, score.total) == (1, 2)
    assert score.notes == ("https://a.example/paid (404)",)


def test_the_judge_sees_what_the_learner_has_and_each_track() -> None:
    request = judge_request("an iPad only", "20 minutes", MODULE)
    assert request.tier is Tier.STRONG and not request.web_search
    assert "<learner_has>" in request.task and "an iPad only" in request.task
    assert "needs: Paid app, Procreate" in request.task


def test_the_judges_verdicts_become_two_scores() -> None:
    reply = JudgeReply(
        tracks=[
            TrackVerdict(
                title="Lines",
                usable=False,
                usable_note="Needs Procreate.",
                one_sitting=True,
                one_sitting_note="Ten minutes.",
            )
        ]
    )
    usable, sitting = judged(reply)
    assert usable == Score(
        "Usable with what they have", 0, 1, ("Lines: Needs Procreate.",)
    )
    assert sitting == Score("Doable in one sitting", 1, 1, ())


def test_the_report_is_a_table_with_what_failed_below() -> None:
    result = LearnerResult(
        "iPad beginner", [Score("Free if asked", 1, 2, ("x: paid",))], 1, 61.4
    )
    text = report([result], "2026-11-29")
    assert "| iPad beginner | 1/2 | 1 | 61 |" in text
    assert "- Free if asked: x: paid" in text


def test_each_made_up_learner_has_a_full_interview() -> None:
    assert len(LEARNERS) == 3
    for learner in LEARNERS:
        assert len(learner.interview.turns) == 8  # every checklist item answered
        assert learner.has and learner.session
