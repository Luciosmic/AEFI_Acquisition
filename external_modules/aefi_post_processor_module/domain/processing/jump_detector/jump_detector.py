"""
jump_detector - Finds the jumps of the primary field during a scan, from the ends of its lines.
See jump_detector_intention.md.

Every array of lines has the shape (lines, points, 6), the channels being I and Q of x, y and z, in the order of time
(scan_path). A pass is one end of a line: the mean of its `border_width` points.
"""

from dataclasses import dataclass
from typing import Dict, List, Tuple

import numpy as np

from ..phase_calibrator.phase_calibrator import AXIS_CHANNELS, axis_angles

UNSTABLE = -1  # point of an unstable period, or of a zone too short to have its own reference
IN_LINE_FLIP = -2  # point of a flip no border has seen


@dataclass(frozen=True)
class JumpSettings:
    """Settings of the study that validated the compensation, chosen on three scans. Frozen: stored with the result."""

    window_lines: int = 5  # passes on each side of a step
    threshold: float = 5.0  # a jump exceeds this many times the noise of the border
    border_agreement: float = 0.5  # smallest step over largest, between the two opposite borders
    window_points: int = 8  # points on each side of a step looked for point by point
    rupture_window: int = 4  # points on each side of a rupture inside a line
    max_rupture_fraction: float = 0.01  # beyond this share of the points, the ruptures come from the object


@dataclass(frozen=True)
class UnstablePeriod:
    """From the last point acquired before the level changed to the first one after it settled."""

    last_before: int
    first_after: int
    score: float  # height of the step common to both borders, over the noise of the border
    channel: int  # the one that gave the score


@dataclass(frozen=True)
class InLineFlip:
    """The level left and came back within less than a line."""

    first: int  # acquisition number of its first point
    last: int
    axis: str
    step: float  # in quadrature
    blind_points: int  # its points when no line end is inside, else 0: the border then gives its level


@dataclass(frozen=True, eq=False)
class JumpDetection:
    zones: np.ndarray  # (lines, points): number of the stable zone, UNSTABLE or IN_LINE_FLIP
    zone_numbers: Tuple[int, ...]  # the zones long enough to have their own reference
    periods: Tuple[UnstablePeriod, ...]
    short_zones: int
    cut_times: np.ndarray  # (cuts,): instants between two passes, in lines
    cut_scores: np.ndarray  # (cuts, 6)
    border_noise: np.ndarray  # (6,): of a step read on the border
    line_noise: np.ndarray  # (6,): of a difference between consecutive lines at the same end
    flips: Tuple[InLineFlip, ...]
    in_line_ruptures: int
    in_line_search: bool  # False: the object varies too sharply in quadrature, no flip was looked for


def enough_points(lines: int, points: int, border_width: int, settings: JumpSettings) -> bool:
    """Whether a jump can stand out: a step touches 2 windows of lines, which must stay a minority of the cuts for the
    noise of the border to be that of the scan without the jump."""
    return lines > 4 * settings.window_lines and points > 2 * border_width and lines * points > 2 * settings.window_points


def robust_noise(values: np.ndarray, axis=0) -> np.ndarray:
    return 1.4826 * np.median(np.abs(values), axis=axis)


def usable_noise(noise: np.ndarray, lines: np.ndarray) -> np.ndarray:
    """A channel without noise, or with rounding errors only, never signals a jump: its noise is made infinite."""
    return np.where(noise > 1e-12 * np.abs(lines).max(), noise, np.inf)


def _passes(lines: np.ndarray, order: np.ndarray, b: int):
    """Both ends of each line: values (2, lines, 6), first and last acquisition number (2, lines)."""
    ends = (slice(0, b), slice(-b, None))
    values = np.stack([lines[:, s].mean(axis=1) for s in ends])
    return values, np.stack([order[:, s].min(axis=1) for s in ends]), np.stack([order[:, s].max(axis=1) for s in ends])


