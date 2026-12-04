"""The headless Claude Code channel: runs `claude -p` under the user's own sign-in.

Claude Code streams its work as one JSON event per line. The channel reads the lines as they
come, passes what they say to `on_progress` (see `progress_from_event`, this channel's adapter),
and takes the reply from the final `result` event.
"""

import json
import os
import shutil
import subprocess
import tempfile
import threading
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ValidationError

from learning_marathon.ai.channel import (
    AiError,
    AiRequest,
    BadReplyError,
    ChannelUnavailableError,
    FileKind,
    Tier,
    file_block,
)
from learning_marathon.ai.progress import Progress, ProgressCallback, ignore_progress

MODELS = {Tier.STANDARD: "sonnet", Tier.STRONG: "opus"}
TIMEOUT_SECONDS = 600
SIGN_IN_CHECK_SECONDS = 30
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
# A window app has no terminal, so Windows would open a new console window for each run of
# Claude Code; this flag runs it with none.
NO_CONSOLE_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
WEB_SEARCH_TOOL = "WebSearch"
WEB_FETCH_TOOL = "WebFetch"


class ClaudeCodeChannel:
    # Photos and PDFs travel inside the message, so the run still needs no file tools.
    reads: frozenset[FileKind] = frozenset({"photo", "pdf"})

    def __init__(self) -> None:
        # Calls run on background threads, a chat beside other work, and cancel() comes
        # from the main thread, so the running processes are shared under a lock.
        self.lock = threading.Lock()
        self.processes: set[subprocess.Popen[str]] = set()
        self.cancelled = False

    def cancel(self) -> None:
        with self.lock:
            self.cancelled = True
            for process in self.processes:
                process.kill()

    def test(self) -> str:
        """Check Claude Code is installed and signed in, without asking the AI anything."""
        try:
            completed = subprocess.run(
                [find_claude(), "auth", "status"],
                check=False,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=SIGN_IN_CHECK_SECONDS,
                env=child_environment(),
                creationflags=NO_CONSOLE_WINDOW,
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            raise AiError(
                f"Couldn't ask Claude Code whether it's signed in: {error}"
            ) from error
        # Only "loggedIn" is read; the rest of the answer is the user's own account.
        status = parse_event(completed.stdout)
        if status is None or status.get("loggedIn") is not True:
            raise ChannelUnavailableError(
                "Claude Code isn't signed in. Run `claude auth login` in a terminal."
            )
        return "Claude Code is installed and signed in."

    def run[ReplyT: BaseModel](
        self,
        request: AiRequest[ReplyT],
        on_progress: ProgressCallback = ignore_progress,
    ) -> ReplyT:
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

            result: dict[str, Any] = {}

            def read(line: str) -> None:
                event = parse_event(line)
                if event is None:
                    return
                if event.get("type") == "result":
                    result.update(event)
                for progress in progress_from_event(event):
                    on_progress(progress)

            completed = self.run_process(
                command, task_input(request), empty_folder, read
            )
        return parse_reply(result, completed, request.reply_type)

    def run_process(
        self, command: list[str], task: str, folder: str, read: Any
    ) -> subprocess.CompletedProcess[str]:
        """Run Claude Code, passing each line of its output to `read` as it arrives."""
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
                    # A broken character, say from a run killed mid-line, must not hide
                    # the real outcome behind a decoding error.
                    errors="replace",
                    cwd=folder,
                    env=child_environment(),
                    creationflags=NO_CONSOLE_WINDOW,
                )
            except FileNotFoundError as error:
                raise ChannelUnavailableError(
                    f"Claude Code could not start: {error}"
                ) from error
            self.processes.add(process)
        timed_out = threading.Event()

        def time_out() -> None:
            timed_out.set()
            process.kill()

        timer = threading.Timer(TIMEOUT_SECONDS, time_out)
        # The task is written and the errors are read on their own threads, so a full
        # pipe on either side can't stall the run.
        problems: list[str] = []
        errors: list[str] = []
        helpers = [
            threading.Thread(target=write_task, args=(process, task, problems)),
            threading.Thread(target=read_errors, args=(process, errors)),
        ]
        lines: list[str] = []
        timer.start()
        for helper in helpers:
            helper.daemon = True
            helper.start()
        try:
            assert process.stdout is not None
            for line in process.stdout:
                lines.append(line)
                read(line)
            process.wait()
        except BaseException:
            # Whatever went wrong while reading, Claude Code must not keep running alone.
            process.kill()
            process.wait()
            raise
        finally:
            timer.cancel()
            for helper in helpers:
                helper.join(timeout=5)
            with self.lock:
                self.processes.discard(process)
        if timed_out.is_set():
            raise AiError(
                f"Claude Code did not answer within {TIMEOUT_SECONDS} seconds."
            )
        if self.cancelled:
            raise AiError("The call was cancelled.")
        return subprocess.CompletedProcess(
            command, process.returncode, "".join(lines), "\n".join(errors + problems)
        )


def write_task(process: subprocess.Popen[str], task: str, problems: list[str]) -> None:
    assert process.stdin is not None
    try:
        process.stdin.write(task)
        process.stdin.close()
    except OSError as error:
        # The process ended before it read the task; keep why for the error message.
        problems.append(f"The task could not be sent: {error}")


