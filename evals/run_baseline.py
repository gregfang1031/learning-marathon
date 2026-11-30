"""Run the baseline: one plain chat request per learner, scored like the app's evaluation.

    uv run python evals/run_baseline.py

It needs headless Claude Code signed in, runs two learners at a time, and writes
`evals/baseline-results.md` and `evals/baseline-results.json`.
"""

import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from datetime import date
from pathlib import Path

from baseline import BaselineResult, report, score_baseline, write_baseline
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


def run_once(learner: Learner) -> BaselineResult:
    # Each learner gets its own channel, and the app's page opener with no search key.
    channel = ClaudeCodeChannel()
    web = WebTools("")
    try:
        started = time.monotonic()
        written = write_baseline(channel, learner)
        seconds = time.monotonic() - started
        return score_baseline(
            channel, learner, written, seconds, lambda url: web.open_page(url).code
        )
    finally:
        web.close()


def run_learner(learner: Learner) -> BaselineResult:
    """Run one learner, once more if it fails, then record the error."""
    errors: list[str] = []
    for attempt in range(1, TRIES + 1):
        print(f"{learner.name}: try {attempt}", flush=True)
        try:
            result = run_once(learner)
        except (AiError, OSError, ValueError) as error:
            errors.append(f"try {attempt} failed: {type(error).__name__}: {error}")
            print(f"{learner.name}: {errors[-1]}", flush=True)
            continue
        result.notes = errors + result.notes
        print(f"{learner.name}: done in {result.seconds:.0f}s", flush=True)
        return result
    return BaselineResult(name=learner.name, notes=[*errors, "recorded as an error"])


def main() -> None:
    started = time.monotonic()
    with ThreadPoolExecutor(max_workers=AT_ONCE) as pool:
        results = list(pool.map(run_learner, PROFILES))
    wall = time.monotonic() - started
    RESULTS_MD.write_text(
        report(results, date.today().isoformat(), wall), encoding="utf-8"
    )
    RESULTS_JSON.write_text(
        json.dumps([asdict(r) for r in results], indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"Saved {RESULTS_MD} and {RESULTS_JSON} after {wall:.0f}s")


if __name__ == "__main__":
    sys.exit(main())
