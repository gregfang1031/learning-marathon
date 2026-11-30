"""The two rows of tabs at the top of the window.

The top bar is on every screen: the app's name with a home icon at the left, and at the right
AI activity (with a dot while an AI call runs) and Global settings, which apply to the whole
app. Clicking the tab of the Global screen in view goes back to where the learner was. Inside a marathon, a second row names it and holds its own tabs, Plan and Settings, so it
is clear that those screens are only about this learning plan.
"""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from learning_marathon.ui import theme
from learning_marathon.ui.widgets import IconButton, card_layout, make_card


def tab_group(owner: QWidget, buttons: list[QPushButton]) -> QButtonGroup:
    group = QButtonGroup(owner)
    group.setExclusive(True)
    for button in buttons:
        button.setCheckable(True)
        group.addButton(button)
    return group


def show_checked(group: QButtonGroup, button: QPushButton | None) -> None:
    """Highlight one tab, or none when the screen in view isn't one of this row's."""
    if button is None:
        group.setExclusive(False)
        for each in group.buttons():
            each.setChecked(False)
        group.setExclusive(True)
    else:
        button.setChecked(True)


def marathon_layout(
    page: QWidget,
    tabs: QWidget,
    content: QWidget,
    trailing: QWidget | None = None,
) -> QScrollArea:
    """Lay out a marathon screen: its tabs at the top, which stay in view, and the tab's
    own content below them, which scrolls. The tabs sit at the content's left edge, in the
    same place on every marathon screen; `trailing` sits at the row's right end. Returns the
    content's scroll area."""
    strip = QWidget()
    strip_row = QHBoxLayout(strip)
    # Room below the card, so its shadow isn't cut off where the scrolling part begins.
    strip_row.setContentsMargins(
        theme.PAGE_MARGIN, theme.SPACE_M, theme.PAGE_MARGIN, theme.SPACE_M
    )
    lined_up = QWidget()
    lined_up.setMaximumWidth(theme.WIDE_PAGE_MAX_WIDTH)
    tab_row = QHBoxLayout(lined_up)
    tab_row.setContentsMargins(0, 0, 0, 0)
    tab_row.addWidget(tabs)
    tab_row.addStretch()
    if trailing is not None:
        tab_row.addWidget(trailing)
    strip_row.addStretch()
    strip_row.addWidget(lined_up, stretch=1)
    strip_row.addStretch()

    content.setMaximumWidth(theme.WIDE_PAGE_MAX_WIDTH)
    centered = QWidget()
    around = QHBoxLayout(centered)
    around.setContentsMargins(
        theme.PAGE_MARGIN, theme.SPACE_S, theme.PAGE_MARGIN, theme.PAGE_MARGIN
    )
    around.addStretch()
    around.addWidget(content, stretch=1, alignment=Qt.AlignmentFlag.AlignTop)
    around.addStretch()
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    scroll.setWidget(centered)

    column = QVBoxLayout(page)
    column.setContentsMargins(0, 0, 0, 0)
    column.setSpacing(0)
    column.addWidget(strip)
    column.addWidget(scroll, stretch=1)
    return scroll


class TopBar(QFrame):
    home_clicked = Signal()
    activity_clicked = Signal()
    settings_clicked = Signal()

    def __init__(self, app_name: str) -> None:
        super().__init__()
        self.setProperty("role", "top_bar")
        self.setFixedHeight(theme.TOP_BAR_HEIGHT)
        self.home_button = IconButton("home", app_name, role="home")
        self.home_button.setToolTip("All your marathons")
        self.home_button.clicked.connect(self.home_clicked)
        self.activity_button = IconButton("activity", "AI activity", role="tab")
        self.activity_button.clicked.connect(self.activity_clicked)
        self.settings_button = IconButton("settings", "Global settings", role="tab")
        self.settings_button.clicked.connect(self.settings_clicked)
        self.tabs = tab_group(self, [self.activity_button, self.settings_button])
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
        row.addWidget(self.home_button)
        row.addStretch()
        row.addWidget(self.activity_button)
        row.addWidget(self.running_dot)
        row.addWidget(self.settings_button)
        self.show_current(None)

    def show_current(self, tab: str | None) -> None:
        """`activity`, `settings`, or None for a screen that isn't one of these tabs."""
        buttons = {"activity": self.activity_button, "settings": self.settings_button}
        show_checked(self.tabs, buttons.get(tab or ""))
        # An open Global screen's tab leads back to where the learner was.
        self.activity_button.setToolTip(
            "Back to where you were"
            if tab == "activity"
            else "Every AI call since the app opened"
        )
        self.settings_button.setToolTip(
            "Back to where you were"
            if tab == "settings"
            else "Settings for the whole app"
        )

    def show_running(self, running: bool) -> None:
        self.running_dot.setVisible(running)


class MarathonTabs(QWidget):
    """A marathon's own tabs, Plan and Settings, at the top of each of its screens. Each
    screen has its own copy with its own tab highlighted; only the tabs stay the same as
    the learner switches. They appear once the plan is being built.
    """

    plan_clicked = Signal()
    settings_clicked = Signal()

    def __init__(self, current: str) -> None:
        super().__init__()
        self.plan_button = IconButton("list-check", "Plan", role="tab")
        self.plan_button.clicked.connect(self.plan_clicked)
        self.settings_button = IconButton("settings", "Settings", role="tab")
        self.settings_button.setToolTip("Settings for this learning plan only")
        self.settings_button.clicked.connect(self.settings_clicked)
        self.tabs = tab_group(self, [self.plan_button, self.settings_button])
        # A small card holds the tabs, sized to them.
        card = make_card()
        inside = QHBoxLayout()
        inside.setContentsMargins(
            theme.SPACE_S, theme.SPACE_S, theme.SPACE_S, theme.SPACE_S
        )
        inside.setSpacing(theme.SPACE_S)
        inside.addWidget(self.plan_button)
        inside.addWidget(self.settings_button)
        column = card_layout(card)
        column.setContentsMargins(0, 0, 0, 0)
        column.addLayout(inside)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(card)
        buttons = {"plan": self.plan_button, "settings": self.settings_button}
        own = buttons[current]
        show_checked(self.tabs, own)
        # A click switches screens; this copy stays on its own screen's tab, or it would
        # show the other tab highlighted when the learner comes back to it.
        self.tabs.buttonClicked.connect(lambda _: show_checked(self.tabs, own))
