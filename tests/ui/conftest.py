from collections.abc import Generator, Iterator
from contextlib import contextmanager
from pathlib import Path

import folders
import pytest
from PySide6.QtCore import QSettings

from learning_marathon.ai.web_tools import NOT_ALLOWED, OpenedPage
from learning_marathon.core.check import PageReader
from learning_marathon.ui import plan_page


@pytest.fixture(autouse=True)
def private_settings(tmp_path: Path) -> Iterator[None]:
    """Each UI test saves its settings (such as the theme) to its own temporary file, never
    to the user's real settings."""
    QSettings.setDefaultFormat(QSettings.Format.IniFormat)
    QSettings.setPath(
        QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(tmp_path)
    )
    # Check while writing is on in the app; tests that are about it turn it on, so the
    # others keep their scripted replies to the write itself.
    QSettings().setValue("plan/check_while_writing", "false")
    yield


@pytest.fixture(autouse=True)
def attachments_folder(tmp_path: Path) -> Iterator[Path]:
    """Each UI test keeps chat files in its own temporary folder."""
    folders.current = tmp_path / "attachments"
    yield folders.current


@contextmanager
def offline_reader() -> Generator[PageReader]:
    yield lambda url: OpenedPage(url, NOT_ALLOWED)


@pytest.fixture(autouse=True)
def no_real_pages(monkeypatch: pytest.MonkeyPatch) -> None:
    """Checks on the plan page never read real web pages in tests: every page the app
    would read itself comes back as not allowed, so checks behave as before."""
    monkeypatch.setattr(plan_page, "app_reader", offline_reader)
