import sqlite3
from datetime import date

import pytest

from learning_marathon.storage import database
from learning_marathon.storage.marathons import MarathonBasics, add_marathon
from learning_marathon.storage.plans import (
    SavedModule,
    SavedSource,
    SavedTrack,
    get_plan,
    save_module_tracks,
    save_outline,
    set_track_state,
)

BASICS = MarathonBasics(
    topic="Chess",
    goal="Beat a friend at chess",
    hours_per_week=3,
    start_date=date(2026, 12, 1),
    end_date=date(2027, 1, 31),
)
MODULES = [
    SavedModule("Openings", "Two openings.", "", "Play both.", 180),
    SavedModule(
        "Tactics", "Forks and pins.", "Uses the openings.", "Spot a fork.", 180
    ),
]
TRACKS = [
    SavedTrack(
        "Italian Game",
        "Both sides develop toward the center.",
        ["Play the first five moves."],
        30,
        [
            SavedSource(
                "Italian Game basics",
                "https://example.com/italian",
                "video",
                "Short.",
                "Free with an account",
            )
        ],
    ),
    SavedTrack("Practice", "Use what you learned.", ["Play three games."], 45),
]


def test_an_outline_has_no_plan_until_saved(connection: sqlite3.Connection) -> None:
    marathon_id = add_marathon(connection, BASICS)
    assert get_plan(connection, marathon_id) is None
    assert get_plan(connection, 999) is None


def test_outline_and_tracks_load_back(connection: sqlite3.Connection) -> None:
    marathon_id = add_marathon(connection, BASICS)
    save_outline(connection, marathon_id, "Openings, then tactics.", MODULES)
    save_module_tracks(connection, marathon_id, 1, TRACKS)

    plan = get_plan(connection, marathon_id)

    assert plan is not None
    assert plan.overview == "Openings, then tactics."
    assert plan.modules[0].tracks == TRACKS
    assert plan.modules[1] == MODULES[1]


def test_a_new_outline_replaces_the_old_plan(connection: sqlite3.Connection) -> None:
    marathon_id = add_marathon(connection, BASICS)
    save_outline(connection, marathon_id, "Old.", MODULES)
    save_module_tracks(connection, marathon_id, 1, TRACKS)
    save_outline(connection, marathon_id, "New.", MODULES[:1])

    plan = get_plan(connection, marathon_id)

    assert plan is not None and plan.overview == "New."
    assert len(plan.modules) == 1 and plan.modules[0].tracks == []
    assert connection.execute("SELECT COUNT(*) FROM track_sources").fetchone() == (0,)


def test_an_outline_for_a_missing_marathon_is_refused(
    connection: sqlite3.Connection,
) -> None:
    with pytest.raises(ValueError):
        save_outline(connection, 999, "Plan.", MODULES)


def test_tracks_for_a_missing_module_are_refused(
    connection: sqlite3.Connection,
) -> None:
    marathon_id = add_marathon(connection, BASICS)
    with pytest.raises(ValueError):
        save_module_tracks(connection, marathon_id, 1, TRACKS)


def test_only_web_links_can_be_stored(connection: sqlite3.Connection) -> None:
    marathon_id = add_marathon(connection, BASICS)
    save_outline(connection, marathon_id, "Plan.", MODULES)
    bad = [
        SavedTrack(
            "T", "K", ["S"], 30, [SavedSource("S", "javascript:alert(1)", "tool", "")]
        )
    ]
    with pytest.raises(sqlite3.IntegrityError):
        save_module_tracks(connection, marathon_id, 1, bad)


def test_deleting_a_marathon_deletes_its_plan(connection: sqlite3.Connection) -> None:
    marathon_id = add_marathon(connection, BASICS)
    save_outline(connection, marathon_id, "Plan.", MODULES)
    save_module_tracks(connection, marathon_id, 1, TRACKS)
    with connection:
        connection.execute("DELETE FROM marathons WHERE id = ?", (marathon_id,))
    for table in ("plan_modules", "plan_tracks", "track_sources"):
        assert connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone() == (0,)


