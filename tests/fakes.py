"""A fake AI channel for tests: it returns scripted replies instead of calling a model."""

import threading
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel

from learning_marathon.ai.channel import AiError, AiRequest, FileKind
from learning_marathon.ai.progress import Progress, ProgressCallback, ignore_progress


@dataclass
class WithProgress:
    """A scripted reply that reports these progress events first, as a streaming call would."""

    reply: BaseModel | AiError
    progress: list[Progress] = field(default_factory=list)


class ScriptedChannel:
    """Returns the given replies in order and records every request it receives.

    A reply may also be an AiError, which is raised instead, to test failures.
    """

    reads: frozenset[FileKind] = frozenset({"photo", "pdf"})

    def __init__(self, replies: Iterable[BaseModel | AiError | WithProgress]) -> None:
        self.replies = list(replies)
        self.requests: list[AiRequest[Any]] = []
        self.cancelled = False

    def cancel(self) -> None:
        self.cancelled = True

    def run[ReplyT: BaseModel](
        self,
        request: AiRequest[ReplyT],
        on_progress: ProgressCallback = ignore_progress,
    ) -> ReplyT:
        self.requests.append(request)
        if not self.replies:
            raise AssertionError("The fake channel ran out of scripted replies.")
        scripted = self.replies.pop(0)
        if isinstance(scripted, WithProgress):
            for event in scripted.progress:
                on_progress(event)
            scripted = scripted.reply
        if isinstance(scripted, AiError):
            raise scripted
        assert isinstance(scripted, request.reply_type), (
            f"Scripted a {type(scripted).__name__} for a request that expects "
            f"{request.reply_type.__name__}."
        )
        return scripted


class HeldChannel(ScriptedChannel):
    """A scripted channel whose calls wait until `release()`, so a test can move around the
    app while an AI call is still running."""

    def __init__(self, replies: Iterable[BaseModel | AiError | WithProgress]) -> None:
        super().__init__(replies)
        self.released = threading.Event()

    def release(self) -> None:
        self.released.set()

    def cancel(self) -> None:
        super().cancel()
        self.released.set()  # closing the window must never leave a call waiting

    def run[ReplyT: BaseModel](
        self,
        request: AiRequest[ReplyT],
        on_progress: ProgressCallback = ignore_progress,
    ) -> ReplyT:
        if not self.released.wait(timeout=10):
            raise AiError("The held call was never released.")
        if self.cancelled:
            raise AiError("Cancelled.")
        return super().run(request, on_progress)
