"""The app's own icon: the Tabler "target" icon on the accent color.

It is drawn from the SVG in `icons/` rather than kept as an image file. The window uses it
directly, and the installer build turns the same drawing into the .exe's .ico file.
"""

from PySide6.QtCore import QByteArray
from PySide6.QtGui import QIcon, QImage, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from learning_marathon.ui.theme import ICONS, LIGHT

SIZES = (16, 24, 32, 48, 64, 128, 256)
# The symbol fills this share of the square, leaving a margin around it.
SYMBOL_SCALE = 0.72
CORNER_RADIUS = 5  # in the icon's 24 by 24 units


def icon_svg() -> str:
    """The target symbol, in the light theme's text-on-accent color, on an accent square."""
    source = (ICONS / "target.svg").read_text(encoding="utf-8")
    # Qt can't draw an <svg> inside another, so only the shapes inside the icon's <svg> tag
    # are kept, drawn with the same stroke settings the Tabler icons use.
    shapes = source.split(">", 1)[1].rsplit("</svg>", 1)[0]
    offset = 12 * (1 - SYMBOL_SCALE)
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24">'
        f'<rect width="24" height="24" rx="{CORNER_RADIUS}" fill="{LIGHT.accent}"/>'
        f'<g transform="translate({offset} {offset}) scale({SYMBOL_SCALE})" fill="none" '
        f'stroke="{LIGHT.on_accent}" stroke-width="2" stroke-linecap="round" '
        f'stroke-linejoin="round">{shapes}</g>'
        "</svg>"
    )


def icon_image(size: int) -> QImage:
    """The icon drawn as a square image `size` pixels wide."""
    renderer = QSvgRenderer(QByteArray(icon_svg().encode("utf-8")))
    image = QImage(size, size, QImage.Format.Format_ARGB32)
    image.fill(0)  # every pixel see-through until the icon is drawn
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    renderer.render(painter)
    painter.end()
    return image


def app_icon() -> QIcon:
    """The icon for the app's windows and taskbar button, at each size Windows asks for."""
    icon = QIcon()
    for size in SIZES:
        icon.addPixmap(QPixmap.fromImage(icon_image(size)))
    return icon
