"""The one interface every AI channel follows."""

from dataclasses import dataclass
from enum import Enum
from typing import Protocol

from pydantic import BaseModel


class Tier(Enum):
    """How capable a model a task needs; each channel maps a tier to one of its models."""

    STANDARD = "standard"
    STRONG = "strong"


@dataclass(frozen=True)
class AiRequest[ReplyT: BaseModel]:
    """One piece of AI work, and the shape its reply must have.

    `instructions` say how to behave (the system prompt); `task` is the work itself.
    """

    instructions: str
    task: str
    reply_type: type[ReplyT]
    tier: Tier = Tier.STANDARD


class Channel(Protocol):
    def run[ReplyT: BaseModel](self, request: AiRequest[ReplyT]) -> ReplyT:
        """Send the request to a model and return its reply, checked against `reply_type`."""
        ...

    def cancel(self) -> None:
        """Stop the call that is running, if any, and refuse new ones. Used when the app
        closes, so no AI work keeps running on the user's account after the window is gone."""
        ...


class AiError(Exception):
    """The AI work could not be done."""


class ChannelUnavailableError(AiError):
    """The channel can't be used at all, for example because it isn't installed."""


class BadReplyError(AiError):
    """The model answered, but not in the shape the request asked for."""