def _border_steps(values: np.ndarray, times: np.ndarray, w: int):
    """At each cut with w passes before and after on each side: its instant and the step of each side (cuts, 2, 6)."""
    instants = np.sort(times.ravel())
    cuts, steps = [], []
    for cut in (instants[:-1] + instants[1:]) / 2:
        i = [int(np.searchsorted(times[s], cut)) for s in (0, 1)]
        if min(i) >= w and max(i) <= times.shape[1] - w:
            cuts.append(cut)
            steps.append([np.median(values[s, i[s]:i[s] + w], axis=0) - np.median(values[s, i[s] - w:i[s]], axis=0)
                          for s in (0, 1)])
    return np.array(cuts), np.array(steps)


def _scores(steps: np.ndarray, agreement: float, lines: np.ndarray):
    """Score of each cut and channel: the step common to both borders over the noise of the border; and that noise."""
    mean, size = steps.mean(axis=1), np.abs(steps)
    noise = robust_noise(mean)
    common = (steps[:, 0] * steps[:, 1] > 0) & (size.min(axis=1) >= agreement * size.max(axis=1))
    return np.where(common, np.abs(mean), 0) / usable_noise(noise, lines), noise


def _periods(values, first, last, times, cuts, scores, line_noise, w: int, threshold: float) -> List[UnstablePeriod]:
    """One period per group of cuts above the threshold, stretched to the differences between lines that go with it."""
    differences = np.diff(values, axis=1)
    strongest = scores.max(axis=1)
    signalled = np.flatnonzero(strongest > threshold)
    periods = []
    groups = np.split(signalled, np.flatnonzero(np.diff(cuts[signalled]) > w) + 1) if len(signalled) else []
    for group in groups:
        near = (times[:, :-1] >= cuts[group[0]] - w) & (times[:, 1:] <= cuts[group[-1]] + w)
        large = (np.abs(differences) > threshold * line_noise).any(axis=2) & near
        if not large.any():
            large = (times[:, 1:] > cuts[group[0]]) & (times[:, :-1] < cuts[group[-1]])
        side, line = np.nonzero(large)
        k = group[int(strongest[group].argmax())]
        # the first change came before the earliest arrival, the last one after the latest departure
        periods.append(UnstablePeriod(
            last_before=int(last[last < first[side, line + 1].min()].max()),
            first_after=int(first[first > last[side, line].max()].min()),
            score=float(strongest[k]), channel=int(scores[k].argmax()),
        ))
    return sorted(periods, key=lambda p: p.last_before)


def _zones(order: np.ndarray, first, last, periods: List[UnstablePeriod], w: int):
    """Zones between the periods. A zone with fewer than w passes on a side joins the periods around it."""
    kept, short = [], 0
    for period in periods:
        if kept:
            before = kept[-1]
            passes = int(((first >= before.first_after) & (last <= period.last_before)).sum(axis=1).min())
            if passes < w:
                short += period.last_before > before.first_after
                strongest = max(before, period, key=lambda p: p.score)
                kept[-1] = UnstablePeriod(before.last_before, max(before.first_after, period.first_after),
                                          strongest.score, strongest.channel)
                continue
        kept.append(period)
    zones = np.zeros(order.shape, int)
    for period in kept:
        zones += order >= period.first_after
    for period in kept:
        zones[(order > period.last_before) & (order < period.first_after)] = UNSTABLE
    for z in range(len(kept) + 1):
        numbers = order[zones == z]
        if (np.isin(first, numbers) & np.isin(last, numbers)).sum(axis=1).min() < w:
            zones[zones == z] = UNSTABLE
            short += 1
    return zones, kept, int(short)


def local_steps(series: np.ndarray, k: int) -> np.ndarray:
    """Step of each channel between neighbours of a series (points, channels): k points after minus k before, their
    common slope (Theil-Sen) removed. Element m is the step between the points m + k - 1 and m + k."""
    windows = np.lib.stride_tricks.sliding_window_view(series, 2 * k, axis=0)
    before, after = windows[..., :k], windows[..., k:]
    i, j = np.triu_indices(k, 1)
    slopes = np.concatenate([(before[..., j] - before[..., i]) / (j - i), (after[..., j] - after[..., i]) / (j - i)], axis=-1)
    slope = np.median(slopes, axis=-1)[..., None]
    u = np.arange(k)
    return np.median(after - slope * (u + 0.5), axis=-1) - np.median(before - slope * (u - k + 0.5), axis=-1)