def read_errors(process: subprocess.Popen[str], errors: list[str]) -> None:
    assert process.stderr is not None
    try:
        errors.append(process.stderr.read())
    except (OSError, ValueError) as error:
        errors.append(f"Its error output could not be read: {error}")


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
    if request.web_search:
        # Web search, and for checks page opening too. Each tool must be allowed as well as
        # offered, or Claude Code asks for permission, which nobody can give in a headless
        # run, and the tool is refused.
        names = (
            [WEB_SEARCH_TOOL, WEB_FETCH_TOOL]
            if request.open_pages
            else [WEB_SEARCH_TOOL]
        )
        tools = ["--tools", ",".join(names), "--allowedTools", ",".join(names)]
    else:
        # No tools at all: the run can't read files, run commands or browse.
        tools = ["--tools", ""]
    # A task with files goes in as one JSON message of content blocks (see task_input).
    files = ["--input-format", "stream-json"] if request.attachments else []
    return [
        executable,
        "--print",
        # One JSON event per line while it works, so progress can be shown live.
        "--output-format",
        "stream-json",
        "--verbose",
        "--json-schema",
        schema,
        "--model",
        MODELS[request.tier],
        "--system-prompt-file",
        str(instructions_file),
        *tools,
        *files,
        # Ignore the user's own CLAUDE.md, plugins, hooks and MCP servers, so every
        # computer gets the same behavior.
        "--safe-mode",
        # Keep the run out of the user's Claude Code history.
        "--no-session-persistence",
    ]


def task_input(request: AiRequest[Any]) -> str:
    """What the run reads on its input: the task as text, or, with files, one user message
    whose content is the task followed by each file (tested on Claude Code 2.1.325)."""
    if not request.attachments:
        return request.task
    content = [{"type": "text", "text": request.task}]
    content.extend(file_block(file) for file in request.attachments)
    message = {"type": "user", "message": {"role": "user", "content": content}}
    return json.dumps(message) + "\n"


def child_environment() -> dict[str, str]:
    env = dict(os.environ)
    for name in OTHER_BILLING_VARIABLES:
        env.pop(name, None)
    return env


def parse_event(line: str) -> dict[str, Any] | None:
    try:
        event = json.loads(line)
    except json.JSONDecodeError:
        return None
    return event if isinstance(event, dict) else None


def progress_from_event(event: dict[str, Any]) -> list[Progress]:
    """This channel's adapter: what one Claude Code event says about the work, as Progress."""
    found: list[Progress] = []
    if event.get("type") == "system" and event.get("subtype") == "init":
        model = event.get("model")
        name = f"Claude Code ({model})" if isinstance(model, str) and model else ""
        found.append(Progress("ready", name or "Claude Code"))
    message = event.get("message")
    content = message.get("content", []) if isinstance(message, dict) else []
    if event.get("type") == "assistant":
        for block in content if isinstance(content, list) else []:
            if (
                isinstance(block, dict)
                and block.get("type") == "text"
                and isinstance(block.get("text"), str)
                and block["text"].strip()
            ):
                # Text between tool calls is the AI saying what it is doing. The reply
                # itself comes back as structured output, not as text.
                found.append(Progress("note", block["text"].strip()))
            if (
                isinstance(block, dict)
                and block.get("type") == "tool_use"
                and block.get("name") == WEB_SEARCH_TOOL
            ):
                tool_input = block.get("input")
                query = (
                    tool_input.get("query") if isinstance(tool_input, dict) else None
                )
                if isinstance(query, str) and query.strip():
                    found.append(Progress("search", query.strip()))
    if event.get("type") == "user":
        tool_result = event.get("tool_use_result")
        if (
            isinstance(tool_result, dict)
            and isinstance(tool_result.get("url"), str)
            and "code" in tool_result
        ):
            # A page the AI opened, with the result code its site gave.
            found.append(
                Progress("opened", tool_result["url"], str(tool_result["code"]))
            )
            return found
        results = (
            tool_result.get("results", []) if isinstance(tool_result, dict) else []
        )
        asked = tool_result.get("query") if isinstance(tool_result, dict) else None
        query = asked.strip() if isinstance(asked, str) else ""
        for result in results if isinstance(results, list) else []:
            links = result.get("content", []) if isinstance(result, dict) else []
            for link in links if isinstance(links, list) else []:
                if isinstance(link, dict) and isinstance(link.get("url"), str):
                    title = str(link.get("title", ""))
                    found.append(Progress("found", link["url"], title, query))
    return found


def parse_reply[ReplyT: BaseModel](
    result: dict[str, Any],
    completed: subprocess.CompletedProcess[str],
    reply_type: type[ReplyT],
) -> ReplyT:
    if not result:
        raise AiError(f"Claude Code gave no result: {describe_failure(completed)}")
    if result.get("subtype") == "error_max_structured_output_retries":
        # Claude Code itself tried and failed to fit the reply to the shape.
        raise BadReplyError("Claude Code's answer didn't fit the expected shape.")
    if completed.returncode != 0 or result.get("is_error"):
        reason = ""
        if result.get("is_error"):
            errors = result.get("errors")
            if isinstance(errors, list) and errors:
                reason = "; ".join(str(error) for error in errors)
            elif isinstance(result.get("result"), str):
                reason = result["result"]
        raise AiError(f"Claude Code failed: {reason or describe_failure(completed)}")
    if "structured_output" not in result:
        raise BadReplyError("Claude Code's answer had no structured output.")
    try:
        return reply_type.model_validate(result["structured_output"])
    except ValidationError as error:
        raise BadReplyError(
            f"The answer didn't match the expected shape: {error}"
        ) from error


def describe_failure(completed: subprocess.CompletedProcess[str]) -> str:
    """What Claude Code said about a failure, for an error message."""
    said = completed.stderr.strip() or next(
        (
            line.strip()
            for line in reversed(completed.stdout.splitlines())
            if line.strip() and parse_event(line) is None
        ),
        "",
    )
    return f"{said[-500:] or 'no output'} (exit code {completed.returncode})"
