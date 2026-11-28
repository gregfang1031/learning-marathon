"""Looking up a site's address on a real model (headless Claude Code); skipped when it isn't
signed in."""

from real_ai import requires_claude_code

from learning_marathon.ai.claude_code import ClaudeCodeChannel
from learning_marathon.core.avoid import look_up_site

pytestmark = requires_claude_code


def test_a_real_lookup_finds_a_named_sites_address() -> None:
    assert "skillshare.com" in look_up_site(ClaudeCodeChannel(), "Skillshare")
