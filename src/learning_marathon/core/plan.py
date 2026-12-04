"""The plan: an outline of every module, then each module written in full when it's needed.

Two kinds of AI call, both on top of the guardrails:
- the outline: every module's title, focus, what it builds on, outcome and minutes;
- one module in full: its tracks, each with knowledge, steps, minutes and sources found by web
  search. A source counts only if its link came up in that call's own search results.

The app, not the AI, decides which weeks each module falls in (`schedule`), so a plan can be
re-paced at once when dates or hours change, and it can say when a plan doesn't fit.
"""

import math
import sqlite3
from collections.abc import Collection, Sequence
from dataclasses import dataclass
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from learning_marathon.ai.channel import AiRequest, Channel, Tier
from learning_marathon.ai.progress import ProgressCallback, ignore_progress
from learning_marathon.core.avoid import describe_avoided, is_avoided
from learning_marathon.core.guardrails import (
    FoundLinks,
    ask_ai,
    fence,
    with_ground_rules,
)
from learning_marathon.core.interview import CHECKLIST, TOPIC_LEAD_IN, describe_basics
from learning_marathon.storage.feedback import SavedFeedback
from learning_marathon.storage.interviews import SavedInterview
from learning_marathon.storage.marathons import MarathonBasics
from learning_marathon.storage.plans import (
    SavedModule,
    SavedPlan,
    SavedSource,
    SavedTrack,
    save_module_tracks,
    save_outline,
)

MAX_SEARCHES_PER_MODULE = 8
# Sizes come from the learner, through the prompts. These wide limits only catch a broken reply.
MAX_MODULES = 20
MAX_MODULE_MINUTES = 100 * 60
MAX_TRACKS = 40
MAX_TRACK_MINUTES = 4 * 60
MAX_STEPS = 12
# The plan fills this share of the learner's time. Learners usually go slower than a plan
# expects, so the rest is left free for catching up.
PLANNED_SHARE = 0.8

HOW_THE_APP_USES_THE_PLAN = """\
How the study app uses the plan:
- The plan is a series of modules, in order, that takes one learner from where they start to the
  finish line they described. Each module ends with something they can make or do.
- Each module is made of tracks. A track is one study sitting: some knowledge to learn, steps to
  follow and links to learn from. The learner ticks it off when they finish it, and the app
  shows their progress from the ticks.
- The app paces the plan: it places the modules into weeks from each module's minutes and the
  learner's minutes per week, and warns them if the plan needs more time than they have.
- The plan's outline is written first, then module 1 in full. Each later module is written in
  full when the learner reaches it, by a writer who sees only the outline and the learner's
  answers. The learner can ask for a module to be written again; that writer also sees the
  module as it is.
"""

OUTLINE_INSTRUCTIONS = f"""\
You write the outline of a personal study plan for one learner.

{HOW_THE_APP_USES_THE_PLAN}
For each module, in order, write:
- title: a few words.
- focus: what the module covers and what it concentrates on, in two to four sentences, specific
  enough that the later writer knows exactly what to teach.
- builds_on: how it uses what earlier modules taught (empty for the first module).
- outcome: what the learner can make or do when the module ends, concrete enough that they can
  tell whether they did it.
- minutes: the time the module needs.
Also write overview: two or three sentences on how the plan reaches the finish line.

How to plan:
- Work backwards from the finish line: decide what the learner must be able to do at the end,
  then the smaller outcomes that lead there, then order the modules so each needs only what came
  before it.
- Start where the learner is. Skip what they already know, and give more time to what they said
  is new or hard for them.
- Make every module mostly practice: making, trying and recalling, not only reading or watching.
- Bring earlier skills back in later modules, so they are practiced again after a gap instead of
  taught once and left.
- Size the modules so the learner finishes one about every one to three weeks of their time
  (the task gives their minutes per week), and give bigger steps more time.
- Make the modules add up to about the planned minutes the task gives, and never more than the
  learner's total time, in 1 to {MAX_MODULES} modules.
- Follow everything the learner told you: finish line, scope, starting point, reasons, how they
  learn, feedback style, constraints, session length and the topic-specific points.
- Keep to what you are sure of; the plan will be fact-checked.

The examples below show the level of detail wanted, from topics unlike most learners'. They are
not content or a structure to copy: write for this learner's topic and answers.
<examples>
<example>
Too vague: focus "Learn the basic chords." outcome "Know some chords."
Better: focus "The open chords G, C, D and E minor, and changing between them in time with a
metronome. Concentrates on clean fretting and keeping the strum going through each change,
since the learner wants to accompany singing." outcome "Play a four-chord song from start to
finish at 60 beats a minute without stopping."
</example>
<example>
Too vague: focus "Get comfortable with Python lists." outcome "Understand lists."
Better: focus "Creating, indexing, slicing and looping over lists, and the difference between
changing a list and making a new one. Uses the learner's own budget data, since that is what
they want to automate." outcome "A script that reads a month of expenses from a list and
prints the total for each category."
</example>
</examples>
"""

