"""Saving and loading the sites one marathon leaves out of its links."""

import sqlite3


def get_avoided_sites(connection: sqlite3.Connection, marathon_id: int) -> list[str]:
    """The marathon's sites, in the order they were added."""
    return [
        site
        for (site,) in connection.execute(
            "SELECT site FROM avoided_sites WHERE marathon_id = ? ORDER BY id",
            (marathon_id,),
        )
    ]


def add_avoided_site(
    connection: sqlite3.Connection, marathon_id: int, site: str
) -> None:
    """Add the site; one already on the list stays where it is."""
    with connection:
        connection.execute(
            "INSERT OR IGNORE INTO avoided_sites (marathon_id, site) VALUES (?, ?)",
            (marathon_id, site),
        )


def remove_avoided_site(
    connection: sqlite3.Connection, marathon_id: int, site: str
) -> None:
    with connection:
        connection.execute(
            "DELETE FROM avoided_sites WHERE marathon_id = ? AND site = ?",
            (marathon_id, site),
        )
