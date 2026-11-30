"""Run the app's real pipeline on the eight profiles, check while writing included, and score
the first draft against the version after the check's fixes (ADR-0011, ADR-0012).

    uv run python evals/run_profiles.py

For each profile: the outline, module 1 as the writer drafts it, and the checker on that
draft, as the plan page does it. The app leaves writing it again to the learner, so this plays
a learner who always presses "Write again with these fixes" when the check lists any: module 1
is written again from the draft and the check's list. One more check of the rewrite, which the
app doesn't run, counts what is left. Draft and final are scored with `scoring.py` and the
rubric in `rubric.py`, two profiles at a time.
It needs headless Claude Code signed in and writes `evals/profiles-results.json` and
`evals/profiles-results.md`.
"""

import json
import sys
import threading
import time
import traceback
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import date
from pathlib import Path
from typing import Any

from learners import Learner
from profiles import PROFILES
from rubric import (
    CRITERIA,
    PageOpener,
    TrackScores,
    as_record,
    averages,
    cell,
    low_notes,
    remembered,
    score_module,
)
from scoring import fits_time, free_where_asked, links_load

from learning_marathon.ai.claude_code import ClaudeCodeChannel
from learning_marathon.ai.web_tools import WebTools
from learning_marathon.core.check import (
    ModuleCheckResult,
    check_module,
    fixes_for,
)
from learning_marathon.core.plan import (
    GroundedModule,
    ModuleOutline,
    PlanOutline,
    write_module,
    write_outline,
)
from learning_marathon.storage.feedback import SavedFeedback
from learning_marathon.storage.plans import SavedModule, SavedSource, SavedTrack

HERE = Path(__file__).parent
RESULTS_JSON = HERE / "profiles-results.json"
RESULTS_MD = HERE / "profiles-results.md"
PARALLEL = 2
ATTEMPTS = 2  # a failed profile is run once more, then recorded as an error

type Record = dict[str, Any]


def saved_module(outline: ModuleOutline, module: GroundedModule) -> SavedModule:
    """The module as the plan page holds it once written: what `save_written_module` saves
    and `get_plan` loads back (core/plan.py, storage/plans.py)."""
    tracks = [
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
    ]
    return SavedModule(
        outline.title,
        outline.focus,
        outline.builds_on,
        outline.outcome,
        outline.minutes,
        tracks,
        module.dropped_sources,
        module.results_unreadable,
    )


def with_check(module: SavedModule, result: ModuleCheckResult) -> SavedModule:
    """The module with its check attached, as `get_plan` loads it once the check is
    saved: what the plan page's "Write again with these fixes" reads."""
    tracks = [
        replace(track, check=result.tracks.get(n))
        for n, track in enumerate(module.tracks, start=1)
    ]
    return replace(module, tracks=tracks, check=result.module)


def tally(result: ModuleCheckResult) -> dict[str, int]:
    """How many of the check's findings came out as each outcome."""
    findings = [f for check in result.tracks.values() for f in check.findings]
    return {
        outcome: sum(f.outcome == outcome for f in findings)
        for outcome in ("problem", "unverified", "verified")
    }


def problem_notes(module: SavedModule, result: ModuleCheckResult) -> list[str]:
    return [
        f"{module.tracks[n - 1].title}: {f.note}"
        for n, check in sorted(result.tracks.items())
        for f in check.findings
        if f.outcome == "problem"
    ]


def score_phase(
    channel: ClaudeCodeChannel,
    open_page: PageOpener,
    learner: Learner,
    outline: PlanOutline,
    module: GroundedModule,
    seconds: float,
) -> Record:
    """One version of module 1 scored as the baseline is, under its names: the code
    scores, then the rubric (`rubric.py`)."""
    free = free_where_asked(module, learner.free_only)
    links = links_load(module, lambda url: open_page(url).code)
    fits = fits_time(outline, learner.basics)
    tracks = score_module(channel, learner, module, open_page)
    notes = [
        f"{score.name}: {note}"
        for score in (free, fits, links)
        for note in score.notes
        if score.passed < score.total
    ] + low_notes(tracks)
    return {
        "name": learner.name,
        "tracks": len(module.tracks),
        "links_total": links.total,
        "links_load": links.passed,
        # The app keeps only links its own search returned, so none are left to count.
        "links_not_from_search": 0,
        "dropped_by_grounding": module.dropped_sources,
        "free_ok": free.passed,
        "free_total": free.total,
        "rubric": [as_record(t) for t in tracks],
        "fits_time": bool(fits.passed),
        "fits_note": fits.notes[0],
        "seconds": round(seconds, 1),
        "notes": notes,
    }


