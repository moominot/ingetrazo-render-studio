# SPDX-License-Identifier: GPL-3.0-or-later
"""A hue slider whose groove is a colour scale: at each place of the groove, the colour that the material's main colour
becomes with the handle there. The handle sits on the colour you get, so the hue is no longer moved blind.

``HueSlider`` is a plain ``QSlider`` (the same range, signals and value helpers as the others); only its groove is drawn
differently. Who uses it says how the hue turns (``turn``: Blender's hue shift for the material editor, the YIQ turn of
:mod:`render_studio.material_fx` for the retouch of a finished picture) and from what colour (``set_reference``).
"""
from __future__ import annotations

import colorsys
import functools
import os

import numpy as np
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import QSlider, QStyle, QStyleOptionSlider

#: When nothing better is known: a plain red, so the groove reads as the colour wheel.
DEFAULT_REFERENCE = (0.85, 0.25, 0.2)
_STOPS = 37                     # one stop every 10° over −180…180°: smooth enough, and cheap


def hsv_turn(rgb, degrees: float):
    """``rgb`` (floats 0..1) with its hue shifted by ``degrees``, as Blender's Hue/Saturation node does."""
    h, s, v = colorsys.rgb_to_hsv(*[min(1.0, max(0.0, float(c))) for c in rgb[:3]])
    return colorsys.hsv_to_rgb((h + degrees / 360.0) % 1.0, s, v)


def main_colour(pixels) -> tuple[float, float, float] | None:
    """The colour that stands for ``pixels`` (any array of 8-bit RGB, …×3): the mean of its most colourful quarter, so a
    brick wall with grey joints reads as brick, not as a muddy mean. ``None`` when there are no pixels."""
    a = np.asarray(pixels).reshape(-1, 3)[:, :3]
    if a.size == 0:
        return None
    if len(a) > 20000:                                   # a big material: a sample is as good
        a = a[:: len(a) // 20000 + 1]
    a = a.astype(np.float32) / 255.0
    chroma = a.max(1) - a.min(1)
    keep = chroma >= np.quantile(chroma, 0.75)
    return tuple(float(c) for c in a[keep].mean(0))


def main_colour_of_file(path, size: int = 64):
    """``main_colour`` of a picture file, read small; ``None`` when it can't be read. Kept while the file stays the same."""
    try:
        stamp = os.stat(path).st_mtime_ns
    except OSError:
        return None
    return _main_colour_of_file(str(path), stamp, size)


@functools.lru_cache(maxsize=64)
def _main_colour_of_file(path, _stamp, size):
    from PySide6.QtGui import QImage
    img = QImage(str(path))
    if img.isNull():
        return None
    img = img.scaled(size, size, Qt.IgnoreAspectRatio, Qt.SmoothTransformation).convertToFormat(QImage.Format_RGB888)
    w, h, line = img.width(), img.height(), img.bytesPerLine()
    raw = np.frombuffer(img.constBits(), np.uint8, count=line * h).reshape(h, line)[:, : w * 3]
    return main_colour(raw.reshape(h, w, 3))


class HueSlider(QSlider):
    """A horizontal slider over a hue turn in degrees, drawn as a colour scale. ``degrees(v)`` says how many degrees the
    slider's raw value ``v`` means (by default the value itself, for a −180…180 slider)."""

    GROOVE = 8                  # px: the height of the coloured groove

    def __init__(self, turn=hsv_turn, degrees=None, parent=None):
        super().__init__(Qt.Horizontal, parent)
        self.turn = turn
        self.degrees = degrees or (lambda v: float(v))
        self.reference = DEFAULT_REFERENCE

    def set_reference(self, rgb) -> None:
        """The colour the scale turns (floats 0..1); ``None``: the default red."""
        self.reference = tuple(float(c) for c in rgb[:3]) if rgb else DEFAULT_REFERENCE
        self.update()

    def colour_at(self, raw: int) -> QColor:
        """The colour the reference becomes with the slider at ``raw``."""
        r, g, b = (min(1.0, max(0.0, float(c))) for c in self.turn(self.reference, self.degrees(raw))[:3])
        return QColor.fromRgbF(r, g, b)

    def _span(self, opt) -> tuple[float, float]:
        """Where the handle's middle is at the lowest and at the highest value."""
        style = self.style()
        groove = style.subControlRect(QStyle.CC_Slider, opt, QStyle.SC_SliderGroove, self)
        handle = style.subControlRect(QStyle.CC_Slider, opt, QStyle.SC_SliderHandle, self)
        half = handle.width() / 2.0
        return groove.left() + half, groove.left() + groove.width() - half

    def paintEvent(self, ev):                    # noqa: N802 - Qt naming
        opt = QStyleOptionSlider()
        self.initStyleOption(opt)
        x0, x1 = self._span(opt)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if not self.isEnabled():
            p.setOpacity(0.35)
        grad = QLinearGradient(x0, 0, x1, 0)
        lo, hi = self.minimum(), self.maximum()
        for i in range(_STOPS):
            t = i / (_STOPS - 1)
            grad.setColorAt(t, self.colour_at(int(round(lo + (hi - lo) * t))))
        h = self.GROOVE
        rect = QRectF(x0 - h / 2.0, (self.height() - h) / 2.0, x1 - x0 + h, h)
        p.setPen(QPen(self.palette().mid().color(), 1))
        p.setBrush(grad)
        p.drawRoundedRect(rect, h / 2.0, h / 2.0)
        p.setOpacity(1.0)
        p.end()
        opt.subControls = QStyle.SC_SliderHandle        # the style draws only the handle, over the scale
        p = QPainter(self)
        self.style().drawComplexControl(QStyle.CC_Slider, opt, p, self)
        p.end()
