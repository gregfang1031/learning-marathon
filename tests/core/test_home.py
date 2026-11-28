import sqlite3
from collections.abc import Iterator

import pytest
from examples import BASICS

from learning_marathon.core.home import marathon_card, marathon_cards
from learning_marathon.storage.database import open_database
from learning_marathon.storage.interviews import SavedInterview, save_interview
from learning_marathon.storage.marathons import add_marathon
from learning_marathon.storage.plans import (
    SavedModule,
    SavedTrack,
    save_module_tracks,
    save_outline,
    set_track_state,
)


@pytest.fixture
def connection() -> Iterator[sqlite3.Connection]:
    connection = open_database(":memory:")
    yield connection
    connection.close()


def test_a_card_says_where_each_marathon_stands(connection: sqlite3.Connection) -> None:
    first = add_marathon(connection, BASICS)
    second = add_marathon(connection, BASICS)
    save_interview(connection, second, SavedInterview("A watercolor lake", [], []))
    modules = [
        SavedModule("One", "F", "", "O", 60),
        SavedModule("Two", "F", "", "O", 60),
    ]
    save_outline(connection, second, "Plan.", modules)
    save_module_tracks(
        connection,
        second,
        1,
        [SavedTrack("T", "K", ["S"], 30), SavedTrack("U", "K", ["S"], 30)],
    )
    set_track_state(connection, second, 1, 1, "done")

    unfinished = marathon_card(connection, first)
    planned = marathon_card(connection, second)

    assert unfinished is not None and unfinished.stage == "interview"
    assert unfinished.title == BASICS.topic  # no interview, so no AI title yet
    assert planned is not None and planned.stage == "plan"
    assert (
        planned.title,
        planned.percent,
        planned.module_now,
        planned.module_count,
    ) == (
        "A watercolor lake",
        25,
        1,
        2,
    )
    assert [c.marathon_id for c in marathon_cards(connection)] == [second, first]


def test_an_interviewed_marathon_without_a_plan_is_still_building(
    connection: sqlite3.Connection,
) -> None:
    marathon_id = add_marathon(connection, BASICS)
    save_interview(connection, marathon_id, SavedInterview("A watercolor lake", [], []))
    card = marathon_card(connection, marathon_id)
    assert card is not None and card.stage == "building"
    assert marathon_card(connection, 999) is None
