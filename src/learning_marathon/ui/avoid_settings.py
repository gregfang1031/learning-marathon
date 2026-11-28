"""The sites to leave out of links, in the Settings tab: one list for every marathon, kept as
an app setting, and one for the marathon in view, kept in its database.

Typing an address adds it at once. Typing a name looks the site up with a web search, which is
an AI task, so it waits for any other; the addresses found show as suggestions to add or
dismiss. Each list applies to modules written from then on; links already saved stay.
"""

import sqlite3
from collections.abc import Callable
from typing import Protocol

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from learning_marathon.ai.channel import Channel
from learning_marathon.core.avoid import look_up_site, site_of
from learning_marathon.storage.avoided import (
    add_avoided_site,
    get_avoided_sites,
    remove_avoided_site,
)
from learning_marathon.ui import theme
from learning_marathon.ui.activity import Activity, activity_hint
from learning_marathon.ui.tasks import AiTasks
from learning_marathon.ui.widgets import IconLabel, clear_layout, make_label, restyle
from learning_marathon.ui.worker import AiWorker, run_in_background

APP_SITES_SETTING = "sources/avoided_sites"


def app_avoided_sites() -> list[str]:
    value = QSettings().value(APP_SITES_SETTING, "")
    return [site for site in str(value or "").split("\n") if site]


def save_app_avoided_sites(sites: list[str]) -> None:
    QSettings().setValue(APP_SITES_SETTING, "\n".join(sites))


def avoided_sites(connection: sqlite3.Connection, marathon_id: int) -> list[str]:
    """Every site a marathon's modules leave out: the app's list, then its own."""
    return list(
        dict.fromkeys(app_avoided_sites() + get_avoided_sites(connection, marathon_id))
    )


class SiteStore(Protocol):
    # Which list this is, so a lookup's suggestions reach the list that asked for them.
    key: object

    def load(self) -> list[str]: ...
    def add(self, site: str) -> None: ...
    def remove(self, site: str) -> None: ...


class AppSites:
    key: object = "every marathon"

    def load(self) -> list[str]:
        return app_avoided_sites()

    def add(self, site: str) -> None:
        sites = app_avoided_sites()
        if site not in sites:
            save_app_avoided_sites([*sites, site])

    def remove(self, site: str) -> None:
        save_app_avoided_sites([s for s in app_avoided_sites() if s != site])


class MarathonSites:
    def __init__(self, connection: sqlite3.Connection, marathon_id: int) -> None:
        self.connection = connection
        self.marathon_id = marathon_id
        self.key: object = marathon_id

    def load(self) -> list[str]:
        return get_avoided_sites(self.connection, self.marathon_id)

    def add(self, site: str) -> None:
        add_avoided_site(self.connection, self.marathon_id, site)

    def remove(self, site: str) -> None:
        remove_avoided_site(self.connection, self.marathon_id, site)


