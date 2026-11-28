"""The plan page: every module listed on the left, the chosen one in full on the right.

A module shows its focus, what it builds on and its outcome, then its tracks, each in its own
field with Knowledge, Steps and Links as dropdowns. Modules after the first are written when
the learner reaches them, so until then they show only their outline.
"""

import html
from datetime import date

from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtGui import QResizeEvent
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QScrollArea,
    QStyle,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from learning_marathon.core.guardrails import normalize_link
from learning_marathon.core.plan import Schedule, schedule
from learning_marathon.storage.marathons import MarathonBasics
from learning_marathon.storage.plans import (
    SavedModule,
    SavedPlan,
    SavedSource,
    SavedTrack,
)
from learning_marathon.ui import theme
from learning_marathon.ui.widgets import (
    UNREADABLE_NOTICE,
    card_layout,
    clear_layout,
    make_card,
    make_label,
)

NOT_WRITTEN = "written when you get here"


class PlanPage(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.plan: SavedPlan | None = None
        self.schedule: Schedule | None = None

        self.title = make_label("heading")
        self.details = make_label("hint")
        self.overview = make_label("hint")
        self.too_long = make_label("error")
        self.too_long.setVisible(False)
        self.module_list = ModuleList()
        self.module_list.currentRowChanged.connect(self.show_module)
        list_card = make_card()
        list_card.setFixedWidth(theme.MODULE_LIST_WIDTH)
        inside = card_layout(list_card)
        for widget in (self.title, self.details, self.overview, self.too_long):
            inside.addWidget(widget)
        inside.addSpacing(theme.FIELD_SPACING)
        inside.addWidget(self.module_list)

        # Rebuilt each time a module is chosen.
        self.detail = QVBoxLayout()
        self.detail.setSpacing(theme.FIELD_SPACING)
        detail_card = make_card()
        card_layout(detail_card).addLayout(self.detail)

        cards = QWidget()
        cards.setMaximumWidth(theme.WIDE_PAGE_MAX_WIDTH)
        row = QHBoxLayout(cards)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(theme.PAGE_MARGIN // 2)
        row.addWidget(list_card, alignment=Qt.AlignmentFlag.AlignTop)
        row.addWidget(detail_card, stretch=1, alignment=Qt.AlignmentFlag.AlignTop)

        # A long plan or module is taller than the window, so the page scrolls.
        centered = QWidget()
        around = QHBoxLayout(centered)
        around.setContentsMargins(*[theme.PAGE_MARGIN] * 4)
        around.addStretch()
        around.addWidget(cards, stretch=1)
        around.addStretch()
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll_area.setWidget(centered)
        page = QVBoxLayout(self)
        page.setContentsMargins(0, 0, 0, 0)
        page.addWidget(self.scroll_area)

    def show_plan(self, title: str, basics: MarathonBasics, plan: SavedPlan) -> None:
        self.plan = plan
        paced = schedule([module.minutes for module in plan.modules], basics)
        self.schedule = paced
        self.title.setText(title)
        self.details.setText(
            f"{basics.hours_per_week:g} hours a week · "
            f"{show_date(basics.start_date)} to {show_date(basics.end_date)}"
        )
        self.overview.setText(plan.overview)
        self.overview.setVisible(bool(plan.overview.strip()))
        self.too_long.setText(
            f"This plan needs {paced.total_minutes} minutes, more than the "
            f"{paced.available_minutes} you have."
        )
        self.too_long.setVisible(not paced.fits)

        # Filled, and module 1 chosen, without signals, so module 1 is drawn once, below.
        self.module_list.blockSignals(True)
        self.module_list.clear()
        for index, module in enumerate(plan.modules):
            self.module_list.addItem(
                f"{index + 1}. {module.title}\n{self.weeks_line(index, module)}"
            )
        if plan.modules:
            self.module_list.setCurrentRow(0)
        self.module_list.blockSignals(False)
        self.module_list.fit_height()
        if plan.modules:
            self.show_module(0)

    def show_module(self, index: int) -> None:
        plan, plan_schedule = self.require_plan()
        if not 0 <= index < len(plan.modules):
            return  # the list was cleared
        module = plan.modules[index]
        clear_layout(self.detail)

        self.detail.addWidget(make_label("heading", module.title))
        first, last = plan_schedule.weeks[index]
        weeks = f"Week {first}" if first == last else f"Weeks {first}–{last}"
        facts = [weeks, f"{module.minutes} min"]
        if module.tracks:
            facts.append(f"{len(module.tracks)} tracks")
        self.detail.addWidget(make_label("hint", " · ".join(facts)))
        self.add_field("Focus", module.focus)
        if module.builds_on.strip():
            self.add_field("Builds on", module.builds_on)
        self.add_field("Outcome", module.outcome)
        if module.results_unreadable:
            # Every link was left out, but not because the searches came back empty.
            self.detail.addWidget(make_label("error", UNREADABLE_NOTICE))
        elif module.dropped_sources:
            self.detail.addWidget(
                make_label("hint", dropped_note(module.dropped_sources))
            )

        if not module.tracks:
            self.detail.addWidget(make_label("hint", f"Its tracks are {NOT_WRITTEN}."))
        for track_index, track in enumerate(module.tracks):
            self.detail.addWidget(TrackField(track, opened=track_index == 0))
        self.scroll_area.verticalScrollBar().setValue(0)

    def add_field(self, name: str, text: str) -> None:
        field = QVBoxLayout()
        field.setSpacing(2)
        field.addWidget(make_label("field", name))
        field.addWidget(make_label("", text))
        self.detail.addLayout(field)

    def weeks_line(self, index: int, module: SavedModule) -> str:
        _, plan_schedule = self.require_plan()
        first, last = plan_schedule.weeks[index]
        weeks = f"week {first}" if first == last else f"weeks {first}–{last}"
        return weeks if module.tracks else f"{weeks}\n{NOT_WRITTEN}"

    def require_plan(self) -> tuple[SavedPlan, Schedule]:
        if self.plan is None or self.schedule is None:
            raise RuntimeError("The plan page has no plan yet.")
        return self.plan, self.schedule


class ModuleList(QListWidget):
    """The plan's modules, one wrapping row each.

    It is as tall as all its rows, so the whole page scrolls rather than the list.
    """

    def __init__(self) -> None:
        super().__init__()
        self.setProperty("role", "modules")
        self.setWordWrap(True)
        self.setTextElideMode(Qt.TextElideMode.ElideNone)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setResizeMode(QListWidget.ResizeMode.Adjust)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self.fit_height()  # a new width changes how many lines each row wraps into

    def fit_height(self) -> None:
        """Give each row the height its wrapped text needs, and the list their total."""
        width = self.viewport().width()
        # Qt draws the text inside the padding and its own small margin on each side.
        margin = self.style().pixelMetric(
            QStyle.PixelMetric.PM_FocusFrameHMargin, None, self
        )
        text_width = max(width - 2 * (theme.MODULE_ROW_PADDING_X + margin + 1), 1)
        total = 0
        for row in range(self.count()):
            item = self.item(row)
            text = self.fontMetrics().boundingRect(
                QRect(0, 0, text_width, 100_000), Qt.TextFlag.TextWordWrap, item.text()
            )
            height = (
                text.height() + 2 * theme.MODULE_ROW_PADDING_Y + theme.MODULE_ROW_GAP
            )
            item.setSizeHint(QSize(width, height))
            total += height
        self.setFixedHeight(total + 2 * self.frameWidth())


class TrackField(QFrame):
    """One track in its own field: its title and minutes, then three dropdowns."""

    def __init__(self, track: SavedTrack, *, opened: bool) -> None:
        super().__init__()
        self.setProperty("role", "track")
        column = QVBoxLayout(self)
        pad = theme.CARD_PADDING // 2
        column.setContentsMargins(pad, pad, pad, pad)
        column.setSpacing(4)
        heading = QHBoxLayout()
        heading.addWidget(make_label("track_title", track.title), stretch=1)
        heading.addWidget(make_label("hint", f"{track.minutes} min"))
        column.addLayout(heading)

        steps = "\n".join(
            f"{number}. {step}" for number, step in enumerate(track.steps, start=1)
        )
        self.sections = [
            Section("Knowledge", text_body(track.knowledge), opened=opened),
            Section("Steps", text_body(steps), opened=opened),
            Section("Links", links_body(track.sources), opened=opened),
        ]
        for section in self.sections:
            column.addWidget(section)


class Section(QWidget):
    """A dropdown: a header that shows or hides what is under it."""

    def __init__(self, name: str, body: QWidget, *, opened: bool) -> None:
        super().__init__()
        self.body = body
        self.header = QToolButton()
        self.header.setProperty("role", "section")
        self.header.setText(name)
        self.header.setCheckable(True)
        self.header.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.header.toggled.connect(self.set_open)
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(2)
        column.addWidget(self.header)
        column.addWidget(body)
        self.header.setChecked(opened)
        self.set_open(opened)

    def set_open(self, opened: bool) -> None:
        arrow = Qt.ArrowType.DownArrow if opened else Qt.ArrowType.RightArrow
        self.header.setArrowType(arrow)
        self.body.setVisible(opened)


def text_body(text: str) -> QWidget:
    body = QWidget()
    column = QVBoxLayout(body)
    column.setContentsMargins(theme.SECTION_INDENT, 0, 0, 0)
    column.addWidget(make_label("", text))
    return body


def links_body(sources: list[SavedSource]) -> QWidget:
    body = QWidget()
    column = QVBoxLayout(body)
    column.setContentsMargins(theme.SECTION_INDENT, 0, 0, 0)
    column.setSpacing(2)
    shown = 0
    for source in sources:
        # Only web links become clickable; the database already refuses anything else.
        if normalize_link(source.url) is None:
            continue
        column.addWidget(link_label(source.title or source.url, source.url))
        column.addWidget(
            make_label("hint", f"{source.kind.capitalize()} · {source.why}")
        )
        shown += 1
    if not shown:
        column.addWidget(make_label("hint", "No links for this track."))
    return body


def link_label(text: str, url: str) -> QLabel:
    """A clickable link. Both parts are escaped, since they come from the AI and the web."""
    label = QLabel(f'<a href="{html.escape(url, quote=True)}">{html.escape(text)}</a>')
    label.setTextFormat(Qt.TextFormat.RichText)
    label.setWordWrap(True)
    label.setOpenExternalLinks(True)
    label.setTextInteractionFlags(Qt.TextInteractionFlag.LinksAccessibleByMouse)
    # A tooltip guesses whether its text is rich text; <qt> settles it, so the escaped link
    # always shows exactly as written.
    label.setToolTip(f"<qt>{html.escape(url)}</qt>")
    return label


def dropped_note(count: int) -> str:
    if count == 1:
        return "1 link was left out because no search returned it."
    return f"{count} links were left out because no search returned them."


def show_date(day: date) -> str:
    return f"{day:%b} {day.day}, {day.year}"
