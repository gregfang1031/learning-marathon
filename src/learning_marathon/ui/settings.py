"""The two settings pages: Global settings, for the whole app, and a marathon's own Settings.

Settings never open a separate window: each is a tab in the one window.
"""

import sqlite3
from collections.abc import Callable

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
from learning_marathon.ui.avoid_settings import (
    AppSites,
    MarathonSites,
    SiteList,
    sites_section,
)
from learning_marathon.ui.tab_bars import MarathonTabs, marathon_layout
from learning_marathon.ui.tasks import AiTasks
from learning_marathon.ui.theme import ThemeChoice, choose_theme, saved_theme
from learning_marathon.ui.widgets import IconButton, card_layout, make_card, make_label

THEME_OPTIONS: list[tuple[ThemeChoice, str, str]] = [
    ("system", "System", "device-desktop"),
    ("light", "Light", "sun"),
    ("dark", "Dark", "moon"),
]


class SettingsPanel(QWidget):
    """Global settings, in a card. The first is Appearance: System, Light or Dark."""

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
