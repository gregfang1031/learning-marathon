"""A fake AI channel for tests: it returns scripted replies instead of calling a model."""

from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel

from learning_marathon.ai.channel import AiError, AiRequest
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
