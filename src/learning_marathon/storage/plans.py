"""Saving and loading a marathon's plan: the outline of every module, and the tracks and
sources of the modules written in full so far."""

import sqlite3
from dataclasses import dataclass, field


@dataclass(frozen=True)
class SavedSource:
    title: str
    url: str
    kind: str
    why: str


@dataclass(frozen=True)
class SavedTrack:
    title: str
    instructions: str
    minutes: int
    sources: list[SavedSource] = field(default_factory=list)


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
        connection.execute("DELETE FROM plan_tracks WHERE module_id = ?", (module_id,))
        for track_position, track in enumerate(tracks, start=1):
            cursor = connection.execute(
                "INSERT INTO plan_tracks (module_id, position, title, instructions, minutes)"
                " VALUES (?, ?, ?, ?, ?)",
                (
                    module_id,
                    track_position,
                    track.title,
                    track.instructions,
                    track.minutes,
                ),
            )
            connection.executemany(
                "INSERT INTO track_sources (track_id, position, title, url, kind, why)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                [
                    (cursor.lastrowid, source_position, s.title, s.url, s.kind, s.why)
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
    for module_id, title, focus, builds_on, outcome, minutes in connection.execute(
        "SELECT id, title, focus, builds_on, outcome, minutes FROM plan_modules"
        " WHERE marathon_id = ? ORDER BY position",
        (marathon_id,),
    ).fetchall():
        tracks = []
        for track_id, track_title, instructions, track_minutes in connection.execute(
            "SELECT id, title, instructions, minutes FROM plan_tracks"
            " WHERE module_id = ? ORDER BY position",
            (module_id,),
        ).fetchall():
            sources = [
                SavedSource(*values)
                for values in connection.execute(
                    "SELECT title, url, kind, why FROM track_sources"
                    " WHERE track_id = ? ORDER BY position",
                    (track_id,),
                )
            ]
            tracks.append(SavedTrack(track_title, instructions, track_minutes, sources))
        modules.append(SavedModule(title, focus, builds_on, outcome, minutes, tracks))
    return SavedPlan(overview=row[0], modules=modules)
