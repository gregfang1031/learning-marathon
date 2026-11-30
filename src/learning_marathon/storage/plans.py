"""Saving and loading a marathon's plan: the outline of every module, and the tracks and
sources of the modules written in full so far."""

import sqlite3
from dataclasses import dataclass, field
from typing import Literal

from learning_marathon.storage.checks import (
    ModuleCheck,
    TrackCheck,
    clear_module_check,
    get_module_check,
    get_track_check,
)

# A track starts open; the learner ticks it done or skips it.
TrackState = Literal["open", "done", "skipped"]


@dataclass(frozen=True)
class SavedSource:
    title: str
    url: str
    kind: str
    why: str
    # What it costs and takes beyond a web browser, in the AI's words; "" if not recorded.
    needs: str = ""


@dataclass(frozen=True)
class SavedTrack:
    title: str
    knowledge: str
    steps: list[str]
    minutes: int
    sources: list[SavedSource] = field(default_factory=list)
    state: TrackState = "open"
    check: TrackCheck | None = None  # None until the track is checked


@dataclass(frozen=True)
class SavedModule:
    title: str
    focus: str
    builds_on: str
    outcome: str
    minutes: int
    tracks: list[SavedTrack] = field(
        default_factory=list
    )  # empty until written in full
    # Links the AI cited that no search in its call returned, so they were left out.
    dropped_sources: int = 0
    # The module's searches ran, but the app couldn't read their results.
    results_unreadable: bool = False
    check: ModuleCheck | None = None  # its learnability check, None until checked
    # Written again from this many findings of the check while writing, and not checked
    # since; 0 when it wasn't (ADR-0011).
    revised_from_check: int = 0


@dataclass(frozen=True)
class SavedPlan:
    overview: str
    modules: list[SavedModule]


def save_outline(
    connection: sqlite3.Connection,
    marathon_id: int,
    overview: str,
    modules: list[SavedModule],
) -> None:
    """Save a new outline, replacing any earlier plan for this marathon (tracks included)."""
    with connection:
        updated = connection.execute(
            "UPDATE marathons SET plan_overview = ? WHERE id = ?",
            (overview, marathon_id),
        )
        if updated.rowcount == 0:
            raise ValueError(f"There is no marathon {marathon_id}.")
        connection.execute(
            "DELETE FROM plan_modules WHERE marathon_id = ?", (marathon_id,)
        )
        connection.executemany(
            "INSERT INTO plan_modules"
            " (marathon_id, position, title, focus, builds_on, outcome, minutes)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            [
                (
                    marathon_id,
                    position,
                    module.title,
                    module.focus,
                    module.builds_on,
                    module.outcome,
                    module.minutes,
                )
                for position, module in enumerate(modules, start=1)
            ],
        )


def save_module_tracks(
    connection: sqlite3.Connection,
    marathon_id: int,
    position: int,
    tracks: list[SavedTrack],
    dropped_sources: int = 0,
    results_unreadable: bool = False,
    revised_from_check: int = 0,
) -> None:
    """Save one module's tracks and sources, replacing any it had."""
    with connection:
        row = connection.execute(
            "SELECT id FROM plan_modules WHERE marathon_id = ? AND position = ?",
            (marathon_id, position),
        ).fetchone()
        if row is None:
            raise ValueError(f"Marathon {marathon_id} has no module {position}.")
        module_id = row[0]
        connection.execute(
            "UPDATE plan_modules SET dropped_sources = ?, results_unreadable = ?,"
            " revised_from_check = ? WHERE id = ?",
            (dropped_sources, int(results_unreadable), revised_from_check, module_id),
        )
        # Written again, the module loses its checks: they judged the old text.
        clear_module_check(connection, module_id)
        connection.execute("DELETE FROM plan_tracks WHERE module_id = ?", (module_id,))
        for track_position, track in enumerate(tracks, start=1):
            cursor = connection.execute(
                "INSERT INTO plan_tracks"
                " (module_id, position, title, knowledge, minutes, state)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (
                    module_id,
                    track_position,
                    track.title,
                    track.knowledge,
                    track.minutes,
                    track.state,
                ),
            )
            track_id = cursor.lastrowid
            connection.executemany(
                "INSERT INTO track_steps (track_id, position, text) VALUES (?, ?, ?)",
                [
                    (track_id, step_position, step)
                    for step_position, step in enumerate(track.steps, start=1)
                ],
            )
            connection.executemany(
                "INSERT INTO track_sources"
                " (track_id, position, title, url, kind, why, needs)"
                " VALUES (?, ?, ?, ?, ?, ?, ?)",
                [
                    (track_id, source_position, s.title, s.url, s.kind, s.why, s.needs)
                    for source_position, s in enumerate(track.sources, start=1)
                ],
            )


def get_plan(connection: sqlite3.Connection, marathon_id: int) -> SavedPlan | None:
    """Load a marathon's plan, or None if it has none yet."""
    row = connection.execute(
        "SELECT plan_overview FROM marathons WHERE id = ?", (marathon_id,)
    ).fetchone()
    if row is None or row[0] is None:
        return None
    modules = []
    for (
        module_id,
        title,
        focus,
        builds_on,
        outcome,
        minutes,
        dropped,
        unreadable,
        revised,
    ) in connection.execute(
        "SELECT id, title, focus, builds_on, outcome, minutes, dropped_sources,"
        " results_unreadable, revised_from_check FROM plan_modules"
        " WHERE marathon_id = ? ORDER BY position",
        (marathon_id,),
    ).fetchall():
        tracks = []
        for (
            track_id,
            track_title,
            knowledge,
            track_minutes,
            state,
        ) in connection.execute(
            "SELECT id, title, knowledge, minutes, state FROM plan_tracks"
            " WHERE module_id = ? ORDER BY position",
            (module_id,),
        ).fetchall():
            steps = [
                text
                for (text,) in connection.execute(
                    "SELECT text FROM track_steps WHERE track_id = ? ORDER BY position",
                    (track_id,),
                )
            ]
            sources = [
                SavedSource(*values)
                for values in connection.execute(
                    "SELECT title, url, kind, why, needs FROM track_sources"
                    " WHERE track_id = ? ORDER BY position",
                    (track_id,),
                )
            ]
            tracks.append(
                SavedTrack(
                    track_title,
                    knowledge,
                    steps,
                    track_minutes,
                    sources,
                    state,
                    get_track_check(connection, track_id),
                )
            )
        modules.append(
            SavedModule(
                title,
                focus,
                builds_on,
                outcome,
                minutes,
                tracks,
                dropped,
                bool(unreadable),
                get_module_check(connection, module_id),
                revised,
            )
        )
    return SavedPlan(overview=row[0], modules=modules)


def set_track_state(
    connection: sqlite3.Connection,
    marathon_id: int,
    module_position: int,
    track_position: int,
    state: TrackState,
) -> None:
    """Tick a track off, skip it, or open it again."""
    with connection:
        updated = connection.execute(
            "UPDATE plan_tracks SET state = ? WHERE position = ? AND module_id ="
            " (SELECT id FROM plan_modules WHERE marathon_id = ? AND position = ?)",
            (state, track_position, marathon_id, module_position),
        )
        if updated.rowcount == 0:
            raise ValueError(
                f"Marathon {marathon_id} has no track {track_position} in module "
                f"{module_position}."
            )