class SiteList(QWidget):
    """One list of sites to leave out, with a field to add an address or look up a name."""

    def __init__(self, title: str, channel: Channel, tasks: AiTasks) -> None:
        super().__init__()
        self.channel = channel
        self.tasks = tasks
        self.store: SiteStore | None = None
        self.marathon_id: int | None = None
        # Per list: the addresses a lookup found, and a note on the last lookup or error.
        self.suggested: dict[object, list[str]] = {}
        self.notes: dict[object, tuple[str, str]] = {}
        self.worker: AiWorker | None = None

        self.field = QLineEdit()
        self.field.setPlaceholderText("An address, such as skillshare.com, or a name")
        self.field.returnPressed.connect(self.submit)
        self.add_button = QPushButton("Add")
        self.add_button.setProperty("role", "secondary")
        self.add_button.clicked.connect(self.submit)
        self.rows = QVBoxLayout()
        self.rows.setSpacing(theme.SPACE_S)
        self.note = make_label("hint")
        # Per list: whether a lookup is running for it, which the hint line points to.
        self.looking: set[object] = set()
        self.activity_hint = activity_hint(tasks.activity)

        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(theme.SPACE_S)
        column.addWidget(make_label("track_title", title))
        column.addLayout(self.rows)
        entry = QHBoxLayout()
        entry.addWidget(self.field, stretch=1)
        entry.addWidget(self.add_button)
        column.addLayout(entry)
        column.addWidget(self.note)
        column.addWidget(self.activity_hint)

    def show_store(self, store: SiteStore, marathon_id: int) -> None:
        """Show this list, inside the marathon whose Settings are open."""
        self.store = store
        self.marathon_id = marathon_id
        self.redraw()

    def redraw(self) -> None:
        clear_layout(self.rows)
        if self.store is None:
            return
        key = self.store.key
        try:
            sites = self.store.load()
        except sqlite3.Error as error:
            sites = []
            self.notes[key] = ("error", f"Couldn't read the list: {error}")
        if not sites:
            self.rows.addWidget(make_label("hint", "None yet."))
        for site in sites:
            self.rows.addLayout(
                self.row("link-off", site, [("Remove", self.remover(site))])
            )
        for site in self.suggested.get(key, []):
            actions = [("Add", self.accepter(site)), ("Dismiss", self.dismisser(site))]
            self.rows.addLayout(self.row("search", f"Found: {site}", actions))
        role, text = self.notes.get(key, ("hint", ""))
        self.note.setProperty("role", role)
        self.note.setText(text)
        self.note.setVisible(bool(text))
        self.activity_hint.setVisible(key in self.looking)
        restyle(self.note)

    def row(
        self, icon: str, text: str, actions: list[tuple[str, Callable[[], None]]]
    ) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(theme.SPACE_S)
        row.addWidget(IconLabel(icon))
        row.addWidget(make_label("", text), stretch=1)
        for word, action in actions:
            button = QPushButton(word)
            button.setProperty("role", "secondary")
            button.clicked.connect(action)
            row.addWidget(button)
        return row

    def remover(self, site: str) -> Callable[[], None]:
        return lambda: self.change(lambda store: store.remove(site))

    def accepter(self, site: str) -> Callable[[], None]:
        def accept() -> None:
            self.drop_suggestion(site)
            self.change(lambda store: store.add(site))

        return accept

    def dismisser(self, site: str) -> Callable[[], None]:
        def dismiss() -> None:
            self.drop_suggestion(site)
            self.redraw()

        return dismiss

    def drop_suggestion(self, site: str) -> None:
        assert self.store is not None
        key = self.store.key
        self.suggested[key] = [s for s in self.suggested.get(key, []) if s != site]

    def change(self, edit: Callable[[SiteStore], None]) -> None:
        assert self.store is not None
        self.notes.pop(self.store.key, None)
        try:
            edit(self.store)
        except sqlite3.Error as error:
            self.notes[self.store.key] = ("error", f"Couldn't save the list: {error}")
        self.redraw()

    def submit(self) -> None:
        text = self.field.text().strip()
        if not text or self.store is None or self.marathon_id is None:
            return
        if (site := site_of(text)) is not None:
            self.field.clear()
            self.drop_suggestion(site)
            self.change(lambda store: store.add(site))
            return
        self.look_up(text)

    def look_up(self, name: str) -> None:
        assert self.store is not None and self.marathon_id is not None
        store, marathon_id = self.store, self.marathon_id
        if self.tasks.busy:
            self.notes[store.key] = ("error", self.tasks.wait_note())
            self.redraw()
            return
        self.tasks.start(marathon_id, name, in_settings=True)
        self.looking.add(store.key)
        self.field.clear()
        self.notes[store.key] = ("hint", f"Searching the web for “{name}”…")
        self.redraw()

        def found(sites: list[str]) -> None:
            self.tasks.finish(marathon_id)
            self.looking.discard(store.key)
            self.looked_up(store, name, sites)

        def failed(error: str) -> None:
            self.tasks.finish(marathon_id)
            self.looking.discard(store.key)
            self.notes[store.key] = ("error", f"Couldn't look up “{name}”: {error}")
            self.redraw()

        self.worker = run_in_background(
            lambda progress: look_up_site(self.channel, name, progress),
            found,
            failed,
            owner=self,
            activity=Activity(f"Looking up “{name}”", "the name you typed in Settings"),
            log=self.tasks.activity,
        )

    def looked_up(self, store: SiteStore, name: str, sites: list[str]) -> None:
        self.worker = None
        try:
            listed = store.load()
        except sqlite3.Error:
            listed = []
        earlier = self.suggested.get(store.key, [])
        new = [s for s in sites if s not in listed and s not in earlier]
        self.suggested[store.key] = earlier + new
        if not sites:
            note = f"No address found for “{name}”. Try typing its address."
        elif all(site in listed for site in sites):
            note = f"“{name}” is already on the list."
        else:
            note = ""
        self.notes[store.key] = ("hint", note)
        if self.store is not None and self.store.key == store.key:
            self.redraw()


class AvoidedSites(QWidget):
    """Both lists: every marathon's, and the open marathon's own."""

    def __init__(
        self, connection: sqlite3.Connection, channel: Channel, tasks: AiTasks
    ) -> None:
        super().__init__()
        self.connection = connection
        self.every = SiteList("Every marathon", channel, tasks)
        self.this = SiteList("This marathon", channel, tasks)
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(theme.SPACE_M)
        column.addWidget(make_label("label", "SITES TO LEAVE OUT"))
        column.addWidget(
            make_label(
                "hint",
                "Links from these sites, and from their subdomains, are left out of every "
                "module written from now on. Type a site's address, or its name to look it "
                "up.",
            )
        )
        column.addWidget(self.every)
        column.addWidget(self.this)

    def show_marathon(self, marathon_id: int | None) -> None:
        """A marathon that isn't saved yet has no list of its own, and no lookups."""
        self.setVisible(marathon_id is not None)
        if marathon_id is not None:
            self.every.show_store(AppSites(), marathon_id)
            self.this.show_store(
                MarathonSites(self.connection, marathon_id), marathon_id
            )
