import pytest
from fakes import ScriptedChannel
from memory_keyring import MemoryKeyring
from PySide6.QtCore import QSettings
from pytestqt.qtbot import QtBot

from learning_marathon.ai.anthropic_api import AnthropicChannel
from learning_marathon.ai.channel import ChannelUnavailableError, Tier
from learning_marathon.ai.chosen import ChosenChannel
from learning_marathon.ai.claude_code import ClaudeCodeChannel
from learning_marathon.ai.keys import SERVICE, get_key
from learning_marathon.ai.openai_compatible import OpenAiCompatibleChannel
from learning_marathon.ui import channel_settings
from learning_marathon.ui.channel_settings import (
    CHANNEL_SETTING,
    ChannelSection,
    KeyField,
    saved_channel,
)
from learning_marathon.ui.settings import GlobalSettingsPage
from learning_marathon.ui.tasks import AiTasks


def section(qtbot: QtBot, tasks: AiTasks | None = None) -> ChannelSection:
    widget = ChannelSection(ChosenChannel(ScriptedChannel([])), tasks or AiTasks())
    qtbot.addWidget(widget)
    return widget


def test_claude_code_is_the_channel_until_another_is_picked(qtbot: QtBot) -> None:
    assert isinstance(saved_channel(), ClaudeCodeChannel)
    widget = section(qtbot)
    assert widget.choices["claude_code"].isChecked()


def test_picking_a_channel_saves_it_and_switches_the_app_to_it(qtbot: QtBot) -> None:
    widget = section(qtbot)
    widget.choices["anthropic"].click()
    assert QSettings().value(CHANNEL_SETTING) == "anthropic"
    current = widget.chosen.current
    assert isinstance(current, AnthropicChannel)
    assert current.models == {
        Tier.STANDARD: "claude-sonnet-5-5",
        Tier.STRONG: "claude-opus-5-5",
    }
    assert not widget.forms["anthropic"].isHidden()
    assert widget.forms["claude_code"].isHidden()
    assert isinstance(saved_channel(), AnthropicChannel)  # and next time the app opens


def test_the_channel_cant_change_while_ai_work_runs(qtbot: QtBot) -> None:
    tasks = AiTasks()
    widget = section(qtbot, tasks)
    tasks.start(1, "Module 2")
    widget.choices["anthropic"].click()
    assert widget.choices["claude_code"].isChecked()
    assert QSettings().value(CHANNEL_SETTING) is None
    assert "Module 2" in widget.note.text() and widget.note.isVisibleTo(widget)


def test_a_key_is_saved_in_windows_and_never_shown_again(
    qtbot: QtBot, memory_keyring: MemoryKeyring
) -> None:
    field = KeyField("anthropic", "API key")
    qtbot.addWidget(field)
    assert field.remove_button.isHidden()
    field.field.setText(" sk-test ")
    field.save_button.click()
    assert memory_keyring.keys == {(SERVICE, "anthropic"): "sk-test"}
    assert field.field.text() == ""  # the key leaves the screen once saved
    assert "A key is saved" in field.field.placeholderText()
    assert not field.remove_button.isHidden()
    field.remove_button.click()
    assert get_key("anthropic") is None


def test_server_settings_rebuild_the_channel_in_use(qtbot: QtBot) -> None:
    widget = section(qtbot)
    widget.choices["openai_compatible"].click()
    form = widget.forms["openai_compatible"]
    fields = form.findChildren(channel_settings.SettingField)
    address, model = fields[0], fields[1]
    address.field.setText("http://localhost:11434/v1")
    address.save()
    model.field.setText("llama3.3")
    model.save()
    current = widget.chosen.current
    assert isinstance(current, OpenAiCompatibleChannel)
    assert (current.base_url, current.model) == (
        "http://localhost:11434/v1",
        "llama3.3",
    )


def test_the_anthropic_models_can_be_changed_under_advanced(qtbot: QtBot) -> None:
    widget = section(qtbot)
    widget.choices["anthropic"].click()
    assert widget.advanced.isHidden()
    widget.advanced_button.click()
    assert not widget.advanced.isHidden()
    strong = widget.advanced.findChildren(channel_settings.SettingField)[1]
    strong.field.setText("claude-opus-5")
    strong.save()
    current = widget.chosen.current
    assert isinstance(current, AnthropicChannel)
    assert current.models[Tier.STRONG] == "claude-opus-5"


class FakeTest:
    def __init__(self, worked: bool) -> None:
        self.worked = worked

    def test(self) -> str:
        if not self.worked:
            raise ChannelUnavailableError("Claude Code isn't signed in.")
        return "Claude Code is installed and signed in."


@pytest.mark.parametrize("worked", [True, False])
def test_the_test_button_says_whether_the_channel_works(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch, worked: bool
) -> None:
    monkeypatch.setattr(channel_settings, "build_channel", lambda _: FakeTest(worked))
    widget = section(qtbot)
    widget.test_button.click()
    qtbot.waitUntil(lambda: widget.test_button.isEnabled())
    assert widget.result.text().startswith(
        "Claude Code is installed" if worked else "Claude Code isn't signed in"
    )
    assert widget.result_icon.name == ("circle-check" if worked else "circle-x")


def test_global_settings_show_the_section_only_for_the_chosen_channel(
    qtbot: QtBot,
) -> None:
    scripted = GlobalSettingsPage(ScriptedChannel([]), AiTasks())
    chosen = GlobalSettingsPage(ChosenChannel(ScriptedChannel([])), AiTasks())
    qtbot.addWidget(scripted)
    qtbot.addWidget(chosen)
    assert scripted.channels is None
    assert chosen.channels is not None


def test_a_setting_changed_during_ai_work_waits_for_it(qtbot: QtBot) -> None:
    tasks = AiTasks()
    widget = section(qtbot, tasks)
    widget.choices["openai_compatible"].click()
    running = widget.chosen.current
    tasks.start(1, "Module 2")
    model = widget.forms["openai_compatible"].findChildren(
        channel_settings.SettingField
    )[1]
    model.field.setText("llama3.3")
    model.save()
    # Closing the app now must still stop the call on the channel it runs on.
    assert widget.chosen.current is running
    tasks.finish(1)
    current = widget.chosen.current
    assert isinstance(current, OpenAiCompatibleChannel) and current.model == "llama3.3"
