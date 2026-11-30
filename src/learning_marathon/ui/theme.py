"""The app's look: every color and size the screens use is named here, once.

Screens refer to these names (through the style sheet roles below), never to raw color values,
so changing the look means changing this file only.
"""

import hashlib
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication, QGraphicsDropShadowEffect, QWidget


@dataclass(frozen=True)
class Palette:
    page: str  # the window background
    surface: str  # cards
    text: str
    text_muted: str  # labels and hints
    border: str  # input outlines
    accent: str  # the one main button per screen, focus outlines
    accent_hover: str
    accent_soft: str  # behind the chosen item in a list
    on_accent: str  # text on the accent color
    error: str
    error_soft: str  # behind a "Problem found" badge
    warning: str  # an "Unverified" badge: not wrong, just not confirmed
    warning_soft: str


LIGHT = Palette(
    page="#F1EFE8",
    surface="#FFFFFF",
    text="#2C2C2A",
    text_muted="#5F5E5A",
    border="#D3D1C7",
    accent="#0F6E56",
    accent_hover="#085041",
    accent_soft="#E1F5EE",
    on_accent="#E1F5EE",
    error="#A32D2D",
    error_soft="#FCEBEB",
    warning="#854F0B",
    warning_soft="#FAEEDA",
)

DARK = Palette(
    page="#2C2C2A",
    surface="#3A3A37",
    text="#F1EFE8",
    text_muted="#B4B2A9",
    border="#5F5E5A",
    accent="#1D9E75",
    accent_hover="#5DCAA5",
    accent_soft="#085041",
    on_accent="#04342C",
    error="#F09595",
    error_soft="#501313",
    warning="#EF9F27",
    warning_soft="#412402",
)

FONT = "Segoe UI"
QUESTION_FONT = "Georgia"  # a serif for interview questions, so the question stands out
# The same serif sets apart text to read (the AI's knowledge, focus and overviews) from the
# sans-serif buttons, labels and facts around it.
READING_FONT = QUESTION_FONT
FONT_SIZE_PT = 10
QUESTION_FONT_SIZE_PT = 15
# Sizes, largest first, so each kind of content is found at a glance.
TITLE_SIZE_PT = FONT_SIZE_PT + 8  # a plan's title
HEADING_SIZE_PT = FONT_SIZE_PT + 5  # a card's or a module's heading
SUBHEADING_SIZE_PT = FONT_SIZE_PT + 2  # a track's title
READING_SIZE_PT = FONT_SIZE_PT + 1
META_SIZE_PT = FONT_SIZE_PT - 1  # chips and small facts
LABEL_SIZE_PT = FONT_SIZE_PT - 2  # small spaced capitals naming a part (FOCUS)
# Spacing, smallest first: inside a part, between parts, between sections.
SPACE_S = 6
SPACE_M = 12
SPACE_L = 22
ICON_SIZE = 16
CIRCLE_SIZE = 26  # the number circle beside each module
TOP_BAR_HEIGHT = 48
DOT_SIZE = 8
DOT_SPACING = 6
ANSWER_HEIGHT = 110
SCROLL_BAR_WIDTH = 10
REVIEW_PART_WIDTH = 460  # each part of the review card takes about three quarters of it
REVIEW_PART_SPACING = 22
CARD_RADIUS = 12
FIELD_RADIUS = 8
CHIP_HEIGHT = 26
CHIP_RADIUS = CHIP_HEIGHT // 2  # fully round ends
PROGRESS_HEIGHT = 6
CARD_PADDING = 32  # airy: generous space inside cards
PAGE_MARGIN = 40  # and around them
FIELD_SPACING = 14
CARD_MAX_WIDTH = 640
WIDE_PAGE_MAX_WIDTH = 1080  # two cards side by side
RESULT_INDENT = 16  # result titles sit under their search
MODULE_LIST_WIDTH = 300  # the plan page's list of modules
CHAT_PANEL_WIDTH = 400  # the chat beside the plan
MODULE_ROW_PADDING_X = 10
MODULE_ROW_PADDING_Y = 8
MODULE_ROW_GAP = 2
SECTION_INDENT = 18  # a dropdown's text sits under its arrow
SHADOW_BLUR = 24
SHADOW_ALPHA = 40  # out of 255: a soft shadow that works on light and dark pages
ARROW_SIZE = 12
# A spin box starts its text 3px further left than other fields.
SPIN_BOX_TEXT_INDENT = 9
ICONS = Path(__file__).parent / "icons"


