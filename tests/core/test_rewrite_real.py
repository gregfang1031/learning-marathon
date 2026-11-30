"""Check while writing on a real model (headless Claude Code): a writer drafts a module, the
stronger checker checks it, and, as a learner pressing "Write again with these fixes" would,
the writer revises the draft from the check's list (ADR-0012). Several minutes; skipped when
Claude Code isn't signed in."""

from dataclasses import replace

from examples import BASICS
from real_ai import requires_claude_code

from learning_marathon.ai.claude_code import ClaudeCodeChannel
from learning_marathon.core.check import check_module, fixes_for
from learning_marathon.core.plan import ModuleOutline, PlanOutline, write_module
from learning_marathon.storage.feedback import SavedFeedback
from learning_marathon.storage.interviews import SavedFinding, SavedInterview
from learning_marathon.storage.plans import SavedModule, SavedSource, SavedTrack

pytestmark = requires_claude_code

INTERVIEW = SavedInterview(
    "Watercolor basics",
    [],
    [
        SavedFinding("starting_point", "never painted with watercolor", None),
        SavedFinding("constraints", "a basic student set, free sources only", None),
        SavedFinding("session_length", "sessions of about 30 minutes", None),
    ],
)
OUTLINE = PlanOutline(
    overview="Watercolor from zero to a small landscape.",
    modules=[
        ModuleOutline(
            title="Flat and graded washes",
            focus="Loading the brush, flat washes and graded washes.",
            builds_on="",
            outcome="Three even flat washes and one graded sky.",
            minutes=60,
        )
    ],
)


def saved(outline: ModuleOutline, written: object) -> SavedModule:
    tracks = [
        SavedTrack(
            t.title,
            t.knowledge,
            list(t.steps),
            t.minutes,
            [SavedSource(s.title, s.url, s.kind, s.why, s.needs) for s in t.sources],
        )
        for t in written.tracks  # type: ignore[attr-defined]
    ]
    m = outline
    return SavedModule(m.title, m.focus, m.builds_on, m.outcome, m.minutes, tracks)


def test_a_real_draft_is_checked_then_revised_from_the_checks_list() -> None:
    channel = ClaudeCodeChannel()
    draft = write_module(channel, BASICS, INTERVIEW, OUTLINE, 1)
    assert draft.tracks
    module = saved(OUTLINE.modules[0], draft)
    result = check_module(channel, BASICS, INTERVIEW, module)
    checked = replace(
        module,
        tracks=[
            replace(track, check=result.tracks.get(n))
            for n, track in enumerate(module.tracks, start=1)
        ],
        check=result.module,
    )
    fixes = fixes_for(checked)
    print(
        f"\n{len(module.tracks)} tracks drafted; the check's list:\n{fixes or '(none)'}"
    )
    if not fixes:
        return  # verified as written: nothing to send
    sent = [SavedFeedback(1, "regenerate", note=fixes, from_check=True)]
    revised = write_module(
        channel, BASICS, INTERVIEW, OUTLINE, 1, feedback=sent, current=module.tracks
    )
    assert revised.tracks
    print(f"revised into {len(revised.tracks)} tracks")
