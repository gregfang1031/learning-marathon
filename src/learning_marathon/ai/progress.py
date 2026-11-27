"""What an AI call is doing while it runs, in one shape every channel can report.

Each channel streams its work in its own format. Its adapter turns that into these events, so a
screen can show live progress for any channel, and the app can check cited links against what
was really found. A channel that can't stream simply sends none.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class Progress:
    """`search`: the AI searched the web for `text`.
    `found`: a search result came back, with its link in `text` and its `title`."""

    kind: Literal["search", "found"]
    text: str
    title: str = ""


type ProgressCallback = Callable[[Progress], None]


def ignore_progress(_: Progress) -> None:
    """For callers that don't need progress."""
