"""Scoring one learner's plan against the evaluation checklist.

The app's own code checks what code can: whether the plan fits the learner's time, whether
every source is free when the learner said free only, and whether every link loads. An AI judge
on the stronger model checks the rest, track by track: usable with what the learner has, and
doable in one sitting.
"""

from collections.abc import Callable
from dataclasses import dataclass

from pydantic import BaseModel

from learning_marathon.ai.channel import AiRequest, Tier
from learning_marathon.core.guardrails import fence, with_ground_rules
from learning_marathon.core.plan import GroundedModule, PlanOutline, schedule
from learning_marathon.storage.marathons import MarathonBasics

LOADED = "200"


@dataclass(frozen=True)
class Score:
    name: str
    passed: int
    total: int
    notes: tuple[str, ...] = ()

    @property
    def text(self) -> str:
        return f"{self.passed}/{self.total}" if self.total else "n/a"


def fits_time(outline: PlanOutline, basics: MarathonBasics) -> Score:
    plan = schedule([module.minutes for module in outline.modules], basics)
    note = f"{plan.total_minutes} of {plan.available_minutes} minutes"
    return Score("Fits their time", int(plan.fits), 1, (note,))


def free_where_asked(module: GroundedModule, free_only: bool) -> Score:
    """Each source's needs line must start with "Free" when the learner said free only."""
    sources = [source for track in module.tracks for source in track.sources]
    if not free_only:
        return Score("Free if asked", 0, 0, ("not asked",))
    paid = [s for s in sources if not s.needs.strip().lower().startswith("free")]
    notes = tuple(f"{s.title}: {s.needs}" for s in paid)
    return Score("Free if asked", len(sources) - len(paid), len(sources), notes)


def links_load(module: GroundedModule, open_page: Callable[[str], str]) -> Score:
    """Each link opened by the app itself; `open_page` gives back the page's code."""
    sources = [source for track in module.tracks for source in track.sources]
    failed = [(s.url, code) for s in sources if (code := open_page(s.url)) != LOADED]
    notes = tuple(f"{url} ({code})" for url, code in failed)
    return Score(
        "Real links that load", len(sources) - len(failed), len(sources), notes
    )


class TrackVerdict(BaseModel):
    title: str
    usable: bool
    usable_note: str
    one_sitting: bool
    one_sitting_note: str


class JudgeReply(BaseModel):
    tracks: list[TrackVerdict]


JUDGE_INSTRUCTIONS = """\
You judge one module of a learning plan for one learner. For each track, in order, decide:
- usable: can this learner do the track with only what they said they have? A device, app or
  account they didn't mention, or anything paid when they said free only, makes it false.
  Judge from the track's steps and its sources' "needs" lines.
- one_sitting: do the track's steps fit in one of the learner's sittings?
Give a short, specific note for each, naming what breaks it when false. Use the track titles
as written.
"""


def judge_request(
    has: str, session: str, module: GroundedModule
) -> AiRequest[JudgeReply]:
    tracks = "\n\n".join(
        f"Track: {track.title}\nMinutes: {track.minutes}\nSteps:\n"
        + "\n".join(f"- {step}" for step in track.steps)
        + "\nSources:\n"
        + "\n".join(f"- {s.title} (needs: {s.needs})" for s in track.sources)
        for track in module.tracks
    )
    task = (
        f"{fence('learner_has', has)}\n\n{fence('one_sitting', session)}\n\n"
        f"{fence('module', tracks)}"
    )
    return AiRequest(
        with_ground_rules(JUDGE_INSTRUCTIONS), task, JudgeReply, Tier.STRONG
    )


def judged(reply: JudgeReply) -> tuple[Score, Score]:
    usable = [t for t in reply.tracks if not t.usable]
    sitting = [t for t in reply.tracks if not t.one_sitting]
    total = len(reply.tracks)
    return (
        Score(
            "Usable with what they have",
            total - len(usable),
            total,
            tuple(f"{t.title}: {t.usable_note}" for t in usable),
        ),
        Score(
            "Doable in one sitting",
            total - len(sitting),
            total,
            tuple(f"{t.title}: {t.one_sitting_note}" for t in sitting),
        ),
    )


@dataclass(frozen=True)
class LearnerResult:
    name: str
    scores: list[Score]
    dropped_links: int
    seconds: float


def report(results: list[LearnerResult], day: str) -> str:
    """The results as a Markdown table, followed by what each failure was."""
    names = [score.name for score in results[0].scores] if results else []
    lines = [
        f"# Evaluation results, {day}",
        "",
        (
            "Each made-up learner got a real outline and first module on headless Claude "
            "Code, scored by the app's own code and an AI judge (`evals/scoring.py`)."
        ),
        "",
        "| Learner | " + " | ".join(names) + " | Links left out | Seconds |",
        "|---|" + "---|" * (len(names) + 2),
    ]
    for result in results:
        cells = " | ".join(score.text for score in result.scores)
        lines.append(
            f"| {result.name} | {cells} | {result.dropped_links} | {result.seconds:.0f} |"
        )
    for result in results:
        notes = [
            f"- {score.name}: {note}"
            for score in result.scores
            for note in score.notes
            if score.passed < score.total
        ]
        if notes:
            lines += ["", f"## {result.name}", "", *notes]
    return "\n".join(lines) + "\n"
