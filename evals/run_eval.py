"""Run the evaluation set: each made-up learner gets a real plan, which is then scored.

    uv run python evals/run_eval.py

It needs headless Claude Code signed in, takes a few minutes per learner, and writes the
scores to `evals/results.md`.
"""

import sys
import time
from datetime import date
from pathlib import Path

from learners import LEARNERS
from scoring import (
    LearnerResult,
    fits_time,
    free_where_asked,
    judge_request,
    judged,
    links_load,
    report,
)

from learning_marathon.ai.claude_code import ClaudeCodeChannel
from learning_marathon.ai.web_tools import WebTools
from learning_marathon.core.guardrails import ask_ai
from learning_marathon.core.plan import write_module, write_outline

RESULTS = Path(__file__).with_name("results.md")


def main() -> None:
    channel = ClaudeCodeChannel()
    # The app's own page opener, with no search key: only its page download is used.
    web = WebTools("")
    results: list[LearnerResult] = []
    for learner in LEARNERS:
        print(f"{learner.name}…", flush=True)
        started = time.monotonic()
        outline = write_outline(channel, learner.basics, learner.interview)
        module = write_module(channel, learner.basics, learner.interview, outline, 1)
        usable, one_sitting = judged(
            ask_ai(channel, judge_request(learner.has, learner.session, module))
        )
        scores = [
            free_where_asked(module, learner.free_only),
            usable,
            fits_time(outline, learner.basics),
            links_load(module, lambda url: web.open_page(url).code),
            one_sitting,
        ]
        results.append(
            LearnerResult(
                learner.name,
                scores,
                module.dropped_sources,
                time.monotonic() - started,
            )
        )
    web.close()
    RESULTS.write_text(report(results, date.today().isoformat()), encoding="utf-8")
    print(f"Saved {RESULTS}")


if __name__ == "__main__":
    sys.exit(main())
