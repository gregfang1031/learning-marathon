"""API keys, kept in Windows Credential Manager through `keyring`.

A key is never written to the database, the settings file or a log, and the app never shows a
saved key again: it can only be replaced or removed.
"""

from typing import Literal

import keyring
from keyring.errors import KeyringError, PasswordDeleteError

from learning_marathon.ai.channel import AiError

SERVICE = "Learning Marathon"

type KeyName = Literal["anthropic", "openai_compatible", "tavily"]


def get_key(name: KeyName) -> str | None:
    """The saved key, or None if there is none or the store can't be read."""
    try:
        key = keyring.get_password(SERVICE, name)
    except KeyringError:
        return None
    return key or None


def save_key(name: KeyName, key: str) -> None:
    try:
        keyring.set_password(SERVICE, name, key.strip())
    except KeyringError as error:
        raise AiError(f"Couldn't save the key in Windows: {error}") from error


def delete_key(name: KeyName) -> None:
    try:
        keyring.delete_password(SERVICE, name)
    except PasswordDeleteError:
        pass  # there was no key to remove
    except KeyringError as error:
        raise AiError(f"Couldn't remove the key from Windows: {error}") from error
