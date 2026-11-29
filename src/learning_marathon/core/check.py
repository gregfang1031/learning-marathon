"""Checks: a second AI step that judges a written module before the learner relies on it.

A track check judges the track's knowledge and opens each of its links: does it load, does it
teach what the track says, and can this learner use it. A module check does that for every
track in one call, and also asks whether the module is learnable for this learner if every
source is correct, listing the gaps that would stop them.

The app, not the AI, has the last word on "verified": it counts only if the page it relied on
was opened in that call and loaded (ADR-0006). A link whose page doesn't exist is a problem.
"""

from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, Field

from learning_marathon.ai.channel import AiRequest, Channel, Tier
from learning_marathon.ai.progress import Progress, ProgressCallback, ignore_progress
from learning_marathon.core.guardrails import (
    ask_ai,
    fence,
    normalize_link,
    with_ground_rules,
)
from learning_marathon.core.plan import describe_learner
from learning_marathon.storage.checks import (
    CheckFinding,
    ModuleCheck,
    Outcome,
    TrackCheck,
)
from learning_marathon.storage.interviews import SavedInterview
from learning_marathon.storage.marathons import MarathonBasics
from learning_marathon.storage.plans import SavedModule, SavedTrack

MAX_SEARCHES_PER_TRACK = 2
MAX_PAGES_PER_TRACK = 3
# A page that isn't there: the link itself is wrong, whatever the AI made of it.
GONE_CODES = {"404", "410"}
WORST: dict[Outcome, int] = {"verified": 0, "unverified": 1, "problem": 2}

CHECK_RULES = """\
How to check a track:
- knowledge: is what the track's knowledge says true? Check it against reliable sources: search
  the web and open the pages you rely on. Give one finding about the knowledge.
- each link: open it. Does it load, does it teach what the track says it teaches, and can this
  learner use it with what they have and within their budget, as their answers say? A paywall,
  a trial that runs out, or an app, device or account they didn't say they have is a problem.
  Give one finding per link, with its address in url.

Outcomes:
- verified: a page you opened in this task shows it. Put that page's address in evidence.
- unverified: you couldn't confirm it either way, for example because the page wouldn't open.
- problem: a page shows it is wrong, or the learner can't use the link.

In note, say in one plain sentence what you found, to the learner ("you"). Never give an
address you didn't open as evidence, and never guess: unverified is an honest answer.
"""

TRACK_INSTRUCTIONS = f"""\
You check one track of a learner's study plan before they rely on it. The track is in
<track>, the module it belongs to in <module>.

{CHECK_RULES}
Use at most {MAX_SEARCHES_PER_TRACK} searches and open at most {MAX_PAGES_PER_TRACK} pages.
"""

MODULE_INSTRUCTIONS = f"""\
You check one module of a learner's study plan before they rely on it. The module is in
<module>, its tracks in <tracks>, in order.

{CHECK_RULES}
Give tracks in the same order as <tracks>, one entry each.

Then judge the module as a whole, in learnable: if every source were correct, could this
learner, from where they start, reach the module's outcome in its minutes?
- verified: they could.
- problem: something would stop them.
- unverified: you can't tell.
In gaps, list each thing the module expects them to know or have that they didn't say they
know or have and no track teaches, one short sentence each, to the learner. In
learnable_note, say in one or two sentences why.

Use at most {{searches}} searches and open at most {{pages}} pages.
"""


class FindingDraft(BaseModel):
    about: Literal["knowledge", "link"]
    url: str = ""
    outcome: Outcome
    note: str = Field(min_length=1)
    evidence: str = ""


class TrackCheckReply(BaseModel):
    findings: list[FindingDraft] = Field(min_length=1, max_length=12)


class ModuleCheckReply(BaseModel):
    tracks: list[TrackCheckReply] = Field(min_length=1)
    learnable: Outcome
    learnable_note: str = Field(min_length=1)
    gaps: list[str] = Field(default_factory=list, max_length=8)


class OpenedPages:
    """The pages a call opened, from its progress events, with the code each gave."""

    def __init__(self, forward: ProgressCallback = ignore_progress) -> None:
        self.forward = forward
        self.codes: dict[str, str] = {}

    def __call__(self, progress: Progress) -> None:
        if progress.kind == "opened" and (key := normalize_link(progress.text)):
            self.codes[key] = progress.title
        self.forward(progress)

    def code_for(self, url: str) -> str | None:
        key = normalize_link(url)
        return self.codes.get(key) if key is not None else None


@dataclass(frozen=True)
class ModuleCheckResult:
    tracks: dict[int, TrackCheck]  # by track position, from 1
    module: ModuleCheck


def worst(outcomes: list[Outcome]) -> Outcome:
    return max(outcomes, key=WORST.__getitem__) if outcomes else "unverified"


def ground(draft: FindingDraft, pages: OpenedPages) -> CheckFinding:
    """The finding as the app accepts it. A verified finding needs its page opened and
    loaded in this call; a link to a page that doesn't exist is a problem."""
    outcome, note = draft.outcome, draft.note.strip()
    if draft.about == "link" and pages.code_for(draft.url) in GONE_CODES:
        return CheckFinding(
            "link", "problem", "This link's page doesn't exist.", draft.url
        )
    if outcome == "verified":
        # A link is verified only by its own page; knowledge by the page it names.
        evidence = draft.url if draft.about == "link" else draft.evidence
        if pages.code_for(evidence) != "200":
            outcome = "unverified"
            note = (
                f"{note} The page this relied on wasn't opened, so it isn't confirmed."
            )
    return CheckFinding(draft.about, outcome, note, draft.url)


