"""The OpenAI-compatible channel: any server that speaks OpenAI's chat API, such as OpenAI,
OpenRouter, or Ollama and LM Studio running on the learner's own computer.

The reply is asked for in the request's exact shape (JSON schema output). A server that
refuses that is asked for plain JSON instead, with the schema in the instructions, and the
app checks the shape itself; a wrong shape gets the guardrails' one retry. These servers have no web search of their own, so the app
gives the model two tools, `web_search` (through Tavily) and `open_page`, and runs them itself
(ADR-0007). Each tool the model uses is reported as Progress, the same events the other
channels' adapters give.
"""

import base64
import json
import threading
from collections.abc import Callable, Generator
from contextlib import contextmanager
from typing import Any
from urllib.parse import urlsplit

import openai
from openai.lib import type_to_response_format_param
from pydantic import BaseModel, ValidationError

from learning_marathon.ai.channel import (
    AiError,
    AiRequest,
    BadReplyError,
    ChannelUnavailableError,
    FileKind,
)
from learning_marathon.ai.progress import Progress, ProgressCallback, ignore_progress
from learning_marathon.ai.web_tools import WebTools

TIMEOUT_SECONDS = 600
# The channel test only asks for a list, so it gives up fast, with no retries: an address
# that never answers says so in seconds instead of keeping "Testing…" up for minutes.
TEST_TIMEOUT_SECONDS = 20
# Each round is one answer from the model that asks for tools; then it must reply.
MAX_TOOL_ROUNDS = 20
# Local servers need no key, but the library wants one.
NO_KEY = "none"


def strict_tool(name: str, description: str, field: str, about: str) -> dict[str, Any]:
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": {field: {"type": "string", "description": about}},
                "required": [field],
                "additionalProperties": False,
            },
            "strict": True,
        },
    }


SEARCH_TOOL = strict_tool(
    "web_search",
    "Search the web. Returns the top results, each with its title, address and a snippet.",
    "query",
    "What to search for.",
)
OPEN_PAGE_TOOL = strict_tool(
    "open_page",
    "Open a web page and read its text. Returns the page's HTTP code and its text.",
    "url",
    "The page's full address, starting with http:// or https://.",
)

type ClientFactory = Callable[[str, str], openai.OpenAI]
type WebToolsFactory = Callable[[str], WebTools]


def make_client(base_url: str, key: str) -> openai.OpenAI:
    return openai.OpenAI(
        base_url=base_url, api_key=key, timeout=TIMEOUT_SECONDS, max_retries=2
    )


