"""Tests for the rubric scoring of the baseline and profile evaluations (no real AI calls)."""

import pytest
from baseline import describe_plainly
from fakes import ScriptedChannel
from profiles import PROFILES
from rubric import (
    LINK_INSTRUCTIONS,
    RUBRIC_INSTRUCTIONS,
    LinkReply,
    PageVerdict,
    RubricReply,
    RubricTrack,
    TrackScores,
    averages,
    combine,
    judged_pages,
    link_request,
    link_scores,
    remembered,
    rubric_request,
    score_module,
)

from learning_marathon.ai.channel import Tier
from learning_marathon.ai.web_tools import FAILED, NOT_ALLOWED, OpenedPage
from learning_marathon.core.plan import GroundedModule, SourceDraft, TrackDraft

LEARNER = PROFILES[0]


def track(title: str, *urls: str) -> TrackDraft:
    return TrackDraft(
        title=title,
        knowledge="k",
        steps=["Do it."],
        minutes=20,
        sources=[
            SourceDraft(title=url, url=url, kind="video", why="", needs="Free")
            for url in urls
        ],
    )


MODULE = GroundedModule(
    tracks=[
        track("Links", "https://a.example/ok", "https://a.example/gone"),
        track("Blocked", "https://b.example/403", "https://b.example/robots"),
        track("Practice"),
    ],
    dropped_sources=0,
)
PAGES = {
    "https://a.example/ok": OpenedPage("https://a.example/ok", "200", "How to do it."),
    "https://a.example/gone": OpenedPage("https://a.example/gone", "404"),
    "https://b.example/403": OpenedPage("https://b.example/403", "403"),
    "https://b.example/robots": OpenedPage("https://b.example/robots", NOT_ALLOWED),
}


def judged(title: str, level: int) -> RubricTrack:
    return RubricTrack(
        title=title,
        usable=level,
        usable_note="u",
        goal=level,
        goal_note="g",
        sitting=level,
        sitting_note="s",
        start=level,
        start_note="t",
    )


def test_a_gone_link_scores_1_a_refused_one_3_and_a_loaded_one_is_judged() -> None:
    channel = ScriptedChannel(
        [LinkReply(pages=[PageVerdict(page=1, score=5, note="Teaches it.")])]
    )
    scores = link_scores(channel, LEARNER, MODULE, PAGES.__getitem__)
    assert [s for s, _ in scores[0]] == [1, 5]
    assert [s for s, _ in scores[1]] == [3, 3]  # a 403 and robots.txt: can't tell
    assert 2 not in scores  # no links
    request = channel.requests[0]
    assert request.instructions.endswith(LINK_INSTRUCTIONS) or (
        LINK_INSTRUCTIONS in request.instructions
    )
    assert not request.web_search and not request.open_pages
    assert "<page>\nPage 1\nTrack: Links" in request.task
    assert "How to do it." in request.task
    assert request.task.count("<page>") == 1  # only the page that loaded is judged


def test_no_loaded_page_means_no_link_judge_call() -> None:
    module = GroundedModule([track("Gone", "https://x.example/a")], 0)
    channel = ScriptedChannel([])
    scores = link_scores(channel, LEARNER, module, lambda url: OpenedPage(url, FAILED))
    assert scores == {0: [(1, "https://x.example/a: gone (failed)")]}
    assert channel.requests == []


def test_the_weighted_total_scales_up_when_a_track_has_no_links() -> None:
    four = {"usable": 4.0, "goal": 4.0, "sitting": 4.0, "start": 4.0}
    assert TrackScores("t", {**four, "links": 2.0}, {}).total == pytest.approx(3.5)
    assert TrackScores("t", four, {}).total == pytest.approx(4.0)
    mixed = TrackScores("t", {"usable": 5, "goal": 1, "sitting": 3, "start": 3}, {})
    # Without links: usable 25, goal 20, sitting 15, start 15, out of 75.
    assert mixed.total == pytest.approx((25 * 5 + 20 * 1 + 15 * 3 + 15 * 3) / 75)


