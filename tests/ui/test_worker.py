import threading

from fakes import ScriptedChannel, WithProgress
from pydantic import BaseModel
from pytestqt.qtbot import QtBot

from learning_marathon.ai.channel import AiError, AiRequest, BadReplyError
from learning_marathon.ai.progress import Progress, ProgressCallback
from learning_marathon.ui.worker import Job, ask, run_in_background


class Capital(BaseModel):
    city: str


REQUEST = AiRequest("Answer.", "Capital of France?", Capital)


def run_and_collect(
    qtbot: QtBot, job: Job
) -> tuple[list[object], list[str], list[Progress]]:
    results: list[object] = []
    failures: list[str] = []
    heard: list[Progress] = []
    worker = run_in_background(job, results.append, failures.append, heard.append)
    qtbot.waitUntil(lambda: bool(results or failures))
    assert worker is not None
    return results, failures, heard


def test_the_reply_comes_back(qtbot: QtBot) -> None:
    channel = ScriptedChannel([Capital(city="Paris")])
    results, failures, _ = run_and_collect(qtbot, ask(channel, REQUEST))
    assert results == [Capital(city="Paris")]
    assert failures == []


def test_an_ai_error_comes_back_as_a_message(qtbot: QtBot) -> None:
    channel = ScriptedChannel([AiError("Not logged in")])
    results, failures, _ = run_and_collect(qtbot, ask(channel, REQUEST))
    assert results == []
    assert failures == ["Not logged in"]


def test_an_unexpected_error_still_reaches_the_screen(qtbot: QtBot) -> None:
    def broken(on_progress: ProgressCallback) -> object:
        raise KeyError("oops")

    results, failures, _ = run_and_collect(qtbot, broken)
    assert results == []
    assert failures == ["Something went wrong: KeyError('oops')"]  # the kind of bug too


def test_progress_reaches_the_window_on_its_own_thread(qtbot: QtBot) -> None:
    search = Progress("search", "capital of France")
    channel = ScriptedChannel([WithProgress(Capital(city="Paris"), [search])])
    threads: list[threading.Thread] = []
    heard: list[Progress] = []

    def on_progress(progress: Progress) -> None:
        threads.append(threading.current_thread())
        heard.append(progress)

    results: list[object] = []
    failures: list[str] = []
    # Kept while it runs, as the window does, so its signals aren't garbage-collected.
    worker = run_in_background(
        ask(channel, REQUEST), results.append, failures.append, on_progress
    )
    qtbot.waitUntil(lambda: bool(results or failures))
    assert worker is not None
    assert failures == []

    assert heard == [search]
    assert threads == [threading.main_thread()]  # where widgets can be changed safely


def test_a_reply_in_the_wrong_shape_gets_one_more_try(qtbot: QtBot) -> None:
    channel = ScriptedChannel([BadReplyError("no shape"), Capital(city="Paris")])
    results, failures, _ = run_and_collect(qtbot, ask(channel, REQUEST))
    assert results == [Capital(city="Paris")]
    assert failures == []
    assert len(channel.requests) == 2
