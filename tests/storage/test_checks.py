import sqlite3

import pytest
from examples import BASICS

from learning_marathon.storage.checks import (
    CheckFinding,
    ModuleCheck,
    TrackCheck,
    save_module_check,
    save_track_checks,
)
from learning_marathon.storage.marathons import add_marathon
from learning_marathon.storage.plans import (
    SavedModule,
    SavedTrack,
    get_plan,
    save_module_tracks,
    save_outline,
)

TRACKS = [
    SavedTrack("Flat wash", "Even color.", ["Paint."], 20),
    SavedTrack("Graded wash", "A fade.", ["Paint."], 20),
]
CHECK = TrackCheck(
    "problem",
    [
        CheckFinding("knowledge", "verified", "Right."),
        CheckFinding(
            "link", "problem", "It needs a paid app.", "https://example.com/a"
        ),
    ],
)


def planned(connection: sqlite3.Connection) -> int:
    marathon_id = add_marathon(connection, BASICS)
    save_outline(
        connection, marathon_id, "Plan.", [SavedModule("Washes", "F.", "", "O.", 40)]
    )
    save_module_tracks(connection, marathon_id, 1, TRACKS)
    return marathon_id


def test_checks_are_saved_and_come_back_with_the_plan(
    connection: sqlite3.Connection,
) -> None:
    marathon_id = planned(connection)
    save_track_checks(connection, marathon_id, 1, {2: CHECK})
    module_check = ModuleCheck("verified", "You can do this.", ["Nothing big."])
    save_module_check(connection, marathon_id, 1, module_check)

    plan = get_plan(connection, marathon_id)
    assert plan is not None
    module = plan.modules[0]
    assert module.tracks[0].check is None  # never checked
    assert module.tracks[1].check == CHECK
    assert module.check == module_check


def test_checking_again_replaces_the_old_check(connection: sqlite3.Connection) -> None:
    marathon_id = planned(connection)
    save_track_checks(connection, marathon_id, 1, {1: CHECK})
    newer = TrackCheck("verified", [CheckFinding("knowledge", "verified", "Right.")])
    save_track_checks(connection, marathon_id, 1, {1: newer})
    plan = get_plan(connection, marathon_id)
    assert plan is not None and plan.modules[0].tracks[0].check == newer


def test_writing_a_module_again_clears_its_checks(
    connection: sqlite3.Connection,
) -> None:
    marathon_id = planned(connection)
    save_track_checks(connection, marathon_id, 1, {1: CHECK})
    save_module_check(
        connection, marathon_id, 1, ModuleCheck("problem", "Gaps.", ["A"])
    )

    save_module_tracks(connection, marathon_id, 1, TRACKS)  # written again

    plan = get_plan(connection, marathon_id)
    assert plan is not None
    assert plan.modules[0].check is None
    assert all(track.check is None for track in plan.modules[0].tracks)
    assert connection.execute("SELECT COUNT(*) FROM check_findings").fetchone() == (0,)


def test_a_check_of_a_track_that_isnt_there_is_refused(
    connection: sqlite3.Connection,
) -> None:
    marathon_id = planned(connection)
    with pytest.raises(ValueError, match="no track 3"):
        save_track_checks(connection, marathon_id, 1, {3: CHECK})


def test_only_known_outcomes_are_stored(connection: sqlite3.Connection) -> None:
    marathon_id = planned(connection)
    with pytest.raises(sqlite3.IntegrityError):
        save_track_checks(connection, marathon_id, 1, {1: TrackCheck("maybe", [])})  # type: ignore[arg-type]