def test_each_criterion_is_averaged_and_links_only_where_scored() -> None:
    reply = RubricReply(
        tracks=[judged("Links", 5), judged("Blocked", 3), judged("P", 1)]
    )
    links = {0: [(1, "gone"), (5, "ok")], 1: [(3, "403")]}
    tracks = combine(reply, MODULE, links)
    assert tracks[0].scores["links"] == 3 and "links" not in tracks[2].scores
    means = averages(tracks)
    assert means["links"] == 3.0  # tracks 1 and 2 only
    assert means["usable"] == 3.0
    # Totals: 4.5 (links 3 at 25%, the rest 5), 3, and 1 (no links).
    assert means["total"] == pytest.approx(round((4.5 + 3 + 1) / 3, 2))


def test_a_judge_that_skips_a_track_is_the_wrong_shape() -> None:
    reply = RubricReply(tracks=[judged("Links", 5)])
    with pytest.raises(ValueError, match="scored 1 tracks of 3"):
        combine(reply, MODULE, {})


def test_scores_outside_1_to_5_are_refused() -> None:
    with pytest.raises(ValueError):
        judged("x", 6)
    with pytest.raises(ValueError):
        PageVerdict(page=1, score=0, note="")


def test_the_judge_sees_the_full_profile_and_the_written_levels() -> None:
    request = rubric_request(LEARNER, MODULE)
    assert request.tier is Tier.STRONG and not request.web_search
    assert f"Goal: {LEARNER.basics.goal}" in request.task
    assert f"What they have: {LEARNER.has}" in request.task
    scope = next(t for t in LEARNER.interview.turns if t.item == "scope")
    assert f"- {scope.question} {scope.answer}" in request.task  # every answer
    assert "- 3: it needs one thing that's easy to get" in RUBRIC_INSTRUCTIONS


def test_scoring_a_module_takes_the_rubric_then_the_link_judge() -> None:
    channel = ScriptedChannel(
        [
            RubricReply(
                tracks=[judged("Links", 4), judged("Blocked", 4), judged("P", 4)]
            ),
            LinkReply(pages=[PageVerdict(page=1, score=5, note="ok")]),
        ]
    )
    tracks = score_module(channel, LEARNER, MODULE, PAGES.__getitem__)
    assert [t.scores.get("links") for t in tracks] == [3, 3, None]


def test_the_main_baseline_is_given_only_the_basics() -> None:
    basics = describe_plainly(LEARNER, "basics")
    assert LEARNER.basics.goal in basics
    assert "Some questions about me" not in basics
    with_answers = describe_plainly(LEARNER, "interview")
    assert with_answers.startswith(basics)
    assert str(LEARNER.interview.turns[0].answer) in with_answers


def test_the_chess_learner_says_they_have_a_lichess_account() -> None:
    chess = next(p for p in PROFILES if p.name.startswith("Chess"))
    assert "Lichess account" in chess.has


def test_a_link_judge_that_skips_a_page_is_asked_again_then_refused() -> None:
    request = link_request(LEARNER, MODULE, [])
    skipped = LinkReply(pages=[PageVerdict(page=1, score=5, note="ok")])
    whole = LinkReply(
        pages=[
            PageVerdict(page=2, score=4, note="ok"),
            PageVerdict(page=1, score=5, note="ok"),
        ]
    )
    assert set(judged_pages(ScriptedChannel([skipped, whole]), request, 2)) == {1, 2}
    with pytest.raises(ValueError, match="each of the 2 pages once"):
        judged_pages(ScriptedChannel([skipped, skipped]), request, 2)


def test_each_link_is_opened_once_for_every_score() -> None:
    opened: list[str] = []

    def open_page(url: str) -> OpenedPage:
        opened.append(url)
        return OpenedPage(url, "404")

    page = remembered(open_page)
    page("https://x.example/a")
    page("https://x.example/a")
    assert opened == ["https://x.example/a"]
