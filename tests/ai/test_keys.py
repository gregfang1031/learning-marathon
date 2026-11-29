from memory_keyring import MemoryKeyring

from learning_marathon.ai.keys import SERVICE, delete_key, get_key, save_key


def test_a_key_is_saved_read_and_removed(memory_keyring: MemoryKeyring) -> None:
    assert get_key("anthropic") is None
    save_key("anthropic", "  sk-test-123 \n")
    assert get_key("anthropic") == "sk-test-123"  # pasted spaces are trimmed
    assert memory_keyring.keys == {(SERVICE, "anthropic"): "sk-test-123"}
    delete_key("anthropic")
    assert get_key("anthropic") is None


def test_removing_a_key_that_isnt_there_is_fine() -> None:
    delete_key("tavily")
    assert get_key("tavily") is None