MODULE_INSTRUCTIONS = f"""\
You write one module of a learner's personal study plan in full, as tracks.

{HOW_THE_APP_USES_THE_PLAN}
The task gives the learner's answers and the plan's outline, which says what this module
covers, what it builds on and what the learner can make or do at its end.

For each track, in order, write:
- title: a few words.
- knowledge: what the learner needs to know for this sitting: the key idea, why it matters, and
  a common mistake to avoid when there is one. Write as much as that takes, up to a few
  paragraphs, until you are confident it covers what the sitting needs.
- steps: what to do in this sitting, in order. Make each step detailed enough to follow without
  opening a link: what to do and how, what it looks like when it's right, and what to do if it
  isn't. Write each step in up to a few sentences, and stop once you are confident its
  instructions are complete and enough to follow. The last step makes or tries something, so
  the learner knows when to tick the track off.
- minutes: how long the sitting takes.
- sources: one or two resources that teach exactly this track. For each give its title, its
  link, its kind (video, article, course, book, tool or exercise), why: one sentence on why
  it suits this learner, and needs: in a few words, what it costs and what it takes beyond a
  web browser. Say first whether it is free, free with an account, a free trial or paid, then
  name the app the lesson is done in (even a free one), a device or an account it needs, such
  as "Free, done in the Krita app" or "Paid course, needs a drawing tablet".

How to write the tracks:
- Size each track to the session length the learner prefers. Together the tracks should come
  close to the module's minutes, and the last one reaches the module's outcome.
- Match the guidance to their starting point: someone new gets a demonstration or a worked
  example to follow before trying alone; someone experienced goes straight to practice and
  harder variations.
- Spend most of each sitting on doing, not watching or reading. Start some tracks by having the
  learner recall or redo something from an earlier track without looking.
- Give them a way to check their work in the feedback style they asked for, such as a
  checklist to compare against, a reference to match, a self-test, or something to show
  someone.
- Every step must be doable with what the learner has, as their answers say. A step must not
  need an app, a device, an account or special materials they didn't say they have, such as a
  tuner app for someone who named only a guitar.
- Stay within this module's focus in the outline.

Getting it right:
- You may write from what you know as well as from pages you open. What you write from memory
  must be current and must agree with the sources you link.
- Anything that changes over time, such as an app's menus and shortcuts, versions, prices, rules
  or recommendations, should come from a page in this task when one shows it. Name the version
  when it matters, as in "In Blender 4.2, ...", and keep to one version across the module.
- If a page teaches something differently from what you remember, follow the page, or give both
  ways and say which the source uses. Never contradict a source you link without saying why.
- Don't present a guess as fact. If you're unsure of a detail, say so plainly or leave it out.
- Explain in your own words. Quote at most a short phrase from a page, and never copy a
  tutorial's text.
- For a source you didn't open or couldn't read, such as a video, a PDF or a page that came back
  empty, describe it only from what its search result shows, such as its title, description and
  chapters, and never say it shows something you didn't see.
- Before you finish, read the module through: no track may contradict itself, and no step may
  stop working because of a setting or choice made in an earlier track.
- The task may include the learner's feedback on earlier modules, and on this one if they asked
  for it to be written again. Use it, but keep this module's focus and outcome from the
  outline: feedback changes how the module teaches, not what it reaches.
  - Difficulty: if earlier modules felt too hard, take smaller steps, show a demonstration or
    worked example before each new skill, and start with an easy win. If too easy, skip what
    they have shown they can do and give harder variations.
  - Time: if tracks took longer than planned, give each one less to do, so it fits their
    session; if they finished early, add a stretch step at the end.
  - Fit: if a module wasn't for them, change the kind of activities and sources (for example
    more hands-on making, or a different teaching style), guided by how they said they learn.
  - Their own words matter most. Later feedback outweighs earlier feedback, and a pattern
    across modules outweighs a single remark. Notes saved from a chat are a reply about their
    own work or questions, which they edited and chose to keep: treat them as their feedback.
  - Some requests to write a module again are a list the app's fact-check wrote, which the
    learner chose to send. Treat these as problems found in that module's content, such as a
    wrong fact or a link they can't use, not as the learner's words about how they learn.
  - If they asked for this module to be written again, the task gives it as it is now in
    <current_module>. Fix each point raised, and keep the rest of it as it is: tracks, steps
    and sources that no point is about stay unless a fix needs them changed. A source you
    keep still has to come from a search in this task, like every source: search for it again,
    for example by its title, and copy its link from that result.

Sources:
- Find every source with web search in this task, and copy its link exactly as the search
  result gave it. Never give a link from memory, or one you only reached by opening a page.
- You may open a page a search found, to see what it teaches and write the track from it.
- Use at most {MAX_SEARCHES_PER_MODULE} searches.
- Prefer sources from established teachers, publishers, or the official documentation of a tool.
- Never cite a source from a site in <avoided_sites>, or from any of its subdomains.
- Every source must be usable with what the learner has and within their budget, as their
  answers on budget and equipment say. Leave out a source that needs an app, a device or an
  account they didn't say they have, or that costs more than they want to spend. A free lesson
  that only works inside a paid app isn't free for someone without that app.
- Judge cost and needs from the search result. When it doesn't say, put what is unsure in
  needs, such as "Free, may need an account".

"""


