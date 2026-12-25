"""Brightness, contrast and color balance for the view.

The math is that of Scriptoria (Utils.pas). It has no Qt dependency.
"""

import sys
from dataclasses import dataclass

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QGridLayout, QLabel, QSlider, QSpinBox

LIMIT = 255


@dataclass(frozen=True)
class Adjustments:
    brightness: int = 0
    contrast: int = 0
    red: int = 0
    green: int = 0
    blue: int = 0

    def is_identity(self) -> bool:
        return self == Adjustments()


def _clamp(value: int) -> int:
    return max(0, min(255, value))


def brightness_contrast_table(brightness: int, contrast: int) -> list[int]:
    """Brightness first, then contrast, as in Scriptoria."""
    factor = ((255 + contrast) / 255) ** 2  # [-255..255] becomes [0..4]
    table = []
    for value in range(256):
        value = _clamp(value + brightness)
        table.append(_clamp(round(((value / 255 - 0.5) * factor + 0.5) * 255)))
    return table


def lookup_tables(adj: Adjustments) -> tuple[bytes, bytes, bytes]:
    """One 256-entry table for each of red, green and blue."""
    base = brightness_contrast_table(adj.brightness, adj.contrast)
    return tuple(bytes(_clamp(v + shift) for v in base) for shift in (adj.red, adj.green, adj.blue))


def apply_to_image(image: QImage, adj: Adjustments) -> QImage:
    """Return an adjusted copy. The source image does not change."""
    if adj.is_identity() or image.isNull():
        return image
    image = image.convertToFormat(QImage.Format.Format_ARGB32)
    width, height = image.width(), image.height()
    data = bytearray(image.constBits())
    red, green, blue = lookup_tables(adj)
    # ARGB32 is one native 32-bit word for each pixel.
    offsets = (2, 1, 0) if sys.byteorder == "little" else (1, 2, 3)
    for offset, table in zip(offsets, (red, green, blue)):
        data[offset::4] = data[offset::4].translate(table)
    return QImage(data, width, height, width * 4, QImage.Format.Format_ARGB32).copy()


class SliderDialog(QDialog):
    """Sliders from -255 to 255 with a Reset button. Emits `changed` with all values."""

    changed = Signal(tuple)

    def __init__(self, title: str, fields: list[tuple[str, int]], parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        layout = QGridLayout(self)
        self._sliders = []
        for row, (label, value) in enumerate(fields):
            slider = QSlider(Qt.Orientation.Horizontal)
            spin = QSpinBox()
            for widget in (slider, spin):
                widget.setRange(-LIMIT, LIMIT)
                widget.setValue(value)
            slider.setMinimumWidth(300)
            slider.valueChanged.connect(spin.setValue)
            spin.valueChanged.connect(slider.setValue)
            slider.valueChanged.connect(self._emit)
            layout.addWidget(QLabel(label), row, 0)
            layout.addWidget(slider, row, 1)
            layout.addWidget(spin, row, 2)
            self._sliders.append(slider)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel
            | QDialogButtonBox.StandardButton.Reset
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        buttons.button(QDialogButtonBox.StandardButton.Reset).clicked.connect(self.reset)
        layout.addWidget(buttons, len(fields), 0, 1, 3)

    def values(self) -> tuple[int, ...]:
        return tuple(slider.value() for slider in self._sliders)

    def reset(self) -> None:
        for slider in self._sliders:
            slider.setValue(0)

    def _emit(self) -> None:
        self.changed.emit(self.values())
