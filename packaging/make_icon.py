"""Saves the app icon (see `learning_marathon/ui/app_icon.py`) as a Windows .ico file.

Usage: uv run python packaging/make_icon.py <output.ico>

Each size is stored as a PNG inside the .ico, which Windows has read since Vista.
"""

import struct
import sys
from pathlib import Path

from PySide6.QtCore import QBuffer, QByteArray, QIODevice
from PySide6.QtGui import QGuiApplication, QImageWriter

from learning_marathon.ui.app_icon import SIZES, icon_image


def png_bytes(size: int) -> bytes:
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    if not QImageWriter(buffer, QByteArray(b"png")).write(icon_image(size)):
        raise RuntimeError(f"Could not draw the {size} px icon.")
    return bytes(data.data())


def ico_bytes(images: list[tuple[int, bytes]]) -> bytes:
    """An .ico file: a header, one directory entry per image, then the PNG data."""
    header = struct.pack("<HHH", 0, 1, len(images))  # reserved, type 1 = icon, count
    offset = len(header) + 16 * len(images)
    entries = b""
    for size, png in images:
        side = 0 if size >= 256 else size  # 0 means 256 in the .ico format
        entries += struct.pack("<BBBBHHII", side, side, 0, 0, 1, 32, len(png), offset)
        offset += len(png)
    return header + entries + b"".join(png for _, png in images)


def main() -> None:
    output = Path(sys.argv[1])
    # Qt needs an application object before it can paint.
    application = QGuiApplication([])
    images = [(size, png_bytes(size)) for size in SIZES]
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(ico_bytes(images))
    application.quit()


if __name__ == "__main__":
    main()
