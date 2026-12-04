"""Tests for the Anthropic API channel. The Anthropic library runs for real, but its web
requests go to a fake server in the test, so nothing is sent and nothing is billed."""

import json
from collections.abc import Callable, Iterator
from typing import Any

import anthropic
import httpx2
import pytest
from pydantic import BaseModel

from learning_marathon.ai.anthropic_api import TEST_TIMEOUT_SECONDS, AnthropicChannel
from learning_marathon.ai.channel import (
    AiError,
    AiRequest,
    Attachment,
    ChannelUnavailableError,
    Tier,
)
from learning_marathon.ai.progress import Progress


class Capital(BaseModel):
    city: str


REQUEST = AiRequest("Answer geography questions.", "Capital of France?", Capital)
SEARCH_REQUEST = AiRequest("Check.", "Find it.", Capital, web_search=True)
CHECK_REQUEST = AiRequest(
    "Check.", "Open it.", Capital, Tier.STRONG, web_search=True, open_pages=True
)
REPLY_TEXT = json.dumps({"city": "Paris"})

type Handler = Callable[[httpx2.Request], httpx2.Response]


def sse(blocks: list[dict[str, Any]], stop_reason: str = "end_turn") -> bytes:
    """A streamed answer made of these blocks, in the events Anthropic's API sends."""
    events: list[tuple[str, dict[str, Any]]] = [
        (
            "message_start",
            {
                "type": "message_start",
                "message": {
                    "id": "msg_1",
                    "type": "message",
                    "role": "assistant",
                    "model": "claude-sonnet-5-5",
                    "content": [],
                    "stop_reason": None,
                    "stop_sequence": None,
                    "usage": {"input_tokens": 10, "output_tokens": 1},
                },
            },
        )
    ]
    for index, block in enumerate(blocks):
        if block["type"] == "text":
            start = {"type": "text", "text": ""}
            delta = {"type": "text_delta", "text": block["text"]}
        elif block["type"] == "server_tool_use":
            start = {**block, "input": {}}
            delta = {
                "type": "input_json_delta",
                "partial_json": json.dumps(block["input"]),
            }
        else:
            start, delta = block, None
        events.append(
            (
                "content_block_start",
                {"type": "content_block_start", "index": index, "content_block": start},
            )
        )
        if delta is not None:
            events.append(
                (
                    "content_block_delta",
                    {"type": "content_block_delta", "index": index, "delta": delta},
                )
            )
        events.append(
            ("content_block_stop", {"type": "content_block_stop", "index": index})
        )
    events.append(
        (
            "message_delta",
            {
                "type": "message_delta",
                "delta": {"stop_reason": stop_reason, "stop_sequence": None},
                "usage": {"output_tokens": 20},
            },
        )
    )
    events.append(("message_stop", {"type": "message_stop"}))
    return "".join(
        f"event: {name}\ndata: {json.dumps(data)}\n\n" for name, data in events
    ).encode()


def streamed(*answers: bytes) -> tuple[Handler, list[dict[str, Any]]]:
    """A fake server that streams these answers in turn, and the requests it got."""
    sent: list[dict[str, Any]] = []
    queue = list(answers)

    def handle(request: httpx2.Request) -> httpx2.Response:
        sent.append(json.loads(request.content))
        return httpx2.Response(
            200, headers={"content-type": "text/event-stream"}, content=queue.pop(0)
        )

    return handle, sent


def channel_for(handle: Handler, key: str | None = "sk-test") -> AnthropicChannel:
    def client(api_key: str) -> anthropic.Anthropic:
        transport = httpx2.MockTransport(handle)
        return anthropic.Anthropic(
            api_key=api_key,
            http_client=httpx2.Client(transport=transport),
            max_retries=0,
        )

    return AnthropicChannel(lambda: key, client_factory=client)


def text(value: str) -> dict[str, Any]:
    return {"type": "text", "text": value}


def search(query: str) -> dict[str, Any]:
    return {
        "type": "server_tool_use",
        "id": "srvtoolu_1",
        "name": "web_search",
        "input": {"query": query},
    }


def results(*links: tuple[str, str]) -> dict[str, Any]:
    return {
        "type": "web_search_tool_result",
        "tool_use_id": "srvtoolu_1",
        "content": [
            {
                "type": "web_search_result",
                "url": url,
                "title": title,
                "encrypted_content": "x",
                "page_age": None,
            }
            for url, title in links
        ],
    }


