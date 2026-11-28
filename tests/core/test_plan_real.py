"""The plan prompts on a real model (headless Claude Code); skipped when it isn't signed in."""

from datetime import date

from examples import BASICS
from real_ai import requires_claude_code

from learning_marathon.ai.claude_code import ClaudeCodeChannel
from learning_marathon.ai.progress import Progress
from learning_marathon.core.plan import (
    ModuleOutline,
    PlanOutline,
    schedule,
    write_module,
    write_outline,
)
from learning_marathon.storage.interviews import SavedFinding, SavedInterview, SavedTurn
from learning_marathon.storage.marathons import MarathonBasics

pytestmark = requires_claude_code

INTERVIEW = SavedInterview(
    title="A watercolor lake",
    turns=[
        SavedTurn(
            "starting_point", "Have you painted before?", "Never with watercolor."
        ),
        SavedTurn(
            "constraints", "What can you spend?", "Under 40 dollars, free videos only."
        ),
        SavedTurn("session_length", "How long are your sessions?", "About 20 minutes."),
    ],
    findings=[
        SavedFinding(
            "finish_line", "hang one A4 mountain lake painting in your hallway", None
        ),
        SavedFinding("starting_point", "never having painted with watercolor", None),
        SavedFinding("constraints", "under 40 dollars and free videos only", None),
        SavedFinding("session_length", "short, about 20 minutes", None),
    ],
)


def test_a_real_outline_fits_the_learners_time() -> None:
    outline = write_outline(ClaudeCodeChannel(), BASICS, INTERVIEW)

    assert 1 <= len(outline.modules) <= 20
    assert all(module.focus and module.outcome for module in outline.modules)
    plan = schedule([module.minutes for module in outline.modules], BASICS)
    # Asked for 80% of the time, the outline must fit with room to spare.
    assert plan.fits
    assert plan.total_minutes >= plan.available_minutes * 0.6


def test_a_real_module_cites_only_links_its_searches_found() -> None:
    channel = ClaudeCodeChannel()
    outline = write_outline(channel, BASICS, INTERVIEW)
    heard: list[Progress] = []

    written = write_module(channel, BASICS, INTERVIEW, outline, 1, heard.append)

    searches = [event for event in heard if event.kind == "search"]
    found = {event.text for event in heard if event.kind == "found"}
    assert searches, "the module should be written with web search"
    assert written.tracks
    cited = [source for track in written.tracks for source in track.sources]
    assert cited, "at least one source should survive grounding"
    assert all(source.url in found for source in cited)  # kept as the search gave them
    assert len(cited) >= written.dropped_sources  # most links were real search results


DRAWING = MarathonBasics(
    "Digital drawing",
    "Draw a portrait of my cat",
    3,
    date(2026, 12, 1),
    date(2027, 2, 28),
)
NO_TABLET = SavedInterview(
    title="A digital portrait of my cat",
    turns=[
        SavedTurn(
            "constraints",
            "What can you spend, and what do you draw on?",
            "Nothing, free only, no trials. A Windows laptop and a mouse, no tablet or iPad.",
        ),
    ],
    findings=[
        SavedFinding(
            "constraints",
            "free only, no trials; a Windows laptop and a mouse, no tablet or iPad",
            None,
        ),
        SavedFinding("starting_point", "has never drawn digitally", None),
    ],
)
FIRST_STROKES = PlanOutline(
    overview="Set up a free drawing app, then shapes, then the portrait.",
    modules=[
        ModuleOutline(
            title="Set up and first strokes",
            focus="Install a free drawing app and get used to drawing with a mouse.",
            builds_on="",
            outcome="A page of clean lines, circles and shaded shapes.",
            minutes=120,
        )
    ],
)


def test_a_real_module_keeps_to_what_the_learner_has_and_can_spend() -> None:
    written = write_module(ClaudeCodeChannel(), DRAWING, NO_TABLET, FIRST_STROKES, 1)

    cited = [source for track in written.tracks for source in track.sources]
    assert cited, "at least one source should survive grounding"
    for source in cited:
        assert source.needs.lower().startswith("free"), source
        described = f"{source.title} {source.needs}".lower()
        for beyond in ("trial", "paid", "ipad", "procreate"):
            assert beyond not in described, source
