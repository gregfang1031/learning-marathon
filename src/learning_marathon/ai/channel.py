"""The one interface every AI channel follows."""

import base64
from dataclasses import dataclass
from enum import Enum
from typing import Any, Literal, Protocol

from pydantic import BaseModel

from learning_marathon.ai.progress import ProgressCallback, ignore_progress


class Tier(Enum):
    """How capable a model a task needs; each channel maps a tier to one of its models."""

    STANDARD = "standard"
    STRONG = "strong"


# A file the model looks at itself, sent inside the message: a photo or a PDF. Text files
# are pasted into the task as text instead, so every channel can read them.
FileKind = Literal["photo", "pdf"]


@dataclass(frozen=True)
class Attachment:
    kind: FileKind
    media_type: str  # such as "image/png" or "application/pdf"
    data: bytes
    name: str  # the file's own name, for the learner's eyes only


def file_block(file: Attachment) -> dict[str, Any]:
    """A file as an Anthropic content block, which Claude Code and the API both take."""
    return {
        "type": "image" if file.kind == "photo" else "document",
        "source": {
            "type": "base64",
            "media_type": file.media_type,
            "data": base64.b64encode(file.data).decode("ascii"),
        },
    }


@dataclass(frozen=True)
class AiRequest[ReplyT: BaseModel]:
    """One piece of AI work, and the shape its reply must have.

    `instructions` say how to behave (the system prompt); `task` is the work itself.
    """

    instructions: str
    task: str
    reply_type: type[ReplyT]
    tier: Tier = Tier.STANDARD
    web_search: bool = False  # allow web search, and nothing else
    # Also let the AI open pages it names: checks (ADR-0006) and module writes (ADR-0013).
    open_pages: bool = False
    # Photos and PDFs sent with the task; only chat messages carry them.
    attachments: tuple[Attachment, ...] = ()


class Channel(Protocol):
    # The kinds of file this channel can send its model.
    @property
    def reads(self) -> frozenset[FileKind]: ...

    def run[ReplyT: BaseModel](
        self,
        request: AiRequest[ReplyT],
        on_progress: ProgressCallback = ignore_progress,
    ) -> ReplyT:
        """Send the request to a model and return its reply, checked against `reply_type`.

        `on_progress` hears what the call does while it runs, on the thread that runs it.
        """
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
