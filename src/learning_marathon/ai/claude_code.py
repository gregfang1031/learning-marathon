"""The headless Claude Code channel: runs `claude -p` under the user's own sign-in."""

import json
import os
import shutil
import subprocess
import tempfile
import threading
from pathlib import Path

from pydantic import BaseModel, ValidationError

from learning_marathon.ai.channel import (
    AiError,
    AiRequest,
    BadReplyError,
    ChannelUnavailableError,
    Tier,
)

MODELS = {Tier.STANDARD: "sonnet", Tier.STRONG: "opus"}
TIMEOUT_SECONDS = 600
# Windows refuses command lines longer than 32,767 characters.
MAX_COMMAND_LENGTH = 32_000
# Environment variables that would make Claude Code bill an API key or another provider
# instead of using the user's Claude sign-in.
OTHER_BILLING_VARIABLES = (
    "ANTHROPIC_API_KEY",
    "ANTHROPIC_AUTH_TOKEN",
    "ANTHROPIC_BASE_URL",
    "CLAUDE_CODE_USE_BEDROCK",
    "CLAUDE_CODE_USE_VERTEX",
    "CLAUDE_CODE_USE_FOUNDRY",
)


class ClaudeCodeChannel:
    def __init__(self) -> None:
        # The call runs on a background thread and cancel() comes from the main thread,
        # so the running process is shared under a lock.
        self.lock = threading.Lock()
        self.process: subprocess.Popen[str] | None = None
        self.cancelled = False

    def cancel(self) -> None:
        with self.lock:
            self.cancelled = True
            if self.process is not None:
                self.process.kill()

    def run[ReplyT: BaseModel](self, request: AiRequest[ReplyT]) -> ReplyT:
        executable = find_claude()
        # The run works in an empty folder, so it has no files nearby. The instructions
        # go in a file in a second folder, which keeps the command line short.
        with (
            tempfile.TemporaryDirectory() as empty_folder,
            tempfile.TemporaryDirectory() as prompt_folder,
        ):
            instructions_file = Path(prompt_folder) / "instructions.txt"
            instructions_file.write_text(request.instructions, encoding="utf-8")
            command = build_command(executable, request, instructions_file)
            if len(subprocess.list2cmdline(command)) > MAX_COMMAND_LENGTH:
                raise AiError("The request is too long to send to Claude Code.")
            completed = self.run_process(command, request.task, empty_folder)
        return parse_reply(completed, request.reply_type)

    def run_process(
        self, command: list[str], task: str, folder: str
    ) -> subprocess.CompletedProcess[str]:
        with self.lock:
            if self.cancelled:
                raise AiError("The call was cancelled.")
            try:
                process = subprocess.Popen(
                    command,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    encoding="utf-8",
                    cwd=folder,
                    env=child_environment(),
                )
            except FileNotFoundError as error:
                raise ChannelUnavailableError(
                    f"Claude Code could not start: {error}"
                ) from error
            self.process = process
        try:
            stdout, stderr = process.communicate(task, timeout=TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired as error:
            process.kill()
            process.communicate()
            raise AiError(
                f"Claude Code did not answer within {TIMEOUT_SECONDS} seconds."
            ) from error
        finally:
            with self.lock:
                self.process = None
        if self.cancelled:
            raise AiError("The call was cancelled.")
        return subprocess.CompletedProcess(command, process.returncode, stdout, stderr)


def find_claude() -> str:
    """The full path of the native Claude Code program."""
    path = shutil.which("claude")
    if path is None:
        raise ChannelUnavailableError("Claude Code is not installed, or not on PATH.")
    # A .cmd or .bat file runs through cmd.exe, which could treat parts of the prompt text
    # as commands, so only the native program is used.
    if Path(path).suffix.lower() in {".cmd", ".bat"}:
        raise ChannelUnavailableError(
            "Learning Marathon needs Claude Code from its native installer; "
            f"the version at {path} isn't supported."
        )
    return path


def build_command[ReplyT: BaseModel](
    executable: str, request: AiRequest[ReplyT], instructions_file: Path
) -> list[str]:
    schema = json.dumps(request.reply_type.model_json_schema())
    return [
        executable,
        "--print",
        "--output-format",
        "json",
        "--json-schema",
        schema,
        "--model",
        MODELS[request.tier],
        "--system-prompt-file",
        str(instructions_file),
        # No tools at all: the run can't read files, run commands or browse.
        "--tools",
        "",
        # Ignore the user's own CLAUDE.md, plugins, hooks and MCP servers, so every
        # computer gets the same behavior.
        "--safe-mode",
        # Keep the run out of the user's Claude Code history.
        "--no-session-persistence",
    ]


def child_environment() -> dict[str, str]:
    env = dict(os.environ)
    for name in OTHER_BILLING_VARIABLES:
        env.pop(name, None)
    return env


def parse_reply[ReplyT: BaseModel](
    completed: subprocess.CompletedProcess[str], reply_type: type[ReplyT]
) -> ReplyT:
    try:
        output = json.loads(completed.stdout)
    except json.JSONDecodeError as error:
        detail = completed.stderr.strip() or completed.stdout.strip()
        raise AiError(f"Claude Code failed: {detail}") from error
    if not isinstance(output, dict):
        raise AiError(f"Claude Code returned unexpected output: {completed.stdout!r}")
    if completed.returncode != 0 or output.get("is_error"):
        raise AiError(f"Claude Code failed: {output.get('result')}")
    if "structured_output" not in output:
        raise BadReplyError("Claude Code's answer had no structured output.")
    try:
        return reply_type.model_validate(output["structured_output"])
    except ValidationError as error:
        raise BadReplyError(
            f"The answer didn't match the expected shape: {error}"
        ) from error
