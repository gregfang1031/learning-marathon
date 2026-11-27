"""Tests for the Claude Code channel with `subprocess.run` replaced, so nothing is really run."""

import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

import pytest
from pydantic import BaseModel, Field

from learning_marathon.ai import claude_code
from learning_marathon.ai.channel import (
    AiError,
    AiRequest,
    BadReplyError,
    Channel,
    ChannelUnavailableError,
    Tier,
)
from learning_marathon.ai.claude_code import OTHER_BILLING_VARIABLES, ClaudeCodeChannel

FAKE_CLAUDE = r"C:\fake\claude.exe"


class Capital(BaseModel):
    city: str


REQUEST = AiRequest(
    instructions="Answer geography questions.",
    task="What is the capital of France?",
    reply_type=Capital,
)


class FakeRun:
    """Stands in for `subprocess.Popen`: records the call and plays back a set result."""

    def __init__(
        self, stdout: str = "", returncode: int = 0, error: Exception | None = None
    ):
        self.stdout = stdout
        self.returncode = returncode
        self.error = error
        self.called = False
        self.killed = False
        self.command: list[str] = []
        self.options: dict[str, Any] = {}
        self.folder_was_empty = False
        self.instructions_sent = ""

    def __call__(self, command: list[str], **options: Any) -> "FakeRun":
        self.called = True
        self.command = command
        self.options = options
        # Read these during the call: the temporary folders are gone afterwards.
        self.folder_was_empty = os.listdir(options["cwd"]) == []
        instructions_file = Path(command[command.index("--system-prompt-file") + 1])
        self.instructions_sent = instructions_file.read_text(encoding="utf-8")
        if isinstance(self.error, FileNotFoundError):
            raise self.error
        return self

    def communicate(
        self, input: str | None = None, timeout: float | None = None
    ) -> tuple[str, str]:
        if input is not None:
            self.options["input"] = input
        if isinstance(self.error, subprocess.TimeoutExpired) and not self.killed:
            raise self.error
        return self.stdout, ""

    def kill(self) -> None:
        self.killed = True


def claude_output(**fields: Any) -> str:
    return json.dumps({"type": "result", "is_error": False, "result": "", **fields})


@pytest.fixture
def fake_run(monkeypatch: pytest.MonkeyPatch) -> FakeRun:
    fake = FakeRun(stdout=claude_output(structured_output={"city": "Paris"}))
    monkeypatch.setattr(claude_code.subprocess, "Popen", fake)
    monkeypatch.setattr(claude_code.shutil, "which", lambda name: FAKE_CLAUDE)
    return fake


def test_channel_follows_the_interface() -> None:
    channel: Channel = ClaudeCodeChannel()
    assert channel is not None


def test_reply_is_returned_as_the_requested_type(fake_run: FakeRun) -> None:
    assert ClaudeCodeChannel().run(REQUEST) == Capital(city="Paris")


def test_run_is_locked_down(fake_run: FakeRun) -> None:
    ClaudeCodeChannel().run(REQUEST)
    command = fake_run.command

    assert command[:2] == [FAKE_CLAUDE, "--print"]
    assert command[command.index("--tools") + 1] == ""
    assert "--safe-mode" in command
    assert "--no-session-persistence" in command
    assert fake_run.instructions_sent == REQUEST.instructions
    assert fake_run.folder_was_empty


def test_task_goes_in_by_stdin_and_schema_by_flag(fake_run: FakeRun) -> None:
    ClaudeCodeChannel().run(REQUEST)
    schema = json.loads(fake_run.command[fake_run.command.index("--json-schema") + 1])

    assert fake_run.options["input"] == REQUEST.task
    assert schema == Capital.model_json_schema()


@pytest.mark.parametrize(
    ("tier", "model"), [(Tier.STANDARD, "sonnet"), (Tier.STRONG, "opus")]
)
def test_tier_picks_the_model(fake_run: FakeRun, tier: Tier, model: str) -> None:
    request = AiRequest("Answer.", "Capital of France?", Capital, tier=tier)
    ClaudeCodeChannel().run(request)
    assert fake_run.command[fake_run.command.index("--model") + 1] == model


