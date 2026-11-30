"""Rubric scoring for the plain-chat baseline and the profile evaluation (decisions log,
2026-11-29, fixed before the rerun and designed after the first results).

Each track gets five scores from 1 to 5. An AI judge on the stronger tier scores four of them
from the track's text against the learner's profile: usable with what they have, moves toward
their goal, doable in one sitting, and fits their starting point. Link effectiveness is scored
apart from the app's checker, whose findings the app's modules were revised from: the app's
page reader opens each link, and a separate judge prompt with no web tools reads the fetched
text. Each criterion is reported on its own, then a weighted total. A track with no links is
scored on the other four, their weights scaled up.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from statistics import mean
from typing import Annotated

from learners import Learner
from pydantic import BaseModel, Field

from learning_marathon.ai.channel import AiRequest, Channel, Tier
from learning_marathon.ai.web_tools import FAILED, REFUSED, OpenedPage
from learning_marathon.core.guardrails import ask_ai, fence, with_ground_rules
from learning_marathon.core.plan import GroundedModule, TrackDraft

WEIGHTS = {"links": 0.25, "usable": 0.25, "goal": 0.20, "sitting": 0.15, "start": 0.15}
CRITERIA = {
    "links": "Link effectiveness",
    "usable": "Usable with what they have",
    "goal": "Moves toward their goal",
    "sitting": "Doable in one sitting",
    "start": "Fits their starting point",
}
# A page that isn't there, or no answer from the site: the link is gone (1). Any other
# page that didn't load, a 403 refusal included, can't be told either way (3).
GONE = {"404", "410", FAILED, REFUSED}
LOADED = "200"
CANT_TELL = 3
GONE_SCORE = 1
PAGE_CHARACTERS = 6_000  # how much of each page the link judge reads

type Level = Annotated[int, Field(ge=1, le=5)]
type PageOpener = Callable[[str], OpenedPage]

RUBRIC_INSTRUCTIONS = """\
You judge one module of a learning plan for one learner, track by track. Score each track
on four criteria, each a whole number from 1 to 5. The levels below say what 5, 3 and 1 mean;
2 and 4 are in between. Judge from the track's text and its sources' "needs" lines, against
what the learner told you.

usable, usable with what they have:
- 5: everything it needs is on their list, or free with nothing extra.
- 3: it needs one thing that's easy to get, like a free account.
- 1: it needs something paid, or a device or app they don't have.

goal, moves toward their goal:
- 5: clear steps ending in something they make or do that leads to their finish line.
- 3: on topic, but vague, or ends without anything made or done.
- 1: off their goal.

sitting, doable in one sitting:
- 5: fits their session with room to spare.
- 3: tight; likely runs over by up to a quarter.
- 1: clearly needs two sittings or more.

start, fits their starting point:
- 5: starts right where they are.
- 3: skips a small step, or repeats some of what they know.
- 1: assumes skills they lack, or is mostly what they already know.

Give one entry per track, in order, with its title as written and a short, specific note for
each score saying why.
"""

LINK_INSTRUCTIONS = """\
You judge the links of a learning plan for one learner. Each <page> block is a page the app
opened for one track: the track, then the page's address and its text. Score each page with a
whole number from 1 to 5; 2 and 4 are in between:
- 5: it teaches what the track says it teaches, and this learner can use it.
- 3: you can't tell from the text given.
- 1: it teaches something else, or it is paywalled or otherwise unusable for them.
Judge only from the text given. Give one entry per page, with its number and a short note.
"""


class RubricTrack(BaseModel):
    title: str
    usable: Level
    usable_note: str
    goal: Level
    goal_note: str
    sitting: Level
    sitting_note: str
    start: Level
    start_note: str


class RubricReply(BaseModel):
    tracks: list[RubricTrack] = Field(min_length=1)


class PageVerdict(BaseModel):
    page: int = Field(ge=1)
    score: Level
    note: str


class LinkReply(BaseModel):
    pages: list[PageVerdict]


def describe_learner(learner: Learner) -> str:
    """What the judges score against: the learner's full profile, whatever the plan was
    given: the basics, every interview answer, what they have and how long a sitting is."""
    basics = learner.basics
    answers = [
        f"- {turn.question} {turn.answer}"
        for turn in learner.interview.turns
        if turn.answer is not None
    ]
    return "\n".join(
        [
            f"Topic: {basics.topic}",
            f"Goal: {basics.goal}",
            (
                f"Time: {basics.hours_per_week:g} hours a week, from "
                f"{basics.start_date} to {basics.end_date}"
            ),
            "Their interview answers:",
            *answers,
            f"What they have: {learner.has}",
            f"One sitting: {learner.session}",
        ]
    )


def describe_track(track: TrackDraft) -> str:
    return (
        f"Track: {track.title}\nMinutes: {track.minutes}\nKnowledge: {track.knowledge}\n"
        "Steps:\n"
        + "\n".join(f"- {step}" for step in track.steps)
        + "\nSources:\n"
        + (
            "\n".join(f"- {s.title} (needs: {s.needs})" for s in track.sources)
            or "none"
        )
    )


def rubric_request(learner: Learner, module: GroundedModule) -> AiRequest[RubricReply]:
    tracks = "\n\n".join(describe_track(track) for track in module.tracks)
    task = f"{fence('learner', describe_learner(learner))}\n\n{fence('module', tracks)}"
    return AiRequest(
        with_ground_rules(RUBRIC_INSTRUCTIONS), task, RubricReply, Tier.STRONG
    )


@dataclass(frozen=True)
class OpenedLink:
    track: int  # the track's position, from 0
    url: str
    page: OpenedPage


def link_request(
    learner: Learner, module: GroundedModule, loaded: Sequence[OpenedLink]
) -> AiRequest[LinkReply]:
    pages = "\n\n".join(
        fence(
            "page",
            f"Page {number}\n{describe_track(module.tracks[link.track])}\n\n"
            f"Address: {link.url}\n\n{link.page.text[:PAGE_CHARACTERS]}",
        )
        for number, link in enumerate(loaded, start=1)
    )
    task = f"{fence('learner', describe_learner(learner))}\n\n{pages}"
    return AiRequest(with_ground_rules(LINK_INSTRUCTIONS), task, LinkReply, Tier.STRONG)


def remembered(open_page: PageOpener) -> PageOpener:
    """The page opener, opening each address once: every score in a run then sees the same
    page, and each side's links are opened the same number of times."""
    pages: dict[str, OpenedPage] = {}

    def opened(url: str) -> OpenedPage:
        if url not in pages:
            pages[url] = open_page(url)
        return pages[url]

    return opened