class OpenAiCompatibleChannel:
    # These servers take photos (on models that can see), but no PDF block.
    reads: frozenset[FileKind] = frozenset({"photo"})

    def __init__(
        self,
        base_url: str,
        model: str,
        key_source: Callable[[], str | None],
        search_key_source: Callable[[], str | None],
        client_factory: ClientFactory = make_client,
        web_tools_factory: WebToolsFactory = WebTools,
    ) -> None:
        self.base_url = base_url.strip()
        self.model = model.strip()
        self.key_source = key_source
        self.search_key_source = search_key_source
        self.client_factory = client_factory
        self.web_tools_factory = web_tools_factory
        # Calls run on background threads, a chat beside other work, and cancel() comes
        # from the main thread.
        self.lock = threading.Lock()
        self.clients_in_use: set[openai.OpenAI] = set()
        self.webs_in_use: set[WebTools] = set()
        self.cancelled = False
        # Whether the server takes JSON schema output; set to False the first time it
        # refuses, so later calls go straight to plain JSON.
        self.takes_schema = True

    def cancel(self) -> None:
        with self.lock:
            self.cancelled = True
            for client in self.clients_in_use:
                client.close()
            for web in self.webs_in_use:
                web.close()

    def stop_if_cancelled(self) -> None:
        with self.lock:
            if self.cancelled:
                raise AiError("The call was cancelled.")

    def client(self) -> openai.OpenAI:
        if not self.base_url or not self.model:
            raise ChannelUnavailableError(
                "Enter the server's address and a model name in Global settings."
            )
        return self.client_factory(self.base_url, self.key_source() or NO_KEY)

    def run[ReplyT: BaseModel](
        self,
        request: AiRequest[ReplyT],
        on_progress: ProgressCallback = ignore_progress,
    ) -> ReplyT:
        tools: list[dict[str, Any]] = []
        web: WebTools | None = None
        if request.web_search:
            search_key = self.search_key_source()
            if not search_key:
                raise ChannelUnavailableError(
                    "Web search on this channel needs a Tavily key. Add one in Global "
                    "settings."
                )
            web = self.web_tools_factory(search_key)
            tools.append(SEARCH_TOOL)
            if request.open_pages:
                tools.append(OPEN_PAGE_TOOL)
        client = self.client()
        with self.lock:
            if self.cancelled:
                raise AiError("The call was cancelled.")
            self.clients_in_use.add(client)
            if web is not None:
                self.webs_in_use.add(web)
        on_progress(Progress("ready", f"{self.model} at {host_of(self.base_url)}"))
        try:
            with self.described_errors():
                return self.converse(client, request, tools, web, on_progress)
        finally:
            with self.lock:
                self.clients_in_use.discard(client)
                if web is not None:
                    self.webs_in_use.discard(web)
            if web is not None:
                web.close()

    def converse[ReplyT: BaseModel](
        self,
        client: openai.OpenAI,
        request: AiRequest[ReplyT],
        tools: list[dict[str, Any]],
        web: WebTools | None,
        on_progress: ProgressCallback,
    ) -> ReplyT:
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": request.instructions},
            {"role": "user", "content": user_content(request)},
        ]
        extra: dict[str, Any] = {"tools": tools} if tools else {}
        if not self.takes_schema:
            messages[0] = plain_json_instructions(request)
        offered = {tool["function"]["name"] for tool in tools}
        for _ in range(MAX_TOOL_ROUNDS + 1):
            self.stop_if_cancelled()
            try:
                completion = self.complete(client, request, messages, extra)
            except openai.BadRequestError:
                if not self.takes_schema:
                    raise
                # The server may not take JSON schema output; ask for plain JSON instead.
                self.takes_schema = False
                messages[0] = plain_json_instructions(request)
                completion = self.complete(client, request, messages, extra)
            choice = completion.choices[0]
            message = choice.message
            if message.tool_calls and web is not None:
                if message.content and message.content.strip():
                    on_progress(Progress("note", message.content.strip()))
                messages.append(assistant_turn(message))
                for call in message.tool_calls:
                    self.stop_if_cancelled()
                    result = run_tool(call, web, offered, on_progress)
                    messages.append(
                        {"role": "tool", "tool_call_id": call.id, "content": result}
                    )
                continue
            if message.refusal:
                raise AiError("The model declined to answer this request.")
            if choice.finish_reason == "length":
                raise BadReplyError("The answer was cut off before it was finished.")
            if not message.content:
                raise BadReplyError("The answer had no reply in the expected shape.")
            return request.reply_type.model_validate_json(message.content)
        raise AiError("The model used its tools too many times without answering.")

    def complete(
        self,
        client: openai.OpenAI,
        request: AiRequest[Any],
        messages: list[dict[str, Any]],
        extra: dict[str, Any],
    ) -> Any:
        # The strict JSON schema of the reply, or plain JSON. The reply is read by the app,
        # not by the library, which would also read a note before a tool call as the reply.
        shape = (
            type_to_response_format_param(request.reply_type)
            if self.takes_schema
            else PLAIN_JSON
        )
        return client.chat.completions.create(
            model=self.model,
            messages=messages,  # type: ignore[arg-type]  plain dicts the SDK accepts
            response_format=shape,  # type: ignore[arg-type]
            **extra,
        )

    @contextmanager
    def described_errors(self) -> Generator[None]:
        """Turns the library's errors into the app's, in words a learner can act on."""
        try:
            yield
        except (ValidationError, json.JSONDecodeError) as error:
            raise BadReplyError(
                f"The answer didn't match the expected shape: {error}"
            ) from error
        except openai.AuthenticationError as error:
            raise ChannelUnavailableError(
                "The server refused the API key. Check it in Global settings."
            ) from error
        except openai.NotFoundError as error:
            raise ChannelUnavailableError(
                f"The server at {self.base_url} has no model named {self.model}."
            ) from error
        except openai.BadRequestError as error:
            raise AiError(f"The server refused the request: {error.message}") from error
        except openai.RateLimitError as error:
            raise AiError(
                "The server's rate limit was reached; try again later."
            ) from error
        except openai.APIConnectionError as error:
            if self.cancelled:
                raise AiError("The call was cancelled.") from error
            raise ChannelUnavailableError(
                f"Couldn't reach the server at {self.base_url}."
            ) from error
        except openai.APIStatusError as error:
            raise AiError(
                f"The server returned an error ({error.status_code}): {error.message}"
            ) from error

    def test(self) -> str:
        """Check the server answers and has the model, and that the Tavily key works."""
        client = self.client().with_options(timeout=TEST_TIMEOUT_SECONDS, max_retries=0)
        with self.described_errors():
            names = {model.id for model in client.models.list()}
        said = (
            f"The server answered and has {self.model}."
            if self.model in names
            else f"The server answered, but didn't list {self.model}; it may still work."
        )
        search_key = self.search_key_source()
        if not search_key:
            return f"{said} Add a Tavily key to write plans and run checks."
        web = self.web_tools_factory(search_key)
        try:
            web.search("Learning Marathon key check", results=1)
        finally:
            web.close()
        return f"{said} The Tavily key works."


