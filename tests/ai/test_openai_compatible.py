"""Tests for the OpenAI-compatible channel. The OpenAI library runs for real, but its web
requests go to a fake server in the test, and the web tools are fakes."""

import json
from collections.abc import Callable
from typing import Any

import httpx2
import openai
import pytest
from pydantic import BaseModel

from learning_marathon.ai.channel import (
    AiError,
    AiRequest,
    Attachment,
    BadReplyError,
    ChannelUnavailableError,
)
from learning_marathon.ai.openai_compatible import (
    TEST_TIMEOUT_SECONDS,
    OpenAiCompatibleChannel,
)
from learning_marathon.ai.progress import Progress
from learning_marathon.ai.web_tools import OpenedPage, SearchResult, WebTools


class Capital(BaseModel):
    city: str


REQUEST = AiRequest("Answer geography questions.", "Capital of France?", Capital)
SEARCH_REQUEST = AiRequest("Check.", "Find it.", Capital, web_search=True)
CHECK_REQUEST = AiRequest(
    "Check.", "Open it.", Capital, web_search=True, open_pages=True
)
SERVER = "http://localhost:11434/v1"

type Handler = Callable[[httpx2.Request], httpx2.Response]


class FakeWeb(WebTools):
    def __init__(self, key: str) -> None:
        self.key = key
        self.searched: list[str] = []
        self.opened: list[str] = []
        self.closed = False

    def search(self, query: str, results: int = 5) -> list[SearchResult]:
        self.searched.append(query)
        return [SearchResult("Paris", "https://example.org/paris", "It's Paris.")]

    def open_page(self, url: str) -> OpenedPage:
        self.opened.append(url)
        return OpenedPage(url, "404")

    def close(self) -> None:
        self.closed = True


def completion(
    content: str | None = None,
    tool_calls: list[dict[str, Any]] | None = None,
    finish_reason: str = "stop",
) -> dict[str, Any]:
    message: dict[str, Any] = {"role": "assistant", "content": content}
    if tool_calls:
        message["tool_calls"] = tool_calls
    return {
        "id": "chatcmpl-1",
        "object": "chat.completion",
        "created": 1,
        "model": "llama3.3",
        "choices": [{"index": 0, "message": message, "finish_reason": finish_reason}],
    }


def call(
    name: str, arguments: dict[str, str], call_id: str = "call_1"
) -> dict[str, Any]:
    return {
        "id": call_id,
        "type": "function",
        "function": {"name": name, "arguments": json.dumps(arguments)},
    }


def server(*answers: dict[str, Any]) -> tuple[Handler, list[dict[str, Any]]]:
    sent: list[dict[str, Any]] = []
    queue = list(answers)

    def handle(request: httpx2.Request) -> httpx2.Response:
        sent.append(json.loads(request.content))
        return httpx2.Response(200, json=queue.pop(0))

    return handle, sent


class Setup:
    def __init__(
        self, handle: Handler, *, search_key: str | None = "tvly-test"
    ) -> None:
        self.webs: list[FakeWeb] = []

        def client(base_url: str, key: str) -> openai.OpenAI:
            transport = httpx2.MockTransport(handle)
            return openai.OpenAI(
                base_url=base_url,
                api_key=key,
                http_client=httpx2.Client(transport=transport),
                max_retries=0,
            )

        def web(key: str) -> FakeWeb:
            self.webs.append(FakeWeb(key))
            return self.webs[-1]

        self.channel = OpenAiCompatibleChannel(
            SERVER, "llama3.3", lambda: None, lambda: search_key, client, web
        )


def test_a_reply_must_come_back_in_its_exact_shape() -> None:
    handle, sent = server(completion(json.dumps({"city": "Paris"})))
    heard: list[Progress] = []
    assert Setup(handle).channel.run(REQUEST, heard.append) == Capital(city="Paris")
    body = sent[0]
    assert body["model"] == "llama3.3"
    assert body["messages"][0] == {
        "role": "system",
        "content": "Answer geography questions.",
    }
    assert body["response_format"]["type"] == "json_schema"
    assert body["response_format"]["json_schema"]["strict"] is True
    assert "tools" not in body
    assert heard == [Progress("ready", "llama3.3 at localhost:11434")]


