"""The two settings pages: Global settings, for the whole app, and a marathon's own Settings.

Settings never open a separate window: each is a tab in the one window.
"""

import sqlite3
from collections.abc import Callable

from PySide6.QtCore import QSettings, QSignalBlocker
from PySide6.QtGui import QShowEvent
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from learning_marathon.ai.channel import Channel
from learning_marathon.ai.chosen import ChosenChannel
from learning_marathon.core.chat import (
    DEFAULT_FOLD,
    DEFAULT_KEEP,
    MAX_KEEP,
    MIN_EXCHANGES,
)
from learning_marathon.core.interview import (
    DEFAULT_QUESTION_LIMIT,
    MAX_QUESTION_LIMIT,
    MIN_QUESTION_LIMIT,
)
from learning_marathon.storage.marathons import get_about_you, set_about_you
from learning_marathon.ui import theme
from learning_marathon.ui.about_you import AboutYouBox, save_about_you, saved_about_you
from learning_marathon.ui.avoid_settings import (
    AppSites,
    MarathonSites,
    SiteList,
    sites_section,
)
from learning_marathon.ui.channel_settings import ChannelSection
from learning_marathon.ui.tab_bars import MarathonTabs, marathon_layout
from learning_marathon.ui.tasks import AiTasks
from learning_marathon.ui.theme import ThemeChoice, choose_theme, saved_theme
from learning_marathon.ui.widgets import IconButton, card_layout, make_card, make_label

THEME_OPTIONS: list[tuple[ThemeChoice, str, str]] = [
    ("system", "System", "device-desktop"),
    ("light", "Light", "sun"),
    ("dark", "Dark", "moon"),
]
QUESTION_LIMIT_SETTING = "interview/question_limit"
CHECK_WHILE_WRITING_SETTING = "plan/check_while_writing"
CHAT_KEEP_SETTING = "chat/keep"
CHAT_FOLD_SETTING = "chat/fold"


def saved_number(name: str, default: int) -> int:
    try:  # the INI file used in tests gives it back as text
        return int(str(QSettings().value(name, default)))
    except ValueError:
        return default  # a hand-edited or broken setting


def saved_question_limit() -> int:
    """The most questions a new interview may ask, as last set in Global settings."""
    limit = saved_number(QUESTION_LIMIT_SETTING, DEFAULT_QUESTION_LIMIT)
    return min(max(limit, MIN_QUESTION_LIMIT), MAX_QUESTION_LIMIT)


def saved_check_while_writing() -> bool:
    """Whether each module is checked once and written again from the check when it is
    first written (ADR-0011); on unless switched off in Global settings."""
    return (
        str(QSettings().value(CHECK_WHILE_WRITING_SETTING, "true")).lower() != "false"
    )


def save_check_while_writing(on: bool) -> None:
    QSettings().setValue(CHECK_WHILE_WRITING_SETTING, "true" if on else "false")


def saved_chat_memory() -> tuple[int, int]:
    """How many exchanges a chat keeps word for word, and how many of the oldest it folds
    into its summary once that many pile up, as last set in Global settings."""
    keep = min(
        max(saved_number(CHAT_KEEP_SETTING, DEFAULT_KEEP), MIN_EXCHANGES), MAX_KEEP
    )
    fold = min(max(saved_number(CHAT_FOLD_SETTING, DEFAULT_FOLD), MIN_EXCHANGES), keep)
    return keep, fold


def save_question_limit(limit: int) -> None:
    QSettings().setValue(QUESTION_LIMIT_SETTING, limit)


def number_box(low: int, high: int) -> QSpinBox:
    box = QSpinBox()
    box.setRange(low, high)
    box.lineEdit().setTextMargins(theme.SPIN_BOX_TEXT_INDENT, 0, 0, 0)
    # Saved when typing is done or an arrow is clicked, not at every keystroke.
    box.setKeyboardTracking(False)
    return box


