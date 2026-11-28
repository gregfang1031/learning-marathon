import sqlite3

from examples import BASICS

from learning_marathon.storage.avoided import (
    add_avoided_site,
    get_avoided_sites,
    remove_avoided_site,
)
from learning_marathon.storage.marathons import add_marathon


def test_each_marathon_keeps_its_own_sites_in_order(
    connection: sqlite3.Connection,
) -> None:
    painting = add_marathon(connection, BASICS)
    other = add_marathon(connection, BASICS)
    add_avoided_site(connection, painting, "skillshare.com")
    add_avoided_site(connection, painting, "domestika.org")
    add_avoided_site(connection, painting, "skillshare.com")  # already there
    add_avoided_site(connection, other, "udemy.com")
    assert get_avoided_sites(connection, painting) == [
        "skillshare.com",
        "domestika.org",
    ]
    assert get_avoided_sites(connection, other) == ["udemy.com"]


def test_a_site_can_be_removed(connection: sqlite3.Connection) -> None:
    marathon_id = add_marathon(connection, BASICS)
    add_avoided_site(connection, marathon_id, "skillshare.com")
    add_avoided_site(connection, marathon_id, "domestika.org")
    remove_avoided_site(connection, marathon_id, "skillshare.com")
    assert get_avoided_sites(connection, marathon_id) == ["domestika.org"]


def test_deleting_a_marathon_deletes_its_sites(connection: sqlite3.Connection) -> None:
    marathon_id = add_marathon(connection, BASICS)
    add_avoided_site(connection, marathon_id, "skillshare.com")
    with connection:
        connection.execute("DELETE FROM marathons WHERE id = ?", (marathon_id,))
    assert get_avoided_sites(connection, marathon_id) == []
