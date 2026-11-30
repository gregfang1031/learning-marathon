"""A baseline to compare the app against: one plain chat request for the same learners.

The request goes to the same channel, model and tier the app writes modules with, may search
the web, and must answer in the same shape as the app's module writer (`ModuleDetail`), so the
same scorers apply. What it leaves out is the app's pipeline: no interview, no outline, no
teaching instructions, no ground rules, and no link grounding. Every link the model gives is
kept; the call's search results are collected only to count how many links came from a search.

The main baseline is given only the basics a learner types on the app's first screen, since
the interview is part of the app and a plain chat doesn't run one. The second is also given
every interview answer, so the app's pipeline can be compared on the same information.
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Literal

from learners import Learner
from rubric import (
    CRITERIA,
    TrackScores,
    as_record,
    averages,
    cell,
    low_notes,
    remembered,
    score_module,
)
from scoring import Score, free_where_asked, links_load

from learning_marathon.ai.channel import AiRequest, Channel, Tier
from learning_marathon.ai.web_tools import OpenedPage
from learning_marathon.core.guardrails import FoundLinks, ask_ai
from learning_marathon.core.plan import GroundedModule, ModuleDetail

type Given = Literal["basics", "interview"]
GIVEN_WORDS: dict[Given, str] = {
    "basics": "the basics only (topic, goal, hours a week, dates)",
    "interview": "the basics and every interview answer",
}

# A minimal system prompt, as in a plain chat. It replaces Claude Code's own coding prompt.
PLAIN_INSTRUCTIONS = "You are a helpful assistant."

PLAIN_REQUEST = (
    "Make me the first module of a study plan to reach this goal. Split it into study "
    "sessions with what to learn, steps, minutes, and one or two links to learn from each, "
    "with what each link costs and needs."
)


def describe_plainly(learner: Learner, given: Given) -> str:
    """What the plain chat is told about the learner, as one plain paragraph."""
    basics = learner.basics
    text = (
        f"I want to learn {basics.topic}. My goal: {basics.goal}. I have "
        f"{basics.hours_per_week:g} hours a week, from {basics.start_date} to "
        f"{basics.end_date}."
    )
    if given == "basics":
        return text
    answers = " ".join(
        f"{turn.question} {turn.answer}"
        for turn in learner.interview.turns
        if turn.answer is not None
    )
    return f"{text} Some questions about me, with my answers: {answers}"


def baseline_request(learner: Learner, given: Given) -> AiRequest[ModuleDetail]:
    task = f"{describe_plainly(learner, given)}\n\n{PLAIN_REQUEST}"
    return AiRequest(
        PLAIN_INSTRUCTIONS, task, ModuleDetail, Tier.STANDARD, web_search=True
    )


@dataclass(frozen=True)
class BaselineModule:
    module: GroundedModule  # every link kept, none dropped
    not_from_search: int  # links that no search in the call returned


def write_baseline(channel: Channel, learner: Learner, given: Given) -> BaselineModule:
    found = FoundLinks()
    detail = ask_ai(channel, baseline_request(learner, given), found)
    sources = [source for track in detail.tracks for source in track.sources]
    missing = sum(1 for source in sources if found.link_for(source.url) is None)
    return BaselineModule(GroundedModule(detail.tracks, 0), missing)


@dataclass
class BaselineResult:
    name: str
    given: Given = "basics"
    tracks: int = 0
    links_total: int = 0
    links_load: int = 0
    links_not_from_search: int = 0
    free_ok: int = 0
    free_total: int = 0
    rubric: list[dict[str, object]] = field(default_factory=list)  # each track's scores
    seconds: float = 0.0  # the writing call alone, not the scoring
    notes: list[str] = field(default_factory=list)


def score_baseline(
    channel: Channel,
    learner: Learner,
    written: BaselineModule,
    given: Given,
    seconds: float,
    open_page: Callable[[str], OpenedPage],
) -> BaselineResult:
    """Score the module with the evaluation's own code and its rubric."""
    module = written.module
    open_page = remembered(open_page)  # each link opened once for both link scores
    free = free_where_asked(module, learner.free_only)
    loads = links_load(module, lambda url: open_page(url).code)
    tracks = score_module(channel, learner, module, open_page)
    return BaselineResult(
        name=learner.name,
        given=given,
        tracks=len(module.tracks),
        links_total=loads.total,
        links_load=loads.passed,
        links_not_from_search=written.not_from_search,
        free_ok=free.passed,
        free_total=free.total,
        rubric=[as_record(t) for t in tracks],
        seconds=round(seconds, 1),
        notes=failure_notes([free, loads]) + low_notes(tracks),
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


def scored_tracks(results: list[BaselineResult]) -> list[TrackScores]:
    return [
        TrackScores(str(t["title"]), dict(t["scores"]), dict(t["notes"]))  # type: ignore[arg-type]
        for r in results
        for t in r.rubric
    ]


def table(results: list[BaselineResult]) -> list[str]:
    keys = [*CRITERIA, "total"]
    lines = [
        (
            "| Learner | Tracks | Links | Links load | Links not from a search | "
            "Free when asked | "
            + " | ".join(CRITERIA.values())
            + " | Weighted total | Seconds |"
        ),
        "|---|" + "---|" * (6 + len(keys)),
    ]
    for r in results:
        means = averages(scored_tracks([r]))
        lines.append(
            f"| {r.name} | {r.tracks} | {r.links_total} | "
            f"{ratio(r.links_load, r.links_total)} | {r.links_not_from_search} | "
            f"{ratio(r.free_ok, r.free_total)} | "
            + " | ".join(cell(means[key]) for key in keys)
            + f" | {r.seconds:.0f} |"
        )
    means = averages(scored_tracks(results))
    lines.append(
        f"| **All** | {sum(r.tracks for r in results)} | "
        f"{sum(r.links_total for r in results)} | "
        f"{ratio(sum(r.links_load for r in results), sum(r.links_total for r in results))} | "
        f"{sum(r.links_not_from_search for r in results)} | "
        f"{ratio(sum(r.free_ok for r in results), sum(r.free_total for r in results))} | "
        + " | ".join(f"**{cell(means[key])}**" for key in keys)
        + f" | {sum(r.seconds for r in results):.0f} |"
    )
    return lines


def report(
    results: dict[Given, list[BaselineResult]], day: str, wall_seconds: float
) -> str:
    """The baseline's results as Markdown: design, a table for each way it was run, then
    the notes."""
    lines = [
        f"# Baseline results, {day}",
        "",
        (
            "What a plain single chat request produces for the same eight learners as the "
            "app's evaluation (`evals/profiles.py`), scored with the same code and rubric "
            "(`evals/scoring.py`, `evals/rubric.py`), so the two can be compared side by side."
        ),
        "",
        "How it was run:",
        "",
        (
            "- Same channel, model and tier the app writes modules with (headless Claude "
            "Code, `Tier.STANDARD`), with web search allowed, and the same reply shape as "
            "the app's module writer (`ModuleDetail`), so the same scorers apply."
        ),
        (
            "- None of the app's pipeline: no interview, no outline step, no teaching "
            "instructions, no ground rules and no link grounding. The system prompt is only "
            f'"{PLAIN_INSTRUCTIONS}" and the request is:'
        ),
        f"  > {PLAIN_REQUEST}",
        (
            "- Run two ways. The main line is given only the basics a learner types on the "
            "app's first screen: it compares the whole app, interview included, against a "
            "plain chat given only the basics. The second line is also given every "
            "interview answer, so the app's pipeline can be compared on the same "
            "information."
        ),
        (
            "- Both are scored against each learner's full profile, whatever they were "
            "given."
        ),
        (
            "- Every link the model returns is kept. The call's own search results are "
            "collected only to count the links that no search returned (from memory)."
        ),
        (
            "- Code scores: free when asked, and links that load for the app's page reader "
            "(a 403 usually means the site turns away automated readers, not that the page "
            "is gone)."
        ),
        (
            "- Rubric scores, 1 to 5, fixed before this run (decisions log, 2026-11-29): an "
            "AI judge on the stronger tier scores usable (25%), goal (20%), one sitting (15%) "
            "and starting point (15%) from the track's text; link effectiveness (25%) is a "
            "separate judge prompt that reads the text of each page the app's reader opened "
            "(a gone page scores 1, a page that couldn't be read 3). It is the same model "
            "family, so it is more independent than the app's checker, not fully. The "
            "weighted total comes after each criterion on its own."
        ),
        (
            "- Seconds cover the one writing call only, not the scoring. A reply in the "
            "wrong shape gets one more try, as in the app; a learner that failed was run "
            "once more before being recorded as an error."
        ),
        "",
        f"Two learners at a time; the whole run took {wall_seconds:.0f} seconds.",
    ]
    for given in ("basics", "interview"):
        lines += ["", f"## Given {GIVEN_WORDS[given]}", "", *table(results[given])]
    lines += ["", "## Notes on low scores and failures"]
    for given in ("basics", "interview"):
        for r in results[given]:
            if r.notes:
                lines += [
                    "",
                    f"### {r.name}, given {given}",
                    "",
                    *(f"- {note}" for note in r.notes),
                ]
    return "\n".join(lines) + "\n"