class ModuleOutline(BaseModel):
    title: str = Field(min_length=1)
    focus: str = Field(min_length=1)
    builds_on: str
    outcome: str = Field(min_length=1)
    minutes: int = Field(ge=15, le=MAX_MODULE_MINUTES)


class PlanOutline(BaseModel):
    overview: str
    modules: list[ModuleOutline] = Field(min_length=1, max_length=MAX_MODULES)


SourceKind = Literal["video", "article", "course", "book", "tool", "exercise"]


class SourceDraft(BaseModel):
    title: str = Field(min_length=1)
    url: str = Field(min_length=1)
    kind: SourceKind
    why: str
    needs: str


class TrackDraft(BaseModel):
    title: str = Field(min_length=1)
    knowledge: str = Field(min_length=1)
    steps: list[Annotated[str, Field(min_length=1)]] = Field(
        min_length=1, max_length=MAX_STEPS
    )
    minutes: int = Field(ge=5, le=MAX_TRACK_MINUTES)
    sources: list[SourceDraft] = Field(max_length=3)


class ModuleDetail(BaseModel):
    tracks: list[TrackDraft] = Field(min_length=1, max_length=MAX_TRACKS)


@dataclass(frozen=True)
class GroundedModule:
    """A module's tracks with only the sources whose links the search really returned.

    With `results_unreadable`, the module was searched for but the app couldn't read the
    results, so every source was dropped; the module is still kept, and the screen tells the
    learner to update Claude Code or the app.
    """

    tracks: list[TrackDraft]
    dropped_sources: int
    results_unreadable: bool = False


@dataclass(frozen=True)
class Schedule:
    weeks: list[tuple[int, int]]  # first and last week of each module, counting from 1
    total_minutes: int
    available_minutes: int

    @property
    def fits(self) -> bool:
        return self.total_minutes <= self.available_minutes


def available_minutes(basics: MarathonBasics) -> int:
    days = (basics.end_date - basics.start_date).days + 1
    return int(basics.hours_per_week * 60 * days / 7)


def planned_minutes(basics: MarathonBasics) -> int:
    """How many minutes of modules the outline is asked for."""
    return int(available_minutes(basics) * PLANNED_SHARE)