def fetch(url: str, call_id: str) -> dict[str, Any]:
    return {
        "type": "server_tool_use",
        "id": call_id,
        "name": "web_fetch",
        "input": {"url": url},
    }


def test_a_reply_comes_back_in_its_exact_shape() -> None:
    handle, sent = streamed(sse([text(REPLY_TEXT)]))
    heard: list[Progress] = []
    assert channel_for(handle).run(REQUEST, heard.append) == Capital(city="Paris")
    body = sent[0]
    assert body["model"] == "claude-sonnet-5-5"
    assert body["system"] == "Answer geography questions."
    assert body["output_config"]["format"]["type"] == "json_schema"
    assert "tools" not in body  # no tools unless the request asks for the web
    assert heard == [Progress("ready", "Anthropic API (claude-sonnet-5-5)")]


def test_searches_and_their_results_are_reported_as_they_come() -> None:
    answer = sse(
        [
            text("Let me look that up."),
            search("capital of France"),
            results(("https://example.org/paris", "Paris")),
            text(REPLY_TEXT),
        ]
    )
    handle, sent = streamed(answer)
    heard: list[Progress] = []
    channel_for(handle).run(SEARCH_REQUEST, heard.append)
    assert [tool["name"] for tool in sent[0]["tools"]] == ["web_search"]
    assert heard[1:] == [
        Progress("note", "Let me look that up."),
        Progress("search", "capital of France"),
        Progress("found", "https://example.org/paris", "Paris", "capital of France"),
    ]


def test_a_check_opens_pages_on_the_stronger_model() -> None:
    answer = sse(
        [
            fetch("https://example.org/ok", "srvtoolu_a"),
            {
                "type": "web_fetch_tool_result",
                "tool_use_id": "srvtoolu_a",
                "content": {
                    "type": "web_fetch_result",
                    "url": "https://example.org/ok",
                    "content": {
                        "type": "document",
                        "source": {
                            "type": "text",
                            "media_type": "text/plain",
                            "data": "Hello",
                        },
                    },
                },
            },
            fetch("https://example.org/gone", "srvtoolu_b"),
            {
                "type": "web_fetch_tool_result",
                "tool_use_id": "srvtoolu_b",
                "content": {
                    "type": "web_fetch_tool_result_error",
                    "error_code": "url_not_accessible",
                },
            },
            text(REPLY_TEXT),
        ]
    )
    handle, sent = streamed(answer)
    heard: list[Progress] = []
    channel_for(handle).run(CHECK_REQUEST, heard.append)
    assert sent[0]["model"] == "claude-opus-5-5"
    assert [tool["name"] for tool in sent[0]["tools"]] == ["web_search", "web_fetch"]
    # A page that loaded reads "200"; a failed one keeps its error name, never "200".
    assert [p for p in heard if p.kind == "opened"] == [
        Progress("opened", "https://example.org/ok", "200"),
        Progress("opened", "https://example.org/gone", "url_not_accessible"),
    ]


def test_a_paused_turn_is_sent_back_to_carry_on() -> None:
    first = sse(
        [search("capital"), results(("https://example.org/a", "A"))], "pause_turn"
    )
    handle, sent = streamed(first, sse([text(REPLY_TEXT)]))
    assert channel_for(handle).run(SEARCH_REQUEST) == Capital(city="Paris")
    assert len(sent) == 2
    resumed = sent[1]["messages"]
    assert resumed[-1]["role"] == "assistant"
    assert [block["type"] for block in resumed[-1]["content"]] == [
        "server_tool_use",
        "web_search_tool_result",
    ]


def test_without_a_key_the_channel_says_where_to_add_one() -> None:
    handle, sent = streamed()
    with pytest.raises(ChannelUnavailableError, match="Add one in Global settings"):
        channel_for(handle, key=None).run(REQUEST)
    assert sent == []  # nothing was sent