def run_profile(learner: Learner) -> Record:
    """One profile through the app's pipeline, on its own channel and page reader."""
    channel = ClaudeCodeChannel()
    # The app's own page reader, as `app_reader` in ui/plan_page.py makes it.
    web = WebTools("")
    took: dict[str, float] = {}

    # For scoring: each link opened once, for links load and link effectiveness, and for
    # the draft and the final alike, so each side opens its links as often as the baseline.
    score_page = remembered(web.open_page)

    def timed[T](phase: str, step: Callable[[], T]) -> T:
        print(f"[{learner.name}] {phase}…", flush=True)
        started = time.monotonic()
        result = step()
        took[phase] = round(time.monotonic() - started, 1)
        return result

    basics, interview = learner.basics, learner.interview
    try:
        outline = timed("outline", lambda: write_outline(channel, basics, interview))
        # A new plan has no feedback and, in this evaluation, no avoided sites.
        draft = timed(
            "draft",
            lambda: write_module(channel, basics, interview, outline, 1),
        )
        draft_saved = saved_module(outline.modules[0], draft)
        check = timed(
            "check",
            lambda: check_module(
                channel, basics, interview, draft_saved, read_page=web.open_page
            ),
        )
        # The list the plan page fills into "Write again with these fixes": the gaps
        # and every finding that isn't verified.
        fixes = fixes_for(with_check(draft_saved, check))
        count = sum(line.startswith("- ") for line in fixes.splitlines())
        final, final_saved, recheck = draft, draft_saved, check
        if count:
            # Sent unedited, PlanPage.start_write saves it as the check's list, which
            # storage strips, and the writer sees it and the draft.
            feedback = [
                SavedFeedback(1, "regenerate", note=fixes.strip(), from_check=True)
            ]
            final = timed(
                "rewrite",
                lambda: write_module(
                    channel,
                    basics,
                    interview,
                    outline,
                    1,
                    feedback=feedback,
                    current=draft_saved.tracks,
                ),
            )
            final_saved = saved_module(outline.modules[0], final)
            # For the evaluation only: what a check of the rewrite still finds.
            recheck = timed(
                "recheck",
                lambda: check_module(
                    channel, basics, interview, final_saved, read_page=web.open_page
                ),
            )
        draft_seconds = took["outline"] + took["draft"]
        final_seconds = draft_seconds + took["check"] + took.get("rewrite", 0)
        draft_scores = timed(
            "score draft",
            lambda: score_phase(
                channel, score_page, learner, outline, draft, draft_seconds
            ),
        )
        if count:
            final_scores = timed(
                "score final",
                lambda: score_phase(
                    channel, score_page, learner, outline, final, final_seconds
                ),
            )
        else:
            # Not written again: the final is the draft, so it keeps the draft's scores.
            final_scores = {**draft_scores, "seconds": round(final_seconds, 1)}
    finally:
        web.close()
    found, left = tally(check), tally(recheck)
    return {
        "name": learner.name,
        "error": None,
        "draft": draft_scores,
        "final": final_scores,
        "checker": {
            "draft_problems": found["problem"],
            "draft_unverified": found["unverified"],
            "draft_verified": found["verified"],
            "learnable": check.module.outcome,
            "learnable_note": check.module.note,
            "gaps": check.module.gaps,
            "draft_problem_notes": problem_notes(draft_saved, check),
            "rewritten": bool(count),
            "fixes_count": count,
            "advice": fixes,
            "recheck_ran": bool(count),
            "recheck_problems": left["problem"],
            "recheck_unverified": left["unverified"],
            "recheck_verified": left["verified"],
            "recheck_learnable": recheck.module.outcome,
            "recheck_gaps": recheck.module.gaps,
            "recheck_problem_notes": problem_notes(final_saved, recheck),
        },
        "phase_seconds": took,
        "outline": outline.model_dump(),
        "draft_tracks": [t.model_dump() for t in draft.tracks],
        "final_tracks": [t.model_dump() for t in final.tracks],
    }


def run_with_retry(learner: Learner) -> Record:
    started = time.monotonic()
    errors: list[str] = []
    for attempt in range(1, ATTEMPTS + 1):
        try:
            record = run_profile(learner)
        except Exception as error:  # noqa: BLE001  any failure is retried, then recorded
            message = f"{type(error).__name__}: {error}"
            print(f"[{learner.name}] attempt {attempt} failed: {message}", flush=True)
            traceback.print_exc()
            errors.append(message)
            continue
        record["attempts"] = attempt
        record["failed_attempts"] = errors
        record["total_seconds"] = round(time.monotonic() - started, 1)
        print(f"[{learner.name}] done", flush=True)
        return record
    return {
        "name": learner.name,
        "error": errors[-1],
        "attempts": ATTEMPTS,
        "failed_attempts": errors,
        "total_seconds": round(time.monotonic() - started, 1),
    }


