"""Tests for the app's own web search and page opening, against a fake web."""

import json
from collections.abc import Callable

import httpx2
import pytest

from learning_marathon.ai.channel import AiError, ChannelUnavailableError
from learning_marathon.ai.web_tools import (
    FAILED,
    NOT_ALLOWED,
    REFUSED,
    UNREADABLE,
    USER_AGENT,
    OpenedPage,
    Robots,
    SearchResult,
    WebTools,
    is_public_address,
    page_text,
)

type Handler = Callable[[httpx2.Request], httpx2.Response]
PUBLIC = "93.184.215.14"


def tools(handle: Handler, addresses: dict[str, str] | None = None) -> WebTools:
    known = addresses or {}
    return WebTools(
        "tvly-test",
        httpx2.Client(transport=httpx2.MockTransport(handle)),
        lambda host: [known.get(host, PUBLIC)],
    )


def test_a_search_sends_the_key_and_returns_each_result() -> None:
    def handle(request: httpx2.Request) -> httpx2.Response:
        assert request.headers["authorization"] == "Bearer tvly-test"
        assert json.loads(request.content) == {"query": "wash", "max_results": 5}
        return httpx2.Response(
            200,
            json={
                "results": [
                    {
                        "title": "Washes",
                        "url": "https://example.org/w",
                        "content": "Flat.",
                    },
                    {"title": "No address"},
                ]
            },
        )

    assert tools(handle).search("wash") == [
        SearchResult("Washes", "https://example.org/w", "Flat.")
    ]


def test_a_refused_search_key_says_where_to_fix_it() -> None:
    with pytest.raises(ChannelUnavailableError, match="Tavily refused"):
        tools(lambda _: httpx2.Response(401)).search("wash")
    with pytest.raises(AiError, match="used up"):
        tools(lambda _: httpx2.Response(432)).search("wash")


def page(html: str, code: int = 200, kind: str = "text/html") -> Handler:
    return lambda _: httpx2.Response(
        code, headers={"content-type": kind}, content=html.encode()
    )


def test_a_page_is_read_as_its_text() -> None:
    html = (
        "<html><head><title>T</title><style>p {}</style></head><body>"
        "<script>alert(1)</script><h1>Flat wash</h1><p>One   even layer.</p></body></html>"
    )
    opened = tools(page(html)).open_page("https://example.org/wash")
    assert opened == OpenedPage(
        "https://example.org/wash", "200", "Flat wash\nOne even layer."
    )


def test_a_missing_page_keeps_its_code() -> None:
    assert tools(page("Not here", 404)).open_page("https://example.org/x").code == "404"


def test_only_web_pages_and_plain_text_are_read() -> None:
    opened = tools(page("%PDF", kind="application/pdf")).open_page(
        "https://e.org/a.pdf"
    )
    assert opened.code == UNREADABLE


@pytest.mark.parametrize(
    "url",
    [
        "http://localhost:8080/admin",
        "http://192.168.1.1/",
        "file:///C:/Users/me/secret.txt",
        "ftp://example.org/file",
    ],
)
def test_addresses_off_the_public_web_are_never_opened(url: str) -> None:
    opened_any: list[str] = []

    def handle(request: httpx2.Request) -> httpx2.Response:
        opened_any.append(str(request.url))
        return httpx2.Response(200)

    addresses = {"localhost": "127.0.0.1", "192.168.1.1": "192.168.1.1"}
    assert tools(handle, addresses).open_page(url).code == REFUSED
    assert opened_any == []


def test_a_redirect_to_the_home_network_is_refused() -> None:
    def handle(request: httpx2.Request) -> httpx2.Response:
        if request.url.host == "example.org":
            return httpx2.Response(302, headers={"location": "http://router.home/"})
        raise AssertionError("the private address must not be opened")

    opened = tools(handle, {"router.home": "10.0.0.1"}).open_page(
        "https://example.org/"
    )
    assert opened.code == REFUSED