class SettingsPanel(QWidget):
    """Global settings, in a card: Appearance (System, Light or Dark), the most questions
    an interview may ask, and how much of a chat is sent word for word."""

    def __init__(self) -> None:
        super().__init__()
        self.theme_buttons = QButtonGroup(self)
        self.theme_buttons.setExclusive(True)
        segments = QFrame()
        segments.setProperty("role", "segments")
        segment_row = QHBoxLayout(segments)
        segment_row.setContentsMargins(2, 2, 2, 2)
        segment_row.setSpacing(2)
        self.choices: dict[ThemeChoice, QPushButton] = {}
        for choice, label, icon in THEME_OPTIONS:
            button = IconButton(icon, label, role="segment")
            button.setCheckable(True)
            button.clicked.connect(self.picker(choice))
            self.theme_buttons.addButton(button)
            segment_row.addWidget(button)
            self.choices[choice] = button

        card = make_card()
        card.setMaximumWidth(theme.CARD_MAX_WIDTH)
        # Other settings are added below these.
        self.inside = inside = card_layout(card)
        inside.setSpacing(theme.SPACE_M)
        inside.addWidget(make_label("heading", "Global settings"))
        inside.addWidget(make_label("hint", "For the whole app and every marathon."))
        inside.addSpacing(theme.SPACE_S)
        inside.addWidget(make_label("label", "APPEARANCE"))
        inside.addWidget(
            make_label("hint", "System follows your Windows light or dark mode.")
        )
        row = QHBoxLayout()
        row.addWidget(segments)
        row.addStretch()
        inside.addLayout(row)

        self.question_limit = number_box(MIN_QUESTION_LIMIT, MAX_QUESTION_LIMIT)
        self.question_limit.valueChanged.connect(save_question_limit)
        inside.addSpacing(theme.SPACE_S)
        inside.addWidget(make_label("label", "INTERVIEW"))
        inside.addWidget(
            make_label(
                "hint",
                "The interview stops by this many questions, or sooner once it knows "
                "enough. An interview already running keeps the limit it started with.",
            )
        )
        limit_row = QHBoxLayout()
        limit_row.addWidget(QLabel("At most"))
        limit_row.addWidget(self.question_limit)
        limit_row.addWidget(QLabel("questions"))
        limit_row.addStretch()
        inside.addLayout(limit_row)

        self.check_while_writing = QCheckBox(
            "Check each new module, then write it again from what the check finds"
        )
        self.check_while_writing.toggled.connect(save_check_while_writing)
        inside.addSpacing(theme.SPACE_S)
        inside.addWidget(make_label("label", "WRITING MODULES"))
        inside.addWidget(
            make_label(
                "hint",
                "When a module is first written, a separate, stronger checker reads it "
                "once, and the writer fixes what it finds. A module then takes about two "
                "to three times as long, and uses more of your quota, or money on an API "
                "key.",
            )
        )
        inside.addWidget(self.check_while_writing)

        self.chat_keep = number_box(MIN_EXCHANGES, MAX_KEEP)
        self.chat_fold = number_box(MIN_EXCHANGES, MAX_KEEP)
        self.chat_keep.valueChanged.connect(self.save_chat_keep)
        self.chat_fold.valueChanged.connect(self.save_chat_fold)
        inside.addSpacing(theme.SPACE_S)
        inside.addWidget(make_label("label", "CHAT MEMORY"))
        inside.addWidget(
            make_label(
                "hint",
                "Each chat reply is written from your plan, a summary of the chat and its "
                "latest exchanges (a message and its reply) word for word. Once this many "
                "exchanges pile up, the oldest are folded into the summary.",
            )
        )
        # Two short rows, so the card never cuts the words off with large text.
        for before, box, after in (
            ("Keep up to", self.chat_keep, "exchanges word for word"),
            ("Then fold the oldest", self.chat_fold, "into the summary"),
        ):
            row = QHBoxLayout()
            row.addWidget(QLabel(before))
            row.addWidget(box)
            row.addWidget(QLabel(after))
            row.addStretch()
            inside.addLayout(row)

        # Centered with stretches, as the other pages' cards are, so the card gets the room
        # its wrapped text needs.
        centered = QHBoxLayout()
        centered.addStretch()
        centered.addWidget(card, stretch=1)
        centered.addStretch()
        page = QVBoxLayout(self)
        page.setContentsMargins(0, 0, 0, 0)
        page.addLayout(centered)
        page.addStretch()
        self.show_saved()

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        self.show_saved()  # the other copy of these settings may have changed them

    def show_saved(self) -> None:
        self.choices[saved_theme()].setChecked(True)
        # Showing them isn't a change to save.
        with QSignalBlocker(self.question_limit):
            self.question_limit.setValue(saved_question_limit())
        with QSignalBlocker(self.check_while_writing):
            self.check_while_writing.setChecked(saved_check_while_writing())
        keep, fold = saved_chat_memory()
        with QSignalBlocker(self.chat_keep), QSignalBlocker(self.chat_fold):
            self.chat_keep.setValue(keep)
            self.chat_fold.setMaximum(keep)
            self.chat_fold.setValue(fold)

    def save_chat_keep(self, keep: int) -> None:
        QSettings().setValue(CHAT_KEEP_SETTING, keep)
        # No more can be folded than are kept; lowering the maximum lowers the value with it.
        self.chat_fold.setMaximum(keep)

    def save_chat_fold(self, fold: int) -> None:
        QSettings().setValue(CHAT_FOLD_SETTING, fold)

    def picker(self, choice: ThemeChoice) -> Callable[[], None]:
        return lambda: self.pick_theme(choice)

    def pick_theme(self, choice: ThemeChoice) -> None:
        app = QApplication.instance()
        if isinstance(app, QApplication):
            choose_theme(app, choice)


