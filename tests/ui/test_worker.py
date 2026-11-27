from fakes import ScriptedChannel
from pydantic import BaseModel
from pytestqt.qtbot import QtBot

from learning_marathon.ai.channel import AiError, AiRequest
from learning_marathon.ui.worker import run_in_background


class Capital(BaseModel):
    city: str


REQUEST = AiRequest("Answer.", "Capital of France?", Capital)


class Broken:
    """A channel with a bug in it."""

    def run(self, request: AiRequest[Capital], on_progress: object = None) -> Capital:
        raise KeyError("oops")

    def cancel(self) -> None:
        pass


def run_and_collect(qtbot: QtBot, channel: object) -> tuple[list[object], list[str]]:
    results: list[object] = []
    failures: list[str] = []
    worker = run_in_background(channel, REQUEST, results.append, failures.append)  # type: ignore[arg-type]
    qtbot.waitUntil(lambda: bool(results or failures))
    assert worker is not None
    return results, failures


def test_the_reply_comes_back(qtbot: QtBot) -> None:
    results, failures = run_and_collect(qtbot, ScriptedChannel([Capital(city="Paris")]))
    assert results == [Capital(city="Paris")]
    assert failures == []


def test_an_ai_error_comes_back_as_a_message(qtbot: QtBot) -> None:
    results, failures = run_and_collect(
        qtbot, ScriptedChannel([AiError("Not logged in")])
    )
    assert results == []
    assert failures == ["Not logged in"]


def test_an_unexpected_error_still_reaches_the_screen(qtbot: QtBot) -> None:
    results, failures = run_and_collect(qtbot, Broken())
    assert results == []
    assert failures == ["Something went wrong: 'oops'"]
