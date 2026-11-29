"""Global settings' AI channel section: where the app sends its AI work, and what each channel
needs (ADR-0003, ADR-0007).

Keys go to Windows Credential Manager (`ai/keys.py`); everything else is a setting. A saved key
is never shown again, only replaced or removed.
"""

from collections.abc import Callable
from typing import Any, Literal

from PySide6.QtCore import QSettings, Signal
from PySide6.QtGui import QShowEvent
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from learning_marathon.ai.anthropic_api import DEFAULT_MODELS, AnthropicChannel
from learning_marathon.ai.channel import AiError, Channel, Tier
from learning_marathon.ai.chosen import ChosenChannel
from learning_marathon.ai.claude_code import ClaudeCodeChannel
from learning_marathon.ai.keys import KeyName, delete_key, get_key, save_key
from learning_marathon.ai.openai_compatible import OpenAiCompatibleChannel
from learning_marathon.ui import theme
from learning_marathon.ui.tasks import AiTasks
from learning_marathon.ui.widgets import IconButton, IconLabel, make_label, theme_icon
from learning_marathon.ui.worker import AiWorker, run_in_background

type ChannelChoice = Literal["claude_code", "anthropic", "openai_compatible"]
CHANNEL_SETTING = "ai/channel"
MODEL_SETTINGS = {
    Tier.STANDARD: "ai/anthropic/standard_model",
    Tier.STRONG: "ai/anthropic/strong_model",
}
SERVER_SETTING = "ai/openai_compatible/base_url"
SERVER_MODEL_SETTING = "ai/openai_compatible/model"

CHANNEL_OPTIONS: list[tuple[ChannelChoice, str, str]] = [
    ("claude_code", "Claude Code", "terminal-2"),
    ("anthropic", "Anthropic API", "key"),
    ("openai_compatible", "OpenAI-compatible", "server"),
]
# What is sent where, for each channel (also on the first-run screen).
PRIVACY: dict[ChannelChoice, str] = {
    "claude_code": "Runs on your own Claude Code sign-in. What you type and your plans go "
    "to Anthropic.",
    "anthropic": "Billed per use to your own Anthropic API account. What you type and your "
    "plans go to Anthropic.",
    "openai_compatible": "What you type and your plans go to the server you enter, and web "
    "searches go to Tavily.",
}


def setting(name: str) -> str:
    return str(QSettings().value(name, "") or "").strip()


def saved_choice() -> ChannelChoice:
    value = setting(CHANNEL_SETTING)
    choices = [choice for choice, _, _ in CHANNEL_OPTIONS]
    return value if value in choices else "claude_code"  # type: ignore[return-value]


def anthropic_models() -> dict[Tier, str]:
    return {
        tier: setting(name) or DEFAULT_MODELS[tier]
        for tier, name in MODEL_SETTINGS.items()
    }


def build_channel(choice: ChannelChoice) -> Any:
    """The channel for `choice`, from the saved settings. Keys are read at each call, so a new
    key works at once."""
    if choice == "anthropic":
        return AnthropicChannel(lambda: get_key("anthropic"), anthropic_models())
    if choice == "openai_compatible":
        return OpenAiCompatibleChannel(
            setting(SERVER_SETTING),
            setting(SERVER_MODEL_SETTING),
            lambda: get_key("openai_compatible"),
            lambda: get_key("tavily"),
        )
    return ClaudeCodeChannel()


def saved_channel() -> Channel:
    return build_channel(saved_choice())


def form_column() -> tuple[QWidget, QVBoxLayout]:
    form = QWidget()
    column = QVBoxLayout(form)
    column.setContentsMargins(0, 0, 0, 0)
    column.setSpacing(theme.SPACE_S)
    return form, column


class KeyField(QWidget):
    """A key's field: paste a key and save it, or remove the saved one."""

    def __init__(
        self,
        name: KeyName,
        label: str,
        hint: str = "",
        on_changed: Callable[[], None] = lambda: None,
    ) -> None:
        super().__init__()
        self.name: KeyName = name
        self.on_changed = on_changed
        self.field = QLineEdit()
        self.field.setEchoMode(QLineEdit.EchoMode.Password)
        self.save_button = QPushButton("Save key")
        self.save_button.setProperty("role", "secondary")
        self.save_button.clicked.connect(self.save)
        self.field.returnPressed.connect(self.save)
        self.remove_button = QPushButton("Remove")
        self.remove_button.setProperty("role", "secondary")
        self.remove_button.clicked.connect(self.remove)
        self.status = make_label("hint")
        self.status.hide()  # shown once there is something to say
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(theme.SPACE_S)
        column.addWidget(make_label("field", label))
        if hint:
            column.addWidget(make_label("hint", hint))
        row = QHBoxLayout()
        row.addWidget(self.field, stretch=1)
        row.addWidget(self.save_button)
        row.addWidget(self.remove_button)
        column.addLayout(row)
        column.addWidget(self.status)
        self.show_saved()

    def show_saved(self) -> None:
        saved = get_key(self.name) is not None
        self.field.setPlaceholderText(
            "A key is saved. Paste a new one to replace it." if saved else "Paste a key"
        )
        self.remove_button.setVisible(saved)

    def save(self) -> None:
        key = self.field.text().strip()
        if not key:
            return
        try:
            save_key(self.name, key)
        except AiError as error:
            self.tell(str(error))
            return
        self.field.clear()
        self.tell("Saved in Windows Credential Manager.")
        self.show_saved()
        self.on_changed()

    def remove(self) -> None:
        try:
            delete_key(self.name)
        except AiError as error:
            self.tell(str(error))
            return
        self.tell("Removed.")
        self.show_saved()
        self.on_changed()

    def tell(self, said: str) -> None:
        self.status.setText(said)
        self.status.show()


