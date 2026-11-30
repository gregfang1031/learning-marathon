"""A baseline to compare the app against: one plain chat request for the same learners.

The request goes to the same channel, model and tier the app writes modules with, may search
the web, and must answer in the same shape as the app's module writer (`ModuleDetail`), so the
app's own scorers apply unchanged. What it leaves out is the app's pipeline: no interview
structure, no outline, no teaching instructions, no ground rules, and no link grounding. Every
link the model gives is kept; the call's search results are collected only to count how many
links came from a search.
"""

from collections.abc import Callable
from dataclasses import dataclass, field

from learners import Learner
from scoring import Score, free_where_asked, judge_request, judged, links_load

from learning_marathon.ai.channel import AiRequest, Channel, Tier
from learning_marathon.core.guardrails import FoundLinks, ask_ai
from learning_marathon.core.plan import GroundedModule, ModuleDetail

# A minimal system prompt, as in a plain chat. It replaces Claude Code's own coding prompt.
PLAIN_INSTRUCTIONS = "You are a helpful assistant."

PLAIN_REQUEST = (
    "Make me the first module of a study plan to reach this goal. Split it into study "
    "sessions with what to learn, steps, minutes, and one or two links to learn from each, "
    "with what each link costs and needs."
)


def describe_plainly(learner: Learner) -> str:
    """Everything the app knew about the learner, as one plain paragraph."""
    basics = learner.basics
    answers = " ".join(
        f"{turn.question} {turn.answer}"
        for turn in learner.interview.turns
        if turn.answer is not None
    )
    return (
        f"I want to learn {basics.topic}. My goal: {basics.goal}. I have "
        f"{basics.hours_per_week:g} hours a week, from {basics.start_date} to "
        f"{basics.end_date}. Some questions about me, with my answers: {answers}"
    )


def baseline_request(learner: Learner) -> AiRequest[ModuleDetail]:
    task = f"{describe_plainly(learner)}\n\n{PLAIN_REQUEST}"
    return AiRequest(
        PLAIN_INSTRUCTIONS, task, ModuleDetail, Tier.STANDARD, web_search=True
    )


@dataclass(frozen=True)
class BaselineModule:
    module: GroundedModule  # every link kept, none dropped
    not_from_search: int  # links that no search in the call returned


def write_baseline(channel: Channel, learner: Learner) -> BaselineModule:
    found = FoundLinks()
    detail = ask_ai(channel, baseline_request(learner), found)
    sources = [source for track in detail.tracks for source in track.sources]
    missing = sum(1 for source in sources if found.link_for(source.url) is None)
    return BaselineModule(GroundedModule(detail.tracks, 0), missing)


@dataclass
class BaselineResult:
    name: str
    tracks: int = 0
    links_total: int = 0
    links_load: int = 0
    links_not_from_search: int = 0
    free_ok: int = 0
    free_total: int = 0
    usable_ok: int = 0
    usable_total: int = 0
    sitting_ok: int = 0
    sitting_total: int = 0
    seconds: float = 0.0  # the writing call alone, not the scoring
    notes: list[str] = field(default_factory=list)


def score_baseline(
    channel: Channel,
    learner: Learner,
    written: BaselineModule,
    seconds: float,
    open_page: Callable[[str], str],
) -> BaselineResult:
    """Score the module with the app evaluation's own scorers and judge."""
    module = written.module
    free = free_where_asked(module, learner.free_only)
    loads = links_load(module, open_page)
    usable, sitting = judged(
        ask_ai(channel, judge_request(learner.has, learner.session, module))
    )
    return BaselineResult(
        name=learner.name,
        tracks=len(module.tracks),
        links_total=loads.total,
        links_load=loads.passed,
        links_not_from_search=written.not_from_search,
        free_ok=free.passed,
        free_total=free.total,
        usable_ok=usable.passed,
        usable_total=usable.total,
        sitting_ok=sitting.passed,
        sitting_total=sitting.total,
        seconds=round(seconds, 1),
        notes=failure_notes([free, loads, usable, sitting]),
    )


