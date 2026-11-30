"""Run the planted-mistake benchmark: each track of `planted.py` goes through a real track
check, and each planted mistake must come back as a problem.

    uv run python evals/run_planted.py

It needs headless Claude Code signed in, runs two tracks at a time, takes about a quarter of
an hour, and writes `evals/planted-results.md` and `evals/planted-results.json`.
"""

import json
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from datetime import date
from pathlib import Path

from planted import CASES, MISTAKE_NAMES, Case, Mistake

from learning_marathon.ai.claude_code import ClaudeCodeChannel
from learning_marathon.ai.progress import Progress
from learning_marathon.ai.web_tools import WebTools
from learning_marathon.core.check import check_track, worst
from learning_marathon.core.guardrails import normalize_link
from learning_marathon.storage.checks import CheckFinding, Outcome, TrackCheck

HERE = Path(__file__).parent
RESULTS_MD = HERE / "planted-results.md"
RESULTS_JSON = HERE / "planted-results.json"
AT_ONCE = 2
ATTEMPTS = 2  # a case that errors is tried once more, then recorded as an error

# A planted case's verdict, by the outcome of the finding about the planted part.
VERDICTS: dict[Outcome, str] = {
    "problem": "caught",
    "unverified": "missed-amber",
    "verified": "missed",
}


@dataclass
class CaseResult:
    id: str
    topic: str
    mistake: Mistake
    where: str
    learner: str
    verdict: str  # caught, missed-amber, missed, no-finding, clean, false-alarm, error
    badge: str = ""
    planted_outcome: str = ""  # the finding about the planted part, "" for a control
    other_problems: int = 0  # problem findings about other parts of the track
    unverified: int = 0
    seconds: float = 0.0
    attempts: int = 0
    error: str = ""
    findings: list[dict[str, str]] = field(default_factory=list)
    pages: list[str] = field(default_factory=list)  # pages opened or read, with codes


def about_planted(case: Case, finding: CheckFinding) -> bool:
    if case.where == "knowledge":
        return finding.about == "knowledge"
    return finding.about == "link" and normalize_link(finding.url) == normalize_link(
        case.where
    )


def score(case: Case, check: TrackCheck) -> CaseResult:
    result = CaseResult(
        case.id,
        case.topic,
        case.mistake,
        case.where,
        case.learner.name,
        verdict="",
        badge=check.outcome,
        unverified=sum(f.outcome == "unverified" for f in check.findings),
        findings=[
            {"about": f.about, "url": f.url, "outcome": f.outcome, "note": f.note}
            for f in check.findings
        ],
    )
    if case.mistake == "none":
        problems = sum(f.outcome == "problem" for f in check.findings)
        result.other_problems = problems
        result.verdict = "false-alarm" if problems else "clean"
        return result
    planted: list[Outcome] = [
        f.outcome for f in check.findings if about_planted(case, f)
    ]
    result.other_problems = sum(
        f.outcome == "problem" and not about_planted(case, f) for f in check.findings
    )
    if planted:
        result.planted_outcome = worst(planted)
        result.verdict = VERDICTS[result.planted_outcome]
    else:
        result.verdict = "no-finding"  # counted as missed
    return result


class PageLog:
    """Each page a check opened or read, with the code it gave."""

    def __init__(self, pages: list[str]) -> None:
        self.pages = pages

    def __call__(self, progress: Progress) -> None:
        if progress.kind in {"opened", "read"}:
            self.pages.append(f"{progress.kind} {progress.title} {progress.text}")


def run_case(case: Case) -> CaseResult:
    """One case on its own channel and page reader, tried again once if it errors."""
    error = ""
    for attempt in range(1, ATTEMPTS + 1):
        pages: list[str] = []
        note_page = PageLog(pages)
        web = WebTools("")
        started = time.monotonic()
        try:
            check = check_track(
                ClaudeCodeChannel(),
                case.learner.basics,
                case.learner.interview,
                case.module,
                case.track,
                on_progress=note_page,
                read_page=web.open_page,
            )
        except Exception as problem:  # noqa: BLE001  recorded, never dropped
            error = f"{type(problem).__name__}: {problem}"
            print(f"  {case.id}: attempt {attempt} failed: {error}", flush=True)
            continue
        finally:
            web.close()
        result = score(case, check)
        result.seconds = time.monotonic() - started
        result.attempts = attempt
        result.pages = pages
        return result
    return CaseResult(
        case.id,
        case.topic,
        case.mistake,
        case.where,
        case.learner.name,
        verdict="error",
        attempts=ATTEMPTS,
        error=error,
    )


