"""The app's own web search and page opening, for channels whose servers have neither (ADR-0007).

Search goes to Tavily with the learner's own Tavily key. Pages are downloaded by the app
itself, so it sees each page's real HTTP code. Only public web addresses are opened: an address
on this computer or the home network is refused, so a page can't trick the AI into reading
them.

The app reads pages under its own name and follows each site's robots.txt (ADR-0008): a site
that forbids the app, or says its pages may not be given to an AI ("ai-input=no"), is left
unread.
"""

import ipaddress
import re
import socket
from collections.abc import Callable
from dataclasses import dataclass
from html.parser import HTMLParser
from importlib.metadata import PackageNotFoundError, version
from urllib.parse import urljoin, urlsplit

import httpx2

from learning_marathon.ai.channel import AiError, ChannelUnavailableError

TAVILY_URL = "https://api.tavily.com/search"
RESULTS_PER_SEARCH = 5
TIMEOUT_SECONDS = 20
MAX_REDIRECTS = 5
MAX_PAGE_BYTES = 2_000_000
MAX_PAGE_CHARACTERS = 20_000
# RFC 9309 asks crawlers to read at least 500 KiB of a robots.txt.
MAX_ROBOTS_BYTES = 512_000
# Codes the app gives a page it didn't load at all; none of them count as loaded.
REFUSED = "refused"  # not a public web address
FAILED = "failed"  # no answer from the site
UNREADABLE = "unreadable"  # not a web page or plain text
NOT_ALLOWED = "not allowed"  # the site's robots.txt says the app may not read it

# The name the app gives in every request, so a site can see who is asking and say no.
AGENT = "LearningMarathon"
HOME_PAGE = "https://github.com/gregfang1031/learning-marathon"


def agent_version() -> str:
    try:
        return version("learning-marathon")
    except PackageNotFoundError:
        return "dev"


USER_AGENT = f"{AGENT}/{agent_version()} (+{HOME_PAGE})"
HEADERS = {"User-Agent": USER_AGENT}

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
        # Each site's answer to "may the app read this?", read once per site.
        self.robots: dict[str, Robots | str] = {}

    def close(self) -> None:
        self.http.close()

    def search(
        self, query: str, results: int = RESULTS_PER_SEARCH
    ) -> list[SearchResult]:
        try:
            response = self.http.post(
                TAVILY_URL,
                headers={**HEADERS, "Authorization": f"Bearer {self.search_key}"},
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
            if (stop := self.refusal(address)) is not None:
                return OpenedPage(url, stop)
            try:
                with self.http.stream("GET", address, headers=HEADERS) as response:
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

    def refusal(self, url: str) -> str | None:
        """Why the app may not read this page, by the site's robots.txt, or None if it may:
        NOT_ALLOWED when the site says no, FAILED when the site didn't answer, REFUSED when
        its robots.txt leads off the public web."""
        parts = urlsplit(url)
        site = f"{parts.scheme}://{parts.netloc}"
        if site not in self.robots:
            self.robots[site] = self.read_robots(site)
        robots = self.robots[site]
        if isinstance(robots, str):
            return robots
        return None if robots.allows(url) else NOT_ALLOWED

    def read_robots(self, site: str) -> "Robots | str":
        """The site's robots.txt, following up to five redirects that stay public (RFC
        9309), or the code to give its pages when it can't be read."""
        address = f"{site}/robots.txt"
        for _ in range(MAX_REDIRECTS + 1):
            if not self.is_public(address):
                return REFUSED
            try:
                with self.http.stream("GET", address, headers=HEADERS) as response:
                    if not reached_public_address(response):
                        return REFUSED
                    if response.is_redirect and "location" in response.headers:
                        address = urljoin(address, response.headers["location"])
                        continue
                    if response.status_code >= 500:
                        # RFC 9309: a server error means the app must stay out.
                        return Robots.nothing_allowed()
                    if response.status_code != 200:
                        return Robots.everything_allowed()  # no robots.txt: no rules
                    return Robots(read_capped(response, MAX_ROBOTS_BYTES))
            except (httpx2.HTTPError, httpx2.InvalidURL):
                return FAILED
        return NOT_ALLOWED  # too many redirects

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


class Robots:
    """A site's robots.txt, read the way RFC 9309 says: the groups for the app's name, or
    else for every agent ("*"), are merged; of the rules that match a path the longest wins,
    with Allow winning a tie; and "*" and "$" in a rule match any text and the end. Content
    signals, where a site says what AI may do with its pages, are read the same way:
    "ai-input=no" means its pages may not be given to an AI."""

    def __init__(self, text: str) -> None:
        rules: dict[str, list[tuple[bool, str]]] = {}
        signals: dict[str, list[str]] = {}
        agents: list[str] = []
        in_group = False
        for raw in text.splitlines():
            line = raw.split("#", 1)[0].strip()
            if ":" not in line:
                continue
            field, value = (part.strip() for part in line.split(":", 1))
            field = field.lower()
            if field == "user-agent":
                if in_group:
                    agents, in_group = [], False
                agents.append(value.split("/", 1)[0].lower())
            elif field in {"allow", "disallow", "content-signal"} and agents:
                in_group = True
                for agent in agents:
                    if field == "content-signal":
                        signals.setdefault(agent, []).append(value)
                    elif value:  # an empty Disallow disallows nothing
                        rules.setdefault(agent, []).append((field == "allow", value))
        own = AGENT.lower()
        self.rules = (
            rules.get(own, rules.get("*", [])) if own in rules or "*" in rules else []
        )
        mine = signals.get(own, signals.get("*", []))
        self.ai_input_refused = any(says_no_to_ai_input(value) for value in mine)

    @classmethod
    def everything_allowed(cls) -> "Robots":
        return cls("")

    @classmethod
    def nothing_allowed(cls) -> "Robots":
        return cls("User-agent: *\nDisallow: /")

    def allows(self, url: str) -> bool:
        if self.ai_input_refused:
            return False
        parts = urlsplit(url)
        path = (parts.path or "/") + (f"?{parts.query}" if parts.query else "")
        best: tuple[int, bool] | None = (
            None  # the longest match so far, and Allow wins ties
        )
        for allow, pattern in self.rules:
            if rule_matches(pattern, path):
                match = (len(pattern), allow)
                if best is None or match > best:
                    best = match
        return best is None or best[1]


def rule_matches(pattern: str, path: str) -> bool:
    """Whether a robots.txt path rule matches from the start of the path."""
    anchored = pattern.endswith("$")
    body = pattern[:-1] if anchored else pattern
    regex = ".*".join(re.escape(piece) for piece in body.split("*"))
    return re.match(regex + ("$" if anchored else ""), path) is not None


def says_no_to_ai_input(value: str) -> bool:
    for pair in value.split(","):
        name, _, setting = pair.partition("=")
        if name.strip().lower() == "ai-input" and setting.strip().lower() == "no":
            return True
    return False


def read_capped(response: httpx2.Response, limit: int = MAX_PAGE_BYTES) -> str:
    """The body as text, cut off at `limit` bytes so a huge download can't fill memory."""
    chunks: list[bytes] = []
    size = 0
    for chunk in response.iter_bytes():
        chunks.append(chunk)
        size += len(chunk)
        if size >= limit:
            break
    encoding = response.encoding or "utf-8"
    return b"".join(chunks)[:limit].decode(encoding, errors="replace")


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
