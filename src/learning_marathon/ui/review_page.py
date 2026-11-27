"""The review card: what the interview found, for the learner to check and edit before saving.

Each part is one sentence: a fixed lead-in ("You prefer feedback that's") and the learner's
editable ending. The parts zig-zag down the card, left, then right, then left again.
"""

from PySide6.QtCore import QEvent, QObject, Qt, Signal
from PySide6.QtGui import QPainter, QPaintEvent, QPalette, QTextOption
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLayout,
    QPushButton,
    QScrollArea,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from learning_marathon.core.interview import (
    CHECKLIST,
    TOPIC_LEAD_IN,
    ChecklistItem,
    ReviewedFinding,
)
from learning_marathon.ui import theme


class ReviewPage(QWidget):
    # Sent with (title, findings) when the learner presses Save.
    approved = Signal(str, object)

    def __init__(self) -> None:
        super().__init__()
        self.title = ""
        self.lines: dict[ChecklistItem, GrowingTextEdit] = {}
        self.evidence_labels: dict[ChecklistItem, QLabel] = {}
        self.evidence: dict[ChecklistItem, str | None] = {}
        # Topic notes: each line with the quote that backs it, rebuilt for every interview.
        self.topic_lines: list[tuple[GrowingTextEdit, str | None, str]] = []
        self.topic_box = QVBoxLayout()
        self.topic_box.setSpacing(theme.REVIEW_PART_SPACING)
        self.result = make_label("hint")
        self.save_button = QPushButton("Save")
        self.save_button.setProperty("role", "primary")
        self.save_button.clicked.connect(self.save)

        self.heading = make_label("heading")
        intro = make_label(
            "hint",
            "Along with your basics, your modules will be personalized from what's here! "
            "Check that it sounds like you, and change any words that don't.",
        )
        self.card = QFrame()
        self.card.setProperty("role", "card")
        self.card.setMaximumWidth(theme.CARD_MAX_WIDTH)
        theme.add_card_shadow(self.card)
        inside = QVBoxLayout(self.card)
        inside.setContentsMargins(*[theme.CARD_PADDING] * 4)
        inside.setSpacing(theme.REVIEW_PART_SPACING)
        inside.addWidget(self.heading)
        inside.addWidget(intro)
        for index, (item, entry) in enumerate(CHECKLIST.items()):
            line = GrowingTextEdit(right=index % 2 == 1)
            line.hint = "We didn't get to this one. Add it if it matters!"
            self.lines[item] = line
            self.evidence_labels[item] = make_label("hint")
            inside.addLayout(
                make_part(
                    entry.lead_in, line, self.evidence_labels[item], index % 2 == 1
                )
            )
        inside.addLayout(self.topic_box)
        buttons = QHBoxLayout()
        buttons.addWidget(self.result, stretch=1)
        buttons.addWidget(self.save_button)
        inside.addLayout(buttons)

        # The card can be taller than the window, so it scrolls.
        centered = QWidget()
        row = QHBoxLayout(centered)
        row.setContentsMargins(*[theme.PAGE_MARGIN] * 4)
        row.addStretch()
        row.addWidget(self.card, stretch=1)
        row.addStretch()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(centered)
        page = QVBoxLayout(self)
        page.setContentsMargins(0, 0, 0, 0)
        page.addWidget(scroll)

    def show_findings(self, title: str, findings: list[ReviewedFinding]) -> None:
        self.title = title
        self.heading.setText(title)
        self.result.clear()
        by_item = {finding.item: finding for finding in findings}
        for item, line in self.lines.items():
            finding = by_item.get(item)
            line.setPlainText(finding.summary if finding else "")
            self.evidence[item] = finding.evidence if finding else None
            note = evidence_note(finding.evidence) if finding else ""
            self.evidence_labels[item].setText(note)
            self.evidence_labels[item].setVisible(bool(note))
        self.show_topic_notes([f for f in findings if f.item == "topic"])

    def show_topic_notes(self, notes: list[ReviewedFinding]) -> None:
        while self.topic_box.count():
            item = self.topic_box.takeAt(0)
            if item is not None and (layout := item.layout()) is not None:
                clear_layout(layout)
        self.topic_lines = []
        # Topic parts carry on the zig-zag after the checklist's parts.
        for index, note in enumerate(notes, start=len(CHECKLIST)):
            right = index % 2 == 1
            line = GrowingTextEdit(right=right)
            line.setPlainText(note.summary)
            evidence = make_label("hint", evidence_note(note.evidence))
            lead_in = note.lead_in or TOPIC_LEAD_IN
            self.topic_box.addLayout(make_part(lead_in, line, evidence, right))
            self.topic_lines.append((line, note.evidence, lead_in))

    def save(self) -> None:
        findings = [
            ReviewedFinding(item, line.toPlainText(), self.evidence[item])
            for item, line in self.lines.items()
            if line.toPlainText().strip()
        ]
        findings += [
            ReviewedFinding("topic", line.toPlainText(), evidence, lead_in)
            for line, evidence, lead_in in self.topic_lines
            if line.toPlainText().strip()
        ]
        self.approved.emit(self.title, findings)

    def show_saved(self) -> None:
        self.result.setProperty("role", "hint")
        self.result.setText("Saved! Nice work!")
        restyle(self.result)

    def show_error(self, message: str) -> None:
        self.result.setProperty("role", "error")
        self.result.setText(message)
        restyle(self.result)