def failure_notes(scores: list[Score]) -> list[str]:
    return [
        f"{score.name}: {note}"
        for score in scores
        if score.passed < score.total
        for note in score.notes
    ]


def ratio(passed: int, total: int) -> str:
    return f"{passed}/{total}" if total else "n/a"


def report(results: list[BaselineResult], day: str, wall_seconds: float) -> str:
    """The baseline's results as Markdown: design, table, totals, then failure notes."""
    lines = [
        f"# Baseline results, {day}",
        "",
        (
            "What a plain single chat request produces for the same eight learners as the "
            "app's evaluation (`evals/profiles.py`), scored with the same code "
            "(`evals/scoring.py`), so the two can be compared side by side."
        ),
        "",
        "How the comparison is kept fair:",
        "",
        (
            "- Same channel, model and tier the app writes modules with (headless Claude "
            "Code, `Tier.STANDARD`), with web search allowed, and the same reply shape as "
            "the app's module writer (`ModuleDetail`), so the same scorers apply."
        ),
        (
            "- The same facts about each learner: topic, goal, hours per week, dates and "
            "every interview answer, given as one plain paragraph."
        ),
        (
            "- None of the app's pipeline: no interview structure, no outline step, no "
            "teaching instructions, no ground rules and no link grounding. The system "
            f'prompt is only "{PLAIN_INSTRUCTIONS}" and the request is:'
        ),
        f"  > {PLAIN_REQUEST}",
        (
            "- Every link the model returns is kept. The call's own search results are "
            "collected only to count the links that no search returned (from memory)."
        ),
        (
            "- Scored by `free_where_asked`, `links_load` (the app's own page opener) and "
            "the same AI judge on the stronger tier, for usable with what they have and "
            "doable in one sitting."
        ),
        (
            "- A 403 from the page opener usually means the site turns away automated "
            "readers, not that the page is gone; a 404 means the page isn't there. The "
            "app's evaluation uses the same opener, so both are held to the same test."
        ),
        (
            "- Seconds cover the one writing call only, not the judge or the link checks. "
            "A reply in the wrong shape gets one more try, as in the app; a profile that "
            "failed was run once more before being recorded as an error."
        ),
        "",
        f"Run with at most two learners at once; the whole run took {wall_seconds:.0f} seconds.",
        "",
        (
            "| Learner | Tracks | Links | Links load | Links not from a search | "
            "Free when asked | Usable | One sitting | Seconds |"
        ),
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in results:
        lines.append(
            f"| {r.name} | {r.tracks} | {r.links_total} | "
            f"{ratio(r.links_load, r.links_total)} | {r.links_not_from_search} | "
            f"{ratio(r.free_ok, r.free_total)} | {ratio(r.usable_ok, r.usable_total)} | "
            f"{ratio(r.sitting_ok, r.sitting_total)} | {r.seconds:.0f} |"
        )
    lines.append(
        f"| **Total** | {sum(r.tracks for r in results)} | "
        f"{sum(r.links_total for r in results)} | "
        f"{ratio(sum(r.links_load for r in results), sum(r.links_total for r in results))} | "
        f"{sum(r.links_not_from_search for r in results)} | "
        f"{ratio(sum(r.free_ok for r in results), sum(r.free_total for r in results))} | "
        f"{ratio(sum(r.usable_ok for r in results), sum(r.usable_total for r in results))} | "
        f"{ratio(sum(r.sitting_ok for r in results), sum(r.sitting_total for r in results))} | "
        f"{sum(r.seconds for r in results):.0f} |"
    )
    noted = [r for r in results if r.notes]
    if noted:
        lines += ["", "## Failure notes"]
    for r in noted:
        lines += ["", f"### {r.name}", "", *(f"- {note}" for note in r.notes)]
    return "\n".join(lines) + "\n"
