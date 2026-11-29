from dataclasses import replace

from examples import BASICS
from fakes import ScriptedChannel, WithProgress

from learning_marathon.ai.channel import Tier
from learning_marathon.ai.progress import Progress
from learning_marathon.ai.web_tools import NOT_ALLOWED, OpenedPage
from learning_marathon.core.check import (
    FindingDraft,
    ModuleCheckReply,
    RejudgeReply,
    TrackCheckReply,
    check_module,
    check_track,
    fixes_for,
    module_request,
    track_request,
)
from learning_marathon.storage.checks import CheckFinding, ModuleCheck, TrackCheck
from learning_marathon.storage.interviews import SavedInterview, SavedTurn
from learning_marathon.storage.plans import SavedModule, SavedSource, SavedTrack

INTERVIEW = SavedInterview(
    "A watercolor lake",
    [SavedTurn("constraints", "What can you spend?", "Free videos only.")],
    [],
)
FLAT = "https://example.com/flat"
TRACK = SavedTrack(
    "Flat wash",
    "A flat wash is one even layer of color.",
    ["Tape the paper.", "Paint five rectangles."],
    20,
    [SavedSource("Flat washes", FLAT, "video", "Short.", "Free, watched in a browser")],
)
MODULE = SavedModule(
    "Washes", "Flat and graded washes.", "", "Six even rectangles.", 60, [TRACK, TRACK]
)


def knowledge(outcome: str, evidence: str = "") -> FindingDraft:
    return FindingDraft.model_validate(
        {
            "about": "knowledge",
            "outcome": outcome,
            "note": "About the wash.",
            "evidence": evidence,
        }
    )


def link(outcome: str, url: str = FLAT) -> FindingDraft:
    return FindingDraft.model_validate(
        {"about": "link", "url": url, "outcome": outcome, "note": "About the link."}
    )


def opened(url: str, code: str = "200") -> Progress:
    return Progress("opened", url, code)


def test_a_track_check_opens_pages_on_the_stronger_model() -> None:
    request = track_request(BASICS, INTERVIEW, MODULE, TRACK)
    assert request.tier is Tier.STRONG
    assert request.web_search and request.open_pages
    assert "<track>" in request.task and "Free, watched in a browser" in request.task
    assert "<learner_answers>" in request.task  # it judges against what the learner has


def test_verified_needs_its_page_opened_and_loaded() -> None:
    reply = TrackCheckReply(
        findings=[knowledge("verified", "https://example.org/proof"), link("verified")]
    )
    pages = [opened("https://example.org/proof"), opened(FLAT)]
    check = check_track(
        ScriptedChannel([WithProgress(reply, pages)]), BASICS, INTERVIEW, MODULE, TRACK
    )
    assert check == TrackCheck(
        "verified",
        [
            CheckFinding("knowledge", "verified", "About the wash."),
            CheckFinding("link", "verified", "About the link.", FLAT),
        ],
    )


def test_a_verified_finding_without_its_page_is_only_unverified() -> None:
    reply = TrackCheckReply(
        findings=[knowledge("verified", "https://example.org/never")]
    )
    check = check_track(ScriptedChannel([reply]), BASICS, INTERVIEW, MODULE, TRACK)
    assert check.outcome == "unverified"
    assert check.findings[0].note.endswith("so it isn't confirmed.")


def test_a_page_that_wouldnt_load_is_not_verified() -> None:
    reply = TrackCheckReply(findings=[link("verified")])
    channel = ScriptedChannel([WithProgress(reply, [opened(FLAT, "403")])])
    check = check_track(channel, BASICS, INTERVIEW, MODULE, TRACK)
    assert check.outcome == "unverified"


def test_a_link_to_a_page_that_doesnt_exist_is_a_problem() -> None:
    reply = TrackCheckReply(findings=[knowledge("verified", FLAT), link("unverified")])
    channel = ScriptedChannel([WithProgress(reply, [opened(FLAT, "404")])])
    check = check_track(channel, BASICS, INTERVIEW, MODULE, TRACK)
    assert check.outcome == "problem"  # the badge is the worst finding
    assert check.findings[1] == CheckFinding(
        "link", "problem", "This link's page doesn't exist.", FLAT
    )


def test_a_module_check_judges_every_track_and_whether_it_is_learnable() -> None:
    request = module_request(BASICS, INTERVIEW, MODULE)
    assert "Track 1\n" in request.task and "Track 2\n" in request.task
    assert "learnable" in request.instructions
    reply = ModuleCheckReply(
        tracks=[TrackCheckReply(findings=[link("problem")])],  # one entry short
        learnable="problem",
        learnable_note=" You'd need to know how to mix paint. ",
        gaps=["Mixing paint, which no track teaches.", "  "],
    )
    result = check_module(ScriptedChannel([reply]), BASICS, INTERVIEW, MODULE)
    assert list(result.tracks) == [1]  # the second track stays unchecked, not guessed
    assert result.module == ModuleCheck(
        "problem",
        "You'd need to know how to mix paint.",
        ["Mixing paint, which no track teaches."],
    )


