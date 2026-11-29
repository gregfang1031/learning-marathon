"""How checks show on the plan page: a badge per checked track and per checked module, the
findings under a track, and the module's learnability check with a way to fix what it found.

Green means verified, amber unverified (it couldn't be confirmed: not wrong, not known right),
and red a problem found. Each badge is an icon with a word.
"""

from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QPushButton, QVBoxLayout, QWidget

from learning_marathon.storage.checks import ModuleCheck, Outcome, TrackCheck
from learning_marathon.storage.plans import SavedSource
from learning_marathon.ui import theme
from learning_marathon.ui.widgets import IconButton, IconLabel, IconTone, make_label

TRACK_WORDS: dict[Outcome, str] = {
    "verified": "Verified",
    "unverified": "Unverified",
    "problem": "Problem found",
}
MODULE_WORDS: dict[Outcome, str] = {
    "verified": "Learnable",
    "unverified": "Unsure",
    "problem": "Gaps found",
}
ICONS: dict[Outcome, str] = {
    "verified": "circle-check",
    "unverified": "help-circle",
    "problem": "circle-x",
}
TONES: dict[Outcome, IconTone] = {
    "verified": "accent",
    "unverified": "warning",
    "problem": "error",
}


def badge(outcome: Outcome, words: dict[Outcome, str]) -> QFrame:
    """A colored chip: the outcome's icon and its word."""
    chip = QFrame()
    chip.setProperty("role", "chip")
    chip.setProperty("tone", outcome)
    chip.setFixedHeight(theme.CHIP_HEIGHT)
    row = QHBoxLayout(chip)
    row.setContentsMargins(theme.SPACE_S + 2, 2, theme.SPACE_S + 4, 2)
    row.setSpacing(theme.SPACE_S)
    row.addWidget(IconLabel(ICONS[outcome], TONES[outcome]))
    text = make_label("chip_text", words[outcome])
    text.setWordWrap(False)
    row.addWidget(text)
    return chip


def finding_row(outcome: Outcome, text: str) -> QHBoxLayout:
    row = QHBoxLayout()
    row.setSpacing(theme.SPACE_S)
    row.addWidget(
        IconLabel(ICONS[outcome], TONES[outcome]), alignment=Qt.AlignmentFlag.AlignTop
    )
    row.addWidget(make_label("", text), stretch=1)
    return row


def findings_body(check: TrackCheck, sources: list[SavedSource]) -> QWidget:
    """What the check found about the track's knowledge and each of its links."""
    titles = {source.url: source.title or source.url for source in sources}
    body = QWidget()
    column = QVBoxLayout(body)
    column.setContentsMargins(0, 0, 0, 0)
    column.setSpacing(theme.SPACE_S)
    for finding in check.findings:
        if finding.about == "knowledge":
            what = "Knowledge"
        else:
            what = f"Link “{titles.get(finding.url, finding.url)}”"
        column.addLayout(finding_row(finding.outcome, f"{what}: {finding.note}"))
    return body


class ModuleCheckView(QWidget):
    """The learnability check: its badge, why, the gaps, and a button to write the module
    again with every issue the checks found as the advice."""

    def __init__(
        self, check: ModuleCheck, fixes: str, on_fix: Callable[[str], None]
    ) -> None:
        super().__init__()
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(theme.SPACE_S)
        top = QHBoxLayout()
        top.addWidget(badge(check.outcome, MODULE_WORDS))
        top.addStretch()
        column.addLayout(top)
        column.addWidget(make_label("", check.note))
        for gap in check.gaps:
            column.addLayout(finding_row("problem", gap))
        self.fix_button: QPushButton | None = None
        if fixes:
            column.addWidget(
                make_label(
                    "hint",
                    "Writing the module again with these fixes clears its ticks. The "
                    "fixes are kept with your feedback, so later writes keep them in mind.",
                )
            )
            self.fix_button = IconButton("refresh", "Write again with these fixes")
            self.fix_button.clicked.connect(lambda: on_fix(fixes))
            row = QHBoxLayout()
            row.addWidget(self.fix_button)
            row.addStretch()
            column.addLayout(row)