def test_the_app_runs_the_search_the_model_asks_for() -> None:
    handle, sent = server(
        completion(
            "Searching.",
            [call("web_search", {"query": "capital of France"})],
            "tool_calls",
        ),
        completion(json.dumps({"city": "Paris"})),
    )
    setup = Setup(handle)
    heard: list[Progress] = []
    assert setup.channel.run(SEARCH_REQUEST, heard.append) == Capital(city="Paris")
    assert [tool["function"]["name"] for tool in sent[0]["tools"]] == ["web_search"]
    assert setup.webs[0].key == "tvly-test" and setup.webs[0].searched == [
        "capital of France"
    ]
    assert heard[1:] == [
        Progress("note", "Searching."),
        Progress("search", "capital of France"),
        Progress("found", "https://example.org/paris", "Paris", "capital of France"),
    ]
    # The second request carries the model's tool call and the search results.
    answered = sent[1]["messages"]
    assert answered[-2]["tool_calls"][0]["function"]["name"] == "web_search"
    assert (
        answered[-1]["role"] == "tool"
        and "example.org/paris" in answered[-1]["content"]
    )
    assert setup.webs[0].closed


def test_a_check_opens_pages_and_reports_their_codes() -> None:
    handle, sent = server(
        completion(None, [call("open_page", {"url": "https://example.org/gone"})]),
        completion(json.dumps({"city": "Paris"})),
    )
    setup = Setup(handle)
    heard: list[Progress] = []
    setup.channel.run(CHECK_REQUEST, heard.append)
    names = [tool["function"]["name"] for tool in sent[0]["tools"]]
    assert names == ["web_search", "open_page"]
    assert Progress("opened", "https://example.org/gone", "404") in heard


def test_web_search_needs_a_tavily_key() -> None:
    handle, sent = server()
    with pytest.raises(ChannelUnavailableError, match="needs a Tavily key"):
        Setup(handle, search_key=None).channel.run(SEARCH_REQUEST)
    assert sent == []


def test_a_server_without_schema_output_is_asked_for_plain_json() -> None:
    sent: list[dict[str, Any]] = []

    def handle(request: httpx2.Request) -> httpx2.Response:
        body = json.loads(request.content)
        sent.append(body)
        if body["response_format"]["type"] == "json_schema":
            return httpx2.Response(
                400, json={"error": {"message": "json_schema is not supported."}}
            )
        return httpx2.Response(200, json=completion(json.dumps({"city": "Paris"})))

    setup = Setup(handle)
    assert setup.channel.run(REQUEST) == Capital(city="Paris")
    assert [body["response_format"]["type"] for body in sent] == [
        "json_schema",
        "json_object",
    ]
    # The schema is written into the instructions instead.
    assert '"city"' in sent[1]["messages"][0]["content"]
    setup.channel.run(REQUEST)  # later calls skip the refused form
    assert [body["response_format"]["type"] for body in sent[2:]] == ["json_object"]


def test_a_plain_json_reply_of_the_wrong_shape_is_a_bad_reply() -> None:
    def handle(request: httpx2.Request) -> httpx2.Response:
        if json.loads(request.content)["response_format"]["type"] == "json_schema":
            return httpx2.Response(400, json={"error": {"message": "unsupported"}})
        return httpx2.Response(200, json=completion(json.dumps({"town": "Paris"})))

    with pytest.raises(BadReplyError):  # the guardrails then try once more
        Setup(handle).channel.run(REQUEST)