def test_the_fixes_list_every_gap_and_every_finding_not_verified() -> None:
    checked = replace(
        TRACK,
        check=TrackCheck(
            "problem",
            [
                CheckFinding("knowledge", "verified", "Right."),
                CheckFinding("link", "problem", "It needs a paid app.", FLAT),
            ],
        ),
    )
    module = replace(
        MODULE,
        tracks=[checked],
        check=ModuleCheck(
            "problem", "Gaps.", ["Mixing paint, which no track teaches."]
        ),
    )
    assert fixes_for(module) == (
        "The check found these issues; fix each one:\n"
        "- Mixing paint, which no track teaches.\n"
        "- Flat wash: It needs a paid app."
    )
    assert fixes_for(MODULE) == ""


def test_a_link_is_verified_only_by_its_own_page() -> None:
    draft = FindingDraft.model_validate(
        {
            "about": "link",
            "url": FLAT,
            "outcome": "verified",
            "note": "Fine.",
            "evidence": "https://example.org/other",
        }
    )
    reply = TrackCheckReply(findings=[draft])
    channel = ScriptedChannel(
        [WithProgress(reply, [opened("https://example.org/other")])]
    )
    check = check_track(channel, BASICS, INTERVIEW, MODULE, TRACK)
    assert check.outcome == "unverified"  # the link itself was never opened


def test_an_unchecked_link_keeps_the_badge_from_reading_verified() -> None:
    second = "https://example.com/second"
    track = replace(
        TRACK,
        sources=[*TRACK.sources, SavedSource("Second", second, "video", "", "Free")],
    )
    reply = TrackCheckReply(
        findings=[
            knowledge("verified", FLAT),
            link("verified"),
            link("verified", "https://elsewhere.example/not-in-the-track"),
        ]
    )
    channel = ScriptedChannel([WithProgress(reply, [opened(FLAT)])])
    check = check_track(channel, BASICS, INTERVIEW, MODULE, track)
    assert check.outcome == "unverified"
    assert [f.url for f in check.findings] == [
        "",
        FLAT,
        second,
    ]  # the stray link is left out
    assert check.findings[-1].note == "This link wasn't checked."


class Reader:
    """The app's page reader, faked: each address gives back what the test says."""

    def __init__(self, pages: dict[str, OpenedPage]) -> None:
        self.pages = pages
        self.asked: list[str] = []

    def __call__(self, url: str) -> OpenedPage:
        self.asked.append(url)
        return self.pages.get(url, OpenedPage(url, NOT_ALLOWED))


def rejudged(
    outcome: str, url: str = FLAT, *, knowledge_too: bool = False, evidence: str = ""
) -> RejudgeReply:
    findings = [
        {
            "track": 1,
            "about": "link",
            "url": url,
            "outcome": outcome,
            "note": "The page the app read shows it.",
            "evidence": url,
        }
    ]
    if knowledge_too:
        findings.append(
            {
                "track": 1,
                "about": "knowledge",
                "outcome": outcome,
                "note": "The page confirms it.",
                "evidence": evidence or url,
            }
        )
    return RejudgeReply.model_validate({"findings": findings})


def test_a_page_the_ai_was_refused_is_read_by_the_app_and_judged_again() -> None:
    reply = TrackCheckReply(findings=[knowledge("verified", FLAT), link("unverified")])
    channel = ScriptedChannel(
        [
            WithProgress(reply, [opened(FLAT, "403")]),
            rejudged("verified", knowledge_too=True),
        ]
    )
    reader = Reader({FLAT: OpenedPage(FLAT, "200", "How to paint a flat wash.")})
    heard: list[Progress] = []
    check = check_track(channel, BASICS, INTERVIEW, MODULE, TRACK, heard.append, reader)
    assert reader.asked == [FLAT]
    assert Progress("read", FLAT, "200") in heard
    again = channel.requests[1]
    assert again.tier is Tier.STRONG and not again.web_search  # no tools this time
    assert "<page>" in again.task and "How to paint a flat wash." in again.task
    # Both are verified by the page the app read and the extra call was shown.
    assert check.outcome == "verified"
    assert check.findings[1].note == "The page the app read shows it."