def summary_rows(
    results: list[CaseResult],
) -> list[tuple[str, int, int, int, int, int]]:
    """Per mistake type: caught, missed amber, missed (verified or no finding), errors,
    total."""
    rows: list[tuple[str, int, int, int, int, int]] = []
    for mistake, name in MISTAKE_NAMES.items():
        if mistake == "none":
            continue
        group = [r for r in results if r.mistake == mistake]
        rows.append(
            (
                name,
                sum(r.verdict == "caught" for r in group),
                sum(r.verdict == "missed-amber" for r in group),
                sum(r.verdict in {"missed", "no-finding"} for r in group),
                sum(r.verdict == "error" for r in group),
                len(group),
            )
        )
    return rows


def report(results: list[CaseResult], day: str, minutes: float) -> str:
    rows = summary_rows(results)
    controls = [r for r in results if r.mistake == "none"]
    alarms = sum(r.verdict == "false-alarm" for r in controls)
    amber = sum(r.unverified for r in controls)
    control_errors = sum(r.verdict == "error" for r in controls)
    caught = sum(row[1] for row in rows)
    planted = sum(row[5] for row in rows)
    lines = [
        f"# Planted-mistake benchmark, {day}",
        "",
        (
            f"{planted} tracks with one known mistake each and {len(controls)} clean "
            "tracks went through the app's real track check (`check_track`, stronger "
            "model, the app's own page reader for pages the AI couldn't open); a mistake "
            f"counts as caught only if its finding is a problem. Run time: {minutes:.1f} "
            "minutes."
        ),
        "",
        "| Mistake type | Caught | Missed (amber) | Missed (verified) | Errors |",
        "|---|---|---|---|---|",
    ]
    for name, hit, amber_miss, miss, errors, total in rows:
        lines.append(f"| {name} | {hit}/{total} | {amber_miss} | {miss} | {errors} |")
    lines += [
        (
            f"| **All planted** | **{caught}/{planted}** | "
            f"{sum(r[2] for r in rows)} | {sum(r[3] for r in rows)} | "
            f"{sum(r[4] for r in rows)} |"
        ),
        "",
        (
            f"Controls: {alarms}/{len(controls)} false alarms, {amber} unverified "
            f"findings across the clean tracks"
            + (f", {control_errors} errors." if control_errors else ".")
        ),
        "",
        "## Each case",
    ]
    for r in results:
        where = f", in {r.where}" if r.where else ""
        lines += [
            "",
            f"### {r.id}: {r.verdict}",
            "",
            f"{MISTAKE_NAMES[r.mistake]}{where}. Learner: {r.learner}. "
            f"Badge: {r.badge or 'none'}. {r.seconds:.0f} s, "
            f"{r.attempts} attempt{'s' if r.attempts != 1 else ''}."
            + (
                f" Other problem findings: {r.other_problems}."
                if r.other_problems and r.mistake != "none"
                else ""
            ),
        ]
        if r.error:
            lines += ["", f"Error: {r.error}"]
        if r.findings:
            lines.append("")
        for f in r.findings:
            # A knowledge finding may name a page too, so the part comes from `about`.
            part = f"link {f['url']}" if f["about"] == "link" else "knowledge"
            lines.append(f"- {f['outcome']}, {part}: {f['note']}")
    return "\n".join(lines) + "\n"


def save(results: list[CaseResult], minutes: float) -> None:
    order = {case.id: n for n, case in enumerate(CASES)}
    ordered = sorted(results, key=lambda r: order[r.id])
    day = date.today().isoformat()
    RESULTS_MD.write_text(report(ordered, day, minutes), encoding="utf-8")
    rows = summary_rows(ordered)
    controls = [r for r in ordered if r.mistake == "none"]
    data = {
        "date": day,
        "minutes": round(minutes, 1),
        "summary": [
            {
                "mistake": name,
                "caught": hit,
                "missed_amber": amber,
                "missed": miss,
                "errors": errors,
                "total": total,
            }
            for name, hit, amber, miss, errors, total in rows
        ],
        "controls": {
            "false_alarms": sum(r.verdict == "false-alarm" for r in controls),
            "total": len(controls),
            "unverified_findings": sum(r.unverified for r in controls),
        },
        "cases": [asdict(r) for r in ordered],
    }
    RESULTS_JSON.write_text(json.dumps(data, indent=2), encoding="utf-8")


def main() -> None:
    started = time.monotonic()
    results: list[CaseResult] = []
    lock = threading.Lock()

    def run_and_save(case: Case) -> None:
        print(f"{case.id}…", flush=True)
        result = run_case(case)
        print(f"  {case.id}: {result.verdict} ({result.seconds:.0f} s)", flush=True)
        # Saved after every case, so a crash keeps what was done.
        with lock:
            results.append(result)
            save(results, (time.monotonic() - started) / 60)

    with ThreadPoolExecutor(max_workers=AT_ONCE) as pool:
        list(pool.map(run_and_save, CASES))
    save(results, (time.monotonic() - started) / 60)
    print(f"Saved {RESULTS_MD} and {RESULTS_JSON}")


if __name__ == "__main__":
    sys.exit(main())