PHASE_SUMS = (
    "tracks",
    "links_total",
    "links_load",
    "links_not_from_search",
    "dropped_by_grounding",
    "free_ok",
    "free_total",
    "fits_time",
    "seconds",
)
CHECKER_SUMS = (
    "draft_problems",
    "draft_unverified",
    "draft_verified",
    "rewritten",
    "fixes_count",
    "recheck_problems",
    "recheck_unverified",
    "recheck_verified",
)


def totals(records: list[Record]) -> Record:
    done = [r for r in records if r.get("error") is None]
    sums: Record = {"profiles": len(records), "succeeded": len(done)}
    for phase in ("draft", "final"):
        sums[phase] = {
            key: round(sum(r[phase][key] for r in done), 1) for key in PHASE_SUMS
        }
        # The rubric averaged over every track of the phase, as the baseline does.
        sums[phase]["rubric"] = averages(
            [track for r in done for track in scored(r[phase])]
        )
    sums["checker"] = {
        key: sum(r["checker"][key] for r in done) for key in CHECKER_SUMS
    }
    sums["checker"]["gaps"] = sum(len(r["checker"]["gaps"]) for r in done)
    sums["checker"]["learnable_problem"] = sum(
        r["checker"]["learnable"] == "problem" for r in done
    )
    return sums


def scored(phase: Record) -> list[TrackScores]:
    return [
        TrackScores(t["title"], dict(t["scores"]), dict(t["notes"]))
        for t in phase["rubric"]
    ]


def means(phase: Record) -> dict[str, float | None]:
    return (
        phase["rubric"]
        if isinstance(phase["rubric"], dict)
        else averages(scored(phase))
    )


def ratio(ok: int, total: int) -> str:
    return f"{ok}/{total}" if total else "n/a"


def phase_rows(draft: Record, final: Record) -> list[str]:
    def row(label: str, value: Callable[[Record], str]) -> str:
        return f"| {label} | {value(draft)} | {value(final)} |"

    return [
        "| | Draft | Final |",
        "|---|---|---|",
        row("Tracks", lambda p: str(p["tracks"])),
        row(
            "Links (dropped by grounding)",
            lambda p: f"{p['links_total']} ({p['dropped_by_grounding']})",
        ),
        row("Links load", lambda p: ratio(p["links_load"], p["links_total"])),
        row("Free when asked", lambda p: ratio(p["free_ok"], p["free_total"])),
        *(
            row(f"{name} (1 to 5)", lambda p, key=key: cell(means(p)[key]))
            for key, name in CRITERIA.items()
        ),
        row("Weighted total (1 to 5)", lambda p: cell(means(p)["total"])),
        row(
            "Fits time",
            lambda p: (
                ("yes" if p["fits_time"] else "no")
                + (f" ({p['fits_note']})" if "fits_note" in p else "")
            ),
        ),
        row("Seconds to this version", lambda p: f"{p['seconds']:.0f}"),
    ]


