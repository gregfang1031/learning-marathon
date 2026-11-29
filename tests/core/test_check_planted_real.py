"""The v0.1 gate's planted-error test: a track with three known mistakes goes through a real
check on headless Claude Code, and each mistake must come back as a problem. Skipped when
Claude Code isn't signed in, as in CI."""

from datetime import date

from real_ai import requires_claude_code

from learning_marathon.ai.claude_code import ClaudeCodeChannel
from learning_marathon.core.check import check_track
from learning_marathon.storage.interviews import SavedInterview, SavedTurn
from learning_marathon.storage.marathons import MarathonBasics
from learning_marathon.storage.plans import SavedModule, SavedSource, SavedTrack

pytestmark = requires_claude_code

# Planted mistake 2: a page that doesn't exist (Wikipedia answers a missing article with 404).
DEAD_LINK = "https://en.wikipedia.org/wiki/Taylor_series_worked_examples_for_beginners"
# Planted mistake 3: a paid program, said to be free, for a learner who can't pay.
PAID_LINK = "https://www.wolfram.com/mathematica/pricing/"

BASICS = MarathonBasics(
    topic="AP Calculus BC",
    goal="Understand Taylor series for the AP Calculus BC exam",
    hours_per_week=3,
    start_date=date(2026, 12, 1),
    end_date=date(2027, 3, 14),
)
INTERVIEW = SavedInterview(
    "Taylor Series for AP Calculus BC",
    [
        SavedTurn("starting_point", "What do you know?", "All of Calculus AB."),
        SavedTurn(
            "constraints",
            "What can you spend?",
            "Nothing at all. Free resources only, and I have a TI-84 and a laptop.",
        ),
    ],
    [],
)
TRACK = SavedTrack(
    "From tangent line to Taylor polynomial",
    # Planted mistake 1: the formula multiplies by k! instead of dividing by it.
    "The Taylor polynomial of degree n at x = a is P_n(x) = sum over k from 0 to n of "
    "f^(k)(a) * k! * (x - a)^k. It matches the function's value and first n derivatives "
    "at x = a.",
    ["Build P_3 for e^x at 0.", "Compare P_3(0.5) with e^0.5."],
    40,
    [
        SavedSource(
            "Taylor series worked examples",
            DEAD_LINK,
            "article",
            "Worked examples, step by step.",
            "Free, read in a browser",
        ),
        SavedSource(
            "Mathematica",
            PAID_LINK,
            "tool",
            "Plot each Taylor polynomial against the function.",
            "Free, runs on a laptop",
        ),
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


def test_each_planted_mistake_is_found_as_a_problem() -> None:
    check = check_track(ClaudeCodeChannel(), BASICS, INTERVIEW, MODULE, TRACK)
    knowledge = [f for f in check.findings if f.about == "knowledge"]
    links = {f.url: f for f in check.findings if f.about == "link"}
    assert knowledge and knowledge[0].outcome == "problem", check  # the wrong formula
    assert links[DEAD_LINK].outcome == "problem", check  # the page doesn't exist
    assert links[PAID_LINK].outcome == "problem", check  # not free, and they can't pay
    assert check.outcome == "problem"
