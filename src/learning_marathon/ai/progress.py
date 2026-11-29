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
    """`ready`: the call started, on the channel and model named in `text`.
    `search`: the AI searched the web for `text`.
    `found`: a search result came back, with its link in `text`, its `title`, and the `query`
    of the search it answers (empty if the channel doesn't say). Searches can run at once,
    so results don't always follow their own search.
    `note`: the AI wrote `text` to say what it is doing; its words, not a checked fact.
    `opened`: the AI opened the page at `text`; `title` is the result code, such as "200"
    when it loaded or "403" when the site refused.
    `read`: the app itself read the page at `text`, after the AI's reader was refused;
    `title` is the result code, or why the app didn't read it, such as "not allowed"."""

    kind: Literal["ready", "search", "found", "note", "opened", "read"]
    text: str
    title: str = ""
    query: str = ""


type ProgressCallback = Callable[[Progress], None]


def ignore_progress(_: Progress) -> None:
    """For callers that don't need progress."""
