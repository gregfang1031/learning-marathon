"""Where each marathon stands, for its card on the home screen."""

import sqlite3
from dataclasses import dataclass
from typing import Literal

from learning_marathon.core.plan import current_module, percent_done
from learning_marathon.storage.interviews import get_interview
from learning_marathon.storage.marathons import (
    MarathonBasics,
    get_marathon,
    list_marathon_ids,
)
from learning_marathon.storage.plans import get_plan

# interview: the interview wasn't finished; building: interviewed, but no plan saved yet;
# plan: the plan exists (its later modules may still be unwritten).
Stage = Literal["interview", "building", "plan"]


@dataclass(frozen=True)
class MarathonCard:
    marathon_id: int
    title: str
    basics: MarathonBasics
    stage: Stage
    percent: int = 0
    module_now: int | None = None  # the module the learner is on, counting from 1
    module_count: int = 0


def marathon_card(
    connection: sqlite3.Connection, marathon_id: int
) -> MarathonCard | None:
    marathon = get_marathon(connection, marathon_id)
    if marathon is None:
        return None
    interview = get_interview(connection, marathon_id)
    if interview is None:
        return MarathonCard(
            marathon_id, marathon.basics.topic, marathon.basics, "interview"
        )
    plan = get_plan(connection, marathon_id)
    if plan is None:
        return MarathonCard(marathon_id, interview.title, marathon.basics, "building")
    now = current_module(plan)
    return MarathonCard(
        marathon_id,
        interview.title,
        marathon.basics,
        "plan",
        percent_done(plan),
        None if now is None else now + 1,
        len(plan.modules),
    )


def marathon_cards(connection: sqlite3.Connection) -> list[MarathonCard]:
    """Every marathon, the newest first."""
    cards = (marathon_card(connection, i) for i in list_marathon_ids(connection))
    return [card for card in cards if card is not None]
