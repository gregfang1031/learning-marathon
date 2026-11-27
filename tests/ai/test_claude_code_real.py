"""Tests that really run headless Claude Code.

They cost nothing on a Claude subscription, and they skip when Claude Code is missing or not
signed in, as in CI.
"""

import json
import subprocess

import pytest
from pydantic import BaseModel

from learning_marathon.ai.channel import AiRequest, ChannelUnavailableError
from learning_marathon.ai.claude_code import ClaudeCodeChannel, find_claude


def claude_code_signed_in() -> bool:
    try:
        executable = find_claude()
        status = subprocess.run(
            [executable, "auth", "status", "--json"],
            capture_output=True,
            check=False,
            text=True,
            encoding="utf-8",
            timeout=60,
        )
        return json.loads(status.stdout).get("loggedIn") is True
    except (ChannelUnavailableError, subprocess.SubprocessError, json.JSONDecodeError):
        return False
    except AttributeError:  # the status output was JSON, but not an object
        return False


pytestmark = pytest.mark.skipif(
    not claude_code_signed_in(), reason="Claude Code is not installed or not signed in"
)


class Capital(BaseModel):
    city: str


class ToolList(BaseModel):
    tool_names: list[str]


def test_real_run_returns_a_structured_reply() -> None:
    request = AiRequest(
        instructions="Answer geography questions with the city name only.",
        task="What is the capital of France?",
        reply_type=Capital,
    )
    assert ClaudeCodeChannel().run(request).city == "Paris"


def test_real_run_has_no_tools_but_structured_output() -> None:
    # Claude Code tells the model which tools it may call. With tools left on, the list
    # includes Read, Bash, Edit and others (checked by hand with `--tools default`).
    # StructuredOutput is how Claude Code returns the reply shape, so it is always there.
    request = AiRequest(
        instructions=(
            "List the exact names of every tool you are able to call in this conversation. "
            "If you have none, return an empty list."
        ),
        task="Which tools can you call?",
        reply_type=ToolList,
    )
    tools = ClaudeCodeChannel().run(request).tool_names
    assert set(tools) <= {"StructuredOutput"}
