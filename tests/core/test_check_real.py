"""A real check on headless Claude Code; skipped when it isn't signed in."""

from datetime import date

from real_ai import requires_claude_code

from learning_marathon.ai.claude_code import ClaudeCodeChannel
from learning_marathon.ai.progress import Progress
from learning_marathon.core.check import check_track
from learning_marathon.storage.interviews import SavedInterview, SavedTurn
from learning_marathon.storage.marathons import MarathonBasics
from learning_marathon.storage.plans import SavedModule, SavedSource, SavedTrack

pytestmark = requires_claude_code

OPENSTAX = (
    "https://openstax.org/books/calculus-volume-2/pages/6-3-taylor-and-maclaurin-series"
)
BASICS = MarathonBasics(
    topic="AP Calculus BC",
    goal="Understand Taylor series for the AP Calculus BC exam",
    hours_per_week=3,
    start_date=date(2026, 11, 23),
    end_date=date(2027, 3, 14),
)
INTERVIEW = SavedInterview(
    "Taylor Series for AP Calculus BC",
    [
        SavedTurn("starting_point", "What do you know?", "All of Calculus AB."),
        SavedTurn("constraints", "What can you use?", "Free resources and a TI-84."),
    ],
    [],
)
TRACK = SavedTrack(
    "From tangent line to Taylor polynomial",
    "A Taylor polynomial P_n(x) = sum of f^(k)(a)/k! (x - a)^k matches a function's value "
    "and its first n derivatives at x = a. Centered at a = 0 it is a Maclaurin polynomial.",
    ["Build P_3 for e^x at 0.", "Compare P_3(0.5) with e^0.5."],
    40,
    [
        SavedSource(
            "6.3 Taylor and Maclaurin Series",
            OPENSTAX,
            "book",
            "A free textbook section with worked examples.",
            "Free, read in a browser",
        )
    ],
)
MODULE = SavedModule(
    "Taylor polynomials",
    "Build a polynomial that matches a function at a point.",
    "",
    "Write P_n for any function at any center.",
    150,
    [TRACK],
)


def test_a_real_check_opens_the_link_and_finds_a_true_track_sound() -> None:
    heard: list[Progress] = []
    check = check_track(
        ClaudeCodeChannel(), BASICS, INTERVIEW, MODULE, TRACK, heard.append
    )
    opened = [p for p in heard if p.kind == "opened"]
    assert opened, "the check should open at least one page"
    links = [f for f in check.findings if f.about == "link"]
    assert links, "there should be a finding about the link"
    # The knowledge is true and the free textbook is usable, so nothing is a problem.
    assert all(f.outcome != "problem" for f in check.findings), check
