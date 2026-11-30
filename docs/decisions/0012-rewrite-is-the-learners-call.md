# 12. The check's fixes go back to the writer only when the learner sends them

Status: Accepted, 2026-11-29. Supersedes the automatic rewrite in ADR-0011; its automatic
check stays.

## Context

Run on eight learner profiles (`evals/run_profiles.py`), check while writing made modules
worse: 3 problems in the drafts became 5 after the automatic rewrite. The writer got the
check's fixes but not the draft, so it wrote a new module with new mistakes. Small gaps, such
as tape or jars, rewrote whole modules. The fixes were also saved as the learner's own request
to write the module again, which every later module writer weighs as the learner's words.

Options considered:

- When to rewrite: automatically, on problems only; automatically, on problems and on gaps
  when the module isn't learnable; automatically, as before; **only when the learner presses
  a rewrite button**.
- What the rewrite sees: **the draft and the fixes, writing the whole module again**; only the
  flagged tracks rewritten, the rest kept word for word.
- The check's list once sent: **read by later modules, marked as the check's findings**; used
  for that rewrite only; saved but not read; kept as the learner's request.

## Decision

The check still runs by itself on each new module, but nothing is written again until the
learner presses "Write again with these fixes" or "Write this module again…". Every rewrite
sees the module as it is and is told to fix each point raised and keep the rest. A list sent
from the check is saved marked as the check's, and later module writers read it as findings
the learner sent, not as their own words.

## Consequences

- Writing a module again is the learner's call, and the buttons for it already exist.
- A new module is final once checked, with no wait for a rewrite, and its tracks can be
  ticked while the check runs.
- A rewrite revises the draft instead of starting over; its tracks are still new text, so
  every badge resets and it keeps its Check button.
- Feedback rows gain a yes/no `from_check` column (migration 14).
- The evaluation's draft-against-final comparison now plays a learner who always presses
  "Write again with these fixes".
