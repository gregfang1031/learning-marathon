from PySide6.QtCore import QSize
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication

from learning_marathon.ui.app_icon import SIZES, app_icon, icon_image
from learning_marathon.ui.theme import LIGHT


def test_the_icon_has_every_size_windows_asks_for(qapp: QApplication) -> None:
    icon = app_icon()
    assert not icon.isNull()
    for size in SIZES:
        assert icon.actualSize(QSize(size, size)) == QSize(size, size)


def test_the_icon_is_the_target_on_the_accent_color(qapp: QApplication) -> None:
    image = icon_image(256)
    corner = image.pixelColor(0, 0)
    assert corner.alpha() == 0  # the rounded corner is see-through
    # Just inside the edge is the accent square; the middle is the target's dot.
    assert image.pixelColor(128, 8).name() == QColor(LIGHT.accent).name()
    assert image.pixelColor(128, 128).name() == QColor(LIGHT.on_accent).name()