class GrowingTextEdit(QTextEdit):
    """A plain-text box that grows to fit its text, so a long line is never cut off."""

    def __init__(self, *, right: bool = False) -> None:
        super().__init__()
        self.setProperty("role", "summary")
        self.setAcceptRichText(False)
        self.side = Qt.AlignmentFlag.AlignRight if right else Qt.AlignmentFlag.AlignLeft
        # Shown while the box is empty. Qt's own placeholder always sits on the left, so this
        # box draws its hint itself, on the same side as its text.
        self.hint = ""
        option = QTextOption()
        option.setWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
        option.setAlignment(self.side)
        self.document().setDefaultTextOption(option)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.document().contentsChanged.connect(self.fit_height)
        self.viewport().installEventFilter(self)
        self.fit_height()

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() == QEvent.Type.Resize:
            self.fit_height()  # a new width changes how many lines the text wraps into
        return super().eventFilter(watched, event)

    def paintEvent(self, event: QPaintEvent) -> None:
        super().paintEvent(event)
        if self.hint and self.document().isEmpty():
            painter = QPainter(self.viewport())
            painter.setPen(self.palette().color(QPalette.ColorRole.PlaceholderText))
            margin = int(self.document().documentMargin())
            area = self.viewport().rect().adjusted(margin, margin, -margin, -margin)
            painter.drawText(area, self.side | Qt.TextFlag.TextWordWrap, self.hint)
            painter.end()

    def fit_height(self) -> None:
        document = self.document()
        document.setTextWidth(self.viewport().width())
        text_height = max(document.size().height(), self.fontMetrics().lineSpacing())
        # The border and padding around the text; these don't depend on whether the box is
        # on screen yet, unlike its viewport.
        margins = self.contentsMargins()
        self.setFixedHeight(int(text_height) + margins.top() + margins.bottom())


def make_part(
    lead_in: str, line: GrowingTextEdit, evidence: QLabel, right: bool
) -> QHBoxLayout:
    """One sentence of the card: the lead-in above the editable ending, then the quote, all
    kept to one side of the card."""
    alignment = Qt.AlignmentFlag.AlignRight if right else Qt.AlignmentFlag.AlignLeft
    lead = make_label("lead", lead_in)
    lead.setAlignment(alignment)
    evidence.setAlignment(alignment)
    part = QWidget()
    part.setMaximumWidth(theme.REVIEW_PART_WIDTH)
    column = QVBoxLayout(part)
    column.setContentsMargins(0, 0, 0, 0)
    column.addWidget(lead)
    column.addWidget(line)
    column.addWidget(evidence)
    row = QHBoxLayout()
    if right:
        row.addStretch()
    row.addWidget(part, stretch=1)
    if not right:
        row.addStretch()
    return row


def clear_layout(layout: QLayout) -> None:
    while layout.count():
        item = layout.takeAt(0)
        if item is None:
            break
        if (widget := item.widget()) is not None:
            # Detach it now, so it's gone from the card at once, then let Qt delete it.
            widget.setParent(None)
            widget.deleteLater()
        elif (inner := item.layout()) is not None:
            clear_layout(inner)


def evidence_note(evidence: str | None) -> str:
    if evidence is None:
        return "No quote from your answers backs this part."
    return f"From your answers: “{evidence}”"


def make_label(role: str, text: str = "") -> QLabel:
    label = QLabel(text)
    label.setProperty("role", role)
    label.setWordWrap(True)
    # The text can come from the AI or the learner, so tags in it ("<div>") stay as written.
    label.setTextFormat(Qt.TextFormat.PlainText)
    return label


def restyle(widget: QWidget) -> None:
    # Qt applies style sheet rules for a property only when the widget is polished again.
    widget.style().unpolish(widget)
    widget.style().polish(widget)
