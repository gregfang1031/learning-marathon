"""Tests that really run headless Claude Code.

They cost nothing on a Claude subscription, and they skip when Claude Code is missing or not
signed in, as in CI.
"""

from pydantic import BaseModel
from real_ai import requires_claude_code

from learning_marathon.ai.channel import AiRequest
from learning_marathon.ai.claude_code import ClaudeCodeChannel
from learning_marathon.ai.progress import Progress

pytestmark = requires_claude_code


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
    heard: list[Progress] = []
    assert ClaudeCodeChannel().run(request, heard.append).city == "Paris"
    # The start names the model the call runs on, for the AI activity tab.
    assert heard[0].kind == "ready" and heard[0].text.startswith("Claude Code (claude-")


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
