"""
scan_path - The scan in the order its points were acquired: one line per travel of the fast axis.
See scan_path_intention.md.
"""

from dataclasses import dataclass
from typing import Optional, Tuple

import numpy as np

# Why a scan cannot be read line by line.
NO_ACQUISITION_ORDER = 'no_acquisition_order'  # the scan file does not number its points
MISSING_POINTS = 'missing_points'  # interrupted scan, or a hole in the measured rectangle
REPEATED_NUMBERS = 'repeated_numbers'  # two points carry the same acquisition number
NOT_LINE_BY_LINE = 'not_line_by_line'  # the points of a line were not acquired one after the other


@dataclass(frozen=True, eq=False)
class ScanPath:
    """Where each point of a complete raster scan stands in time."""

    order: np.ndarray  # (lines, points): acquisition number of each point, lines in time order, points along the fast axis
    fast_axis: str  # 'x' or 'y'
    _corner: Tuple[int, int]  # first measured (row, column) of the grid
    _shape: Tuple[int, int]  # of the grid
    _sequence: np.ndarray  # line of the grid that each line in time order comes from

    def lines(self, grid: np.ndarray) -> np.ndarray:
        """A grid (H, W, ...) as lines (lines, points, ...)."""
        rows, columns = self.order.shape if self.fast_axis == 'x' else self.order.shape[::-1]
        top, left = self._corner
        measured = grid[top:top + rows, left:left + columns]
        return (measured if self.fast_axis == 'x' else measured.swapaxes(0, 1))[self._sequence]

    def to_grid(self, lines: np.ndarray, fill) -> np.ndarray:
        """Lines (lines, points, ...) back on the grid (H, W, ...), `fill` where nothing was measured."""
        grid = np.full(self._shape + lines.shape[2:], fill, dtype=lines.dtype)
        placed = np.empty_like(lines)
        placed[self._sequence] = lines
        placed = placed if self.fast_axis == 'x' else placed.swapaxes(0, 1)
        top, left = self._corner
        grid[top:top + placed.shape[0], left:left + placed.shape[1]] = placed
        return grid


def read_scan_path(rank: Optional[np.ndarray]) -> Tuple[Optional[ScanPath], Optional[str]]:
    """
    The path of a scan from the acquisition rank of each node of its grid (H, W), NaN where nothing was measured.

    Returns:
        (path, None), or (None, reason) when the scan is not a complete rectangle acquired line after line.
    """
    if rank is None:
        return None, NO_ACQUISITION_ORDER
    measured = ~np.isnan(rank)
    if not measured.any():
        return None, MISSING_POINTS
    rows, columns = np.flatnonzero(measured.any(axis=1)), np.flatnonzero(measured.any(axis=0))
    top, left = int(rows[0]), int(columns[0])
    inside = rank[top:rows[-1] + 1, left:columns[-1] + 1]
    if np.isnan(inside).any():
        return None, MISSING_POINTS
    numbers, order = np.unique(inside, return_inverse=True)
    if len(numbers) != inside.size:
        return None, REPEATED_NUMBERS
    order = order.reshape(inside.shape)

    for fast_axis, lines in (('x', order), ('y', order.T)):
        sequence = np.argsort(lines.mean(axis=1))
        ordered = lines[sequence]
        steps = np.diff(ordered, axis=1)
        if ordered.shape[1] > 1 and ((steps == 1).all(axis=1) | (steps == -1).all(axis=1)).all():
            return ScanPath(ordered, fast_axis, (top, left), rank.shape, sequence), None
    return None, NOT_LINE_BY_LINE
