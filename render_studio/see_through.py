# SPDX-License-Identifier: GPL-3.0-or-later
"""360° pictures whose sky is cut out (transparent): the render's own sky, clouds and sun show there."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

#: The share of the picture's upper half that has to be see-through: a few soft pixels are not a cut-out sky.
LEAST = 0.02


def clear_sky(path) -> bool:
    """Whether the 360° picture at ``path`` is a PNG with its sky cut out. Read once for each state of the file."""
    if not path or Path(str(path)).suffix.lower() != ".png":
        return False
    try:
        st = Path(str(path)).stat()
    except OSError:
        return False
    return _clear(str(path), st.st_mtime_ns, st.st_size)


@lru_cache(maxsize=64)
def _clear(path: str, _when: int, _size: int) -> bool:
    import numpy as np
    from PySide6.QtCore import QSize
    from PySide6.QtGui import QImage, QImageReader
    reader = QImageReader(path)
    if reader.size().isValid() and not QImage(1, 1, reader.imageFormat()).hasAlphaChannel() \
            and reader.imageFormat() != QImage.Format_Indexed8:
        return False                                   # nothing to look at: the usual picture
    reader.setAllocationLimit(0)
    reader.setScaledSize(QSize(256, 128))
    image = reader.read()
    if image.isNull() or not image.hasAlphaChannel():
        return False
    image = image.convertToFormat(QImage.Format_RGBA8888)
    px = np.frombuffer(image.constBits(), np.uint8, count=image.bytesPerLine() * image.height()).reshape(image.height(), -1)
    alpha = px[: image.height() // 2, 3: image.width() * 4: 4]
    return float((alpha < 128).mean()) > LEAST