def error_reply(status: int, message: str) -> Handler:
    def handle(_: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(
            status,
            json={"type": "error", "error": {"type": "error", "message": message}},
        )

    return handle


def test_a_refused_key_is_explained() -> None:
    with pytest.raises(ChannelUnavailableError, match="refused the API key"):
        channel_for(error_reply(401, "invalid x-api-key")).run(REQUEST)


def test_other_errors_keep_anthropics_own_words() -> None:
    with pytest.raises(AiError, match="credit balance is too low"):
        channel_for(error_reply(400, "Your credit balance is too low.")).run(REQUEST)


def test_a_refusal_is_not_taken_as_a_reply() -> None:
    handle, _ = streamed(sse([text("{}")], "refusal"))
    with pytest.raises(AiError, match="declined"):
        channel_for(handle).run(REQUEST)


def test_the_key_test_asks_for_both_models_without_using_the_ai() -> None:
    asked: list[str] = []

    def handle(request: httpx2.Request) -> httpx2.Response:
        asked.append(f"{request.method} {request.url.path}")
        model = request.url.path.rsplit("/", 1)[-1]
        return httpx2.Response(
            200,
            json={
                "type": "model",
                "id": model,
                "display_name": model,
                "created_at": "2026-01-01T00:00:00Z",
            },
        )

    assert "key works" in channel_for(handle).test()
    assert asked == [
        "GET /v1/models/claude-sonnet-5-5",
        "GET /v1/models/claude-opus-5-5",
    ]


def test_a_reply_split_over_text_blocks_is_joined() -> None:
    answer = sse(
        [
            text("A note first."),
            search("capital"),
            results(("https://example.org/a", "A")),
            text('{"city": '),
            text('"Paris"}'),
        ]
    )
    handle, _ = streamed(answer)
    assert channel_for(handle).run(SEARCH_REQUEST) == Capital(city="Paris")


def test_an_opened_page_is_reported_by_the_address_asked_for() -> None:
    answer = sse(
        [
            fetch("http://example.org/page", "srvtoolu_a"),
            {
                "type": "web_fetch_tool_result",
                "tool_use_id": "srvtoolu_a",
                "content": {
                    "type": "web_fetch_result",
                    "url": "https://www.example.org/page",  # after a redirect
                    "content": {
                        "type": "document",
                        "source": {
                            "type": "text",
                            "media_type": "text/plain",
                            "data": "Hi",
                        },
                    },
                },
            },
            text(REPLY_TEXT),
        ]
    )
    handle, _ = streamed(answer)
    heard: list[Progress] = []
    channel_for(handle).run(CHECK_REQUEST, heard.append)
    assert Progress("opened", "http://example.org/page", "200") in heard


def test_a_connection_that_drops_mid_answer_is_an_ai_error() -> None:
    whole = sse([text(REPLY_TEXT)])

    def dropping() -> Iterator[bytes]:
        yield whole[:200]
        raise httpx2.RemoteProtocolError("peer closed connection")

    def handle(_: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(
            200, headers={"content-type": "text/event-stream"}, content=dropping()
        )

    with pytest.raises(AiError, match="connection to Anthropic broke"):
        channel_for(handle).run(REQUEST)


class Closable:
    def __init__(self) -> None:
        self.closed = False

    def close(self) -> None:
        self.closed = True


def test_cancel_closes_every_call_running_side_by_side() -> None:
    # A chat reply can stream beside a module write; closing the window stops both.
    channel = AnthropicChannel(lambda: "sk-test")
    streams = [Closable(), Closable()]
    channel.streams.update(streams)
    channel.cancel()
    assert all(stream.closed for stream in streams)


def test_photos_and_pdfs_go_with_the_task_as_content_blocks() -> None:
    handle, sent = streamed(sse([text(REPLY_TEXT)]))
    photo = Attachment("photo", "image/jpeg", b"jpg", "tree.jpg")
    pdf = Attachment("pdf", "application/pdf", b"pdf", "notes.pdf")
    request = AiRequest("Look.", "What is here?", Capital, attachments=(photo, pdf))
    channel_for(handle).run(request)
    content = sent[0]["messages"][0]["content"]
    assert content[0] == {"type": "text", "text": "What is here?"}
    assert [block["type"] for block in content[1:]] == ["image", "document"]
    assert content[1]["source"]["media_type"] == "image/jpeg"


def test_the_test_gives_up_fast_when_anthropic_doesnt_answer() -> None:
    tries: list[object] = []

    def handle(request: httpx2.Request) -> httpx2.Response:
        tries.append(request.extensions["timeout"]["read"])
        raise httpx2.ConnectTimeout("no answer", request=request)

    def client(api_key: str) -> anthropic.Anthropic:
        # Built like the app's own client, which waits long and tries again for a run.
        return anthropic.Anthropic(
            api_key=api_key,
            http_client=httpx2.Client(transport=httpx2.MockTransport(handle)),
            timeout=600,
            max_retries=2,
        )

    with pytest.raises(AiError):
        AnthropicChannel(lambda: "sk-test", client_factory=client).test()
    assert tries == [TEST_TIMEOUT_SECONDS]  # one short try, no retries