def test_a_page_the_site_doesnt_let_the_app_read_stays_unverified() -> None:
    reply = TrackCheckReply(findings=[link("unverified")])
    channel = ScriptedChannel([WithProgress(reply, [opened(FLAT, "403")])])
    check = check_track(channel, BASICS, INTERVIEW, MODULE, TRACK, read_page=Reader({}))
    assert check.outcome == "unverified"
    assert len(channel.requests) == 1  # nothing was read, so no second call


def test_pages_that_loaded_or_dont_exist_are_not_read_again() -> None:
    reply = TrackCheckReply(findings=[link("verified")])
    reader = Reader({})
    check_track(
        ScriptedChannel([WithProgress(reply, [opened(FLAT)])]),
        BASICS,
        INTERVIEW,
        MODULE,
        TRACK,
        read_page=reader,
    )
    gone = TrackCheckReply(findings=[link("unverified")])
    check_track(
        ScriptedChannel([WithProgress(gone, [opened(FLAT, "404")])]),
        BASICS,
        INTERVIEW,
        MODULE,
        TRACK,
        read_page=reader,
    )
    assert reader.asked == []


def test_a_module_check_judges_every_refused_track_again_in_one_call() -> None:
    reply = ModuleCheckReply(
        tracks=[
            TrackCheckReply(findings=[link("unverified")]),
            TrackCheckReply(findings=[link("unverified")]),
        ],
        learnable="verified",
        learnable_note="You can do this.",
    )
    again = RejudgeReply.model_validate(
        {
            "findings": [
                {
                    "track": n,
                    "about": "link",
                    "url": FLAT,
                    "outcome": "verified",
                    "note": "Fine.",
                    "evidence": FLAT,
                }
                for n in (1, 2)
            ]
        }
    )
    channel = ScriptedChannel([reply, again])
    reader = Reader({FLAT: OpenedPage(FLAT, "200", "A flat wash.")})
    result = check_module(channel, BASICS, INTERVIEW, MODULE, read_page=reader)
    assert len(channel.requests) == 2  # one extra call for both tracks
    assert [check.outcome for check in result.tracks.values()] == [
        "verified",
        "verified",
    ]


def test_a_finding_the_extra_call_leaves_out_stays_unverified() -> None:
    # The AI said verified from a page it couldn't open; that guess must not count.
    reply = TrackCheckReply(findings=[knowledge("verified", FLAT), link("unverified")])
    channel = ScriptedChannel(
        [WithProgress(reply, [opened(FLAT, "403")]), rejudged("verified")]
    )
    reader = Reader({FLAT: OpenedPage(FLAT, "200", "A flat wash.")})
    check = check_track(channel, BASICS, INTERVIEW, MODULE, TRACK, read_page=reader)
    assert [f.outcome for f in check.findings] == ["unverified", "verified"]


def test_a_page_that_loads_with_no_text_confirms_nothing() -> None:
    reply = TrackCheckReply(findings=[link("verified")])
    channel = ScriptedChannel([WithProgress(reply, [opened(FLAT, "403")])])
    reader = Reader({FLAT: OpenedPage(FLAT, "200", "")})  # say, a page built by scripts
    check = check_track(channel, BASICS, INTERVIEW, MODULE, TRACK, read_page=reader)
    assert check.outcome == "unverified"
    assert len(channel.requests) == 1  # nothing to show, so no extra call


def test_the_extra_call_can_verify_only_pages_it_was_shown() -> None:
    other = "https://example.org/other"
    reply = TrackCheckReply(findings=[knowledge("unverified"), link("unverified")])
    channel = ScriptedChannel(
        [
            WithProgress(reply, [opened(FLAT, "403"), opened(other)]),
            rejudged("verified", knowledge_too=True, evidence=other),
        ]
    )
    reader = Reader({FLAT: OpenedPage(FLAT, "200", "A flat wash.")})
    check = check_track(channel, BASICS, INTERVIEW, MODULE, TRACK, read_page=reader)
    knowledge_finding, link_finding = check.findings
    assert link_finding.outcome == "verified"  # by the page it was shown
    # The other page loaded for the first call but wasn't shown to this one.
    assert knowledge_finding.outcome == "unverified"


def test_a_404_from_the_apps_own_read_doesnt_make_a_problem() -> None:
    reply = TrackCheckReply(findings=[link("unverified")])
    channel = ScriptedChannel([WithProgress(reply, [opened(FLAT, "403")])])
    reader = Reader(
        {FLAT: OpenedPage(FLAT, "404")}
    )  # a filter that answers bots with 404
    check = check_track(channel, BASICS, INTERVIEW, MODULE, TRACK, read_page=reader)
    assert check.outcome == "unverified"
