"""
line_compensator - Removes from each line of a scan the straight baseline joining its two ends.
See line_compensator_intention.md.
"""

from dataclasses import dataclass
from typing import Optional, Sequence

import numpy as np

from ..scan_path.scan_path import ScanPath, read_scan_path

DEFAULT_LINE_END_POINTS = 3  # points read at each end of a line, as in the study of the corrections independent of the object

# Why the lines are not compensated, besides the reasons of scan_path.
LINES_TOO_SHORT = 'lines_too_short'  # a line holds fewer than two ends of `end_points` points

# What the compensation assumes of the scan, stored with it.
HYPOTHESIS = "les k points de chaque bout sont hors du champ de l'objet"


@dataclass(frozen=True, eq=False)
class LineCompensation:
    """
    The scan with each line set on its ends, or why it is left as it is. Lines are in time order, ends in time order:
    the start is where the travel of the fast axis began, the end where it stopped. Complex values are I + iQ per axis.
    """

    end_points: int
    reason: Optional[str] = None  # why the lines are left as they are; None when `compensated` is given
    path: Optional[ScanPath] = None
    compensated: Optional[np.ndarray] = None  # (H, W, 6): the scan, each compensated line minus its baseline
    line_coordinate: Optional[np.ndarray] = None  # (lines,): slow-axis coordinate of each line
    direction: Optional[np.ndarray] = None  # (lines,): +1 when the travel goes toward increasing coordinates, else -1
    first_point: Optional[np.ndarray] = None  # (lines,): acquisition number of the first point of the line
    last_point: Optional[np.ndarray] = None  # (lines,): of the last one
    start_coordinate: Optional[np.ndarray] = None  # (lines,): fast-axis coordinate of the start, mean of its valid points
    end_coordinate: Optional[np.ndarray] = None  # (lines,)
    start_valid_points: Optional[np.ndarray] = None  # (lines,): valid points among the `end_points` of the start
    end_valid_points: Optional[np.ndarray] = None  # (lines,)
    start_primary_field: Optional[np.ndarray] = None  # (lines, 3) complex: mean of the start before the reference is removed
    end_primary_field: Optional[np.ndarray] = None  # (lines, 3) complex
    start_baseline: Optional[np.ndarray] = None  # (lines, 3) complex: baseline removed at the start, NaN if not compensated
    end_baseline: Optional[np.ndarray] = None  # (lines, 3) complex
    line_compensated: Optional[np.ndarray] = None  # (lines,) bool: False when an end has no valid point

    @property
    def applied(self) -> bool:
        return self.compensated is not None

    @property
    def uncompensated_lines(self) -> np.ndarray:
        """Ranks in time order of the lines left as they are, an end without any valid point."""
        return np.flatnonzero(~self.line_compensated) if self.applied else np.array([], dtype=int)


def _complex(values: np.ndarray) -> np.ndarray:
    """(..., 6) as I and Q of x, y, z -> (..., 3) complex."""
    return values[..., 0::2] + 1j * values[..., 1::2]


def _mean(values: np.ndarray, valid: np.ndarray):
    """Mean over the valid points of each line (lines, points, ...) -> (lines, ...), NaN without any, and their number."""
    count = valid.sum(axis=1)
    weights = valid.reshape(valid.shape + (1,) * (values.ndim - valid.ndim))
    total = np.where(weights, values, 0.0).sum(axis=1)
    with np.errstate(invalid='ignore', divide='ignore'):
        mean = total / count.reshape(count.shape + (1,) * (total.ndim - 1))
    return np.where(count.reshape(count.shape + (1,) * (total.ndim - 1)) > 0, mean, np.nan), count


def _axis(coords: Sequence[float], size: int) -> np.ndarray:
    """The coordinates of the `size` nodes of a grid axis: the square grid pads the measured ones, step after step."""
    coords = np.asarray(coords, float)
    step = np.mean(np.diff(coords)) if coords.size > 1 else 1.0
    return np.concatenate([coords, coords[-1] + step * np.arange(1, size - coords.size + 1)])[:size]


def compensate_lines(data: np.ndarray, primary: np.ndarray, rank: Optional[np.ndarray], x_coords: Sequence[float],
                     y_coords: Sequence[float], end_points: int = DEFAULT_LINE_END_POINTS) -> LineCompensation:
    """
    Each line of a scan (H, W, 6) minus the baseline, linear in the fast-axis coordinate, that joins the mean of its
    `end_points` first points to the mean of its `end_points` last ones. Empty (NaN) points are left out of the means.

    Args:
        data: the scan once its reference is removed, in the sensor frame
        primary: the same scan before its reference is removed, phase calibrated: the primary field read at each end
        rank: acquisition number of each node (H, W), NaN where nothing was measured; None when it is not known
        x_coords, y_coords: coordinates of the columns and of the rows of the grid

    Returns:
        A compensation without `compensated`, with its reason, when the scan cannot be read line by line.
    """
    if end_points < 1:
        raise ValueError(f"end_points must be at least 1, got {end_points}")
    path, reason = read_scan_path(rank)
    if path is None:
        return LineCompensation(end_points, reason)
    if path.order.shape[1] < 2 * end_points:
        return LineCompensation(end_points, LINES_TOO_SHORT, path)

    columns, rows = np.meshgrid(_axis(x_coords, data.shape[1]), _axis(y_coords, data.shape[0]))
    fast, slow = (columns, rows) if path.fast_axis == 'x' else (rows, columns)
    lines, before = path.lines(data), path.lines(primary)
    along, numbers = path.lines(fast), path.lines(rank)

    in_time = np.argsort(path.order, axis=1)

    def timed(values):
        index = in_time.reshape(in_time.shape + (1,) * (values.ndim - 2))
        return np.take_along_axis(values, index, axis=1)

    t_lines, t_before, t_along, t_numbers = timed(lines), timed(before), timed(along), timed(numbers)
    valid = np.isfinite(t_lines).all(axis=2)
    ends = (slice(0, end_points), slice(-end_points, None))
    (start, n_start), (stop, n_stop) = (_mean(t_lines[:, e], valid[:, e]) for e in ends)
    (s_start, _), (s_stop, _) = (_mean(t_along[:, e], valid[:, e]) for e in ends)
    (p_start, _), (p_stop, _) = (_mean(t_before[:, e], valid[:, e]) for e in ends)
    compensated_line = (n_start > 0) & (n_stop > 0)

    slope = (stop - start) / np.where(compensated_line, s_stop - s_start, 1.0)[:, None]
    baseline = start[:, None, :] + slope[:, None, :] * (along - s_start[:, None])[..., None]
    corrected = np.where(compensated_line[:, None, None], lines - baseline, lines)
    inside = path.to_grid(np.ones(lines.shape[:2], bool), False)
    compensated = np.where(inside[..., None], path.to_grid(corrected, np.nan), data)

    no = ~compensated_line[:, None]
    return LineCompensation(
        end_points, None, path, compensated,
        line_coordinate=path.lines(slow)[:, 0],
        direction=np.where(t_along[:, -1] >= t_along[:, 0], 1, -1),
        first_point=t_numbers[:, 0].astype(int), last_point=t_numbers[:, -1].astype(int),
        start_coordinate=s_start, end_coordinate=s_stop,
        start_valid_points=n_start, end_valid_points=n_stop,
        start_primary_field=_complex(p_start), end_primary_field=_complex(p_stop),
        start_baseline=np.where(no, np.nan, _complex(start)), end_baseline=np.where(no, np.nan, _complex(stop)),
        line_compensated=compensated_line,
    )
