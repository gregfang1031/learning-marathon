"""The attachments folder of the UI test running now, inside that test's own temporary
folder, so no test keeps files where another can see them (set by tests/ui/conftest.py)."""

from pathlib import Path

current = Path()


def attachments() -> Path:
    return current