def schedule(minutes: list[int], basics: MarathonBasics) -> Schedule:
    """Lay the modules into weeks, one after another, at the learner's hours per week."""
    per_week = basics.hours_per_week * 60
    weeks: list[tuple[int, int]] = []
    done = 0
    for needed in minutes:
        first = math.floor(done / per_week) + 1
        done += needed
        last = max(first, math.ceil(done / per_week))
        weeks.append((first, last))
    return Schedule(weeks, sum(minutes), available_minutes(basics))


@dataclass(frozen=True)
class Personal:
    """What the learner wrote about themselves in Settings: for every marathon, and for
    this one. Every call that plans or checks their learning reads it; the interview
    doesn't."""

    everywhere: str = ""
    this_marathon: str = ""

    @property
    def written(self) -> bool:
        return bool(self.everywhere.strip() or self.this_marathon.strip())


NO_PERSONAL = Personal()


def describe_personal(personal: Personal) -> str:
    """The learner's own notes about themselves, fenced, with which wins where they
    disagree: the more specific, this marathon's notes, then its interview."""
    parts = []
    if personal.everywhere.strip():
        parts.append(
            "What they wrote about themselves for every marathon:\n"
            + fence("learner_profile", personal.everywhere.strip())
        )
    if personal.this_marathon.strip():
        parts.append(
            "What they wrote about themselves for this marathon:\n"
            + fence("marathon_profile", personal.this_marathon.strip())
        )
    if not parts:
        return ""
    return (
        "\n\nThe learner's own notes about themselves, written in Settings. Use them "
        "throughout. Where they disagree, the more specific wins: their notes for this "
        "marathon first, then this marathon's interview, then their notes for every "
        "marathon.\n" + "\n".join(parts)
    )


def outline_request(
    basics: MarathonBasics,
    interview: SavedInterview,
    personal: Personal = NO_PERSONAL,
) -> AiRequest[PlanOutline]:
    weeks = ((basics.end_date - basics.start_date).days + 1) / 7
    task = (
        f"{describe_learner(basics, interview, personal)}\n\n"
        f"Time: {available_minutes(basics)} minutes in total, "
        f"{basics.hours_per_week * 60:g} minutes a week for {weeks:.1f} weeks.\n"
        f"Planned minutes: {planned_minutes(basics)}, which is {PLANNED_SHARE:.0%} of their "
        "time. Learners usually go slower than a plan expects, so the rest is left free for "
        "catching up."
    )
    return AiRequest(
        with_ground_rules(OUTLINE_INSTRUCTIONS), task, PlanOutline, Tier.STANDARD
    )


def module_request(
    basics: MarathonBasics,
    interview: SavedInterview,
    outline: PlanOutline,
    position: int,
    feedback: list[SavedFeedback] | None = None,
    avoided: Collection[str] = (),
    personal: Personal = NO_PERSONAL,
    current: Sequence[SavedTrack] = (),
) -> AiRequest[ModuleDetail]:
    """The call that writes one module. With `current`, the module is being written again
    and the writer sees it as it is, so it revises it rather than starting over."""
    if not 1 <= position <= len(outline.modules):
        raise ValueError(f"The outline has no module {position}.")
    module = outline.modules[position - 1]
    # The learner's feedback is their own words, so it is fenced as information too.
    said = (
        f"{fence('learner_feedback', describe_feedback(feedback, outline))}\n\n"
        if feedback
        else ""
    )
    # Sites the learner wants left out; the app drops any link from them that still comes.
    leave_out = (
        f"{fence('avoided_sites', describe_avoided(avoided))}\n\n" if avoided else ""
    )
    # The module as it is, when it is written again; AI text, so fenced as information.
    now = f"{fence('current_module', describe_tracks(current))}\n\n" if current else ""
    # The module's title is AI text, so it is named only inside the fenced outline.
    again = " again" if current else ""
    task = (
        f"{describe_learner(basics, interview, personal)}\n\n"
        f"{fence('plan_outline', describe_outline(outline))}\n\n"
        f"{said}"
        f"{now}"
        f"{leave_out}"
        f"Write module {position} of the outline{again} in full ({module.minutes} minutes)."
    )
    return AiRequest(
        with_ground_rules(MODULE_INSTRUCTIONS),
        task,
        ModuleDetail,
        Tier.STANDARD,
        web_search=True,
        open_pages=True,  # to read what its sources teach (ADR-0013)
    )


