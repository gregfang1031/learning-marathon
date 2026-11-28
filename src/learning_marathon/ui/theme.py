"""The app's look: every color and size the screens use is named here, once.

Screens refer to these names (through the style sheet roles below), never to raw color values,
so changing the look means changing this file only.
"""

import hashlib
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import Qt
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
)

FONT = "Segoe UI"
QUESTION_FONT = "Georgia"  # a serif for interview questions, so the question stands out
FONT_SIZE_PT = 10
QUESTION_FONT_SIZE_PT = 15
DOT_SIZE = 8
DOT_SPACING = 6
ANSWER_HEIGHT = 110
SCROLL_BAR_WIDTH = 10
REVIEW_PART_WIDTH = 460  # each part of the review card takes about three quarters of it
REVIEW_PART_SPACING = 22
CARD_RADIUS = 12
FIELD_RADIUS = 8
CARD_PADDING = 32  # airy: generous space inside cards
PAGE_MARGIN = 40  # and around them
FIELD_SPACING = 14
CARD_MAX_WIDTH = 640
WIDE_PAGE_MAX_WIDTH = 1080  # two cards side by side
RESULT_INDENT = 16  # result titles sit under their search
MODULE_LIST_WIDTH = 300  # the plan page's list of modules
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
    QLabel[role="heading"] {{ font-size: {FONT_SIZE_PT + 5}pt; font-weight: 600; }}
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
    QLineEdit, QPlainTextEdit, QTextEdit, QDoubleSpinBox, QDateEdit {{
        background: {p.surface};
        border: 1px solid {p.border};
        border-radius: {FIELD_RADIUS}px;
        padding: 6px 8px;
    }}
    QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QDoubleSpinBox:focus,
    QDateEdit:focus {{
        border: 1px solid {p.accent};
    }}
    QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {{
        width: 22px;
        border: none;
        background: transparent;
    }}
    QDoubleSpinBox::up-arrow {{ image: url("{icon_url("chevron-up", p.text_muted)}"); }}
    QDoubleSpinBox::down-arrow, QDateEdit::down-arrow {{
        image: url("{icon_url("chevron-down", p.text_muted)}");
    }}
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
        padding: {MODULE_ROW_PADDING_Y}px {MODULE_ROW_PADDING_X}px;
        margin-bottom: {MODULE_ROW_GAP}px;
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
    hints = app.styleHints()

    def restyle() -> None:
        palette = palette_for(hints.colorScheme())
        app.setPalette(qt_palette(palette))
        app.setStyleSheet(style_sheet(palette))

    restyle()
    hints.colorSchemeChanged.connect(restyle)


def add_card_shadow(card: QWidget) -> None:
    # Qt style sheets can't draw shadows, so cards get a shadow effect instead.
    shadow = QGraphicsDropShadowEffect(card)
    shadow.setBlurRadius(SHADOW_BLUR)
    shadow.setOffset(0, 2)
    shadow.setColor(QColor(0, 0, 0, SHADOW_ALPHA))
    card.setGraphicsEffect(shadow)
