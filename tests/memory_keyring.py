"""A key store that keeps keys in memory, for tests.

Kept apart from `fakes`, so the test setup that uses it loads nothing else early.
"""

from keyring.backend import KeyringBackend
from keyring.errors import PasswordDeleteError


class MemoryKeyring(KeyringBackend):
    """Keys kept in memory for one test, so no test reads or writes the real Windows
    Credential Manager."""

    priority = 1.0  # type: ignore[assignment]  keyring declares it as a class property

    def __init__(self) -> None:
        super().__init__()
        self.keys: dict[tuple[str, str], str] = {}

    def get_password(self, service: str, username: str) -> str | None:
        return self.keys.get((service, username))

    def set_password(self, service: str, username: str, password: str) -> None:
        self.keys[(service, username)] = password

    def delete_password(self, service: str, username: str) -> None:
        if self.keys.pop((service, username), None) is None:
            raise PasswordDeleteError("No such key.")