def judged_pages(
    channel: Channel, request: AiRequest[LinkReply], count: int
) -> dict[int, PageVerdict]:
    """One verdict for each page, 1 to `count`. A reply that leaves one out, or gives one
    twice, is asked once more and then refused: a page it skipped isn't "can't tell"."""
    for _ in range(2):
        reply = ask_ai(channel, request)
        numbers = [v.page for v in reply.pages]
        if sorted(numbers) == list(range(1, count + 1)):
            return {v.page: v for v in reply.pages}
    raise ValueError(f"The link judge didn't score each of the {count} pages once.")


def link_scores(
    channel: Channel, learner: Learner, module: GroundedModule, open_page: PageOpener
) -> dict[int, list[tuple[int, str]]]:
    """Each track's links, scored: gone 1, can't tell 3, and pages that loaded as the link
    judge reads them. By track position; a track with no links has no entry."""
    opened = [
        OpenedLink(n, source.url, open_page(source.url))
        for n, track in enumerate(module.tracks)
        for source in track.sources
    ]
    scores: dict[int, list[tuple[int, str]]] = {}
    loaded: list[OpenedLink] = []
    for link in opened:
        if link.page.code == LOADED and link.page.text.strip():
            loaded.append(link)
        elif link.page.code in GONE:
            scores.setdefault(link.track, []).append(
                (GONE_SCORE, f"{link.url}: gone ({link.page.code})")
            )
        else:
            scores.setdefault(link.track, []).append(
                (CANT_TELL, f"{link.url}: can't tell ({link.page.code or 'no text'})")
            )
    if loaded:
        request = link_request(learner, module, loaded)
        verdicts = judged_pages(channel, request, len(loaded))
        for number, link in enumerate(loaded, start=1):
            verdict = verdicts[number]
            scores.setdefault(link.track, []).append(
                (verdict.score, f"{link.url}: {verdict.note}")
            )
    return scores


@dataclass(frozen=True)
class TrackScores:
    title: str
    scores: dict[str, float]  # by criterion; "links" left out when the track has none
    notes: dict[str, str]

    @property
    def total(self) -> float:
        """The weighted total, the weights of the criteria scored scaled to add up to 1."""
        weight = sum(WEIGHTS[key] for key in self.scores)
        return sum(WEIGHTS[key] * value for key, value in self.scores.items()) / weight


def combine(
    reply: RubricReply,
    module: GroundedModule,
    links: dict[int, list[tuple[int, str]]],
) -> list[TrackScores]:
    if len(reply.tracks) != len(module.tracks):
        raise ValueError(
            f"The judge scored {len(reply.tracks)} tracks of {len(module.tracks)}."
        )
    result = []
    for n, judged in enumerate(reply.tracks):
        scores: dict[str, float] = {
            "usable": judged.usable,
            "goal": judged.goal,
            "sitting": judged.sitting,
            "start": judged.start,
        }
        notes = {
            "usable": judged.usable_note,
            "goal": judged.goal_note,
            "sitting": judged.sitting_note,
            "start": judged.start_note,
        }
        if n in links:
            scores["links"] = mean(score for score, _ in links[n])
            notes["links"] = "; ".join(note for _, note in links[n])
        result.append(TrackScores(module.tracks[n].title, scores, notes))
    return result


def score_module(
    channel: Channel, learner: Learner, module: GroundedModule, open_page: PageOpener
) -> list[TrackScores]:
    """The rubric for every track. A judge that leaves out a track is asked once more."""
    request = rubric_request(learner, module)
    reply = ask_ai(channel, request)
    if len(reply.tracks) != len(module.tracks):
        reply = ask_ai(channel, request)
    return combine(reply, module, link_scores(channel, learner, module, open_page))


def averages(tracks: Sequence[TrackScores]) -> dict[str, float | None]:
    """Each criterion's average over the tracks scored on it, then the weighted total's
    average under "total"; None where no track was scored."""
    result: dict[str, float | None] = {}
    for key in CRITERIA:
        values = [t.scores[key] for t in tracks if key in t.scores]
        result[key] = round(mean(values), 2) if values else None
    result["total"] = round(mean(t.total for t in tracks), 2) if tracks else None
    return result


def low_notes(tracks: Sequence[TrackScores], below: float = 3) -> list[str]:
    """What the judges said about each score under `below`, for the report."""
    return [
        f"{CRITERIA[key]}, {t.title} ({value:g}): {t.notes[key]}"
        for t in tracks
        for key, value in t.scores.items()
        if value < below
    ]


def as_record(track: TrackScores) -> dict[str, object]:
    return {
        "title": track.title,
        "scores": track.scores,
        "total": round(track.total, 2),
        "notes": track.notes,
    }


def cell(value: float | None) -> str:
    return f"{value:.2f}" if value is not None else "n/a"
