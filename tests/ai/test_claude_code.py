"""Tests for the Claude Code channel with `subprocess.Popen` replaced, so nothing is really run."""

import base64
import io
import json
import os
import sys
import threading
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from pydantic import BaseModel, Field

from learning_marathon.ai import claude_code
from learning_marathon.ai.channel import (
    AiError,
    AiRequest,
    Attachment,
    BadReplyError,
    Channel,
    ChannelUnavailableError,
    Tier,
)
from learning_marathon.ai.claude_code import (
    OTHER_BILLING_VARIABLES,
    ClaudeCodeChannel,
    progress_from_event,
)
from learning_marathon.ai.progress import Progress

FAKE_CLAUDE = r"C:\fake\claude.exe"


class Capital(BaseModel):
    city: str


REQUEST = AiRequest(
    instructions="Answer geography questions.",
    task="What is the capital of France?",
    reply_type=Capital,
)


class FakeStdin:
    def __init__(self) -> None:
        self.written = ""

    def write(self, data: str) -> None:
        self.written += data

    def close(self) -> None:
        pass


class FakeRun:
    """Stands in for `subprocess.Popen`: records the call and streams back set output.

    With `hang`, the output never ends until the process is killed, as a stuck run would.
    """

    def __init__(
        self, stdout: str = "", returncode: int = 0, error: Exception | None = None
    ):
        self.stdout_text = stdout
        self.returncode = returncode
        self.error = error
        self.hang = False
        self.called = False
        self.killed = threading.Event()
        self.command: list[str] = []
        self.options: dict[str, Any] = {}
        self.folder_was_empty = False
        self.instructions_sent = ""
        self.stdin = FakeStdin()
        self.stderr = io.StringIO("")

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

    @property
    def stdout(self) -> Iterator[str]:
        if self.hang:
            self.killed.wait(timeout=10)
            return iter([])
        return iter(self.stdout_text.splitlines(keepends=True))

    def wait(self) -> int:
        return self.returncode

    def kill(self) -> None:
        self.killed.set()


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

    assert fake_run.stdin.written == REQUEST.task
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
    fake_run.stdout_text = claude_output(is_error=True, result="Not logged in")
    with pytest.raises(AiError, match="Not logged in"):
        ClaudeCodeChannel().run(REQUEST)


def test_missing_structured_output_raises(fake_run: FakeRun) -> None:
    fake_run.stdout_text = claude_output(result="Paris")
    with pytest.raises(BadReplyError):
        ClaudeCodeChannel().run(REQUEST)


def test_reply_of_the_wrong_shape_raises(fake_run: FakeRun) -> None:
    fake_run.stdout_text = claude_output(structured_output={"town": "Paris"})
    with pytest.raises(BadReplyError):
        ClaudeCodeChannel().run(REQUEST)


def test_output_that_is_not_json_raises(fake_run: FakeRun) -> None:
    fake_run.stdout_text = "something went wrong"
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