def report(records: list[Record], sums: Record, day: str, seconds: float) -> str:
    done = [r for r in records if r.get("error") is None]
    lines = [
        f"# Profile evaluation: draft against final, {day}",
        "",
        (
            "Each of the eight profiles in `evals/profiles.py` went through the app's real "
            "pipeline on headless Claude Code: the outline, module 1 drafted by the writer "
            "(standard tier, web search, links kept only if the search returned them), the "
            "checker on the draft (strong tier, with the app's own page reader), as check "
            "while writing does (ADR-0011). Writing it again is the learner's call "
            '(ADR-0012), so the run plays a learner who always presses "Write again with '
            'these fixes" when the check lists any: the gaps and every finding not '
            "verified, sent unedited, and the writer revises the draft from them. One more "
            "check of the rewrite, which the app doesn't run, counts the problems left. "
            "Draft and "
            "final are scored by `evals/scoring.py`: the app's own code for links, cost and "
            "time, and the rubric fixed before this run (`evals/rubric.py`, decisions log "
            "2026-11-29): an AI judge scores each track 1 to 5 for usable (25%), goal (20%), "
            "one sitting (15%) and starting point (15%), and a separate judge prompt scores "
            "link effectiveness (25%) from the text of each page the app's reader opened, "
            "apart from the app's checker that the final was revised from. Each criterion "
            "is shown on its own, then the weighted total. When the draft wasn't "
            "rewritten, the final is the draft and keeps its scores. Seconds count from the "
            "outline to that version. Runner: `evals/run_profiles.py`; raw data: "
            "`evals/profiles-results.json`."
        ),
        "",
        (
            f"Total run time: {seconds / 60:.0f} minutes, {PARALLEL} profiles at a time. "
            f"Profiles scored: {sums['succeeded']} of {sums['profiles']}."
        ),
        "",
        "## Totals",
        "",
    ]
    # The per-profile rows without fits time and seconds, which don't add up the same way.
    lines += phase_rows(sums["draft"], sums["final"])[:-2]
    lines += [
        (
            f"| Fits time | {sums['draft']['fits_time']} of {len(done)} "
            f"| {sums['final']['fits_time']} of {len(done)} |"
        ),
    ]
    c = sums["checker"]
    lines += [
        "",
        (
            f"Checker: {c['draft_problems']} problems, {c['draft_unverified']} unverified "
            f"and {c['draft_verified']} verified findings in the drafts; "
            f"{c['learnable_problem']} drafts judged not learnable, {c['gaps']} gaps; "
            f"{c['rewritten']} of {len(done)} rewritten. After the rewrites: "
            f"{c['recheck_problems']} problems, {c['recheck_unverified']} unverified and "
            f"{c['recheck_verified']} verified (unrewritten drafts count their own check)."
        ),
        "",
        "## Checker",
        "",
        (
            "| Profile | Problems in draft | Unverified | Verified | Learnable | Gaps "
            "| Rewritten | Problems left | Unverified left | Verified left |"
        ),
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in done:
        k = r["checker"]
        left = (
            f"{k['recheck_problems']} | {k['recheck_unverified']} | "
            f"{k['recheck_verified']}"
            if k["recheck_ran"]
            else "not rechecked | | "
        )
        lines.append(
            f"| {r['name']} | {k['draft_problems']} | {k['draft_unverified']} | "
            f"{k['draft_verified']} | {k['learnable']} | {len(k['gaps'])} | "
            f"{'yes' if k['rewritten'] else 'no'} | {left} |"
        )
    lines += ["", "## Each profile"]
    for r in records:
        lines += ["", f"### {r['name']}", ""]
        if r.get("error") is not None:
            lines.append(f"Failed after {r['attempts']} attempts: {r['error']}")
            continue
        lines += phase_rows(r["draft"], r["final"])
        took = ", ".join(f"{k} {v:.0f}" for k, v in r["phase_seconds"].items())
        lines += ["", f"Seconds by phase: {took}."]
    lines += ["", "## Notes on each failure"]
    for r in records:
        if r.get("error") is not None:
            lines += ["", f"### {r['name']}", "", f"- Error: {r['error']}"]
            continue
        k = r["checker"]
        notes = [f"- Draft, {n}" for n in r["draft"]["notes"]]
        if k["rewritten"]:
            notes += [f"- Final, {n}" for n in r["final"]["notes"]]
        notes += [f"- Checker, draft problem: {n}" for n in k["draft_problem_notes"]]
        notes += [f"- Checker, draft gap: {g}" for g in k["gaps"]]
        if k["recheck_ran"]:
            notes += [
                f"- Recheck, problem left: {n}" for n in k["recheck_problem_notes"]
            ]
            notes += [f"- Recheck, gap left: {g}" for g in k["recheck_gaps"]]
        if r["failed_attempts"]:
            notes += [f"- First attempt failed: {e}" for e in r["failed_attempts"]]
        if notes:
            lines += ["", f"### {r['name']}", "", *notes]
    return "\n".join(lines) + "\n"


def save(records: list[Record | None], day: str, seconds: float) -> None:
    finished = [r for r in records if r is not None]
    sums = totals(finished)
    data = {
        "date": day,
        "pipeline": "app, check while writing (ADR-0011), then Write again with these "
        "fixes pressed (ADR-0012)",
        "total_seconds": round(seconds, 1),
        "totals": sums,
        "profiles": finished,
    }
    RESULTS_JSON.write_text(
        json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    RESULTS_MD.write_text(report(finished, sums, day, seconds), encoding="utf-8")


def main() -> None:
    day = date.today().isoformat()
    started = time.monotonic()
    records: list[Record | None] = [None] * len(PROFILES)
    lock = threading.Lock()

    def run(index: int) -> None:
        record = run_with_retry(PROFILES[index])
        # Saved after each profile, in the profiles' order, so a stopped run keeps its work.
        with lock:
            records[index] = record
            save(records, day, time.monotonic() - started)

    with ThreadPoolExecutor(max_workers=PARALLEL) as pool:
        list(pool.map(run, range(len(PROFILES))))
    save(records, day, time.monotonic() - started)
    print(f"Saved {RESULTS_JSON} and {RESULTS_MD}", flush=True)


if __name__ == "__main__":
    sys.exit(main())