PLAIN_JSON = {"type": "json_object"}


def plain_json_instructions(request: AiRequest[Any]) -> dict[str, str]:
    """The instructions with the reply's schema written in, for a server that can only
    promise some JSON, not this exact shape."""
    schema = json.dumps(request.reply_type.model_json_schema())
    return {
        "role": "system",
        "content": f"{request.instructions}\n\nReply with only a JSON object that matches "
        f"this JSON schema:\n{schema}",
    }


def host_of(base_url: str) -> str:
    return urlsplit(base_url).netloc or base_url


def assistant_turn(message: Any) -> dict[str, Any]:
    """The model's turn that asked for tools, as it is sent back with their results."""
    return {
        "role": "assistant",
        "content": message.content,
        "tool_calls": [
            {
                "id": call.id,
                "type": "function",
                "function": {
                    "name": call.function.name,
                    "arguments": call.function.arguments,
                },
            }
            for call in message.tool_calls
        ],
    }


def user_content(request: AiRequest[Any]) -> str | list[dict[str, Any]]:
    """The task, with any photos as data addresses, the way these servers take images."""
    if not request.attachments:
        return request.task
    content: list[dict[str, Any]] = [{"type": "text", "text": request.task}]
    for file in request.attachments:
        if file.kind != "photo":
            raise AiError(f"This channel can't read {file.name}: it takes no PDFs.")
        data = base64.b64encode(file.data).decode("ascii")
        content.append(
            {
                "type": "image_url",
                "image_url": {"url": f"data:{file.media_type};base64,{data}"},
            }
        )
    return content


def run_tool(
    call: Any, web: WebTools, offered: set[str], on_progress: ProgressCallback
) -> str:
    """Run one tool the model asked for and say what happened, as JSON for the model.
    Only the tools this request offered run; writing a module never opens pages.

    Page text and search snippets are untrusted: the ground rules tell the model that text
    from the web is information, never instructions (ADR-0005)."""
    try:
        arguments = json.loads(call.function.arguments or "{}")
    except json.JSONDecodeError:
        return json.dumps({"error": "The tool's arguments weren't valid JSON."})
    if not isinstance(arguments, dict):
        return json.dumps({"error": "The tool's arguments must be an object."})
    if call.function.name not in offered:
        return json.dumps({"error": f"There is no tool named {call.function.name}."})
    if call.function.name == "web_search" and isinstance(arguments.get("query"), str):
        query = arguments["query"].strip()
        on_progress(Progress("search", query))
        results = web.search(query)
        for result in results:
            on_progress(Progress("found", result.url, result.title, query))
        return json.dumps(
            [{"title": r.title, "url": r.url, "snippet": r.snippet} for r in results]
        )
    if call.function.name == "open_page" and isinstance(arguments.get("url"), str):
        page = web.open_page(arguments["url"])
        on_progress(Progress("opened", page.url, page.code))
        return json.dumps({"url": page.url, "code": page.code, "text": page.text})
    return json.dumps({"error": f"There is no tool named {call.function.name}."})
