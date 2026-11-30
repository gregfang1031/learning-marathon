"""Run the baseline: one plain chat request per learner, scored like the app's evaluation.

    uv run python evals/run_baseline.py

It runs each learner twice, given only the basics and given every interview answer too. It
needs headless Claude Code signed in, runs two at a time, and writes
`evals/baseline-results.md` and `evals/baseline-results.json`.
"""

import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from datetime import date
from pathlib import Path

from baseline import BaselineResult, Given, report, score_baseline, write_baseline
from learners import Learner
from profiles import PROFILES

from learning_marathon.ai.channel import AiError
from learning_marathon.ai.claude_code import ClaudeCodeChannel
from learning_marathon.ai.web_tools import WebTools

HERE = Path(__file__).parent
RESULTS_MD = HERE / "baseline-results.md"
RESULTS_JSON = HERE / "baseline-results.json"
AT_ONCE = 2
TRIES = 2
WAYS: tuple[Given, ...] = ("basics", "interview")


def run_once(learner: Learner, given: Given) -> BaselineResult:
    # Each run gets its own channel, and the app's page opener with no search key.
    channel = ClaudeCodeChannel()
    web = WebTools("")
    try:
        started = time.monotonic()
        written = write_baseline(channel, learner, given)
        seconds = time.monotonic() - started
        return score_baseline(channel, learner, written, given, seconds, web.open_page)
    finally:
        web.close()


def run_learner(job: tuple[Learner, Given]) -> BaselineResult:
    """Run one learner one way, once more if it fails, then record the error."""
    learner, given = job
    label = f"{learner.name} ({given})"
    errors: list[str] = []
    for attempt in range(1, TRIES + 1):
        print(f"{label}: try {attempt}", flush=True)
        try:
            result = run_once(learner, given)
        except (AiError, OSError, ValueError) as error:
            errors.append(f"try {attempt} failed: {type(error).__name__}: {error}")
            print(f"{label}: {errors[-1]}", flush=True)
            continue
        result.notes = errors + result.notes
        print(f"{label}: done in {result.seconds:.0f}s", flush=True)
        return result
    return BaselineResult(
        name=learner.name, given=given, notes=[*errors, "recorded as an error"]
    )


def main() -> None:
    started = time.monotonic()
    jobs = [(learner, given) for given in WAYS for learner in PROFILES]
    with ThreadPoolExecutor(max_workers=AT_ONCE) as pool:
        done = list(pool.map(run_learner, jobs))
    wall = time.monotonic() - started
    results: dict[Given, list[BaselineResult]] = {
        given: [r for r in done if r.given == given] for given in WAYS
    }
    RESULTS_MD.write_text(
        report(results, date.today().isoformat(), wall), encoding="utf-8"
    )
    RESULTS_JSON.write_text(
        json.dumps(
            {given: [asdict(r) for r in rs] for given, rs in results.items()},
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"Saved {RESULTS_MD} and {RESULTS_JSON} after {wall:.0f}s")


if __name__ == "__main__":
    sys.exit(main())
