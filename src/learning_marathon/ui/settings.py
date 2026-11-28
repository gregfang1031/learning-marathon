"""Settings, and the top bar whose tabs lead to them.

Settings never open a separate window: they are a tab in the one window, beside Plan.
"""

import sqlite3
from collections.abc import Callable

from PySide6.QtCore import Signal
from PySide6.QtGui import QShowEvent
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from learning_marathon.ai.channel import Channel
from learning_marathon.ui import theme
from learning_marathon.ui.avoid_settings import AvoidedSites
from learning_marathon.ui.tasks import AiTasks
from learning_marathon.ui.theme import ThemeChoice, choose_theme, saved_theme
from learning_marathon.ui.widgets import IconButton, card_layout, make_card, make_label

THEME_OPTIONS: list[tuple[ThemeChoice, str, str]] = [
    ("system", "System", "device-desktop"),
    ("light", "Light", "sun"),
    ("dark", "Dark", "moon"),
]


class TopBar(QFrame):
    """A slim bar on every screen. At the left, the app's name with a home icon, which
    returns to the home screen; inside a marathon, its tabs, Plan and Settings; and on every
    screen, the AI activity tab, with a dot while an AI call runs.

    The tab for the screen in view is highlighted. Plan always returns to where the learner
    is in their marathon (the form, the interview, the build or the plan).
    """

    home_clicked = Signal()
    plan_clicked = Signal()
    settings_clicked = Signal()
    activity_clicked = Signal()

    def __init__(self, app_name: str) -> None:
        super().__init__()
        self.setProperty("role", "top_bar")
        self.setFixedHeight(theme.TOP_BAR_HEIGHT)
        self.plan_button = IconButton("list-check", "Plan", role="tab")
        self.settings_button = IconButton("settings", "Settings", role="tab")
        self.activity_button = IconButton("activity", "AI activity", role="tab")
        self.activity_button.setToolTip("Every AI call since the app opened")
        self.tabs = QButtonGroup(self)
        self.tabs.setExclusive(True)
        for button in (self.plan_button, self.settings_button, self.activity_button):
            button.setCheckable(True)
            self.tabs.addButton(button)
        self.plan_button.clicked.connect(self.plan_clicked)
        self.settings_button.clicked.connect(self.settings_clicked)
        self.activity_button.clicked.connect(self.activity_clicked)
        # Filled while an AI call runs.
        self.running_dot = QFrame()
        self.running_dot.setProperty("role", "dot")
        self.running_dot.setProperty("filled", True)
        self.running_dot.setFixedSize(theme.DOT_SIZE, theme.DOT_SIZE)
        self.running_dot.setToolTip("An AI call is running")
        self.running_dot.setVisible(False)
        row = QHBoxLayout(self)
        row.setContentsMargins(theme.PAGE_MARGIN // 2, 0, theme.PAGE_MARGIN // 2, 0)
        row.setSpacing(theme.SPACE_S)
        self.home_button = IconButton("home", app_name, role="home")
        self.home_button.setToolTip("All your marathons")
        self.home_button.clicked.connect(self.home_clicked)
        row.addWidget(self.home_button)
        row.addStretch()
        row.addWidget(self.plan_button)
        row.addWidget(self.settings_button)
        row.addWidget(self.activity_button)
        row.addWidget(self.running_dot)
        self.show_current("plan")

    def show_current(self, tab: str) -> None:
        buttons = {"settings": self.settings_button, "activity": self.activity_button}
        button = buttons.get(tab, self.plan_button)
        if tab == "home":
            # No tab is highlighted on Home.
            self.tabs.setExclusive(False)
            for each in self.tabs.buttons():
                each.setChecked(False)
            self.tabs.setExclusive(True)
            return
        button.setChecked(True)

    def show_running(self, running: bool) -> None:
        self.running_dot.setVisible(running)

    def show_tabs(self, visible: bool) -> None:
        """The tabs belong to a marathon, so the home screen has none."""
        self.plan_button.setVisible(visible)
        self.settings_button.setVisible(visible)


class SettingsPanel(QWidget):
    """The settings, in a card. The first is Appearance: System, Light or Dark."""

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
        inside.addWidget(make_label("heading", "Settings"))
        inside.addSpacing(theme.SPACE_S)
        inside.addWidget(make_label("label", "APPEARANCE"))
        inside.addWidget(
            make_label("hint", "System follows your Windows light or dark mode.")
        )
        row = QHBoxLayout()
        row.addWidget(segments)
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

    def picker(self, choice: ThemeChoice) -> Callable[[], None]:
        return lambda: self.pick_theme(choice)

    def pick_theme(self, choice: ThemeChoice) -> None:
        app = QApplication.instance()
        if isinstance(app, QApplication):
            choose_theme(app, choice)


class SettingsPage(QWidget):
    """The Settings tab's page: the settings, centered like the other pages' cards. Below
    the app's own settings come the sites to leave out of the open marathon's links."""

    def __init__(
        self, connection: sqlite3.Connection, channel: Channel, tasks: AiTasks
    ) -> None:
        super().__init__()
        self.panel = SettingsPanel()
        self.avoided = AvoidedSites(connection, channel, tasks)
        self.panel.inside.addSpacing(theme.SPACE_M)
        self.panel.inside.addWidget(self.avoided)
        inner = QWidget()
        around = QVBoxLayout(inner)
        around.setContentsMargins(*[theme.PAGE_MARGIN] * 4)
        around.addWidget(self.panel, stretch=1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(inner)
        page = QVBoxLayout(self)
        page.setContentsMargins(0, 0, 0, 0)
        page.addWidget(scroll)

    def show_marathon(self, marathon_id: int | None) -> None:
        self.avoided.show_marathon(marathon_id)
