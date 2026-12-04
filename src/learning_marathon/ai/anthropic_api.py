"""The Anthropic API channel: calls Claude with the learner's own API key, billed per use.

The reply comes back in the request's exact shape (structured output). Web search and page
opening are Anthropic's own server tools, so the app only switches them on. The call streams,
and each finished block of the answer passes through `progress_from_block`, this channel's
adapter, so the app sees searches, results and opened pages as they happen.
"""

import threading
from collections.abc import Callable, Generator
from contextlib import contextmanager
from typing import Any

import anthropic
import httpx2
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

DEFAULT_MODELS = {Tier.STANDARD: "claude-sonnet-5-5", Tier.STRONG: "claude-opus-5-5"}
MAX_TOKENS = 32_000
TIMEOUT_SECONDS = 600
# The channel test only asks for a list, so it gives up fast, with no retries: an address
# that never answers says so in seconds instead of keeping "Testing…" up for minutes.
TEST_TIMEOUT_SECONDS = 20
# A turn that uses many server tools can pause; it is sent back to carry on, this many times.
MAX_PAUSES = 5
WEB_SEARCH_TOOL = {"type": "web_search_20260209", "name": "web_search"}
WEB_FETCH_TOOL = {"type": "web_fetch_20260209", "name": "web_fetch"}
# Anthropic's page reader gives no HTTP code, only whether the page loaded. A page that loaded
# is reported as "200", so the checks treat it like Claude Code's; a failure keeps its error
# name, such as "url_not_accessible", which never counts as loaded.
LOADED = "200"

type ClientFactory = Callable[[str], anthropic.Anthropic]


def make_client(key: str) -> anthropic.Anthropic:
    return anthropic.Anthropic(api_key=key, timeout=TIMEOUT_SECONDS, max_retries=2)


class AnthropicChannel:
    reads: frozenset[FileKind] = frozenset({"photo", "pdf"})

    def __init__(
        self,
        key_source: Callable[[], str | None],
        models: dict[Tier, str] | None = None,
        client_factory: ClientFactory = make_client,
    ) -> None:
        self.key_source = key_source
        self.models = models or DEFAULT_MODELS
        self.client_factory = client_factory
        # Calls run on background threads, a chat beside other work, and cancel() comes
        # from the main thread.
        self.lock = threading.Lock()
        self.streams: set[Any] = set()
        self.cancelled = False

    def cancel(self) -> None:
        with self.lock:
            self.cancelled = True
            for stream in self.streams:
                stream.close()

    def client(self) -> anthropic.Anthropic:
        key = self.key_source()
        if not key:
            raise ChannelUnavailableError(
                "There's no Anthropic API key yet. Add one in Global settings."
            )
        return self.client_factory(key)

    def run[ReplyT: BaseModel](
        self,
        request: AiRequest[ReplyT],
        on_progress: ProgressCallback = ignore_progress,
    ) -> ReplyT:
        client = self.client()
        model = self.models[request.tier]
        on_progress(Progress("ready", f"Anthropic API ({model})"))
        tools: list[dict[str, str]] = []
        if request.web_search:
            tools.append(WEB_SEARCH_TOOL)
            if request.open_pages:
                tools.append(WEB_FETCH_TOOL)
        content: str | list[dict[str, Any]] = request.task
        if request.attachments:
            content = [{"type": "text", "text": request.task}]
            content.extend(file_block(file) for file in request.attachments)
        messages: list[dict[str, Any]] = [{"role": "user", "content": content}]
        tool_calls: dict[str, tuple[str, dict[str, object]]] = {}
        with described_errors(model):
            for _ in range(MAX_PAUSES + 1):
                message = self.stream_once(
                    client, model, request, tools, messages, tool_calls, on_progress
                )
                if message.stop_reason != "pause_turn":
                    return reply_from(message, request.reply_type)
                # The server paused a long tool turn; sending the turn back resumes it.
                messages.append(
                    {"role": "assistant", "content": blocks_to_send(message.content)}
                )
        raise AiError("The answer took too many steps to finish.")

    def stream_once(
        self,
        client: anthropic.Anthropic,
        model: str,
        request: AiRequest[Any],
        tools: list[dict[str, str]],
        messages: list[dict[str, Any]],
        tool_calls: dict[str, tuple[str, dict[str, object]]],
        on_progress: ProgressCallback,
    ) -> Any:
        extra: dict[str, Any] = {"tools": tools} if tools else {}
        stream_manager = client.messages.stream(
            model=model,
            max_tokens=MAX_TOKENS,
            system=request.instructions,
            messages=messages,  # type: ignore[arg-type]  plain dicts the SDK accepts
            # The schema, not the library's own parsing: that reads every text block as
            # the reply, but Claude may write a note before it searches.
            output_config={
                "format": {
                    "type": "json_schema",
                    "schema": anthropic.transform_schema(request.reply_type),
                }
            },
            **extra,
        )
        with stream_manager as stream:
            with self.lock:
                if self.cancelled:
                    raise AiError("The call was cancelled.")
                self.streams.add(stream)
            try:
                for event in stream:
                    if event.type == "content_block_stop":
                        for progress in progress_from_block(
                            event.content_block, tool_calls
                        ):
                            on_progress(progress)
                return stream.get_final_message()
            except Exception as error:
                if self.cancelled:  # closing the stream breaks the read
                    raise AiError("The call was cancelled.") from error
                raise
            finally:
                with self.lock:
                    self.streams.discard(stream)

    def test(self) -> str:
        """Check the key and both models without asking the AI anything (no charge)."""
        client = self.client().with_options(timeout=TEST_TIMEOUT_SECONDS, max_retries=0)
        for model in dict.fromkeys(self.models.values()):
            with described_errors(model):
                client.models.retrieve(model)
        return "The key works, and both models are available."


