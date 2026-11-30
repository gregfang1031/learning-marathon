"""Writing a module again (ADR-0012): the writer sees the module as it is, the check's list of
fixes is said to be the check's, and every step has to be doable with what the learner has."""

from examples import BASICS
from fakes import ScriptedChannel

from learning_marathon.core.check import MODULE_INSTRUCTIONS as CHECK_MODULE
from learning_marathon.core.plan import (
    MODULE_INSTRUCTIONS,
    ModuleDetail,
    ModuleOutline,
    PlanOutline,
    TrackDraft,
    describe_feedback,
    module_request,
    write_module,
)
from learning_marathon.storage.feedback import SavedFeedback
from learning_marathon.storage.interviews import SavedFinding, SavedInterview
from learning_marathon.storage.plans import SavedSource, SavedTrack

INTERVIEW = SavedInterview(
    "Watercolor", [], [SavedFinding("constraints", "a student set", None)]
)
OUTLINE = PlanOutline(
    overview="Washes, then a lake.",
    modules=[
        ModuleOutline(
            title="Washes", focus="Flat washes.", builds_on="", outcome="o", minutes=60
        )
    ],
)
CURRENT = [
    SavedTrack(
        "Flat wash",
        "Load the brush fully.",
        ["Paint five rectangles.", "Compare them."],
        30,
        [SavedSource("Wash video", "https://example.org/wash", "video", "", "Free")],
    ),
    SavedTrack("Graded wash", "Add water each stroke.", ["Fade blue."], 30),
]


def test_a_module_written_again_shows_the_writer_the_module_as_it_is() -> None:
    task = module_request(BASICS, INTERVIEW, OUTLINE, 1, current=CURRENT).task
    assert "<current_module>\nTrack 1\nTitle: Flat wash (30 min)" in task
    assert "  2. Compare them." in task
    assert "  - Wash video: https://example.org/wash (needs: Free)" in task
    assert "Track 2\nTitle: Graded wash (30 min)" in task
    assert task.endswith("Write module 1 of the outline again in full (60 minutes).")
    assert "keep the rest of it as it is" in MODULE_INSTRUCTIONS


def test_a_first_write_has_no_module_to_revise() -> None:
    task = module_request(BASICS, INTERVIEW, OUTLINE, 1).task
    assert "<current_module>" not in task
    assert task.endswith("Write module 1 of the outline in full (60 minutes).")


def test_the_module_as_it_is_reaches_the_writers_call() -> None:
    detail = ModuleDetail(
        tracks=[
            TrackDraft(
                title="Flat wash",
                knowledge="k",
                steps=["s"],
                minutes=30,
                sources=[],
            )
        ]
    )
    channel = ScriptedChannel([detail])
    write_module(channel, BASICS, INTERVIEW, OUTLINE, 1, current=CURRENT)
    assert "<current_module>" in channel.requests[0].task


def test_the_checks_fixes_are_said_to_be_the_checks_not_the_learners() -> None:
    feedback = [
        SavedFeedback(
            1, "regenerate", note="- Flat wash: the video is paid.", from_check=True
        ),
        SavedFeedback(1, "regenerate", note="More painting"),
    ]
    text = describe_feedback(feedback, OUTLINE)
    checks_list, own_words = text.splitlines()
    assert checks_list == (
        "Module 1 (Washes), the app's check found these and the learner sent them to be "
        "fixed (they may have edited the list): - Flat wash: the video is paid."
    )
    assert own_words == "Module 1 (Washes), asked to write it again: More painting"
    assert "not as the learner's words about how they learn" in MODULE_INSTRUCTIONS


def test_steps_must_be_doable_with_what_the_learner_has() -> None:
    # The writer is told, and the checker counts a step they can't do against learnability.
    assert "Every step must be doable with what the learner has" in MODULE_INSTRUCTIONS
    assert "Go through every step of every track" in CHECK_MODULE
    assert "it is a gap, and\nlearnable is a problem" in CHECK_MODULE
