"""Saving and loading checks: a badge and its findings for each checked track, and the
learnability check of a module. Both are cleared when the module is written again."""

import sqlite3
from dataclasses import dataclass, field
from typing import Literal

# verified: a page the AI opened shows it; unverified: it couldn't be confirmed either way;
# problem: a page shows it is wrong, or the learner can't use the link.
Outcome = Literal["verified", "unverified", "problem"]
FindingAbout = Literal["knowledge", "link"]


@dataclass(frozen=True)
class CheckFinding:
    about: FindingAbout
    outcome: Outcome
    note: str
    url: str = ""  # the link a link finding is about


@dataclass(frozen=True)
class TrackCheck:
    """A track's badge, which is its worst finding, and the findings under it."""

    outcome: Outcome
    findings: list[CheckFinding] = field(default_factory=list)


@dataclass(frozen=True)
class ModuleCheck:
    """Whether the module is learnable for this learner, and the gaps that stop them."""

    outcome: Outcome
    note: str
    gaps: list[str] = field(default_factory=list)


def module_id(connection: sqlite3.Connection, marathon_id: int, position: int) -> int:
    row = connection.execute(
        "SELECT id FROM plan_modules WHERE marathon_id = ? AND position = ?",
        (marathon_id, position),
    ).fetchone()
    if row is None:
        raise ValueError(f"The plan has no module {position}.")
    return row[0]


def track_ids(connection: sqlite3.Connection, module: int) -> list[int]:
    return [
        track_id
        for (track_id,) in connection.execute(
            "SELECT id FROM plan_tracks WHERE module_id = ? ORDER BY position",
            (module,),
        )
    ]


def save_track_checks(
    connection: sqlite3.Connection,
    marathon_id: int,
    module_position: int,
    checks: dict[int, TrackCheck],
) -> None:
    """Save the checks of some of a module's tracks, by track position, replacing any
    earlier check of those tracks."""
    with connection:
        tracks = track_ids(
            connection, module_id(connection, marathon_id, module_position)
        )
        for position, check in checks.items():
            if not 1 <= position <= len(tracks):
                raise ValueError(f"Module {module_position} has no track {position}.")
            track = tracks[position - 1]
            connection.execute("DELETE FROM track_checks WHERE track_id = ?", (track,))
            connection.execute(
                "INSERT INTO track_checks (track_id, outcome) VALUES (?, ?)",
                (track, check.outcome),
            )
            connection.executemany(
                "INSERT INTO check_findings (track_id, position, about, url, outcome, note)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                [
                    (track, n, f.about, f.url, f.outcome, f.note)
                    for n, f in enumerate(check.findings, start=1)
                ],
            )


def save_module_check(
    connection: sqlite3.Connection,
    marathon_id: int,
    module_position: int,
    check: ModuleCheck,
) -> None:
    with connection:
        module = module_id(connection, marathon_id, module_position)
        connection.execute("DELETE FROM module_checks WHERE module_id = ?", (module,))
        connection.execute(
            "INSERT INTO module_checks (module_id, outcome, note) VALUES (?, ?, ?)",
            (module, check.outcome, check.note),
        )
        connection.executemany(
            "INSERT INTO module_gaps (module_id, position, text) VALUES (?, ?, ?)",
            [(module, n, gap) for n, gap in enumerate(check.gaps, start=1)],
        )


def get_track_check(connection: sqlite3.Connection, track_id: int) -> TrackCheck | None:
    row = connection.execute(
        "SELECT outcome FROM track_checks WHERE track_id = ?", (track_id,)
    ).fetchone()
    if row is None:
        return None
    findings = [
        CheckFinding(about, outcome, note, url)
        for about, outcome, note, url in connection.execute(
            "SELECT about, outcome, note, url FROM check_findings"
            " WHERE track_id = ? ORDER BY position",
            (track_id,),
        )
    ]
    return TrackCheck(row[0], findings)


def get_module_check(connection: sqlite3.Connection, module: int) -> ModuleCheck | None:
    row = connection.execute(
        "SELECT outcome, note FROM module_checks WHERE module_id = ?", (module,)
    ).fetchone()
    if row is None:
        return None
    gaps = [
        text
        for (text,) in connection.execute(
            "SELECT text FROM module_gaps WHERE module_id = ? ORDER BY position",
            (module,),
        )
    ]
    return ModuleCheck(row[0], row[1], gaps)


def clear_module_check(connection: sqlite3.Connection, module: int) -> None:
    """Called when a module is written again; its tracks' checks go with its tracks."""
    connection.execute("DELETE FROM module_checks WHERE module_id = ?", (module,))