def test_a_server_that_refuses_both_forms_says_why() -> None:
    def handle(_: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(400, json={"error": {"message": "Bad model input."}})

    with pytest.raises(AiError, match="Bad model input"):
        Setup(handle).channel.run(REQUEST)


def test_a_server_that_isnt_running_is_explained() -> None:
    def handle(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError("refused", request=request)

    with pytest.raises(ChannelUnavailableError, match="Couldn't reach the server"):
        Setup(handle).channel.run(REQUEST)


def test_a_missing_address_or_model_says_where_to_add_it() -> None:
    channel = OpenAiCompatibleChannel("", "", lambda: None, lambda: None)
    with pytest.raises(ChannelUnavailableError, match="Global settings"):
        channel.run(REQUEST)


def test_the_test_lists_the_models_and_tries_the_search_key() -> None:
    def handle(request: httpx2.Request) -> httpx2.Response:
        assert request.url.path == "/v1/models"
        return httpx2.Response(
            200,
            json={
                "object": "list",
                "data": [
                    {
                        "id": "llama3.3",
                        "object": "model",
                        "created": 1,
                        "owned_by": "me",
                    }
                ],
            },
        )

    setup = Setup(handle)
    said = setup.channel.test()
    assert "has llama3.3" in said and "Tavily key works" in said
    assert setup.webs[0].searched  # one search, to check the key
    assert "Add a Tavily key" in Setup(handle, search_key=None).channel.test()


def test_a_tool_that_wasnt_offered_doesnt_run() -> None:
    handle, sent = server(
        completion(None, [call("open_page", {"url": "https://example.org/x"})]),
        completion(json.dumps({"city": "Paris"})),
    )
    setup = Setup(handle)
    setup.channel.run(SEARCH_REQUEST)  # writing a module: search only
    assert setup.webs[0].opened == []
    assert "no tool named open_page" in sent[1]["messages"][-1]["content"]


def test_closing_the_app_stops_the_tool_loop() -> None:
    handle, sent = server(
        completion(
            None,
            [
                call("web_search", {"query": "one"}, "call_1"),
                call("web_search", {"query": "two"}, "call_2"),
            ],
        ),
    )
    setup = Setup(handle)
    heard: list[Progress] = []

    def hear(progress: Progress) -> None:
        heard.append(progress)
        if progress.kind == "found":
            setup.channel.cancel()  # the window closes during the first search

    with pytest.raises(AiError, match="cancelled"):
        setup.channel.run(SEARCH_REQUEST, hear)
    assert setup.webs[0].searched == ["one"]  # the second search never ran
    assert len(sent) == 1


class Closable:
    def __init__(self) -> None:
        self.closed = False

    def close(self) -> None:
        self.closed = True


def test_cancel_closes_every_call_running_side_by_side() -> None:
    # A chat reply can run beside a module write; closing the window stops both.
    channel = OpenAiCompatibleChannel("", "", lambda: None, lambda: None)
    clients, webs = [Closable(), Closable()], [Closable(), Closable()]
    channel.clients_in_use.update(clients)  # type: ignore[arg-type]
    channel.webs_in_use.update(webs)  # type: ignore[arg-type]
    channel.cancel()
    assert all(item.closed for item in clients + webs)


def test_a_photo_goes_as_a_data_address_and_a_pdf_is_refused() -> None:
    handle, sent = server(completion(json.dumps({"city": "Paris"})))
    photo = Attachment("photo", "image/png", b"png", "lake.png")
    request = AiRequest("Look.", "What is here?", Capital, attachments=(photo,))
    Setup(handle).channel.run(request)
    text_part, image = sent[0]["messages"][1]["content"]
    assert text_part == {"type": "text", "text": "What is here?"}
    assert image["image_url"]["url"] == "data:image/png;base64,cG5n"

    pdf = Attachment("pdf", "application/pdf", b"pdf", "notes.pdf")
    with pytest.raises(AiError, match="takes no PDFs"):
        Setup(handle).channel.run(
            AiRequest("Look.", "What?", Capital, attachments=(pdf,))
        )
    assert OpenAiCompatibleChannel("", "", lambda: None, lambda: None).reads == {
        "photo"
    }


def test_the_test_gives_up_fast_on_an_address_that_never_answers() -> None:
    tries: list[object] = []

    def handle(request: httpx2.Request) -> httpx2.Response:
        tries.append(request.extensions["timeout"]["read"])
        raise httpx2.ConnectTimeout("no answer", request=request)

    def client(base_url: str, key: str) -> openai.OpenAI:
        # Built like the app's own client, which waits long and tries again for a run.
        return openai.OpenAI(
            base_url=base_url,
            api_key=key,
            http_client=httpx2.Client(transport=httpx2.MockTransport(handle)),
            timeout=600,
            max_retries=2,
        )

    channel = OpenAiCompatibleChannel(
        SERVER, "llama3.3", lambda: None, lambda: None, client
    )
    with pytest.raises(ChannelUnavailableError):
        channel.test()
    assert tries == [TEST_TIMEOUT_SECONDS]  # one short try, no retries