def icon_url(name: str, color: str) -> str:
    """A copy of one of the icons in `icons/`, drawn in `color`, for use in the style sheet.

    The icon files draw in "currentColor", which Qt style sheets can't set, so each color gets
    its own small copy in the temporary folder.
    """
    source = (ICONS / f"{name}.svg").read_text(encoding="utf-8")
    text = source.replace("currentColor", color)
    folder = Path(tempfile.gettempdir()) / "learning-marathon-icons"
    folder.mkdir(exist_ok=True)
    # Naming the copy after its content means an edited icon gets a new file, never a stale one.
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]
    tinted = folder / f"{name}-{digest}.svg"
    if not tinted.exists():
        # Write a private file first and then rename it into place, so no app ever reads a
        # half-written icon, even when two copies of the app start at once.
        handle, partial = tempfile.mkstemp(dir=folder, suffix=".partial")
        with os.fdopen(handle, "w", encoding="utf-8") as file:
            file.write(text)
        try:
            os.replace(partial, tinted)
        except PermissionError:  # another copy of the app just wrote the same file
            os.remove(partial)
    return tinted.as_posix()


def palette_for(scheme: Qt.ColorScheme) -> Palette:
    return DARK if scheme == Qt.ColorScheme.Dark else LIGHT


def style_sheet(palette: Palette) -> str:
    """The Qt style sheet for one palette. Widgets opt in through their `role` property."""
    p = palette
    return f"""
    QWidget {{
        font-family: "{FONT}";
        font-size: {FONT_SIZE_PT}pt;
        color: {p.text};
    }}
    QMainWindow, QStackedWidget > QWidget {{ background: {p.page}; }}
    QFrame[role="card"] {{ background: {p.surface}; border-radius: {CARD_RADIUS}px; }}
    QLabel[role="heading"] {{ font-size: {HEADING_SIZE_PT}pt; font-weight: 600; }}
    QLabel[role="title"] {{ font-size: {TITLE_SIZE_PT}pt; font-weight: 600; }}
    QLabel[role="reading"] {{
        font-family: "{READING_FONT}";
        font-size: {READING_SIZE_PT}pt;
    }}
    QLabel[role="label"] {{
        color: {p.text_muted};
        font-size: {LABEL_SIZE_PT}pt;
        font-weight: 600;
        letter-spacing: 1px;
    }}
    QLabel[role="meta"] {{ color: {p.text_muted}; font-size: {META_SIZE_PT}pt; }}
    QFrame[role="chip"] {{ background: {p.page}; border-radius: {CHIP_RADIUS}px; }}
    QLabel[role="chip_text"] {{ font-size: {META_SIZE_PT}pt; }}
    QFrame[role="chip"][tone="verified"] {{ background: {p.accent_soft}; }}
    QFrame[role="chip"][tone="unverified"] {{ background: {p.warning_soft}; }}
    QFrame[role="chip"][tone="problem"] {{ background: {p.error_soft}; }}
    QFrame[role="chip"][tone="verified"] QLabel {{ color: {p.accent}; font-weight: 600; }}
    QFrame[role="chip"][tone="unverified"] QLabel {{ color: {p.warning}; font-weight: 600; }}
    QFrame[role="chip"][tone="problem"] QLabel {{ color: {p.error}; font-weight: 600; }}
    QFrame[role="outcome"] {{ background: {p.accent_soft}; border-radius: {FIELD_RADIUS}px; }}
    QLabel[role="outcome"] {{ color: {p.text}; }}
    QLabel[role="kind"] {{
        color: {p.text_muted};
        font-size: {LABEL_SIZE_PT}pt;
        font-weight: 600;
        letter-spacing: 1px;
    }}
    QLabel[role="stat_value"] {{ font-size: {HEADING_SIZE_PT}pt; font-weight: 600; }}
    QLabel[role="stat_label"] {{ color: {p.text_muted}; font-size: {META_SIZE_PT}pt; }}
    QFrame[role="stat"] {{ background: {p.page}; border-radius: {FIELD_RADIUS}px; }}
    QLabel[role="circle"] {{
        border: 1px solid {p.border};
        border-radius: {CIRCLE_SIZE // 2}px;
        color: {p.text_muted};
        font-size: {META_SIZE_PT}pt;
        font-weight: 600;
    }}
    QLabel[role="circle"][state="current"] {{
        background: {p.accent};
        border: 1px solid {p.accent};
        color: {p.on_accent};
    }}
    QLabel[role="circle"][state="done"] {{
        background: {p.accent_soft};
        border: 1px solid {p.accent_soft};
        color: {p.accent};
    }}
    QFrame[role="line"] {{ background: {p.border}; }}
    QFrame[role="line"][state="done"] {{ background: {p.accent}; }}
    QLabel[role="track_title"] {{ font-size: {SUBHEADING_SIZE_PT}pt; font-weight: 600; }}
    QFrame[role="track"][state="done"] QLabel[role="track_title"] {{ color: {p.text_muted}; }}
    QFrame[role="track"][state="skipped"] QLabel[role="track_title"] {{
        color: {p.text_muted};
        text-decoration: line-through;
    }}
    QFrame[role="top_bar"] {{ background: {p.surface}; border-bottom: 1px solid {p.border}; }}
    QLabel[role="app_name"] {{ font-weight: 600; }}
    QPushButton[role="home"] {{
        background: transparent;
        border: none;
        border-radius: {FIELD_RADIUS}px;
        padding: 6px 10px;
        font-weight: 600;
    }}
    QPushButton[role="home"]:hover {{ background: {p.page}; }}
    QFrame[role="marathon_card"] {{
        background: {p.surface};
        border: 1px solid {p.border};
        border-radius: {CARD_RADIUS}px;
    }}
    QFrame[role="marathon_card"]:hover, QFrame[role="marathon_card"]:focus {{
        border: 1px solid {p.accent};
    }}
    QPushButton[role="tab"], QPushButton[role="segment"] {{
        background: transparent;
        border: none;
        border-radius: {FIELD_RADIUS}px;
        padding: 6px 14px;
        color: {p.text_muted};
    }}
    QPushButton[role="tab"]:hover, QPushButton[role="segment"]:hover {{ color: {p.text}; }}
    QPushButton[role="tab"]:checked, QPushButton[role="segment"]:checked {{
        background: {p.accent_soft};
        color: {p.text};
        font-weight: 600;
    }}
    QFrame[role="segments"] {{ border: 1px solid {p.border}; border-radius: {FIELD_RADIUS}px; }}
    QProgressBar {{
        background: {p.page};
        border: none;
        border-radius: {PROGRESS_HEIGHT // 2}px;
        max-height: {PROGRESS_HEIGHT}px;
    }}
    QProgressBar::chunk {{ background: {p.accent}; border-radius: {PROGRESS_HEIGHT // 2}px; }}
    QLabel[role="field"] {{ color: {p.text_muted}; }}
    QLabel[role="error"] {{ color: {p.error}; }}
    QLabel[role="hint"] {{ color: {p.text_muted}; }}
    QLabel[role="cheer"] {{ font-weight: 600; }}
    QLabel[role="step"] {{ color: {p.text_muted}; }}
    QLabel[role="step"][state="running"] {{ color: {p.accent}; font-weight: 600; }}
    QLabel[role="step"][state="done"] {{ color: {p.text}; }}
    QLabel[role="search"] {{ font-weight: 600; }}
    QLabel[role="result"] {{ color: {p.text_muted}; font-size: {FONT_SIZE_PT - 1}pt; }}
    QLabel[role="lead"] {{
        font-family: "{QUESTION_FONT}";
        font-size: {FONT_SIZE_PT + 3}pt;
    }}
    QTextEdit[role="summary"] {{ font-size: {FONT_SIZE_PT + 1}pt; font-weight: 600; }}
    QLabel[role="question"] {{
        font-family: "{QUESTION_FONT}";
        font-size: {QUESTION_FONT_SIZE_PT}pt;
    }}
    QFrame[role="dot"] {{ background: {p.border}; border-radius: {DOT_SIZE // 2}px; }}
    QFrame[role="dot"][filled="true"] {{ background: {p.accent}; }}
    QScrollArea, QScrollArea > QWidget > QWidget {{ background: {p.page}; }}
    QScrollBar:vertical {{ background: {p.page}; width: {SCROLL_BAR_WIDTH}px; }}
    QScrollBar::handle:vertical {{
        background: {p.border};
        border-radius: {SCROLL_BAR_WIDTH // 2}px;
        min-height: 40px;
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: none; }}
    QScrollBar:horizontal {{ background: {p.page}; height: {SCROLL_BAR_WIDTH}px; }}
    QAbstractScrollArea::corner {{ background: {p.page}; }}
    QScrollBar::handle:horizontal {{
        background: {p.border};
        border-radius: {SCROLL_BAR_WIDTH // 2}px;
        min-width: 40px;
    }}
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}
    QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{ background: none; }}
    QLineEdit, QPlainTextEdit, QTextEdit, QSpinBox, QDoubleSpinBox, QDateEdit {{
        background: {p.surface};
        border: 1px solid {p.border};
        border-radius: {FIELD_RADIUS}px;
        padding: 6px 8px;
    }}
    QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QSpinBox:focus,
    QDoubleSpinBox:focus, QDateEdit:focus {{
        border: 1px solid {p.accent};
    }}
    QSpinBox::up-button, QSpinBox::down-button,
    QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {{
        width: 22px;
        border: none;
        background: transparent;
    }}
    QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {{
        image: url("{icon_url("chevron-up", p.text_muted)}");
    }}
    QSpinBox::down-arrow, QDoubleSpinBox::down-arrow, QDateEdit::down-arrow {{
        image: url("{icon_url("chevron-down", p.text_muted)}");
    }}
    QSpinBox::up-arrow, QSpinBox::down-arrow,
    QDoubleSpinBox::up-arrow, QDoubleSpinBox::down-arrow, QDateEdit::down-arrow {{
        width: {ARROW_SIZE}px;
        height: {ARROW_SIZE}px;
    }}
    QCheckBox {{ spacing: 8px; }}
    QCheckBox::indicator {{
        width: 16px;
        height: 16px;
        border: 1px solid {p.border};
        border-radius: 4px;
        background: {p.surface};
    }}
    QCheckBox::indicator:checked {{
        background: {p.accent};
        border: 1px solid {p.accent};
        image: url("{icon_url("check", p.on_accent)}");
    }}
    QDateEdit::drop-down {{
        width: 26px;
        border: none;
        background: transparent;
    }}
    QPushButton[role="primary"] {{
        background: {p.accent};
        color: {p.on_accent};
        border: none;
        border-radius: {FIELD_RADIUS}px;
        padding: 9px 20px;
        font-weight: 600;
    }}
    QPushButton[role="primary"]:hover {{ background: {p.accent_hover}; }}
    QPushButton[role="primary"]:disabled {{
        background: {p.page};
        color: {p.text_muted};
        border: 1px solid {p.border};
    }}
    QPushButton[role="secondary"] {{
        background: transparent;
        color: {p.text};
        border: 1px solid {p.border};
        border-radius: {FIELD_RADIUS}px;
        padding: 8px 18px;
    }}
    QPushButton[role="secondary"]:hover {{ border: 1px solid {p.accent}; }}
    QStatusBar {{ background: {p.page}; color: {p.text_muted}; }}
    QListWidget[role="modules"] {{ background: transparent; border: none; }}
    QListWidget[role="modules"]::item {{
        border-radius: {FIELD_RADIUS}px;
        color: {p.text};
    }}
    QListWidget[role="modules"]::item:hover {{ background: {p.page}; }}
    QListWidget[role="modules"]::item:selected {{
        background: {p.accent_soft};
        color: {p.text};
    }}
    QFrame[role="track"] {{
        border: 1px solid {p.border};
        border-radius: {FIELD_RADIUS}px;
    }}
    QToolButton[role="section"] {{
        border: none;
        background: transparent;
        color: {p.text_muted};
        padding: 2px 0;
    }}
    QLabel[role="track_title"] {{ font-weight: 600; }}
    QPushButton[role="link"] {{
        background: transparent;
        border: none;
        color: {p.accent};
        padding: 2px 4px;
        text-decoration: underline;
    }}
    QFrame[role="chat_panel"] {{
        background: {p.surface};
        border-left: 1px solid {p.border};
    }}
    QFrame[role="chat_panel"] QScrollArea,
    QFrame[role="chat_panel"] QScrollArea > QWidget > QWidget {{ background: {p.surface}; }}
    QFrame[role="chat_learner"] {{
        background: {p.accent_soft};
        border-radius: {FIELD_RADIUS}px;
    }}
    QFrame[role="chat_ai"] {{ background: {p.page}; border-radius: {FIELD_RADIUS}px; }}
    """