class SettingField(QWidget):
    """A line of text kept in the settings, saved when typing is done."""

    def __init__(
        self,
        name: str,
        label: str,
        placeholder: str,
        on_saved: Callable[[], None],
    ) -> None:
        super().__init__()
        self.name = name
        self.on_saved = on_saved
        self.field = QLineEdit(setting(name))
        self.field.setPlaceholderText(placeholder)
        self.field.editingFinished.connect(self.save)
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(theme.SPACE_S)
        column.addWidget(make_label("field", label))
        column.addWidget(self.field)

    def save(self) -> None:
        value = self.field.text().strip()
        if value != setting(self.name):
            QSettings().setValue(self.name, value)
            self.on_saved()


class ChannelSection(QWidget):
    """Pick the AI channel, fill in what it needs, and test that it works."""

    # The chosen channel passed its test; anything changed since means testing again.
    works = Signal()
    changed = Signal()

    def __init__(self, chosen: ChosenChannel, tasks: AiTasks) -> None:
        super().__init__()
        self.chosen = chosen
        self.tasks = tasks
        self.choice: ChannelChoice = saved_choice()
        self.worker: AiWorker | None = None
        # A setting changed while AI work ran; the channel is rebuilt once it's done.
        self.waiting_rebuild = False
        tasks.changed.connect(self.tasks_changed)
        # Counts every change to the channel or its settings, so a test result from before
        # a change is never taken as the result for what is there now.
        self.version = 0

        self.buttons = QButtonGroup(self)
        self.buttons.setExclusive(True)
        segments = QFrame()
        segments.setProperty("role", "segments")
        segment_row = QHBoxLayout(segments)
        segment_row.setContentsMargins(2, 2, 2, 2)
        segment_row.setSpacing(2)
        self.choices: dict[ChannelChoice, QPushButton] = {}
        for choice, label, icon in CHANNEL_OPTIONS:
            button = IconButton(icon, label, role="segment")
            button.setCheckable(True)
            button.clicked.connect(self.picker(choice))
            self.buttons.addButton(button)
            segment_row.addWidget(button)
            self.choices[choice] = button

        # Only the chosen channel's form is shown; the others are hidden and take no room.
        self.forms: dict[ChannelChoice, QWidget] = {
            "claude_code": self.claude_code_form(),
            "anthropic": self.anthropic_form(),
            "openai_compatible": self.server_form(),
        }

        self.note = make_label("hint")
        self.note.hide()
        self.test_button = IconButton("check", "Test")
        self.test_button.clicked.connect(self.test)
        self.result_icon = IconLabel("circle-check", "accent")
        self.result_icon.hide()
        self.result = make_label("hint")
        test_row = QHBoxLayout()
        test_row.addWidget(self.test_button)
        test_row.addWidget(self.result_icon)
        test_row.addWidget(self.result, stretch=1)

        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(theme.SPACE_M)
        column.addWidget(make_label("label", "AI CHANNEL"))
        column.addWidget(
            make_label(
                "hint",
                "Where the app sends its AI work. You can switch whenever no AI work is "
                "running.",
            )
        )
        row = QHBoxLayout()
        row.addWidget(segments)
        row.addStretch()
        column.addLayout(row)
        column.addWidget(self.note)
        for form in self.forms.values():
            column.addWidget(form)
        column.addLayout(test_row)
        self.show_choice()

    def claude_code_form(self) -> QWidget:
        form, column = form_column()
        column.addWidget(make_label("hint", PRIVACY["claude_code"]))
        return form

    def anthropic_form(self) -> QWidget:
        form, column = form_column()
        column.addWidget(make_label("hint", PRIVACY["anthropic"]))
        column.addWidget(
            KeyField(
                "anthropic",
                "API key",
                "From console.anthropic.com, under API Keys.",
                self.mark_changed,
            )
        )
        advanced = QWidget()
        inside = QVBoxLayout(advanced)
        inside.setContentsMargins(0, 0, 0, 0)
        inside.setSpacing(theme.SPACE_S)
        for tier, label in (
            (Tier.STANDARD, "Model for most work"),
            (Tier.STRONG, "Model for checks"),
        ):
            inside.addWidget(
                SettingField(
                    MODEL_SETTINGS[tier], label, DEFAULT_MODELS[tier], self.rebuild
                )
            )
        advanced.hide()
        self.advanced_button = IconButton("chevron-down", "Advanced")
        self.advanced_button.setCheckable(True)
        self.advanced_button.toggled.connect(self.show_advanced)
        row = QHBoxLayout()
        row.addWidget(self.advanced_button)
        row.addStretch()
        column.addLayout(row)
        column.addWidget(advanced)
        self.advanced = advanced
        return form

    def server_form(self) -> QWidget:
        form, column = form_column()
        column.addWidget(make_label("hint", PRIVACY["openai_compatible"]))
        column.addWidget(
            SettingField(
                SERVER_SETTING,
                "Server address",
                "Such as http://localhost:11434/v1",
                self.rebuild,
            )
        )
        column.addWidget(
            SettingField(
                SERVER_MODEL_SETTING, "Model name", "Such as llama3.3", self.rebuild
            )
        )
        column.addWidget(
            KeyField(
                "openai_compatible",
                "API key",
                "Leave empty for a local server.",
                self.mark_changed,
            )
        )
        column.addWidget(
            KeyField(
                "tavily",
                "Tavily key, for web search",
                "Writing plans and running checks need web search. tavily.com gives "
                "1,000 free searches a month.",
                self.mark_changed,
            )
        )
        return form

    def show_advanced(self, shown: bool) -> None:
        self.advanced.setVisible(shown)
        self.advanced_button.icon_name = "chevron-up" if shown else "chevron-down"
        button = self.advanced_button
        button.setIcon(theme_icon(button.icon_name, button.tone))

    def picker(self, choice: ChannelChoice) -> Callable[[], None]:
        return lambda: self.pick(choice)

    def pick(self, choice: ChannelChoice) -> None:
        if choice == self.choice:
            return
        if self.tasks.busy:
            self.note.setText(
                f"“{self.tasks.label}” is still running. Switch when it's done."
            )
            self.note.show()
            self.show_choice()
            return
        self.choice = choice
        QSettings().setValue(CHANNEL_SETTING, choice)
        self.chosen.use(build_channel(choice))
        self.show_choice()
        self.mark_changed()

    def rebuild(self) -> None:
        """A setting changed, so the channel in use is built again from it. While AI work
        runs it waits, so closing the app still stops the call on the channel it runs on."""
        self.mark_changed()
        if self.tasks.busy:
            self.waiting_rebuild = True
            return
        self.waiting_rebuild = False
        self.chosen.use(build_channel(self.choice))

    def mark_changed(self) -> None:
        self.version += 1
        self.changed.emit()

    def tasks_changed(self) -> None:
        if self.waiting_rebuild and not self.tasks.busy:
            self.waiting_rebuild = False
            self.chosen.use(build_channel(self.choice))

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        self.refresh()

    def refresh(self) -> None:
        """Show what is saved now: the other copy of this section (first-run setup, or
        Global settings) may have changed it."""
        saved = saved_choice()
        for field in self.findChildren(SettingField):
            field.field.setText(setting(field.name))
        for key in self.findChildren(KeyField):
            key.show_saved()
        if saved != self.choice:
            self.choice = saved
            self.show_choice()

    def show_choice(self) -> None:
        self.choices[self.choice].setChecked(True)
        for choice, form in self.forms.items():
            form.setVisible(choice == self.choice)
        if not self.tasks.busy:
            self.note.hide()
        self.result_icon.hide()
        self.result.clear()

    def test(self) -> None:
        # Until this test passes, the channel isn't known to work, even if it did before.
        self.mark_changed()
        choice, version = self.choice, self.version
        self.test_button.setEnabled(False)
        self.result_icon.hide()
        self.result.setText("Testing…")
        self.worker = run_in_background(
            lambda _: build_channel(choice).test(),
            lambda said: self.tested(choice, version, str(said), worked=True),
            lambda reason: self.tested(choice, version, reason, worked=False),
            owner=self,
        )

    def tested(
        self, choice: ChannelChoice, version: int, said: str, *, worked: bool
    ) -> None:
        self.worker = None
        self.test_button.setEnabled(True)
        if choice != self.choice:
            return  # the learner has switched to another channel since
        if version != self.version:
            # A key or setting changed while it ran, so this result is for the old ones.
            self.result_icon.hide()
            self.result.setText("Something changed while testing. Test again.")
            return
        self.result_icon.name = "circle-check" if worked else "circle-x"
        self.result_icon.tone = "accent" if worked else "error"
        self.result_icon.redraw()
        self.result_icon.show()
        self.result.setText(said)
        if worked:
            self.works.emit()
