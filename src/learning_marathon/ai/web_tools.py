"""The app's own web search and page opening, for channels whose servers have neither (ADR-0007).

Search goes to Tavily with the learner's own Tavily key. Pages are downloaded by the app
itself, so it sees each page's real HTTP code. Only public web addresses are opened: an address
on this computer or the home network is refused, so a page can't trick the AI into reading
them.
"""

import ipaddress
import socket
from collections.abc import Callable
from dataclasses import dataclass
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

import httpx2

from learning_marathon.ai.channel import AiError, ChannelUnavailableError

TAVILY_URL = "https://api.tavily.com/search"
RESULTS_PER_SEARCH = 5
TIMEOUT_SECONDS = 20
MAX_REDIRECTS = 5
MAX_PAGE_BYTES = 2_000_000
MAX_PAGE_CHARACTERS = 20_000
# Codes the app gives a page it didn't load at all; none of them count as loaded.
REFUSED = "refused"  # not a public web address
FAILED = "failed"  # no answer from the site
UNREADABLE = "unreadable"  # not a web page or plain text

type Resolver = Callable[[str], list[str]]


@dataclass(frozen=True)
class SearchResult:
    title: str
    url: str
    snippet: str


@dataclass(frozen=True)
class OpenedPage:
    url: str
    code: str  # the site's HTTP code, such as "200" or "404", or one of the app's own
    text: str = ""


def resolve(host: str) -> list[str]:
    """Every address the host name points to."""
    return [str(info[4][0]) for info in socket.getaddrinfo(host, None)]


class WebTools:
    def __init__(
        self,
        search_key: str,
        client: httpx2.Client | None = None,
        resolver: Resolver = resolve,
    ) -> None:
        self.search_key = search_key
        # Redirects are followed by hand, so each new address is checked before it is opened.
        self.http = client or httpx2.Client(
            timeout=TIMEOUT_SECONDS, follow_redirects=False
        )
        self.resolver = resolver

    def close(self) -> None:
        self.http.close()

    def search(
        self, query: str, results: int = RESULTS_PER_SEARCH
    ) -> list[SearchResult]:
        try:
            response = self.http.post(
                TAVILY_URL,
                headers={"Authorization": f"Bearer {self.search_key}"},
                json={"query": query, "max_results": results},
            )
        except httpx2.HTTPError as error:
            raise AiError(f"Couldn't reach Tavily: {error}") from error
        if response.status_code == 401:
            raise ChannelUnavailableError(
                "Tavily refused the search key. Check it in Global settings."
            )
        if response.status_code in {429, 432, 433}:
            raise AiError("Tavily's searches are used up for now; try again later.")
        if response.status_code != 200:
            raise AiError(f"Tavily returned an error ({response.status_code}).")
        try:
            answer = response.json()
        except ValueError as error:
            raise AiError("Tavily's answer couldn't be read.") from error
        found = answer.get("results") if isinstance(answer, dict) else None
        return [
            SearchResult(
                str(item.get("title", "")), item["url"], str(item.get("content", ""))
            )
            for item in (found if isinstance(found, list) else [])
            if isinstance(item, dict) and isinstance(item.get("url"), str)
        ]

    def open_page(self, url: str) -> OpenedPage:
        """Download a page and return its text, following redirects that stay public."""
        address = url.strip()
        for _ in range(MAX_REDIRECTS + 1):
            if not self.is_public(address):
                return OpenedPage(url, REFUSED)
            try:
                with self.http.stream("GET", address) as response:
                    # The host's name could point somewhere else by the time the app
                    # connects, so the address it really reached is checked too.
                    if not reached_public_address(response):
                        return OpenedPage(url, REFUSED)
                    if response.is_redirect and "location" in response.headers:
                        address = urljoin(address, response.headers["location"])
                        continue
                    code = str(response.status_code)
                    kind = response.headers.get("content-type", "").lower()
                    if response.status_code != 200:
                        return OpenedPage(url, code)
                    if "html" not in kind and "text/plain" not in kind:
                        return OpenedPage(url, UNREADABLE)
                    body = read_capped(response)
            except (httpx2.HTTPError, httpx2.InvalidURL):
                return OpenedPage(url, FAILED)
            text = page_text(body) if "html" in kind else body
            return OpenedPage(url, code, text[:MAX_PAGE_CHARACTERS])
        return OpenedPage(url, FAILED)  # too many redirects

    def is_public(self, url: str) -> bool:
        """True for an http or https address whose host is on the public internet."""
        try:
            parts = urlsplit(url)
            host = parts.hostname
        except ValueError:
            return False
        if parts.scheme not in {"http", "https"} or not host:
            return False
        try:
            addresses = self.resolver(host)
        except (OSError, ValueError):  # including a name that isn't a valid host name
            return False
        return bool(addresses) and all(is_public_address(a) for a in addresses)


# IPv6 ranges that carry an IPv4 address inside them, which `is_global` doesn't look into.
EMBEDDED_IPV4 = [
    ipaddress.ip_network("::/96"),  # the old IPv4-compatible form
    ipaddress.ip_network("64:ff9b::/96"),  # NAT64
]


def is_public_address(address: str) -> bool:
    try:
        ip = ipaddress.ip_address(address.split("%")[0])
    except ValueError:
        return False
    if isinstance(ip, ipaddress.IPv6Address):
        if ip.ipv4_mapped is not None:
            ip = ip.ipv4_mapped
        elif any(ip in network for network in EMBEDDED_IPV4):
            ip = ipaddress.IPv4Address(int(ip) & 0xFFFFFFFF)
    return ip.is_global


def reached_public_address(response: httpx2.Response) -> bool:
    """Whether the connection went to a public address. A fake transport in tests has no
    connection to look at, so there is nothing to refuse."""
    stream = response.extensions.get("network_stream")
    if stream is None:
        return True
    reached = stream.get_extra_info("server_addr")
    return not reached or is_public_address(str(reached[0]))


def read_capped(response: httpx2.Response) -> str:
    """The body as text, cut off at MAX_PAGE_BYTES so a huge download can't fill memory."""
    chunks: list[bytes] = []
    size = 0
    for chunk in response.iter_bytes():
        chunks.append(chunk)
        size += len(chunk)
        if size >= MAX_PAGE_BYTES:
            break
    encoding = response.encoding or "utf-8"
    return b"".join(chunks)[:MAX_PAGE_BYTES].decode(encoding, errors="replace")


SKIPPED_TAGS = {"script", "style", "noscript", "template", "svg", "head"}
BLOCK_TAGS = {
    "p", "div", "br", "li", "tr", "section", "article", "header", "footer",
    "h1", "h2", "h3", "h4", "h5", "h6", "pre", "blockquote", "table", "ul", "ol",
}  # fmt: skip


class TextOfPage(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self.skipping = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in SKIPPED_TAGS:
            self.skipping += 1
        elif tag in BLOCK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in SKIPPED_TAGS and self.skipping:
            self.skipping -= 1
        elif tag in BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self.skipping:
            self.parts.append(data)


def page_text(html: str) -> str:
    """The readable text of a web page: no scripts, styles or tags, one line per block."""
    parser = TextOfPage()
    parser.feed(html)
    lines = (" ".join(line.split()) for line in "".join(parser.parts).splitlines())
    return "\n".join(line for line in lines if line)