def test_timeout_raises_and_stops_the_process(
    fake_run: FakeRun, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(claude_code, "TIMEOUT_SECONDS", 0.2)
    fake_run.hang = True
    with pytest.raises(AiError, match="did not answer"):
        ClaudeCodeChannel().run(REQUEST)
    assert fake_run.killed.is_set()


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
    while not channel.processes and time.monotonic() - started < 5:
        time.sleep(0.05)
    channel.cancel()
    thread.join(timeout=10)

    assert not thread.is_alive()
    assert time.monotonic() - started < 10  # far less than the 30 s the process wanted
    assert len(errors) == 1 and "cancelled" in str(errors[0])


def test_cancel_stops_calls_running_side_by_side(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # A chat can run beside a module write, so both must stop when the window closes.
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

    threads = [threading.Thread(target=call) for _ in range(2)]
    started = time.monotonic()
    for thread in threads:
        thread.start()
    while len(channel.processes) < 2 and time.monotonic() - started < 5:
        time.sleep(0.05)
    assert len(channel.processes) == 2
    channel.cancel()
    for thread in threads:
        thread.join(timeout=10)

    assert not any(thread.is_alive() for thread in threads)
    assert len(errors) == 2 and all("cancelled" in str(e) for e in errors)
    assert not channel.processes


def test_temporary_folders_are_removed(fake_run: FakeRun) -> None:
    ClaudeCodeChannel().run(REQUEST)
    instructions_file = fake_run.command[
        fake_run.command.index("--system-prompt-file") + 1
    ]
    assert not Path(fake_run.options["cwd"]).exists()
    assert not Path(instructions_file).parent.exists()


SEARCH_EVENT = {
    "type": "assistant",
    "message": {
        "content": [
            {
                "type": "tool_use",
                "name": "WebSearch",
                "input": {"query": "flat wash tutorial"},
            }
        ]
    },
}
# Text between tool calls: the AI saying what it is doing. Blank text is not a note.
NOTE_EVENT = {
    "type": "assistant",
    "message": {
        "content": [
            {"type": "text", "text": "  I'll search for a flat wash tutorial.\n"},
            {"type": "text", "text": "   "},
        ]
    },
}
RESULTS_EVENT = {
    "type": "user",
    "message": {
        "content": [{"type": "tool_result", "content": "Web search results..."}]
    },
    "tool_use_result": {
        "query": "flat wash tutorial",
        "results": [
            {
                "tool_use_id": "t1",
                "content": [
                    {"title": "Flat washes", "url": "https://example.com/flat-wash"},
                    {"title": "Graded washes", "url": "https://example.org/graded"},
                ],
            }
        ],
    },
}


def stream(*events: dict[str, Any]) -> str:
    return "".join(json.dumps(event) + "\n" for event in events)


def test_progress_is_reported_as_the_run_streams(fake_run: FakeRun) -> None:
    fake_run.stdout_text = stream(
        {"type": "system", "subtype": "init", "model": "claude-sonnet-5-5"},
        NOTE_EVENT,
        SEARCH_EVENT,
        RESULTS_EVENT,
        json.loads(claude_output(structured_output={"city": "Paris"})),
    )
    heard: list[Progress] = []

    reply = ClaudeCodeChannel().run(REQUEST, heard.append)

    assert reply == Capital(city="Paris")
    assert heard == [
        Progress("ready", "Claude Code (claude-sonnet-5-5)"),
        Progress("note", "I'll search for a flat wash tutorial."),
        Progress("search", "flat wash tutorial"),
        Progress(
            "found",
            "https://example.com/flat-wash",
            "Flat washes",
            "flat wash tutorial",
        ),
        Progress(
            "found", "https://example.org/graded", "Graded washes", "flat wash tutorial"
        ),
    ]


def test_lines_that_are_not_events_are_skipped(fake_run: FakeRun) -> None:
    fake_run.stdout_text = "warming up\n" + claude_output(
        structured_output={"city": "Paris"}
    )
    assert ClaudeCodeChannel().run(REQUEST) == Capital(city="Paris")


def test_a_stream_without_a_result_is_an_error(fake_run: FakeRun) -> None:
    fake_run.stdout_text = stream(SEARCH_EVENT)
    with pytest.raises(AiError, match="no result"):
        ClaudeCodeChannel().run(REQUEST)


def test_the_run_streams_its_events(fake_run: FakeRun) -> None:
    ClaudeCodeChannel().run(REQUEST)
    command = fake_run.command
    assert command[command.index("--output-format") + 1] == "stream-json"
    assert "--verbose" in command  # Claude Code needs it to stream in print mode


def test_web_search_is_the_only_tool_when_allowed(fake_run: FakeRun) -> None:
    request = AiRequest("Find.", "Find a tutorial.", Capital, web_search=True)
    ClaudeCodeChannel().run(request)
    command = fake_run.command
    assert command[command.index("--tools") + 1] == "WebSearch"
    assert command[command.index("--allowedTools") + 1] == "WebSearch"


def test_a_check_may_also_open_pages(fake_run: FakeRun) -> None:
    request = AiRequest(
        "Check.", "Check a track.", Capital, web_search=True, open_pages=True
    )
    ClaudeCodeChannel().run(request)
    command = fake_run.command
    assert command[command.index("--tools") + 1] == "WebSearch,WebFetch"
    assert command[command.index("--allowedTools") + 1] == "WebSearch,WebFetch"


def test_an_opened_page_is_reported_with_its_result_code() -> None:
    event = {
        "type": "user",
        "tool_use_result": {
            "url": "https://example.com/a",
            "code": 403,
            "codeText": "Forbidden",
            "result": "Blocked.",
        },
    }
    assert progress_from_event(event) == [
        Progress("opened", "https://example.com/a", "403")
    ]


def test_without_web_search_no_tool_is_allowed(fake_run: FakeRun) -> None:
    ClaudeCodeChannel().run(REQUEST)
    assert "--allowedTools" not in fake_run.command


@pytest.mark.parametrize(
    "event",
    [
        {},
        {"type": "assistant", "message": "not a dict"},
        {
            "type": "assistant",
            "message": {"content": [{"type": "tool_use", "name": "Other"}]},
        },
        {
            "type": "assistant",
            "message": {"content": [{"type": "tool_use", "name": "WebSearch"}]},
        },
        {"type": "user", "tool_use_result": "Structured output provided successfully"},
        {
            "type": "user",
            "tool_use_result": {"results": [{"content": [{"title": "no url"}]}]},
        },
    ],
)
def test_the_adapter_ignores_events_it_does_not_know(event: dict[str, Any]) -> None:
    assert progress_from_event(event) == []


def test_a_tool_input_of_an_unknown_shape_is_ignored() -> None:
    event = {
        "type": "assistant",
        "message": {
            "content": [{"type": "tool_use", "name": "WebSearch", "input": "text"}]
        },
    }
    assert progress_from_event(event) == []


def test_an_error_result_says_what_claude_code_reported(fake_run: FakeRun) -> None:
    fake_run.stdout_text = claude_output(
        is_error=True, subtype="error_during_execution", errors=["Search unavailable"]
    )
    fake_run.returncode = 1
    with pytest.raises(AiError, match="Search unavailable"):
        ClaudeCodeChannel().run(REQUEST)


def test_a_reply_claude_code_could_not_fit_to_the_shape_is_a_bad_reply(
    fake_run: FakeRun,
) -> None:
    fake_run.stdout_text = claude_output(
        is_error=True, subtype="error_max_structured_output_retries", errors=["..."]
    )
    with pytest.raises(BadReplyError):  # so the guardrails give it one more try
        ClaudeCodeChannel().run(REQUEST)


def test_a_failed_exit_is_not_reported_with_the_answer_text(fake_run: FakeRun) -> None:
    fake_run.stdout_text = claude_output(result="Paris is the capital.")
    fake_run.returncode = 3
    with pytest.raises(AiError, match="exit code 3") as raised:
        ClaudeCodeChannel().run(REQUEST)
    assert "Paris" not in str(raised.value)


def test_an_error_while_reading_stops_the_process_and_is_raised(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # A real process prints one search event and would then run for 30 s.
    monkeypatch.setattr(claude_code.shutil, "which", lambda name: sys.executable)
    script = (
        "import sys, time\n"
        f"print({json.dumps(json.dumps(SEARCH_EVENT))}, flush=True)\n"
        "time.sleep(30)\n"
    )
    monkeypatch.setattr(
        claude_code, "build_command", lambda *args: [sys.executable, "-c", script]
    )
    channel = ClaudeCodeChannel()

    def broken_screen(progress: Progress) -> None:
        raise RuntimeError("the screen is gone")

    started = time.monotonic()
    with pytest.raises(RuntimeError, match="the screen is gone"):
        channel.run(REQUEST, broken_screen)

    assert time.monotonic() - started < 10  # the process was stopped, not waited for
    assert not channel.processes


@pytest.mark.parametrize(
    ("said", "signed_in"),
    [
        ('{"loggedIn": true, "email": "x"}', True),
        ('{"loggedIn": false}', False),
        ("", False),
    ],
)
def test_the_sign_in_check_reads_only_logged_in(
    monkeypatch: pytest.MonkeyPatch, said: str, signed_in: bool
) -> None:
    ran: list[list[str]] = []

    def fake_run(command: list[str], **_: Any) -> Any:
        ran.append(command)
        return claude_code.subprocess.CompletedProcess(command, 0, said, "")

    monkeypatch.setattr(claude_code.shutil, "which", lambda name: FAKE_CLAUDE)
    monkeypatch.setattr(claude_code.subprocess, "run", fake_run)
    if signed_in:
        assert "signed in" in ClaudeCodeChannel().test()
    else:
        with pytest.raises(ChannelUnavailableError, match="claude auth login"):
            ClaudeCodeChannel().test()
    assert ran == [[FAKE_CLAUDE, "auth", "status"]]


PHOTO = Attachment("photo", "image/png", b"png bytes", "lake.png")
PDF = Attachment("pdf", "application/pdf", b"%PDF bytes", "notes.pdf")


def test_files_go_in_as_one_json_message_with_tools_still_off(
    fake_run: FakeRun,
) -> None:
    request = AiRequest("Look.", "What is in these?", Capital, attachments=(PHOTO, PDF))
    ClaudeCodeChannel().run(request)
    command = fake_run.command
    assert command[command.index("--input-format") + 1] == "stream-json"
    assert command[command.index("--tools") + 1] == ""
    message = json.loads(fake_run.stdin.written)
    assert message["type"] == "user"
    text, photo, pdf = message["message"]["content"]
    assert text == {"type": "text", "text": "What is in these?"}
    assert photo["type"] == "image" and photo["source"]["media_type"] == "image/png"
    assert base64.b64decode(photo["source"]["data"]) == b"png bytes"
    assert pdf["type"] == "document"
    assert pdf["source"]["media_type"] == "application/pdf"


def test_a_task_without_files_still_goes_in_as_plain_text(fake_run: FakeRun) -> None:
    ClaudeCodeChannel().run(REQUEST)
    assert "--input-format" not in fake_run.command
