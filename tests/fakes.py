"""A fake AI channel for tests: it returns scripted replies instead of calling a model."""

from collections.abc import Iterable
from typing import Any

from pydantic import BaseModel

from learning_marathon.ai.channel import AiError, AiRequest


class ScriptedChannel:
    """Returns the given replies in order and records every request it receives.

    A reply may also be an AiError, which is raised instead, to test failures.
    """

    def __init__(self, replies: Iterable[BaseModel | AiError]) -> None:
        self.replies = list(replies)
        self.requests: list[AiRequest[Any]] = []
        self.cancelled = False

    def cancel(self) -> None:
        self.cancelled = True

    def run[ReplyT: BaseModel](self, request: AiRequest[ReplyT]) -> ReplyT:
        self.requests.append(request)
        if not self.replies:
            raise AssertionError("The fake channel ran out of scripted replies.")
        reply = self.replies.pop(0)
        if isinstance(reply, AiError):
            raise reply
        assert isinstance(reply, request.reply_type), (
            f"Scripted a {type(reply).__name__} for a request that expects "
            f"{request.reply_type.__name__}."
        )
        return reply