def qt_palette(palette: Palette) -> QPalette:
    """Qt's own color roles, which Fusion uses for what style sheets don't cover (check marks,
    arrows, selected text)."""
    qt = QPalette()
    roles = {
        QPalette.ColorRole.Window: palette.page,
        QPalette.ColorRole.Base: palette.surface,
        QPalette.ColorRole.AlternateBase: palette.page,
        QPalette.ColorRole.Button: palette.surface,
        QPalette.ColorRole.Text: palette.text,
        QPalette.ColorRole.WindowText: palette.text,
        QPalette.ColorRole.ButtonText: palette.text,
        QPalette.ColorRole.PlaceholderText: palette.text_muted,
        QPalette.ColorRole.Highlight: palette.accent,
        QPalette.ColorRole.HighlightedText: palette.on_accent,
        QPalette.ColorRole.Link: palette.accent,
    }
    for role, color in roles.items():
        qt.setColor(role, QColor(color))
    return qt


def apply_theme(app: QApplication) -> None:
    """Style the whole app, and restyle it whenever Windows switches between light and dark."""
    # Fusion draws every widget the same way on every Windows version, so the style sheet
    # looks as designed.
    app.setStyle("Fusion")
    restyle(app)
    app.styleHints().colorSchemeChanged.connect(lambda: restyle(app))


