"""
border_reference - The reference of a scan: the mean of the measured points of its outer rings.
See border_reference_intention.md.
"""

from dataclasses import dataclass
from typing import Tuple

import numpy as np

# Rings of the band, counted from the outside: the width of the study that validated the border reference.
DEFAULT_BORDER_WIDTH = 5


@dataclass(frozen=True, eq=False)
class BorderReference:
    """The mean voltage of the band, and the band that gave it."""

    vector: np.ndarray  # one mean per channel, NaN for a channel without any point in the band
    width: int  # rings really used: fewer than asked for on a small grid, 0 without any point
    points: int  # measured points of the band


def _band(data: np.ndarray, border_width: int) -> Tuple[np.ndarray, int]:
    """The measured points (H, W) of the band, and the width used."""
    if border_width < 1:
        raise ValueError(f"The border needs at least one ring, not {border_width}")
    measured = ~np.isnan(data).all(axis=2)
    if not measured.any():
        return measured, 0
    rows, cols = np.flatnonzero(measured.any(axis=1)), np.flatnonzero(measured.any(axis=0))
    top, bottom, left, right = rows[0], rows[-1], cols[0], cols[-1]  # the rectangle really measured
    smallest_side = int(min(bottom - top, right - left)) + 1
    width = max(1, min(border_width, (smallest_side - 1) // 2))  # an inside is left, as long as the grid has one
    y, x = np.indices(measured.shape)
    ring = np.minimum.reduce([y - top, bottom - y, x - left, right - x])
    return measured & (ring < width), width


def border_pixels(data: np.ndarray, border_width: int = DEFAULT_BORDER_WIDTH) -> np.ndarray:
    """The measured points (n, C) of the band of a scan (H, W, C)."""
    return data[_band(data, border_width)[0]]


def border_reference(data: np.ndarray, border_width: int = DEFAULT_BORDER_WIDTH) -> BorderReference:
    """The mean of each channel over the measured points of the band of a scan (H, W, C)."""
    band, width = _band(data, border_width)
    pixels = data[band]
    vector = np.full(data.shape[2], np.nan)
    known = ~np.isnan(pixels).all(axis=0) if len(pixels) else np.zeros(data.shape[2], bool)
    vector[known] = np.nanmean(pixels[:, known], axis=0)
    return BorderReference(vector=vector, width=width, points=len(pixels))