def track_check(
    reply: TrackCheckReply, pages: OpenedPages, track: SavedTrack
) -> TrackCheck:
    """The track's findings as the app accepts them. Findings about links the track
    doesn't have are left out, and a link of the track with no finding counts as not
    checked, so the badge can't read Verified while a link went unchecked."""
    links: dict[str, str] = {}
    for source in track.sources:
        if (key := normalize_link(source.url)) is not None:
            links[key] = source.url
    findings: list[CheckFinding] = []
    covered: set[str] = set()
    for draft in reply.findings:
        if draft.about == "link":
            key = normalize_link(draft.url)
            if key is None or key not in links:
                continue
            covered.add(key)
            draft = draft.model_copy(update={"url": links[key]})
        findings.append(ground(draft, pages))
    for key, url in links.items():
        if key not in covered:
            findings.append(
                CheckFinding("link", "unverified", "This link wasn't checked.", url)
            )
    return TrackCheck(worst([f.outcome for f in findings]), findings)


def describe_module(module: SavedModule) -> str:
    lines = [f"Title: {module.title}", f"Focus: {module.focus}"]
    if module.builds_on.strip():
        lines.append(f"Builds on: {module.builds_on}")
    lines += [f"Outcome: {module.outcome}", f"Minutes: {module.minutes}"]
    return "\n".join(lines)


def describe_track(track: SavedTrack) -> str:
    steps = "\n".join(f"  {n}. {step}" for n, step in enumerate(track.steps, start=1))
    links = "\n".join(
        f"  - {s.title}: {s.url} (needs: {s.needs or 'not given'})"
        for s in track.sources
    )
    return (
        f"Title: {track.title} ({track.minutes} min)\n"
        f"Knowledge: {track.knowledge}\n"
        f"Steps:\n{steps}\n"
        f"Links:\n{links or '  (none)'}"
    )


def track_request(
    basics: MarathonBasics,
    interview: SavedInterview,
    module: SavedModule,
    track: SavedTrack,
) -> AiRequest[TrackCheckReply]:
    task = (
        f"{describe_learner(basics, interview)}\n\n"
        f"{fence('module', describe_module(module))}\n\n"
        f"{fence('track', describe_track(track))}\n\n"
        "Check this track."
    )
    return AiRequest(
        with_ground_rules(TRACK_INSTRUCTIONS),
        task,
        TrackCheckReply,
        Tier.STRONG,
        web_search=True,
        open_pages=True,
    )


def module_request(
    basics: MarathonBasics, interview: SavedInterview, module: SavedModule
) -> AiRequest[ModuleCheckReply]:
    count = len(module.tracks)
    tracks = "\n\n".join(
        f"Track {n}\n{describe_track(track)}"
        for n, track in enumerate(module.tracks, start=1)
    )
    instructions = MODULE_INSTRUCTIONS.format(
        searches=MAX_SEARCHES_PER_TRACK * count, pages=MAX_PAGES_PER_TRACK * count
    )
    task = (
        f"{describe_learner(basics, interview)}\n\n"
        f"{fence('module', describe_module(module))}\n\n"
        f"{fence('tracks', tracks)}\n\n"
        "Check every track of this module, then whether it is learnable."
    )
    return AiRequest(
        with_ground_rules(instructions),
        task,
        ModuleCheckReply,
        Tier.STRONG,
        web_search=True,
        open_pages=True,
    )


def check_track(
    channel: Channel,
    basics: MarathonBasics,
    interview: SavedInterview,
    module: SavedModule,
    track: SavedTrack,
    on_progress: ProgressCallback = ignore_progress,
) -> TrackCheck:
    pages = OpenedPages(on_progress)
    reply = ask_ai(channel, track_request(basics, interview, module, track), pages)
    return track_check(reply, pages, track)


def check_module(
    channel: Channel,
    basics: MarathonBasics,
    interview: SavedInterview,
    module: SavedModule,
    on_progress: ProgressCallback = ignore_progress,
) -> ModuleCheckResult:
    pages = OpenedPages(on_progress)
    reply = ask_ai(channel, module_request(basics, interview, module), pages)
    # A reply with fewer entries than tracks leaves the rest unchecked, not guessed.
    tracks = {
        n: track_check(entry, pages, track)
        for n, (entry, track) in enumerate(zip(reply.tracks, module.tracks), start=1)
    }
    gaps = [gap.strip() for gap in reply.gaps if gap.strip()]
    return ModuleCheckResult(
        tracks, ModuleCheck(reply.learnable, reply.learnable_note.strip(), gaps)
    )


def fixes_for(module: SavedModule) -> str:
    """What the checks found to fix, as advice for writing the module again."""
    lines = [f"- {gap}" for gap in (module.check.gaps if module.check else [])]
    for track in module.tracks:
        if track.check is None:
            continue
        for finding in track.check.findings:
            if finding.outcome != "verified":
                lines.append(f"- {track.title}: {finding.note}")
    if not lines:
        return ""
    return "The check found these issues; fix each one:\n" + "\n".join(lines)
