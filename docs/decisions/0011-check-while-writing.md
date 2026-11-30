# 11. Each new module is checked once and written again with the check's fixes

Status: Accepted, 2026-11-29. Its automatic rewrite is superseded by [ADR-0012](0012-rewrite-is-the-learners-call.md).

## Context

A module's facts and links were checked only when the learner pressed Check (ADR-0006), so a
learner who never pressed it studied an unchecked module. The check already finds what is wrong,
and "Write again with these fixes" already hands it to the writer; the learner just had to
press both. This is the evaluator–optimizer pattern: a writer agent drafts, a separate,
stronger checker agent judges, and the judgement goes back to the writer.

Options considered:

- **Check on a button only:** as before; nothing extra unless the learner asks.
- **One round:** draft, one check, one rewrite with the fixes.
- **Up to two rounds, or until verified (at most three):** better results, two to three times
  the extra time and calls, and each round tends to find new, smaller gaps.
- For the rewrite: **only the tracks the check flagged**, or **the whole module**.
- For what triggers it: **anything not verified**, or **only problems and gaps** (many sites
  block automated reading, so "couldn't confirm" findings are common and often about good links).

## Decision

When a module is first written (module 1 when the plan is built, later modules from "Write
this module"), the app presses "Check the whole module" for the learner: the stronger checker
runs the same check as the button. If it finds a problem or a learnability gap, the app presses
"Write again with these fixes", and the whole module is written again with them. One round. The
learner's own "Write again" is left as before. A switch in Global settings, on by default,
turns it off.

## Consequences

- No new pipeline: both steps are the buttons' own, so they behave, save and show in the AI
  activity tab exactly as when pressed by hand.
- A module takes about two to three times as long to reach its final version, and uses more
  strong-model calls: subscription quota on Claude Code, money on an API key.
- The draft shows at once, marked "Checking…", and can't be ticked until the round is done.
- A draft with only unconfirmed findings keeps its amber badges; the rewritten module is not
  checked again, says so, and keeps its Check button.
- As with the button, the fixes are saved with the module's rewrite advice, so later module
  writes see them too.
