"""Sites the learner wants left out of their plan.

A site is kept as its domain, such as "skillshare.com", and a link is from it when its host is
that domain or one of its subdomains. A site the learner names instead of typing its address is
looked up with a web search, and only addresses the search really linked to are suggested.
"""

import re
from collections.abc import Collection
from urllib.parse import urlsplit

from pydantic import BaseModel, Field

from learning_marathon.ai.channel import AiRequest, Channel, Tier
from learning_marathon.ai.progress import ProgressCallback, ignore_progress
from learning_marathon.core.guardrails import (
    FoundLinks,
    ask_ai,
    fence,
    with_ground_rules,
)

MAX_SUGGESTIONS = 3
# Endings that make a name look like an address without being one ("Node.js", "Chart.py").
FILE_ENDINGS = {"js", "ts", "jsx", "tsx", "py", "rb", "css", "html", "md", "json"}
MAX_LOOKUP_SEARCHES = 2

LOOKUP_INSTRUCTIONS = f"""\
The learner wants links from a site left out of their study plan, and named the site in
<site_name> instead of typing its address. Find the address it lives at.

- Search the web for the site, using at most {MAX_LOOKUP_SEARCHES} searches.
- In addresses, give the domain of each website the name means, such as "skillshare.com" for
  Skillshare: no https://, no www. and no path.
- Give only domains that your search results link to. Never give one from memory.
- If the name could mean more than one site, give the ones the learner most likely means, at
  most {MAX_SUGGESTIONS}. If you can't find the site, give no addresses.
"""


class SiteAddresses(BaseModel):
    addresses: list[str] = Field(max_length=10)


def site_of(text: str) -> str | None:
    """The site an address names, as lists keep it: its lowercase domain without "www.".

    Anything after the domain, such as a path, is dropped, so a pasted link works too. Text
    with a space or without a dot isn't an address, and gives None; so does a name that ends
    like a file, such as "Node.js", unless it is written as a link.
    """
    text = text.strip()
    if not text or any(character.isspace() for character in text):
        return None
    written_as_link = "://" in text or "/" in text or text.lower().startswith("www.")
    try:
        host = urlsplit(text if "://" in text else f"//{text}").hostname
    except ValueError:
        return None
    if host is None:
        return None
    host = host.rstrip(".").removeprefix("www.")
    labels = host.split(".")
    if len(labels) < 2 or not all(
        re.fullmatch(r"[a-z0-9-]+", label) for label in labels
    ):
        return None
    if labels[-1] in FILE_ENDINGS and not written_as_link:
        return None
    return host


def is_avoided(url: str, sites: Collection[str]) -> bool:
    """Whether the link is from one of the sites or from one of their subdomains."""
    try:
        host = urlsplit(url.strip()).hostname
    except ValueError:
        return False
    if host is None:
        return False
    host = host.rstrip(".")
    return any(host == site or host.endswith(f".{site}") for site in sites)


def describe_avoided(sites: Collection[str]) -> str:
    return "\n".join(f"- {site}" for site in sites)


def lookup_request(name: str) -> AiRequest[SiteAddresses]:
    return AiRequest(
        with_ground_rules(LOOKUP_INSTRUCTIONS),
        fence("site_name", name.strip()),
        SiteAddresses,
        Tier.STANDARD,
        web_search=True,
    )


def look_up_site(
    channel: Channel, name: str, on_progress: ProgressCallback = ignore_progress
) -> list[str]:
    """The addresses a named site may live at, for the learner to accept or dismiss."""
    found = FoundLinks(on_progress)
    reply = ask_ai(channel, lookup_request(name), found)
    return ground_addresses(reply, found)


def ground_addresses(reply: SiteAddresses, found: FoundLinks) -> list[str]:
    """Keep only addresses that one of the call's own search results linked to, at that
    address itself (or its www.), so a shared ending such as "co.uk" never passes."""
    hosts = {site_of(link) for link in found.links.values()}
    kept: list[str] = []
    for address in reply.addresses:
        site = site_of(address)
        if site is not None and site not in kept and site in hosts:
            kept.append(site)
    return kept[:MAX_SUGGESTIONS]
