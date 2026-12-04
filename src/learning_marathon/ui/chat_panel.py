"""The chat panel beside the plan: a marathon's chat sessions, like any AI chat app's.

The learner picks a session (or starts one), says what a message is about (the whole
marathon, a module or a track), and sends it. Each reply is written from the database, not
from a long chat history (see `core/chat.py`), and runs beside other AI work. The Memory
view shows exactly what the next message will be sent with.
"""

import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import (
    QFont,
    QKeyEvent,
    QPixmap,
    QStandardItem,
    QStandardItemModel,
    QTextCharFormat,
    QTextCursor,
    QTextDocument,
)
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from learning_marathon.ai.channel import Channel
from learning_marathon.core.chat import (
    KIND_WORDS,
    LINK,
    PHOTO_TYPES,
    TEXT_SUFFIXES,
    ChatAnswer,
    FileRefused,
    LoadedFile,
    Memory,
    about_words,
    answer,
    describe_memory,
    exchanges_to_fold,
    feedback_module,
    feedback_note,
    files_fit,
    fold_summary,
    load_file,
)
from learning_marathon.core.guardrails import normalize_link
from learning_marathon.core.plan import NO_PERSONAL
from learning_marathon.storage.chats import (
    About,
    ChatFile,
    ChatMessage,
    add_exchange,
    delete_session,
    get_messages,
    get_session,
    list_sessions,
    remove_stored,
    rename_session,
    save_chat_feedback,
    save_summary,
    set_use_profile,
    start_session,
    store_file,
)
from learning_marathon.storage.feedback import SavedFeedback, get_feedback
from learning_marathon.storage.interviews import get_interview
from learning_marathon.storage.marathons import get_marathon
from learning_marathon.storage.plans import SavedPlan, get_plan
from learning_marathon.ui import theme
from learning_marathon.ui.about_you import personal_for
from learning_marathon.ui.activity import Activity
from learning_marathon.ui.settings import saved_chat_memory
from learning_marathon.ui.tasks import AiTasks
from learning_marathon.ui.widgets import (
    IconButton,
    SendOnEnter,
    clear_layout,
    make_chip,
    make_label,
)
from learning_marathon.ui.worker import AiWorker, run_in_background

NEW_CHAT = "New chat"
PLACEHOLDER = "Ask anything… (Enter to send, Shift+Enter for a new line)"


@dataclass(frozen=True)
class Pending:
    """A message whose reply is being written, and the chat it goes to."""

    marathon_id: int
    session_id: int | None  # None: a new chat, saved together with this reply
    message: ChatMessage
    files: tuple[LoadedFile, ...] = ()
    use_profile: bool = True  # for a new chat, kept with it when it is saved


def about_choices(plan: SavedPlan | None) -> list[About]:
    """What a message can be about: the whole marathon, then each module and its tracks."""
    choices = [About()]
    for number, module in enumerate(plan.modules if plan else [], start=1):
        choices.append(About(number, None, module.title))
        choices.extend(
            About(number, place, track.title)
            for place, track in enumerate(module.tracks, start=1)
        )
    return choices


def about_label(about: About) -> str:
    if about.module is None:
        return "The whole marathon"
    if about.track is None:
        return f"{about.module}. {about.title}"
    return f"      {about.title}"


def exchanges_of(messages: list[ChatMessage]) -> int:
    return len(messages) // 2


def exchanges_words(count: int, word: str) -> str:
    """Like "last 3 exchanges", or "last exchange" when there is one."""
    return f"{word} exchange" if count == 1 else f"{word} {count} exchanges"


def history_words(summary: bool, recent: int) -> str:
    """What of the chat so far a reply is sent with, for AI activity: nothing for a new
    chat, never "its last 0 exchanges"."""
    if summary and recent:
        return f"; the chat's summary and its {exchanges_words(recent, 'last')}"
    if summary:
        return "; the chat's summary"
    if recent:
        return f"; the chat's {exchanges_words(recent, 'last')}"
    return ""


# How close to the bottom counts as at the newest message, in pixels.
AT_END_SLACK = 8


def render_markdown(text: str) -> str:
    """The AI's Markdown as rich text for a label, read strictly: HTML in it shows as
    text, and bare "www." addresses don't become links. As a second guard behind
    `ground_reply`, only web links written out in the saved text, which the app already
    checked against the reply's own searches, stay clickable; any other link the Markdown
    reader made (a `file:` address, a half-written one) becomes plain text."""
    kept = {
        key
        for match in LINK.finditer(text)
        if (key := normalize_link(match["target"] or match["auto"] or match["bare"]))
    }
    document = QTextDocument()
    document.setMarkdown(
        text,
        QTextDocument.MarkdownFeature.MarkdownDialectCommonMark
        | QTextDocument.MarkdownFeature.MarkdownNoHTML,
    )
    # Found first and changed after, since changing the text's look reshapes its pieces.
    unchecked: list[tuple[int, int]] = []
    block = document.begin()
    while block.isValid():
        pieces = block.begin()
        while not pieces.atEnd():
            piece = pieces.fragment()
            pieces += 1
            look = piece.charFormat()
            if look.isAnchor() and normalize_link(look.anchorHref()) not in kept:
                unchecked.append((piece.position(), piece.position() + piece.length()))
        block = block.next()
    for start, end in unchecked:
        cursor = QTextCursor(document)
        cursor.setPosition(start)
        cursor.setPosition(end, QTextCursor.MoveMode.KeepAnchor)
        cursor.setCharFormat(QTextCharFormat())
    return document.toHtml()