def _ruptures(series: np.ndarray, k: int, threshold: float, lines: np.ndarray):
    """Sharp steps of a series in the order of time: (point, channel, step), the strongest of each neighbourhood."""
    steps = local_steps(series, k)
    size = np.abs(steps) / usable_noise(robust_noise(steps), lines)
    found = []
    for channel in range(series.shape[1]):
        left = size[:, channel].copy()
        while left.max() > threshold:
            m = int(left.argmax())
            found.append((m + k, channel, float(steps[m, channel])))
            left[max(0, m - k):m + k + 1] = 0
    return sorted(found)


def _in_line_flips(lines, order, first, last, b: int, settings: JumpSettings):
    """Flips of less than a line, that the border may miss. Looked for in the quadrature left by the single border
    reference, where an object without losses leaves almost nothing."""
    n, points, _ = lines.shape
    i, j = np.arange(n)[:, None], np.arange(points)[None, :]
    band = np.minimum(np.minimum(i, n - 1 - i), np.minimum(j, points - 1 - j)) < b
    left = lines - lines[band].mean(axis=0)
    angles, _ = axis_angles(lines[band].mean(axis=0))
    quadrature = np.stack([left[..., q] * np.cos(angles[axis]) - left[..., p] * np.sin(angles[axis])
                           for axis, (p, q) in AXIS_CHANNELS.items()], axis=-1)
    series = quadrature.reshape(-1, 3)[np.argsort(order.ravel())]
    ruptures = _ruptures(series, settings.window_points, settings.threshold, lines)
    searched = len(ruptures) <= settings.max_rupture_fraction * len(series)
    flips = []
    for channel, axis in enumerate(AXIS_CHANNELS) if searched else ():
        queue = [r for r in ruptures if r[1] == channel]
        while len(queue) > 1:
            start, end = queue[0], queue[1]
            small, large = sorted((abs(start[2]), abs(end[2])))
            if end[0] - start[0] < points and start[2] * end[2] < 0 and small >= settings.border_agreement * large:
                a, z = start[0], end[0] - 1
                seen = ((first >= a) & (last <= z)).any()
                flips.append(InLineFlip(a, z, axis, start[2], 0 if seen else z - a + 1))
                queue = queue[2:]
            else:
                queue = queue[1:]
    return tuple(sorted(flips, key=lambda f: f.first)), len(ruptures), searched


def detect_jumps(lines: np.ndarray, order: np.ndarray, border_width: int, settings: JumpSettings = JumpSettings()) -> JumpDetection:
    """The stable zones and the unstable periods of a scan, read on the ends of its lines, and the flips inside a line."""
    w = settings.window_lines
    values, first, last = _passes(lines, order, border_width)
    times = (first + last) / 2 / order.shape[1]
    cuts, steps = _border_steps(values, times, w)
    scores, border_noise = _scores(steps, settings.border_agreement, lines)
    line_noise = robust_noise(np.diff(values, axis=1), axis=(0, 1))
    periods = _periods(values, first, last, times, cuts, scores, line_noise, w, settings.threshold)
    zones, periods, short = _zones(order, first, last, periods, w)
    numbers = tuple(z for z in range(len(periods) + 1) if (zones == z).any())
    flips, ruptures, searched = _in_line_flips(lines, order, first, last, border_width, settings)
    for flip in flips:
        if flip.blind_points:
            zones[(order >= flip.first) & (order <= flip.last)] = IN_LINE_FLIP
    return JumpDetection(
        zones=zones, zone_numbers=numbers, periods=tuple(periods), short_zones=short, cut_times=cuts, cut_scores=scores,
        border_noise=border_noise, line_noise=line_noise, flips=flips, in_line_ruptures=ruptures, in_line_search=searched,
    )