def test_a_public_redirect_is_followed() -> None:
    def handle(request: httpx2.Request) -> httpx2.Response:
        if request.url.path == "/old":
            return httpx2.Response(301, headers={"location": "/new"})
        return httpx2.Response(
            200, headers={"content-type": "text/plain"}, content=b"Hi"
        )

    assert tools(handle).open_page("https://example.org/old").text == "Hi"


def test_a_site_that_doesnt_answer_is_reported() -> None:
    def handle(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectTimeout("slow", request=request)

    assert tools(handle).open_page("https://example.org/").code == FAILED


def test_page_text_drops_scripts_and_keeps_blocks_apart() -> None:
    assert page_text("<div>A</div><div>B<script>x</script></div>") == "A\nB"


@pytest.mark.parametrize(
    ("address", "public"),
    [
        ("8.8.8.8", True),
        ("::ffff:127.0.0.1", False),  # IPv4 inside IPv6
        ("::127.0.0.1", False),  # the old IPv4-compatible form
        ("64:ff9b::c0a8:101", False),  # NAT64 of 192.168.1.1
        ("169.254.169.254", False),  # link-local
        ("not an address", False),
    ],
)
def test_addresses_are_judged_by_where_they_really_lead(
    address: str, public: bool
) -> None:
    assert is_public_address(address) is public


class Connection:
    def __init__(self, address: str) -> None:
        self.address = address

    def get_extra_info(self, name: str) -> object:
        return (self.address, 443) if name == "server_addr" else None


def test_a_name_that_leads_home_at_connect_time_is_refused() -> None:
    # The name looked public when checked, but the connection went to the home network.
    def handle(_: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(
            200,
            headers={"content-type": "text/plain"},
            content=b"router admin",
            extensions={"network_stream": Connection("192.168.1.1")},
        )

    assert tools(handle).open_page("https://rebind.example/").code == REFUSED


def test_strange_addresses_fail_quietly() -> None:
    long_label = "https://" + "a" * 64 + ".com/"
    real_resolver = WebTools(
        "k", httpx2.Client(transport=httpx2.MockTransport(page("")))
    )
    assert real_resolver.open_page(long_label).code == REFUSED
    assert tools(page("Hi")).open_page("http://exa\tmple.com/").code == FAILED


def test_an_odd_tavily_answer_gives_no_results() -> None:
    assert (
        tools(lambda _: httpx2.Response(200, json=["not", "a", "dict"])).search("x")
        == []
    )


def site(robots: str | None, robots_code: int = 200) -> tuple[Handler, list[str]]:
    """A site with this robots.txt (None: it has none) and one page, and who asked."""
    asked: list[str] = []

    def handle(request: httpx2.Request) -> httpx2.Response:
        asked.append(f"{request.url.path} {request.headers['user-agent']}")
        if request.url.path == "/robots.txt":
            if robots is None:
                return httpx2.Response(404)
            return httpx2.Response(robots_code, text=robots)
        return httpx2.Response(
            200, headers={"content-type": "text/plain"}, content=b"Hi"
        )

    return handle, asked


def test_the_app_asks_under_its_own_name_and_reads_robots_first() -> None:
    handle, asked = site("User-agent: *\nAllow: /")
    assert tools(handle).open_page("https://example.org/page").code == "200"
    assert [line.split(" ")[0] for line in asked] == ["/robots.txt", "/page"]
    assert all(line.split(" ", 1)[1] == USER_AGENT for line in asked)
    assert USER_AGENT.startswith("LearningMarathon/")


@pytest.mark.parametrize(
    "robots",
    [
        "User-agent: LearningMarathon\nDisallow: /",
        "User-agent: *\nDisallow: /page",
        "User-agent: *\nContent-Signal: search=yes, ai-input=no\nAllow: /",
        "User-agent: LearningMarathon\nContent-Signal: ai-input=no\n",
    ],
)
def test_a_site_that_says_no_is_left_unread(robots: str) -> None:
    handle, asked = site(robots)
    assert tools(handle).open_page("https://example.org/page").code == NOT_ALLOWED
    assert [line.split(" ")[0] for line in asked] == ["/robots.txt"]  # never the page


@pytest.mark.parametrize(
    "robots",
    [
        None,  # no robots.txt: no rules
        "User-agent: *\nContent-Signal: search=yes,ai-train=no,use=reference\nAllow: /",
        "User-agent: Amazonbot\nContent-Signal: ai-input=no\nDisallow: /",
    ],
)
def test_a_site_that_doesnt_say_no_is_read(robots: str | None) -> None:
    handle, _ = site(robots)
    assert tools(handle).open_page("https://example.org/page").code == "200"


def test_a_site_whose_robots_txt_fails_is_left_unread() -> None:
    handle, _ = site("oops", robots_code=503)
    assert tools(handle).open_page("https://example.org/page").code == NOT_ALLOWED


def test_robots_is_read_once_per_site() -> None:
    handle, asked = site("User-agent: *\nAllow: /")
    reader = tools(handle)
    reader.open_page("https://example.org/a")
    reader.open_page("https://example.org/b")
    assert [line.split(" ")[0] for line in asked] == ["/robots.txt", "/a", "/b"]


CLOUDFLARE_LAYOUT = """\
# BEGIN Cloudflare Managed content
User-agent: *
Content-Signal: search=yes,ai-train=no
Allow: /
# END Cloudflare Managed Content

User-agent: *
Disallow: /private/
"""


@pytest.mark.parametrize(
    ("robots", "path", "allowed"),
    [
        (CLOUDFLARE_LAYOUT, "/private/x", False),  # the site's own group still counts
        (CLOUDFLARE_LAYOUT, "/manual/x", True),
        (
            "User-agent: *\nAllow: /\nDisallow: /private/",
            "/private/x",
            False,
        ),  # longest wins
        ("User-agent: *\nDisallow: /\nAllow: /manual/", "/manual/x", True),
        ("User-agent: *\nDisallow: /p\nAllow: /p", "/page", True),  # a tie: Allow wins
        ("User-agent: *\nDisallow: /*.pdf$", "/files/a.pdf", False),
        ("User-agent: *\nDisallow: /*.pdf$", "/files/a.pdf.html", True),
        ("User-agent: LearningMarathon\n\nDisallow: /", "/x", False),  # a blank line
        (
            "User-agent: LearningMarathon/1.0\nDisallow: /",
            "/x",
            False,
        ),  # with a version
        ("User-agent: OtherBot\nDisallow: /\n\nUser-agent: *\nAllow: /", "/x", True),
        ("User-agent: *\nDisallow:", "/x", True),  # an empty rule disallows nothing
    ],
)
def test_robots_rules_are_read_as_rfc_9309_says(
    robots: str, path: str, allowed: bool
) -> None:
    assert Robots(robots).allows(f"https://example.org{path}") is allowed


def test_a_robots_txt_that_moves_is_followed() -> None:
    def handle(request: httpx2.Request) -> httpx2.Response:
        if request.url.path == "/robots.txt" and request.url.host == "example.org":
            return httpx2.Response(
                301, headers={"location": "https://www.example.org/robots.txt"}
            )
        if request.url.path == "/robots.txt":
            return httpx2.Response(200, text="User-agent: *\nDisallow: /")
        return httpx2.Response(
            200, headers={"content-type": "text/plain"}, content=b"Hi"
        )

    assert tools(handle).open_page("https://example.org/page").code == NOT_ALLOWED


def test_a_site_that_doesnt_answer_for_robots_txt_fails_quietly() -> None:
    def handle(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError("down", request=request)

    assert tools(handle).open_page("https://example.org/page").code == FAILED