def test_other_billing_routes_are_never_passed_on(
    fake_run: FakeRun, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name in OTHER_BILLING_VARIABLES:
        monkeypatch.setenv(name, "test-value-not-real")
    ClaudeCodeChannel().run(REQUEST)
    passed_on = set(fake_run.options["env"])
    assert passed_on.isdisjoint(OTHER_BILLING_VARIABLES)
    assert "ANTHROPIC_API_KEY" in OTHER_BILLING_VARIABLES


def test_too_long_request_is_refused_before_running(fake_run: FakeRun) -> None:
    class Huge(BaseModel):
        answer: str = Field(description="x" * 40_000)

    with pytest.raises(AiError, match="too long"):
        ClaudeCodeChannel().run(AiRequest("Answer.", "Anything.", Huge))
    assert not fake_run.called


def test_error_result_raises(fake_run: FakeRun) -> None:
    fake_run.stdout = claude_output(is_error=True, result="Not logged in")
    with pytest.raises(AiError, match="Not logged in"):
        ClaudeCodeChannel().run(REQUEST)


def test_missing_structured_output_raises(fake_run: FakeRun) -> None:
    fake_run.stdout = claude_output(result="Paris")
    with pytest.raises(BadReplyError):
        ClaudeCodeChannel().run(REQUEST)


def test_reply_of_the_wrong_shape_raises(fake_run: FakeRun) -> None:
    fake_run.stdout = claude_output(structured_output={"town": "Paris"})
    with pytest.raises(BadReplyError):
        ClaudeCodeChannel().run(REQUEST)


def test_output_that_is_not_json_raises(fake_run: FakeRun) -> None:
    fake_run.stdout = "something went wrong"
    fake_run.returncode = 1
    with pytest.raises(AiError, match="something went wrong"):
        ClaudeCodeChannel().run(REQUEST)


def test_claude_code_not_on_path_raises_unavailable(
    fake_run: FakeRun, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(claude_code.shutil, "which", lambda name: None)
    with pytest.raises(ChannelUnavailableError, match="not installed"):
        ClaudeCodeChannel().run(REQUEST)
    assert not fake_run.called


@pytest.mark.parametrize("script", [r"C:\npm\claude.cmd", r"C:\npm\claude.BAT"])
def test_batch_file_install_is_refused(
    fake_run: FakeRun, monkeypatch: pytest.MonkeyPatch, script: str
) -> None:
    monkeypatch.setattr(claude_code.shutil, "which", lambda name: script)
    with pytest.raises(ChannelUnavailableError, match="native installer"):
        ClaudeCodeChannel().run(REQUEST)
    assert not fake_run.called


def test_program_that_fails_to_start_raises_unavailable(fake_run: FakeRun) -> None:
    fake_run.error = FileNotFoundError("file vanished")
    with pytest.raises(ChannelUnavailableError, match="could not start"):
        ClaudeCodeChannel().run(REQUEST)


def test_timeout_raises_and_stops_the_process(fake_run: FakeRun) -> None:
    fake_run.error = subprocess.TimeoutExpired("claude", 1)
    with pytest.raises(AiError, match="did not answer"):
        ClaudeCodeChannel().run(REQUEST)
    assert fake_run.killed


def test_a_cancelled_channel_refuses_new_calls(fake_run: FakeRun) -> None:
    channel = ClaudeCodeChannel()
    channel.cancel()
    with pytest.raises(AiError, match="cancelled"):
        channel.run(REQUEST)
    assert not fake_run.called


def test_cancel_stops_a_running_call(monkeypatch: pytest.MonkeyPatch) -> None:
    # A real, slow process stands in for Claude Code, so this needs no sign-in.
    monkeypatch.setattr(claude_code.shutil, "which", lambda name: sys.executable)
    slow = [sys.executable, "-c", "import time; time.sleep(30)"]
    monkeypatch.setattr(claude_code, "build_command", lambda *args: slow)
    channel = ClaudeCodeChannel()
    errors: list[Exception] = []

    def call() -> None:
        try:
            channel.run(REQUEST)
        except AiError as error:
            errors.append(error)

    thread = threading.Thread(target=call)
    started = time.monotonic()
    thread.start()
    while channel.process is None and time.monotonic() - started < 5:
        time.sleep(0.05)
    channel.cancel()
    thread.join(timeout=10)

    assert not thread.is_alive()
    assert time.monotonic() - started < 10  # far less than the 30 s the process wanted
    assert len(errors) == 1 and "cancelled" in str(errors[0])


def test_temporary_folders_are_removed(fake_run: FakeRun) -> None:
    ClaudeCodeChannel().run(REQUEST)
    instructions_file = fake_run.command[
        fake_run.command.index("--system-prompt-file") + 1
    ]
    assert not Path(fake_run.options["cwd"]).exists()
    assert not Path(instructions_file).parent.exists()