# The palette in use, for the few things a style sheet can't color (icons).
current_palette = LIGHT

ThemeChoice = Literal["system", "light", "dark"]
THEME_CHOICES: tuple[ThemeChoice, ...] = ("system", "light", "dark")
THEME_SETTING = "appearance/theme"


def saved_theme() -> ThemeChoice:
    value = QSettings().value(THEME_SETTING, "system")
    return value if value in THEME_CHOICES else "system"  # type: ignore[return-value]


# The learner's choice in Settings; "system" follows Windows.
chosen_theme: ThemeChoice = "system"


def restyle(app: QApplication) -> None:
    """Color the app for the chosen theme, or for Windows' light or dark mode."""
    global current_palette
    if chosen_theme == "system":
        current_palette = palette_for(app.styleHints().colorScheme())
    else:
        current_palette = LIGHT if chosen_theme == "light" else DARK
    app.setStyleSheet(style_sheet(current_palette))
    # Set last, so widgets that redraw on a palette change (icons) see the new colors.
    app.setPalette(qt_palette(current_palette))


def choose_theme(app: QApplication, choice: ThemeChoice) -> None:
    """Follow Windows, or always use light or dark; saved for the next time the app opens."""
    global chosen_theme
    chosen_theme = choice
    # Also tell Qt, so the parts Windows draws (such as the title bar) match where it can.
    hints = app.styleHints()
    if choice == "system":
        hints.unsetColorScheme()
    else:
        hints.setColorScheme(
            Qt.ColorScheme.Light if choice == "light" else Qt.ColorScheme.Dark
        )
    QSettings().setValue(THEME_SETTING, choice)
    restyle(app)


def add_card_shadow(card: QWidget) -> None:
    # Qt style sheets can't draw shadows, so cards get a shadow effect instead.
    shadow = QGraphicsDropShadowEffect(card)
    shadow.setBlurRadius(SHADOW_BLUR)
    shadow.setOffset(0, 2)
    shadow.setColor(QColor(0, 0, 0, SHADOW_ALPHA))
    card.setGraphicsEffect(shadow)
