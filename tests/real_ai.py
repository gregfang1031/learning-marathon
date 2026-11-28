"""Shared by the tests that really run headless Claude Code.

Those tests cost nothing on a Claude subscription. They skip when Claude Code is missing or not
signed in, as in CI.
"""

import json
import subprocess

import pytest

from learning_marathon.ai.channel import ChannelUnavailableError
from learning_marathon.ai.claude_code import find_claude


def claude_code_signed_in() -> bool:
    try:
        executable = find_claude()
        status = subprocess.run(
            [executable, "auth", "status", "--json"],
            capture_output=True,
            check=False,
            text=True,
            encoding="utf-8",
            timeout=60,
        )
        return json.loads(status.stdout).get("loggedIn") is True
    except (ChannelUnavailableError, subprocess.SubprocessError, json.JSONDecodeError):
        return False
    except AttributeError:  # the status output was JSON, but not an object
        return False


requires_claude_code = pytest.mark.skipif(
    not claude_code_signed_in(), reason="Claude Code is not installed or not signed in"
)
