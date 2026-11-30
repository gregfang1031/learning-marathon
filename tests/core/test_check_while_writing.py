"""Check while writing (ADR-0011): what a first draft's check hands back to the writer."""

from learning_marathon.core.check import ModuleCheckResult, round_findings
from learning_marathon.storage.checks import CheckFinding, ModuleCheck, TrackCheck
from learning_marathon.storage.plans import SavedModule, SavedTrack

TRACKS = [
    SavedTrack("Flat wash", "Load the brush.", ["Paint."], 20),
    SavedTrack("Graded wash", "Add water.", ["Fade."], 30),
]
MODULE = SavedModule("Washes", "f", "", "o", 60, TRACKS)
VERIFIED = TrackCheck(
    "verified", [CheckFinding("knowledge", "verified", "Matches the page.")]
)


def test_what_the_check_found_becomes_advice_with_a_count() -> None:
    result = ModuleCheckResult(
        tracks={
            1: VERIFIED,
            2: TrackCheck(
                "problem",
                [
                    CheckFinding("knowledge", "problem", "Water goes in first."),
                    CheckFinding(
                        "link", "unverified", "The page didn't load.", "https://x.y"
                    ),
                ],
            ),
        },
        module=ModuleCheck("problem", "Needs paper.", ["Watercolor paper."]),
    )
    advice, count = round_findings(MODULE, result)
    assert count == 2  # the gap and the problem; the unconfirmed link stays a badge
    assert "- Watercolor paper." in advice
    assert "- Graded wash: Water goes in first." in advice
    assert "The page didn't load." not in advice
    assert "Flat wash" not in advice  # verified as written


def test_a_draft_that_passed_needs_no_rewrite() -> None:
    result = ModuleCheckResult(
        tracks={1: VERIFIED, 2: VERIFIED},
        module=ModuleCheck("verified", "Learnable from where they start."),
    )
    assert round_findings(MODULE, result) == ("", 0)


def test_a_draft_with_only_unconfirmed_findings_keeps_its_draft() -> None:
    result = ModuleCheckResult(
        tracks={
            1: VERIFIED,
            2: TrackCheck(
                "unverified",
                [
                    CheckFinding(
                        "link", "unverified", "The site blocks readers.", "https://x.y"
                    )
                ],
            ),
        },
        module=ModuleCheck("verified", "Learnable."),
    )
    assert round_findings(MODULE, result) == ("", 0)


def test_a_module_judged_not_learnable_without_gaps_still_counts() -> None:
    result = ModuleCheckResult(
        tracks={1: VERIFIED, 2: VERIFIED},
        module=ModuleCheck("problem", "Too big a jump from where they start."),
    )
    advice, count = round_findings(MODULE, result)
    assert count == 1 and "- Too big a jump from where they start." in advice