def reply_from[ReplyT: BaseModel](message: Any, reply_type: type[ReplyT]) -> ReplyT:
    if message.stop_reason == "refusal":
        raise AiError("Claude declined to answer this request.")
    if message.stop_reason == "max_tokens":
        raise BadReplyError("The answer was cut off before it was finished.")
    # The reply is the text after the last tool block; earlier text was notes along the
    # way. It is joined in case the answer split it into several text blocks.
    reply: list[str] = []
    for block in message.content:
        if block.type == "text":
            reply.append(block.text)
        elif block.type != "thinking":
            reply = []
    if not "".join(reply).strip():
        raise BadReplyError("The answer had no reply in the expected shape.")
    return reply_type.model_validate_json("".join(reply))


def blocks_to_send(content: list[Any]) -> list[dict[str, Any]]:
    """The finished blocks of a paused turn, as the API wants them sent back."""
    return [
        block.model_dump(mode="json", exclude_none=True, exclude={"parsed_output"})
        for block in content
    ]


@contextmanager
def described_errors(model: str) -> Generator[None]:
    """Turns the SDK's errors into the app's, in words a learner can act on."""
    try:
        yield
    except ValidationError as error:
        raise BadReplyError(
            f"The answer didn't match the expected shape: {error}"
        ) from error
    except (anthropic.AuthenticationError, anthropic.PermissionDeniedError) as error:
        raise ChannelUnavailableError(
            "Anthropic refused the API key. Check it in Global settings."
        ) from error
    except anthropic.NotFoundError as error:
        raise ChannelUnavailableError(
            f"Anthropic has no model named {model}. Check it in Global settings."
        ) from error
    except anthropic.RateLimitError as error:
        raise AiError(
            "Anthropic's rate limit was reached; try again in a minute."
        ) from error
    except anthropic.APIConnectionError as error:
        raise AiError(f"Couldn't reach Anthropic: {error}") from error
    except httpx2.TransportError as error:
        # The library wraps errors while sending, not while the answer streams in.
        raise AiError(f"The connection to Anthropic broke: {error}") from error
    except anthropic.APIStatusError as error:
        raise AiError(
            f"Anthropic returned an error ({error.status_code}): {error.message}"
        ) from error


def progress_from_block(
    block: Any, tool_calls: dict[str, tuple[str, dict[str, object]]]
) -> list[Progress]:
    """This channel's adapter: what one finished block of the answer says, as Progress.

    `tool_calls` remembers each server tool call by its id, so a result can be matched to
    the search it answers or the page it opened."""
    kind = getattr(block, "type", None)
    if kind == "server_tool_use":
        tool_input = block.input if isinstance(block.input, dict) else {}
        tool_calls[block.id] = (block.name, tool_input)
        query = tool_input.get("query")
        if block.name == "web_search" and isinstance(query, str) and query.strip():
            return [Progress("search", query.strip())]
        return []
    if kind == "web_search_tool_result":
        if not isinstance(block.content, list):
            return []  # the search failed; there are no results to show
        _, asked = tool_calls.get(block.tool_use_id, ("", {}))
        query = asked.get("query")
        searched = query.strip() if isinstance(query, str) else ""
        return [
            Progress("found", result.url, result.title, searched)
            for result in block.content
        ]
    if kind == "web_fetch_tool_result":
        content = block.content
        _, asked = tool_calls.get(block.tool_use_id, ("", {}))
        # The address the model asked for, which is the link being checked; the page's
        # own address can differ after a redirect.
        asked_url = asked.get("url")
        if content.type == "web_fetch_result":
            url = asked_url if isinstance(asked_url, str) else content.url
            return [Progress("opened", url, LOADED)]
        return (
            [Progress("opened", asked_url, str(content.error_code))]
            if isinstance(asked_url, str)
            else []
        )
    if kind == "text":
        text = block.text.strip()
        # Text between tool calls is Claude saying what it does; the reply itself is JSON.
        if text and not text.startswith("{"):
            return [Progress("note", text)]
    return []