def scrolling_page(content: QWidget) -> QScrollArea:
    """A settings page: its content with the page margins, scrolling when it's long."""
    inner = QWidget()
    around = QVBoxLayout(inner)
    around.setContentsMargins(*[theme.PAGE_MARGIN] * 4)
    around.addWidget(content, stretch=1)
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    scroll.setWidget(inner)
    return scroll


def filled(page: QWidget, content: QWidget) -> None:
    column = QVBoxLayout(page)
    column.setContentsMargins(0, 0, 0, 0)
    column.addWidget(scrolling_page(content))


class GlobalSettingsPage(QWidget):
    """Global settings, on every screen: what applies to the whole app. After Appearance
    come the sites every marathon leaves out of its links."""

    def __init__(self, channel: Channel, tasks: AiTasks) -> None:
        super().__init__()
        self.panel = SettingsPanel()
        # About you comes first, under the page's heading and its line.
        self.about_you = AboutYouBox(
            "ABOUT YOU",
            "Anything about you the app should keep in mind in every marathon: your background, devic"
            "es and apps, budget, how you like to learn and get feedback. Plans, modules, checks and "
            "chat replies read it, not the interview. It stays on this computer and goes to your AI c"
            "hannel with those calls.",
            "For example: I'm a student with a Windows laptop and no budget for courses. I "
            "learn best by making things, in sessions of about 40 minutes.",
        )
        self.about_you.show_store("everywhere", saved_about_you, save_about_you)
        self.panel.inside.insertWidget(3, self.about_you)
        self.panel.inside.insertSpacing(4, theme.SPACE_S)
        # The channel can be switched only when the app runs on the one the learner chose
        # (tests give the window a scripted channel instead).
        self.channels: ChannelSection | None = None
        if isinstance(channel, ChosenChannel):
            self.channels = ChannelSection(channel, tasks)
            self.panel.inside.addSpacing(theme.SPACE_M)
            self.panel.inside.addWidget(self.channels)
        self.sites = SiteList(channel, tasks)
        self.panel.inside.addSpacing(theme.SPACE_M)
        self.panel.inside.addWidget(
            sites_section(
                self.sites,
                "For every marathon. Links from these sites, and from their subdomains, "
                "are left out of every module written from now on. Type a site's address, "
                "or its name to look it up.",
            )
        )
        self.sites.show_store(AppSites())
        filled(self, self.panel)


class MarathonSettingsPage(QWidget):
    """A marathon's own Settings, only about this learning plan: the sites it leaves out on
    top of the ones in Global settings."""

    def __init__(
        self, connection: sqlite3.Connection, channel: Channel, tasks: AiTasks
    ) -> None:
        super().__init__()
        self.connection = connection
        self.marathon_id: int | None = None
        self.sites = SiteList(channel, tasks)
        self.tabs = MarathonTabs("settings")
        self.only_for = make_label("hint")
        card = make_card()
        inside = card_layout(card)
        inside.setSpacing(theme.SPACE_M)
        inside.addWidget(make_label("heading", "Settings"))
        inside.addWidget(self.only_for)
        inside.addSpacing(theme.SPACE_S)
        self.about_you = AboutYouBox(
            "ABOUT YOU, FOR THIS MARATHON",
            "Anything about you for this learning plan only. Read with your note in Global settings; "
            "where they differ, this one comes first, then this marathon's interview.",
            "For example: for this one I can only practise on weekends, in longer sessions.",
        )
        inside.addWidget(self.about_you)
        inside.addSpacing(theme.SPACE_S)
        inside.addWidget(
            sites_section(
                self.sites,
                "On top of the sites in Global settings. Links from these sites, and from "
                "their subdomains, are left out of this marathon's modules written from now "
                "on. Type a site's address, or its name to look it up.",
            )
        )
        # The marathon's tabs on the left, in the same place as on the plan page.
        marathon_layout(self, self.tabs, card)

    def show_marathon(self, marathon_id: int, title: str) -> None:
        self.marathon_id = marathon_id
        self.only_for.setText(
            f"Only for {title}." if title else "Only for this learning plan."
        )
        self.sites.show_store(MarathonSites(self.connection, marathon_id), marathon_id)
        self.about_you.show_store(
            marathon_id,
            lambda: get_about_you(self.connection, marathon_id),
            lambda text: set_about_you(self.connection, marathon_id, text),
        )