def test_tracks_saved_before_steps_existed_still_load(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # A database at schema version 3, with a track that has one block of instructions.
    monkeypatch.setattr(database, "MIGRATIONS", database.MIGRATIONS[:3])
    connection = database.open_database(":memory:")
    marathon_id = add_marathon(connection, BASICS)
    with connection:
        connection.execute(
            "UPDATE marathons SET plan_overview = 'Plan.' WHERE id = ?", (marathon_id,)
        )
        module = connection.execute(
            "INSERT INTO plan_modules"
            " (marathon_id, position, title, focus, builds_on, outcome, minutes)"
            " VALUES (?, 1, 'Openings', 'Two openings.', '', 'Play both.', 180)",
            (marathon_id,),
        )
        connection.execute(
            "INSERT INTO plan_tracks (module_id, position, title, instructions, minutes)"
            " VALUES (?, 1, 'Italian Game', 'Play the first five moves.', 30)",
            (module.lastrowid,),
        )
    monkeypatch.undo()

    database.migrate(connection)

    plan = get_plan(connection, marathon_id)
    assert plan is not None
    # Its instructions become its one step, so nothing written is lost.
    assert plan.modules[0].tracks == [
        SavedTrack("Italian Game", "", ["Play the first five moves."], 30)
    ]
    connection.close()


def test_a_track_can_be_ticked_skipped_and_opened_again(
    connection: sqlite3.Connection,
) -> None:
    marathon_id = add_marathon(connection, BASICS)
    save_outline(connection, marathon_id, "Plan.", MODULES)
    save_module_tracks(connection, marathon_id, 1, TRACKS)

    for state in ("done", "skipped", "open"):
        set_track_state(connection, marathon_id, 1, 2, state)  # type: ignore[arg-type]
        plan = get_plan(connection, marathon_id)
        assert plan is not None and plan.modules[0].tracks[1].state == state
    with pytest.raises(ValueError):
        set_track_state(connection, marathon_id, 1, 9, "done")
    with pytest.raises(sqlite3.IntegrityError):
        set_track_state(connection, marathon_id, 1, 1, "finished")  # type: ignore[arg-type]


def test_writing_a_module_again_clears_its_ticks(
    connection: sqlite3.Connection,
) -> None:
    marathon_id = add_marathon(connection, BASICS)
    save_outline(connection, marathon_id, "Plan.", MODULES)
    save_module_tracks(connection, marathon_id, 1, TRACKS)
    set_track_state(connection, marathon_id, 1, 1, "done")
    save_module_tracks(connection, marathon_id, 1, TRACKS)
    plan = get_plan(connection, marathon_id)
    assert plan is not None and all(t.state == "open" for t in plan.modules[0].tracks)


def test_sources_saved_before_needs_lines_existed_have_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # A database at schema version 6, before sources had a needs line.
    monkeypatch.setattr(database, "MIGRATIONS", database.MIGRATIONS[:6])
    connection = database.open_database(":memory:")
    marathon_id = add_marathon(connection, BASICS)
    save_outline(connection, marathon_id, "Plan.", MODULES)
    with connection:
        track = connection.execute(
            "INSERT INTO plan_tracks (module_id, position, title, minutes)"
            " SELECT id, 1, 'Italian Game', 30 FROM plan_modules WHERE position = 1"
        )
        connection.execute(
            "INSERT INTO track_sources (track_id, position, title, url, kind, why)"
            " VALUES (?, 1, 'Basics', 'https://example.com/a', 'video', 'Short.')",
            (track.lastrowid,),
        )
    monkeypatch.undo()

    database.migrate(connection)

    plan = get_plan(connection, marathon_id)
    assert plan is not None
    source = plan.modules[0].tracks[0].sources[0]
    assert source.needs == ""  # unknown, not guessed
    connection.close()


def test_a_module_written_again_from_a_check_says_so_until_written_again(
    connection: sqlite3.Connection,
) -> None:
    marathon_id = add_marathon(connection, BASICS)
    save_outline(
        connection, marathon_id, "o", [SavedModule("Washes", "f", "", "o", 60)]
    )
    track = SavedTrack("Flat wash", "Load the brush.", ["Paint."], 20)
    save_module_tracks(connection, marathon_id, 1, [track], revised_from_check=3)
    plan = get_plan(connection, marathon_id)
    assert plan is not None and plan.modules[0].revised_from_check == 3
    save_module_tracks(connection, marathon_id, 1, [track])  # the learner's own rewrite
    plan = get_plan(connection, marathon_id)
    assert plan is not None and plan.modules[0].revised_from_check == 0