def write_outline(
    channel: Channel,
    basics: MarathonBasics,
    interview: SavedInterview,
    on_progress: ProgressCallback = ignore_progress,
    personal: Personal = NO_PERSONAL,
) -> PlanOutline:
    return ask_ai(channel, outline_request(basics, interview, personal), on_progress)


def write_module(
    channel: Channel,
    basics: MarathonBasics,
    interview: SavedInterview,
    outline: PlanOutline,
    position: int,
    on_progress: ProgressCallback = ignore_progress,
    feedback: list[SavedFeedback] | None = None,
    avoided: Collection[str] = (),
    personal: Personal = NO_PERSONAL,
    current: Sequence[SavedTrack] = (),
) -> GroundedModule:
    found = FoundLinks(on_progress)
    request = module_request(
        basics,
        interview,
        outline,
        position,
        feedback,
        avoided,
        personal,
        current,
    )
    detail = ask_ai(channel, request, found)
    return ground(detail, found, avoided)


def ground(
    detail: ModuleDetail, found: FoundLinks, avoided: Collection[str] = ()
) -> GroundedModule:
    """Keep only sources whose links the call's own web searches returned, and leave out
    any from a site the learner avoids. Those aren't counted as dropped: the learner asked
    for them to go, so the screen has nothing to warn about."""
    tracks: list[TrackDraft] = []
    dropped = 0
    for track in detail.tracks:
        kept: list[SourceDraft] = []
        wanted = [s for s in track.sources if not is_avoided(s.url, avoided)]
        for source in wanted:
            if (link := found.link_for(source.url)) is not None:
                # Keep the link exactly as the search gave it.
                kept.append(source.model_copy(update={"url": link}))
        dropped += len(wanted) - len(kept)
        tracks.append(track.model_copy(update={"sources": kept}))
    return GroundedModule(tracks, dropped, found.results_unreadable)


def save_plan_outline(
    connection: sqlite3.Connection, marathon_id: int, outline: PlanOutline
) -> None:
    """Save the outline as the marathon's plan, replacing any earlier one."""
    save_outline(
        connection,
        marathon_id,
        outline.overview.strip(),
        [
            SavedModule(m.title, m.focus, m.builds_on, m.outcome, m.minutes)
            for m in outline.modules
        ],
    )


def save_written_module(
    connection: sqlite3.Connection,
    marathon_id: int,
    position: int,
    module: GroundedModule,
    revised_from_check: int = 0,
) -> None:
    save_module_tracks(
        connection,
        marathon_id,
        position,
        [
            SavedTrack(
                track.title,
                track.knowledge,
                list(track.steps),
                track.minutes,
                [
                    SavedSource(s.title, s.url, s.kind, s.why, s.needs)
                    for s in track.sources
                ],
            )
            for track in module.tracks
        ],
        module.dropped_sources,
        module.results_unreadable,
        revised_from_check,
    )


def describe_learner(
    basics: MarathonBasics,
    interview: SavedInterview,
    personal: Personal = NO_PERSONAL,
) -> str:
    """Everything the learner told the app, each part fenced as information."""
    lead_ins: dict[str, str] = {
        item: entry.lead_in for item, entry in CHECKLIST.items()
    }
    review = [
        f"- {lead_ins.get(finding.item) or finding.lead_in or TOPIC_LEAD_IN} {finding.summary}"
        for finding in interview.findings
    ]
    answers = []
    for number, turn in enumerate(interview.turns, start=1):
        answers.append(f"Q{number} [{turn.item}]: {turn.question}")
        answers.append(
            f"A{number}: {turn.answer if turn.answer is not None else '(skipped)'}"
        )
    return (
        f"{fence('learner_basics', describe_basics(basics))}\n\n"
        "What the learner confirmed about themselves (the most reliable part):\n"
        f"{fence('learner_review', chr(10).join(review) or '(nothing)')}\n\n"
        "The interview it came from:\n"
        f"{fence('learner_answers', chr(10).join(answers) or '(no questions)')}"
        f"{describe_personal(personal)}"
    )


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


