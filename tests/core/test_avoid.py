import pytest
from fakes import ScriptedChannel, WithProgress

from learning_marathon.ai.progress import Progress
from learning_marathon.core.avoid import (
    LOOKUP_INSTRUCTIONS,
    MAX_SUGGESTIONS,
    SiteAddresses,
    is_avoided,
    look_up_site,
    site_of,
)


@pytest.mark.parametrize(
    ("typed", "site"),
    [
        ("skillshare.com", "skillshare.com"),
        ("  Skillshare.COM ", "skillshare.com"),
        ("www.domestika.org", "domestika.org"),
        ("https://www.domestika.org/en/courses?page=2", "domestika.org"),
        ("m.youtube.com/watch?v=1", "m.youtube.com"),
        ("bbc.co.uk", "bbc.co.uk"),
        ("https://nodejs.org", "nodejs.org"),
        ("www.example.js", "example.js"),  # written as a link, so taken as one
    ],
)
def test_an_address_is_kept_as_its_domain(typed: str, site: str) -> None:
    assert site_of(typed) == site


@pytest.mark.parametrize(
    "typed",
    [
        "Domestika",
        "Khan Academy",
        "skillshare",
        "",
        "two words.com",
        "a_b.com",
        "Node.js",
        "Three.js",
    ],
)
def test_a_name_is_not_an_address(typed: str) -> None:
    assert site_of(typed) is None


@pytest.mark.parametrize(
    ("url", "avoided"),
    [
        ("https://skillshare.com/classes/1", True),
        ("https://www.skillshare.com/en/classes/1", True),
        ("https://blog.skillshare.com/post", True),
        ("https://notskillshare.com/classes/1", False),
        ("https://skillshare.com.example.org/x", False),
        ("https://example.com/?ref=skillshare.com", False),
        ("not a link", False),
    ],
)
def test_a_link_is_avoided_on_the_site_and_its_subdomains(
    url: str, avoided: bool
) -> None:
    assert is_avoided(url, ["skillshare.com"]) is avoided


def test_a_named_site_is_looked_up_with_a_web_search() -> None:
    channel = ScriptedChannel(
        [
            WithProgress(
                SiteAddresses(addresses=["domestika.org"]),
                [
                    Progress("search", "Domestika"),
                    Progress("found", "https://www.domestika.org/en", "Domestika"),
                ],
            )
        ]
    )
    assert look_up_site(channel, "Domestika") == ["domestika.org"]
    request = channel.requests[0]
    assert request.web_search
    assert "<site_name>\nDomestika\n</site_name>" in request.task
    assert "Never give one from memory" in LOOKUP_INSTRUCTIONS


def test_only_addresses_the_search_linked_to_are_suggested() -> None:
    reply = SiteAddresses(
        addresses=[
            "https://www.domestika.org/",
            "domestika.org",
            "domestika.com",
            "Domestika",
        ]
    )
    found = [Progress("found", "https://www.domestika.org/en", "Domestika")]
    channel = ScriptedChannel([WithProgress(reply, found)])
    # The second is the same site again, the third no search returned, the last isn't one.
    assert look_up_site(channel, "Domestika") == ["domestika.org"]


def test_no_more_than_a_few_addresses_are_suggested() -> None:
    sites = [f"site{n}.com" for n in range(6)]
    found = [Progress("found", f"https://{site}/", site) for site in sites]
    channel = ScriptedChannel([WithProgress(SiteAddresses(addresses=sites), found)])
    assert look_up_site(channel, "Sites") == sites[:MAX_SUGGESTIONS]


def test_a_shared_ending_is_never_suggested() -> None:
    reply = SiteAddresses(addresses=["co.uk", "bbc.co.uk"])
    found = [Progress("found", "https://www.bbc.co.uk/bitesize", "Bitesize")]
    channel = ScriptedChannel([WithProgress(reply, found)])
    assert look_up_site(channel, "BBC Bitesize") == ["bbc.co.uk"]