THUMBNAIL_WIDTH = 160
SaveFeedback = Callable[
    [ChatMessage, str], str | None
]  # returns why it failed, if it did


def file_pieces(files: tuple[ChatFile, ...], folder: Path | None) -> list[QWidget]:
    """A small picture of each saved photo, and a chip naming every other file (or a
    photo not saved yet, still waiting for its reply)."""
    pieces: list[QWidget] = []
    for file in files:
        saved = folder is not None and bool(file.stored)
        picture = (
            QPixmap(str(folder / file.stored))
            if saved and folder is not None and file.kind == "photo"
            else None
        )
        if picture is not None and not picture.isNull():
            label = QLabel()
            label.setPixmap(
                picture.scaledToWidth(
                    min(THUMBNAIL_WIDTH, picture.width()),
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
            label.setToolTip(file.name)
            pieces.append(label)
        else:
            missing = (
                saved and folder is not None and not (folder / file.stored).exists()
            )
            words = f"{KIND_WORDS[file.kind]}: {file.name}"
            chip = make_chip(
                "paperclip", f"{words} (copy missing)" if missing else words
            )
            if missing and folder is not None:
                chip.setToolTip(f"The app's copy should be at {folder / file.stored}")
            pieces.append(chip)
    return pieces


class FeedbackEditor(QWidget):
    """Under a reply: Save as feedback opens a box filled with the reply, for the learner
    to cut down to what later modules should know, then save."""

    def __init__(
        self, message: ChatMessage, on_save: SaveFeedback, drafts: dict[int, str]
    ) -> None:
        super().__init__()
        self.message = message
        self.on_save = on_save
        # Notes being edited, by reply, kept by the panel, so a redraw (a reply landing,
        # say) never throws away what the learner has typed.
        self.drafts = drafts
        column = QVBoxLayout(self)
        column.setContentsMargins(0, theme.SPACE_S, 0, 0)
        if message.saved_as_feedback:
            column.addWidget(make_label("meta", "Saved as feedback"))
            return
        self.open_button = IconButton("check", "Save as feedback")
        self.open_button.clicked.connect(self.open)
        self.hint = make_label(
            "hint",
            "Keep only what later modules should know. They are written from your words.",
        )
        self.box = QPlainTextEdit(drafts.get(message.id or 0, message.text))
        self.box.setFixedHeight(theme.ANSWER_HEIGHT)
        self.box.textChanged.connect(self.keep_draft)
        self.save_button = QPushButton("Save")
        self.save_button.setProperty("role", "secondary")
        self.save_button.clicked.connect(self.save)
        cancel = QPushButton("Cancel")
        cancel.setProperty("role", "secondary")
        cancel.clicked.connect(self.cancel)
        self.buttons = QWidget()
        row = QHBoxLayout(self.buttons)
        row.setContentsMargins(0, 0, 0, 0)
        row.addStretch()
        row.addWidget(cancel)
        row.addWidget(self.save_button)
        self.error = make_label("error")
        start = QHBoxLayout()
        start.addWidget(self.open_button)
        start.addStretch()
        column.addLayout(start)
        for widget in (self.hint, self.box, self.buttons, self.error):
            column.addWidget(widget)
        self.close_editor()
        if message.id in drafts:
            self.open()

    def open(self) -> None:
        self.open_button.hide()
        for widget in (self.hint, self.box, self.buttons):
            widget.show()
        self.box.setFocus()

    def keep_draft(self) -> None:
        if self.message.id is not None:
            self.drafts[self.message.id] = self.box.toPlainText()

    def cancel(self) -> None:
        self.drafts.pop(self.message.id or 0, None)
        self.box.setPlainText(self.message.text)
        self.drafts.pop(self.message.id or 0, None)  # setting the text kept it again
        self.close_editor()

    def close_editor(self) -> None:
        self.open_button.show()
        for widget in (self.hint, self.box, self.buttons, self.error):
            widget.hide()

    def save(self) -> None:
        problem = self.on_save(self.message, self.box.toPlainText())
        if problem:
            self.error.setText(problem)
            self.error.show()


def bubble(
    message: ChatMessage,
    folder: Path | None = None,
    on_save: SaveFeedback | None = None,
    drafts: dict[int, str] | None = None,
) -> QFrame:
    """One message: the learner's as typed, with its files; the AI's as Markdown (bold,
    lists, links), with Save as feedback under it once it is saved."""
    frame = QFrame()
    frame.setProperty(
        "role", "chat_learner" if message.role == "learner" else "chat_ai"
    )
    inside = QVBoxLayout(frame)
    inside.setContentsMargins(
        theme.SPACE_M, theme.SPACE_S, theme.SPACE_M, theme.SPACE_S
    )
    inside.setSpacing(2)
    if message.role == "learner":
        inside.addWidget(make_label("meta", f"About {about_words(message.about)}"))
    # The learner's words stay exactly as typed; the AI's reply is Markdown, whose links
    # the app has already checked against the reply's own searches.
    if message.role == "learner":
        text = QLabel(message.text)
        text.setTextFormat(Qt.TextFormat.PlainText)
    else:
        text = QLabel(render_markdown(message.text))
        text.setTextFormat(Qt.TextFormat.RichText)
    text.setWordWrap(True)
    text.setOpenExternalLinks(True)
    text.setTextInteractionFlags(
        Qt.TextInteractionFlag.TextBrowserInteraction
        | Qt.TextInteractionFlag.TextSelectableByKeyboard
    )
    inside.addWidget(text)
    pieces = file_pieces(message.files, folder)
    if pieces:
        row = QHBoxLayout()
        for piece in pieces:
            row.addWidget(piece)
        row.addStretch()
        inside.addLayout(row)
    if message.role == "ai" and message.id is not None and on_save is not None:
        inside.addWidget(
            FeedbackEditor(message, on_save, {} if drafts is None else drafts)
        )
    return frame


def file_filter(reads: frozenset[str]) -> str:
    """The kinds the file picker offers: text always, photos and PDFs if the channel can
    send them."""
    kinds = []
    if "photo" in reads:
        kinds.append("Photos (" + " ".join(f"*{s}" for s in PHOTO_TYPES) + ")")
    if "pdf" in reads:
        kinds.append("PDFs (*.pdf)")
    kinds.append(
        "Text and code (" + " ".join(f"*{s}" for s in sorted(TEXT_SUFFIXES)) + ")"
    )
    every = " ".join(part[part.index("(") + 1 : -1] for part in kinds)
    return ";;".join([f"Everything it can read ({every})", *kinds])


class ChatPanel(QFrame):
    closed = Signal()
    edit_profile = Signal()  # the learner wants to change their notes about themselves

    def __init__(
        self,
        connection: sqlite3.Connection,
        channel: Channel,
        tasks: AiTasks,
        attachments: Path,
    ) -> None:
        """`attachments` is the folder where copies of attached files are kept."""
        super().__init__()
        self.setProperty("role", "chat_panel")
        self.folder = attachments
        self.setFixedWidth(theme.CHAT_PANEL_WIDTH)
        self.connection = connection
        self.channel = channel
        self.tasks = tasks
        self.marathon_id = 0
        self.session_id: int | None = (
            None  # None: a new chat, saved with its first reply
        )
        # One reply is written at a time.
        self.waiting: Pending | None = None
        # Replies that failed, by marathon and chat: the learner's message and why, shown
        # when that chat is open.
        self.failed: dict[
            tuple[int, int | None], tuple[str, str, tuple[LoadedFile, ...]]
        ] = {}
        self.attached: list[LoadedFile] = []  # picked for the next message
        self.drafts: dict[int, str] = {}  # feedback notes being edited, by reply
        self.new_chat_uses_profile = True  # "Use my profile" for a chat not saved yet
        self.reply_worker: AiWorker | None = None
        self.folding: dict[int, AiWorker] = {}  # summaries being rewritten, by session

        self.sessions = QComboBox()
        self.sessions.activated.connect(self.pick_session)
        rename = IconButton("pencil", "")
        rename.setToolTip("Rename this chat")
        rename.clicked.connect(self.start_rename)
        new = IconButton("plus", "New")
        new.clicked.connect(self.new_chat)
        close = IconButton("x", "")
        close.setToolTip("Hide the chat")
        close.clicked.connect(self.closed.emit)
        top = QHBoxLayout()
        top.addWidget(self.sessions, stretch=1)
        for button in (rename, new, close):
            top.addWidget(button)

        self.rename_box = QLineEdit()
        self.rename_box.setPlaceholderText("A name for this chat")
        self.rename_box.returnPressed.connect(self.finish_rename)
        self.rename_box.hide()

        self.memory_button = IconButton("notes", "Memory")
        self.memory_button.setCheckable(True)
        self.memory_button.setToolTip("What the AI is sent with your next message")
        self.memory_button.toggled.connect(self.show_memory)
        self.delete_button = IconButton("trash", "Delete chat")
        self.delete_button.clicked.connect(self.ask_delete)
        self.use_profile = QCheckBox("Use my profile")
        self.use_profile.setChecked(True)
        self.use_profile.setToolTip(
            "Replies in this chat read what you wrote about yourself in Settings"
        )
        self.use_profile.toggled.connect(self.profile_toggled)
        edit = QPushButton("edit profile")
        edit.setProperty("role", "link")
        edit.setFlat(True)
        edit.clicked.connect(self.edit_profile.emit)
        tools = QHBoxLayout()
        tools.addWidget(self.memory_button)
        tools.addStretch()
        tools.addWidget(self.delete_button)
        profile_row = QHBoxLayout()
        profile_row.addWidget(self.use_profile)
        profile_row.addWidget(edit)
        profile_row.addStretch()

        self.confirm = QWidget()
        confirm_row = QHBoxLayout(self.confirm)
        confirm_row.setContentsMargins(0, 0, 0, 0)
        confirm_row.addWidget(make_label("error", "Delete this chat and its messages?"))
        self.confirm_yes = yes = QPushButton("Delete")
        yes.setProperty("role", "secondary")
        yes.clicked.connect(self.delete_chat)
        no = QPushButton("Keep")
        no.setProperty("role", "secondary")
        no.clicked.connect(self.confirm.hide)
        confirm_row.addWidget(yes)
        confirm_row.addWidget(no)
        self.confirm.hide()

        self.messages = QVBoxLayout()
        self.messages.setSpacing(theme.SPACE_M)
        holder = QWidget()
        column = QVBoxLayout(holder)
        column.setContentsMargins(0, 0, theme.SPACE_S, 0)
        column.addLayout(self.messages)
        column.addStretch()
        self.message_scroll = QScrollArea()
        self.message_scroll.setWidgetResizable(True)
        self.message_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.message_scroll.setWidget(holder)
        self.message_holder = holder
        # Kept at the newest message while new bubbles are laid out, until the learner
        # scrolls up to read; then a redraw keeps their place instead.
        self.stick_to_end = True
        bar = self.message_scroll.verticalScrollBar()
        bar.rangeChanged.connect(self.range_changed)
        bar.valueChanged.connect(self.scrolled)

        self.memory_heading = make_label(
            "label", "WHAT THE AI IS SENT WITH YOUR NEXT MESSAGE"
        )
        self.memory_view = QPlainTextEdit()
        self.memory_view.setReadOnly(True)
        for widget in (self.memory_heading, self.memory_view):
            widget.hide()

        self.note = make_label("hint")
        self.note.hide()
        self.error = make_label("error")
        self.error.hide()

        self.about = QComboBox()
        self.about_model = QStandardItemModel(self.about)
        self.about.setModel(self.about_model)
        self.about.currentIndexChanged.connect(self.about_changed)
        about_row = QHBoxLayout()
        about_row.addWidget(make_label("field", "About"))
        about_row.addWidget(self.about, stretch=1)

        self.input = QPlainTextEdit()
        self.input.setPlaceholderText(PLACEHOLDER)
        self.input.setFixedHeight(theme.ANSWER_HEIGHT)
        self.send_button = IconButton("send", "Send", role="primary")
        self.send_button.clicked.connect(self.send)
        SendOnEnter(self.input, self.send_button)
        attach = IconButton("paperclip", "Attach")
        attach.setToolTip("Attach photos, PDFs or text and code files")
        attach.clicked.connect(self.pick_files)
        send_row = QHBoxLayout()
        send_row.addWidget(attach)
        send_row.addStretch()
        send_row.addWidget(self.send_button)
        # The files picked for the next message, each a button that takes it off again.
        self.file_row = QHBoxLayout()
        self.file_note = make_label("hint")
        self.saved_note = make_label("hint")
        self.saved_note.hide()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(*[theme.SPACE_M] * 4)
        layout.setSpacing(theme.SPACE_S)
        layout.addLayout(top)
        layout.addWidget(self.rename_box)
        layout.addLayout(tools)
        layout.addLayout(profile_row)
        layout.addWidget(self.confirm)
        layout.addWidget(self.message_scroll, stretch=1)
        layout.addWidget(self.memory_heading)
        layout.addWidget(self.memory_view, stretch=1)
        layout.addWidget(self.note)
        layout.addWidget(self.saved_note)
        layout.addWidget(self.error)
        layout.addLayout(about_row)
        layout.addWidget(self.input)
        layout.addLayout(self.file_row)
        layout.addWidget(self.file_note)
        layout.addLayout(send_row)
        self.show_files()

    # Which marathon and session are shown.

    def show_marathon(self, marathon_id: int) -> None:
        """Show this marathon's chats, opening the one used last. Called whenever its plan
        is shown again, so the About list follows the plan (a module written, say)."""
        opened = marathon_id != self.marathon_id
        if opened:
            self.marathon_id = marathon_id
            sessions = list_sessions(self.connection, marathon_id)
            self.session_id = sessions[0].id if sessions else None
            self.new_chat_uses_profile = True  # another marathon's new chat starts on
            self.error.hide()
            self.saved_note.hide()
            self.confirm.hide()
            self.finish_rename(save=False)
        self.fill_about()
        if opened:
            self.follow_chat_about()
        self.redraw(to_end=opened)

    def follow_chat_about(self) -> None:
        """Set About to what the open chat's last question was about, if that part is
        still in the plan, so a reopened chat carries on where it was."""
        if self.session_id is None:
            return
        asked = [
            message.about
            for message in get_messages(self.connection, self.session_id)
            if message.role == "learner"
        ]
        if not asked:
            return
        for row in range(self.about_model.rowCount()):
            if self.about_at(row) == asked[-1]:
                self.about.setCurrentIndex(row)
                return

    def fill_about(self) -> None:
        chosen = self.current_about()
        self.about.blockSignals(True)
        self.about_model.clear()
        bold = QFont()
        bold.setBold(True)
        for choice in about_choices(get_plan(self.connection, self.marathon_id)):
            item = QStandardItem(about_label(choice))
            item.setData(choice, Qt.ItemDataRole.UserRole)
            if choice.module is not None and choice.track is None:
                item.setFont(bold)
            self.about_model.appendRow(item)
        # Keep what was chosen if it's still in the plan, by place and title.
        index = next(
            (
                row
                for row in range(self.about_model.rowCount())
                if self.about_at(row) == chosen
            ),
            0,
        )
        self.about.setCurrentIndex(index)
        self.about.blockSignals(False)

    def about_at(self, row: int) -> About:
        item = self.about_model.item(row)
        about = item.data(Qt.ItemDataRole.UserRole) if item is not None else None
        return about if isinstance(about, About) else About()

    def current_about(self) -> About:
        return self.about_at(max(self.about.currentIndex(), 0))

    def redraw(self, *, to_end: bool = False) -> None:
        """Draw the session list, the open session's messages, and what can be done.
        It goes to the newest message when `to_end`, or when the learner was already
        there; otherwise it keeps their place, so reading an older reply isn't cut off."""
        bar = self.message_scroll.verticalScrollBar()
        to_end = to_end or self.stick_to_end
        place = bar.value()
        holder = self.message_holder
        focused = QApplication.focusWidget()
        if focused is not None and holder.isAncestorOf(focused):
            # Let go of it first: a focused widget taken away hands focus to the next one,
            # and the scroll area would jump to show that one.
            focused.clearFocus()
        if not to_end:
            # Held at its height while the new bubbles are laid out, so it never shrinks
            # for a moment and loses the place.
            holder.setMinimumHeight(holder.height())
        sessions = list_sessions(self.connection, self.marathon_id)
        if self.session_id is not None and all(
            s.id != self.session_id for s in sessions
        ):
            self.session_id = None  # deleted
            self.new_chat_uses_profile = True
        self.sessions.clear()
        if self.session_id is None:
            self.sessions.addItem(NEW_CHAT, None)
        for session in sessions:
            self.sessions.addItem(session.title or NEW_CHAT, session.id)
        self.sessions.setCurrentIndex(max(self.sessions.findData(self.session_id), 0))

        clear_layout(self.messages)
        shown = (
            get_messages(self.connection, self.session_id)
            if self.session_id is not None
            else []
        )
        if not shown and not self.pending_here():
            self.messages.addWidget(
                make_label(
                    "hint",
                    "Ask about your plan, a module or a track, or about your own work. "
                    "Replies are written from your plan, your progress and your "
                    "feedback, and can search the web.",
                )
            )
        for message in shown:
            self.messages.addWidget(
                bubble(message, self.folder, self.save_feedback, self.drafts)
            )
        if self.waiting is not None and self.pending_here():
            self.messages.addWidget(bubble(self.waiting.message))  # files not saved yet
            self.messages.addWidget(
                make_label("hint", "Writing a reply… its searches show in AI activity.")
            )
        key = (self.marathon_id, self.session_id)
        if failed := self.failed.get(key):
            text, why, files = failed
            if not self.input.toPlainText().strip() and not self.attached:
                # Given back only into an empty box, so it never mixes with new work.
                del self.failed[key]
                self.input.setPlainText(text)
                self.attached = list(files)
                self.say(why)
            else:
                self.say(
                    f"{why} Your message from then is kept: empty the box and take off "
                    "its files, then open this chat again to get it back."
                )
        self.show_files()  # the channel may have changed, and what it can read with it
        self.use_profile.blockSignals(True)
        self.use_profile.setChecked(self.profile_on())
        self.use_profile.blockSignals(False)
        # A chat whose reply is being written can't be deleted until the reply lands.
        self.delete_button.setEnabled(
            self.session_id is not None and not self.pending_here()
        )
        self.show_send_state()
        if self.memory_button.isChecked():
            self.fill_memory()
        if to_end:
            self.stick_to_end = True
            bar.setValue(bar.maximum())  # and again as the new bubbles get their height
        else:
            bar.setValue(place)
            QTimer.singleShot(0, self, lambda: self.settle(place))

    def range_changed(self, _low: int, high: int) -> None:
        if self.stick_to_end:
            self.message_scroll.verticalScrollBar().setValue(high)

    def scrolled(self, value: int) -> None:
        maximum = self.message_scroll.verticalScrollBar().maximum()
        self.stick_to_end = value >= maximum - AT_END_SLACK

    def settle(self, place: int) -> None:
        self.message_scroll.verticalScrollBar().setValue(place)
        self.message_holder.setMinimumHeight(0)

    def pending_here(self) -> bool:
        """The reply being written belongs to the chat on screen."""
        return self.waiting is not None and (
            self.waiting.marathon_id,
            self.waiting.session_id,
        ) == (self.marathon_id, self.session_id)

    def show_send_state(self) -> None:
        waiting = self.waiting is not None
        self.send_button.setEnabled(not waiting)
        if waiting and not self.pending_here():
            self.note.setText(
                "A reply in another chat is still being written. One at a time, so "
                "this waits for it."
            )
            self.note.show()
        else:
            self.note.hide()

    def pick_session(self, row: int) -> None:
        session = self.sessions.itemData(row)
        self.session_id = session if isinstance(session, int) else None
        self.error.hide()
        self.saved_note.hide()
        self.confirm.hide()
        self.finish_rename(save=False)
        self.follow_chat_about()
        self.redraw(to_end=True)

    def new_chat(self) -> None:
        self.session_id = None
        self.new_chat_uses_profile = True
        self.error.hide()
        self.saved_note.hide()
        self.confirm.hide()
        self.finish_rename(save=False)
        self.redraw(to_end=True)
        self.input.setFocus()

    # Renaming and deleting.

    def start_rename(self) -> None:
        if self.session_id is None:
            return  # a new chat gets its name from its first reply
        session = get_session(self.connection, self.session_id)
        self.rename_box.setText(session.title if session else "")
        self.rename_box.show()
        self.rename_box.setFocus()
        self.rename_box.selectAll()

    def finish_rename(self, save: bool = True) -> None:
        title = self.rename_box.text().strip()
        if save and title and self.session_id is not None:
            try:
                rename_session(self.connection, self.session_id, title)
            except sqlite3.Error as error:
                self.say(f"Couldn't rename the chat: {error}")
        self.rename_box.hide()
        if save:
            self.redraw()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Escape and self.rename_box.isVisible():
            self.finish_rename(save=False)
            return
        super().keyPressEvent(event)

    def ask_delete(self) -> None:
        if self.session_id is not None:
            self.confirm.show()

    def delete_chat(self) -> None:
        self.confirm.hide()
        self.finish_rename(save=False)
        if self.session_id is None or self.pending_here():
            return
        try:
            left = delete_session(self.connection, self.session_id, self.folder)
        except sqlite3.Error as error:
            self.say(f"Couldn't delete the chat: {error}")
            return
        sessions = list_sessions(self.connection, self.marathon_id)
        self.session_id = sessions[0].id if sessions else None
        self.new_chat_uses_profile = True
        self.follow_chat_about()
        self.redraw(to_end=True)
        if left:
            self.say(
                f"Chat deleted, but {len(left)} attached file copies couldn't be removed "
                f"(open in another program?). They are in {self.folder}."
            )

    # "Use my profile", kept with each chat.

    def profile_on(self) -> bool:
        if self.session_id is None:
            return self.new_chat_uses_profile
        try:
            session = get_session(self.connection, self.session_id)
        except sqlite3.Error:
            return True
        return session.use_profile if session is not None else True

    def profile_toggled(self, on: bool) -> None:
        if self.session_id is None:
            self.new_chat_uses_profile = on
        else:
            try:
                set_use_profile(self.connection, self.session_id, on)
            except sqlite3.Error as error:
                self.say(f"Couldn't save that: {error}")
                self.use_profile.blockSignals(True)
                self.use_profile.setChecked(not on)  # shows what is really kept
                self.use_profile.blockSignals(False)
        if self.memory_button.isChecked():
            self.fill_memory()

    # The Memory view.

    def about_changed(self) -> None:
        if self.memory_button.isChecked():
            self.fill_memory()

    def show_memory(self, shown: bool) -> None:
        self.message_scroll.setVisible(not shown)
        self.memory_heading.setVisible(shown)
        self.memory_view.setVisible(shown)
        if shown:
            self.fill_memory()

    def fill_memory(self) -> None:
        memory_text, history = self.memory_for(self.session_id, self.current_about())
        recent = exchanges_of(history)
        self.memory_view.setPlainText(
            f"{memory_text}\n\n"
            f"Then this chat's {exchanges_words(recent, 'latest')}, word for word, "
            "and your new message."
            if recent
            else f"{memory_text}\n\nThen your new message."
        )

    def memory_for(
        self, session_id: int | None, about: About
    ) -> tuple[str, list[ChatMessage]]:
        """The stored memory a message about `about` is sent with, built fresh from the
        database, and the session's messages not folded into its summary yet."""
        marathon = get_marathon(self.connection, self.marathon_id)
        assert marathon is not None
        memory = Memory(
            marathon.basics,
            get_interview(self.connection, self.marathon_id),
            get_plan(self.connection, self.marathon_id),
            get_feedback(self.connection, self.marathon_id),
            personal_for(self.connection, self.marathon_id)
            if self.use_profile.isChecked()
            else NO_PERSONAL,
        )
        session = get_session(self.connection, session_id) if session_id else None
        summary = session.summary if session else ""
        folded = session.folded if session else 0
        history = (
            get_messages(self.connection, session_id)[folded * 2 :]
            if session_id
            else []
        )
        return describe_memory(memory, about, summary), history

    # Sending a message, and keeping the summary up to date.

    def send(self) -> None:
        text = self.input.toPlainText().strip()
        if not text or self.waiting is not None:
            return
        self.error.hide()
        self.saved_note.hide()
        # Checked again now: the channel may have changed since the files were picked.
        unreadable = [
            file.name
            for file in self.attached
            if file.kind != "text" and file.kind not in self.channel.reads
        ]
        if unreadable:
            self.say(
                f"This AI channel can't read {', '.join(unreadable)}. Take "
                f"{'it' if len(unreadable) == 1 else 'them'} off to send."
            )
            self.show_files()
            return
        if problem := files_fit(self.attached):
            self.say(problem)
            return
        about = self.current_about()
        try:
            memory_text, history = self.memory_for(self.session_id, about)
            session = (
                get_session(self.connection, self.session_id)
                if self.session_id
                else None
            )
        except sqlite3.Error as error:
            self.say(f"Couldn't read what the reply needs: {error}")
            return
        files = tuple(self.attached)
        pending = Pending(
            self.marathon_id,
            self.session_id,
            ChatMessage(
                "learner",
                text,
                about,
                tuple(ChatFile(file.kind, file.name, "") for file in files),
            ),
            files,
            self.use_profile.isChecked(),
        )
        self.waiting = pending
        self.input.clear()
        self.attached = []
        self.show_files()
        self.redraw(to_end=True)
        recent = exchanges_of(history)
        summary = session is not None and bool(session.summary.strip())
        self.tasks.chat_started()
        self.reply_worker = run_in_background(
            lambda on_progress: answer(
                self.channel, memory_text, history, text, on_progress, files
            ),
            lambda reply: self.replied(pending, reply),
            lambda reason: self.reply_failed(pending, reason),
            owner=self,
            activity=Activity(
                "Chat reply",
                f"About {about_words(about)}; your plan, progress and feedback"
                f"{'; your profile' if pending.use_profile else ''}"
                f"{history_words(summary, recent)}",
            ),
            log=self.tasks.activity,
        )

    def replied(self, pending: Pending, reply: object) -> None:
        here = self.pending_here()
        self.tasks.chat_finished()
        self.waiting = None
        self.reply_worker = None
        assert isinstance(reply, ChatAnswer)
        answer_message = ChatMessage("ai", reply.text, pending.message.about)
        saved: int | None = None
        stored: list[str] = []
        try:
            # The files' copies are kept only now, with the message they belong to.
            for file in pending.files:
                stored.append(store_file(self.folder, file.name, file.data))
            message = ChatMessage(
                "learner",
                pending.message.text,
                pending.message.about,
                tuple(
                    ChatFile(file.kind, file.name, name)
                    for file, name in zip(pending.files, stored, strict=True)
                ),
            )
            if pending.session_id is None:
                # A new chat is saved only now, with its first message and reply. If the
                # learner changed "Use my profile" meanwhile, still on it, that is kept.
                still_here = (
                    self.marathon_id == pending.marathon_id and self.session_id is None
                )
                use_profile = (
                    self.new_chat_uses_profile if still_here else pending.use_profile
                )
                saved = start_session(
                    self.connection,
                    pending.marathon_id,
                    message,
                    answer_message,
                    reply.title,
                    use_profile,
                )
                if self.marathon_id == pending.marathon_id and self.session_id is None:
                    self.session_id = saved  # still on that new chat: it opens
            elif add_exchange(
                self.connection,
                pending.session_id,
                message,
                answer_message,
                reply.title,
            ):
                saved = pending.session_id
            # Otherwise the chat was deleted while the reply was written.
        except (sqlite3.Error, OSError) as error:
            self.keep_failed(pending, f"The reply couldn't be saved: {error}")
        if saved is None:
            remove_stored(self.folder, stored)  # nothing points to these copies
        if saved is not None:
            self.fold_if_due(saved)
        self.redraw(to_end=here)

    def pick_files(self) -> None:
        names, _ = QFileDialog.getOpenFileNames(
            self, "Attach files", "", file_filter(self.channel.reads)
        )
        self.attach([Path(name) for name in names])

    def attach(self, paths: list[Path]) -> None:
        """Check and add files for the next message; any that can't go are said why."""
        problems = []
        for path in paths:
            try:
                file = load_file(path, self.channel.reads)
            except FileRefused as refused:
                problems.append(str(refused))
                continue
            if problem := files_fit([*self.attached, file]):
                problems.append(f"{file.name} wasn't added: {problem}")
                continue
            self.attached.append(file)
        if problems:
            self.say(" ".join(problems))
        self.show_files()

    def show_files(self) -> None:
        clear_layout(self.file_row)
        for place, file in enumerate(self.attached):
            chip = IconButton("x", f"{KIND_WORDS[file.kind]}: {file.name}")
            chip.setToolTip("Take this file off the message")
            chip.clicked.connect(lambda _=False, place=place: self.unattach(place))
            self.file_row.addWidget(chip)
        self.file_row.addStretch()
        reads = self.channel.reads
        limits = (
            ""
            if "pdf" in reads
            else " This channel can't read PDFs, and photos need a model that can see images."
        )
        self.file_note.setText(
            "Files are sent to your AI channel once, with this message, and a copy is "
            f"kept in the app's data folder.{limits}"
        )
        self.file_note.setVisible(bool(self.attached))

    def unattach(self, place: int) -> None:
        del self.attached[place]
        self.show_files()

    def save_feedback(self, message: ChatMessage, text: str) -> str | None:
        """Save the learner's edited note as feedback on the module the message was about.
        Returns why it couldn't be saved, or None."""
        if not text.strip():
            return "Write what later modules should know first."
        if message.id is None:
            return "This reply isn't saved yet."
        try:
            plan = get_plan(self.connection, self.marathon_id)
            module = feedback_module(plan, message.about)
            if module is None:
                return (
                    "There's no plan to save it to yet."
                    if plan is None or not plan.modules
                    else f"{message.about.title} isn't in your plan as it was any more, "
                    "so this note has no module to go to."
                )
            note = SavedFeedback(
                module, "chat", note=feedback_note(message.about, text)
            )
            if not save_chat_feedback(
                self.connection, self.marathon_id, message.id, note
            ):
                return "This reply was saved as feedback already, or is gone."
        except sqlite3.Error as error:
            return f"Couldn't save it: {error}"
        self.drafts.pop(message.id, None)
        self.saved_note.setText(
            f"Saved as feedback on module {module}. Modules written from now on read it."
        )
        self.saved_note.show()
        self.redraw()
        return None

    def reply_failed(self, pending: Pending, reason: str) -> None:
        self.tasks.chat_finished()
        self.waiting = None
        self.reply_worker = None
        self.keep_failed(pending, f"The reply couldn't be written: {reason}")
        self.redraw()

    def keep_failed(self, pending: Pending, why: str) -> None:
        """Keep why a reply failed, with the learner's message, for when its chat is shown
        (now, or when they open it again), so nothing they typed is lost."""
        key = (pending.marathon_id, pending.session_id)
        self.failed[key] = (pending.message.text, why, pending.files)
        if key != (self.marathon_id, self.session_id):
            self.say(
                f"A reply in \u201c{self.chat_name(pending.session_id)}\u201d couldn't "
                "be written. Open that chat to see why and send it again."
            )

    def chat_name(self, session_id: int | None) -> str:
        try:
            session = get_session(self.connection, session_id) if session_id else None
        except sqlite3.Error:
            session = None
        return (session.title if session else "") or NEW_CHAT

    def say(self, text: str) -> None:
        self.error.setText(text)
        self.error.show()

    def fold_if_due(self, session_id: int) -> None:
        """Once enough exchanges pile up, a separate call folds the oldest into the
        session's summary (Greg's choice of `keep` and `fold`, in Global settings)."""
        if session_id in self.folding:
            return  # checked again when that one ends
        session = get_session(self.connection, session_id)
        if session is None:
            return
        messages = get_messages(self.connection, session_id)
        keep, fold = saved_chat_memory()
        count = exchanges_to_fold(exchanges_of(messages) - session.folded, keep, fold)
        if not count:
            return
        older = messages[session.folded * 2 : (session.folded + count) * 2]
        covered = session.folded + count
        self.tasks.chat_started()
        self.folding[session_id] = run_in_background(
            lambda on_progress: fold_summary(
                self.channel, session.summary, older, on_progress
            ),
            lambda summary: self.folded(session_id, summary, covered, session.folded),
            lambda reason: self.fold_failed(session_id, reason),
            owner=self,
            activity=Activity(
                "Chat summary",
                f"The chat's summary so far and its {count} oldest exchanges not in it",
            ),
            log=self.tasks.activity,
        )

    def folded(
        self, session_id: int, summary: object, covered: int, was_folded: int
    ) -> None:
        assert isinstance(summary, str)
        if not summary.strip():  # never move exchanges out of view for nothing
            self.fold_failed(session_id, "The summary came back empty.")
            return
        self.tasks.chat_finished()
        del self.folding[session_id]
        try:
            save_summary(self.connection, session_id, summary, covered, was_folded)
        except sqlite3.Error as error:
            self.say(f"Couldn't save the chat's summary: {error}")
            return
        self.fold_if_due(session_id)  # more may have piled up meanwhile
        if self.memory_button.isChecked():
            self.fill_memory()

    def fold_failed(self, session_id: int, reason: str) -> None:
        self.tasks.chat_finished()
        del self.folding[session_id]
        # Nothing is lost: the exchanges stay word for word until a later fold works.
        if self.session_id == session_id:
            self.say(
                f"The chat's summary couldn't be updated, so it tries again after the "
                f"next reply. {reason}"
            )