def describe_tracks(tracks: Sequence[SavedTrack]) -> str:
    return "\n\n".join(
        f"Track {n}\n{describe_track(track)}" for n, track in enumerate(tracks, start=1)
    )


def describe_outline(outline: PlanOutline) -> str:
    lines = [f"Overview: {outline.overview}"]
    for number, module in enumerate(outline.modules, start=1):
        lines.append(
            f"Module {number}: {module.title} ({module.minutes} minutes)\n"
            f"  Focus: {module.focus}\n"
            f"  Builds on: {module.builds_on or '(nothing, it comes first)'}\n"
            f"  Outcome: {module.outcome}"
        )
    return "\n".join(lines)


def module_finished(module: SavedModule) -> bool:
    """Every track is ticked or skipped (a module not written yet isn't finished)."""
    return bool(module.tracks) and all(t.state != "open" for t in module.tracks)


def current_module(plan: SavedPlan) -> int | None:
    """The index of the first module not finished, or None once all are."""
    for index, module in enumerate(plan.modules):
        if not module_finished(module):
            return index
    return None


def percent_done(plan: SavedPlan) -> int:
    """How much of the plan is done, weighted by minutes.

    Ticked minutes out of the plan's minutes: skipped tracks leave the total, and a module
    not written yet counts by its outline minutes.
    """
    done = 0
    total = 0
    for module in plan.modules:
        if not module.tracks:
            total += module.minutes
            continue
        for track in module.tracks:
            if track.state == "skipped":
                continue
            total += track.minutes
            if track.state == "done":
                done += track.minutes
    if not total:
        # Nothing left to count: done if every module is finished (all skipped, say).
        return 100 if plan.modules and current_module(plan) is None else 0
    return round(100 * done / total)


DIFFICULTY_WORDS = {
    "too_easy": "too easy",
    "about_right": "about right",
    "too_hard": "too hard",
}
TIME_WORDS = {
    "less": "took less time than planned",
    "about": "took about as long as planned",
    "more": "took more time than planned",
}
FIT_WORDS = {"liked": "liked it", "ok": "it was OK", "not_for_me": "not for them"}


def describe_feedback(feedback: list[SavedFeedback], outline: PlanOutline) -> str:
    """The learner's feedback, oldest first, one line per entry. The check's fixes that the
    learner sent are said to be the check's, not their own words (ADR-0012)."""
    lines = []
    for entry in feedback:
        index = entry.module_position - 1
        title = (
            outline.modules[index].title if 0 <= index < len(outline.modules) else ""
        )
        module = f"Module {entry.module_position}" + (f" ({title})" if title else "")
        if entry.kind == "chat":
            lines.append(f"{module}, a note they saved from a chat: {entry.note}")
            continue
        if entry.kind == "regenerate" and entry.from_check:
            lines.append(
                f"{module}, the app's check found these and the learner sent them to be "
                f"fixed (they may have edited the list): {entry.note}"
            )
            continue
        if entry.kind == "regenerate":
            lines.append(
                f"{module}, asked to write it again: {entry.note or '(no reason)'}"
            )
            continue
        parts = []
        if entry.difficulty:
            parts.append(f"difficulty {DIFFICULTY_WORDS[entry.difficulty]}")
        if entry.time_taken:
            parts.append(TIME_WORDS[entry.time_taken])
        if entry.fit:
            parts.append(FIT_WORDS[entry.fit])
        if entry.note:
            parts.append(f"in their words: {entry.note}")
        lines.append(f"{module}: {'; '.join(parts) or '(nothing filled in)'}")
    return "\n".join(lines)


def outline_from_plan(plan: SavedPlan) -> PlanOutline:
    """The saved plan's outline, as the module writer sees it."""
    return PlanOutline(
        overview=plan.overview,
        modules=[
            ModuleOutline(
                title=m.title,
                focus=m.focus,
                builds_on=m.builds_on,
                outcome=m.outcome,
                minutes=m.minutes,
            )
            for m in plan.modules
        ],
    )


def can_write(plan: SavedPlan, index: int) -> bool:
    """A module not written yet can be written once every track before it is ticked or
    skipped."""
    if plan.modules[index].tracks:
        return False
    return index == 0 or module_finished(plan.modules[index - 1])
