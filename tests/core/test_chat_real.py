"""The chat on a real model (headless Claude Code); skipped when it isn't signed in."""

import re
from pathlib import Path

from examples import BASICS
from PySide6.QtGui import QColor, QImage
from real_ai import requires_claude_code

from learning_marathon.ai.claude_code import ClaudeCodeChannel
from learning_marathon.ai.progress import Progress
from learning_marathon.core.chat import (
    Memory,
    answer,
    describe_memory,
    fold_summary,
    load_file,
)
from learning_marathon.core.plan import Personal
from learning_marathon.storage.chats import About, ChatMessage
from learning_marathon.storage.plans import SavedModule, SavedPlan, SavedTrack

pytestmark = requires_claude_code

PLAN = SavedPlan(
    "From flat washes to a lake.",
    [
        SavedModule(
            "Kit and washes",
            "A small kit and flat washes.",
            "",
            "Paint six even rectangles in one color.",
            150,
            [
                SavedTrack(
                    "Flat wash",
                    "Load the brush fully and keep a bead of paint moving down.",
                    ["Tape the paper.", "Paint five rectangles."],
                    20,
                    state="done",
                ),
            ],
        ),
    ],
)


def test_a_real_reply_answers_from_the_stored_memory_with_only_found_links() -> None:
    memory = describe_memory(
        Memory(BASICS, None, PLAN, []), About(1, 1, "Flat wash"), ""
    )
    found: list[str] = []

    def heard(progress: Progress) -> None:
        if progress.kind == "found":
            found.append(progress.text.rstrip("/"))

    reply = answer(
        ClaudeCodeChannel(),
        memory,
        [],
        "What does the module I'm on want me to make by the end? One sentence.",
        heard,
    )
    assert "rectangle" in reply.text.lower()
    assert reply.title
    for link in re.findall(r"\]\((https?://[^)\s]+)\)", reply.text):
        assert link.rstrip("/") in found


def test_a_real_summary_keeps_what_matters() -> None:
    summary = fold_summary(
        ClaudeCodeChannel(),
        "",
        [
            ChatMessage("learner", "My washes get hard edges at the bottom."),
            ChatMessage("ai", "Tilt the board and pick up the bead with a damp brush."),
        ],
    )
    assert "edge" in summary.lower()


def test_a_real_reply_looks_at_an_attached_photo(qapp: object, tmp_path: Path) -> None:
    image = QImage(64, 64, QImage.Format.Format_RGB32)
    image.fill(QColor("red"))
    path = tmp_path / "swatch.png"
    image.save(str(path))
    channel = ClaudeCodeChannel()
    reply = answer(
        channel,
        describe_memory(Memory(BASICS, None, PLAN, []), About(), ""),
        [],
        "What colour is my swatch in the attached photo? One word.",
        files=[load_file(path, channel.reads)],
    )
    assert "red" in reply.text.lower()


def test_a_real_reply_uses_what_the_learner_wrote_about_themselves() -> None:
    personal = Personal("I always paint on A5 paper, in a small sketchbook.", "")
    reply = answer(
        ClaudeCodeChannel(),
        describe_memory(Memory(BASICS, None, PLAN, [], personal), About(), ""),
        [],
        "What paper size do I usually paint on? Answer in a few words.",
    )
    assert "a5" in reply.text.lower()
