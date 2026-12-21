"""
jump_compensator - Gives each point of a scan that jumped its own primary field reference, joined at the border.
See jump_compensator_intention.md.
"""

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import numpy as np

from ..border_reference.border_reference import DEFAULT_BORDER_WIDTH, border_reference
from ..jump_detector.jump_detector import (
    IN_LINE_FLIP,
    UNSTABLE,
    JumpDetection,
    JumpSettings,
    UnstablePeriod,
    detect_jumps,
    enough_points,
    local_steps,
    robust_noise,
    usable_noise,
)
from ..scan_path.scan_path import ScanPath, read_scan_path

# Why the single border reference stays, besides the reasons of scan_path.
TOO_SMALL = 'too_small'  # not enough lines or points for a jump to stand out
NO_JUMP = 'no_jump'  # looked for, none found
NO_STABLE_ZONE = 'no_stable_zone'  # the level never settles long enough to be read


@dataclass(frozen=True)
class Rupture:
    """Where the level changes inside a line of an unstable period."""

    line: int  # in time order
    by_step: int  # position in the line, in time order: the sharpest step between neighbours
    by_neighbours: int  # position that best joins the corrected line to the lines around it
    share: float  # part of the difference of the levels found in that step
    located: bool  # both readings agree; else the reference goes linearly from one end of the line to the other
    empty: Tuple[int, int]  # positions left empty around a located rupture: first, last + 1


@dataclass(frozen=True, eq=False)
class Jump:
    """A jump between two stable zones, compensated."""

    zone_before: int
    zone_after: int
    before: np.ndarray  # (6,): border read on the last lines of the zone before, both ends of a line weighing the same
    after: np.ndarray  # (6,): on the first lines of the zone after
    ruptures: Tuple[Rupture, ...]
    empty_points: int


@dataclass(frozen=True, eq=False)
class JumpCompensation:
    """The reference of each point when the scan jumped. Without `references`, the single border reference stays."""

    settings: JumpSettings
    reason: Optional[str] = None  # why the single border reference stays; None when `references` is given
    path: Optional[ScanPath] = None
    detection: Optional[JumpDetection] = None
    border_width: Optional[int] = None  # points really used at each end of a line
    references: Optional[np.ndarray] = None  # (H, W, 6), NaN where the point has none
    empty: Optional[np.ndarray] = None  # (H, W): measured, but left without a reference
    zones: Optional[np.ndarray] = None  # (H, W): number of the stable zone, UNSTABLE, IN_LINE_FLIP or OUTSIDE
    zone_references: Optional[Dict[int, np.ndarray]] = None
    zone_points: Optional[Dict[int, int]] = None  # border points averaged in each stable zone
    main_zone: Optional[int] = None  # the longest: its reference is read, the others are joined to it
    jumps: Tuple[Jump, ...] = ()

    @property
    def applied(self) -> bool:
        return self.references is not None


OUTSIDE = -3  # node of the grid without a measured point


@dataclass(frozen=True, eq=False)
class _BorderLevels:
    """What the border reads on each side of a jump: per side of the fast axis, over the `w` lines next to it."""

    means: Tuple[np.ndarray, np.ndarray]  # before, after: (2 sides, 6)

    @property
    def before(self) -> np.ndarray:
        return self.means[0].mean(axis=0)

    @property
    def after(self) -> np.ndarray:
        return self.means[1].mean(axis=0)


def _levels_around(lines, zones, before: int, after: int, w: int, b: int) -> _BorderLevels:
    ends = (slice(0, b), slice(lines.shape[1] - b, lines.shape[1]))
    means = []
    for zone, last_lines in ((before, True), (after, False)):
        sides = []
        for s in ends:
            stable = np.flatnonzero((zones[:, s] == zone).all(axis=1))
            sides.append(lines[stable[-w:] if last_lines else stable[:w], s].reshape(-1, lines.shape[2]).mean(axis=0))
        means.append(np.stack(sides))
    return _BorderLevels(tuple(means))


def _zone_means(lines, detection: JumpDetection, b: int) -> Tuple[Dict[int, np.ndarray], Dict[int, int]]:
    """Mean of the border of each stable zone: the ends of its lines, or the whole band when there is only one zone."""
    n, points, _ = lines.shape
    border = np.zeros((n, points), bool)
    border[:, :b] = border[:, -b:] = True
    if len(detection.zone_numbers) == 1:
        border[:b] = border[-b:] = True
    masks = {z: border & (detection.zones == z) for z in detection.zone_numbers}
    return {z: lines[m].mean(axis=0) for z, m in masks.items()}, {z: int(m.sum()) for z, m in masks.items()}


def _joined(means: Dict[int, np.ndarray], levels: List[_BorderLevels], numbers: Tuple[int, ...], main: int) -> Dict[int, np.ndarray]:
    """The reference of the main zone, shifted for the others by the jumps read between them."""
    at = numbers.index(main)
    joined = {main: means[main]}
    for i in range(at, len(numbers) - 1):
        joined[numbers[i + 1]] = joined[numbers[i]] + levels[i].after - levels[i].before
    for i in range(at, 0, -1):
        joined[numbers[i - 1]] = joined[numbers[i]] - levels[i - 1].after + levels[i - 1].before
    return joined


def _levels_of_the_period(timed, forward, period: UnstablePeriod, levels: _BorderLevels, references, line_noise,
                          b: int, threshold: float):
    """The reference read on the border at both ends of each line of a period: its first line, and (lines, 2 ends, 6).

    `timed` holds the lines with their points in time order. An end is compared with the same side of the stable zones,
    a profile going linearly from the one before to the one after. The two ends of a turn share their mean, unless they
    differ by more than `threshold` times the noise: the level then changed during the turn.
    """
    points = timed.shape[1]
    t0, t1 = period.last_before / points, period.first_after / points
    first = period.last_before // points + (period.last_before % points == points - 1)
    last = period.first_after // points - (period.first_after % points == 0)

    def read(line: int, end: bool) -> np.ndarray:
        side = int(bool(forward[line]) == end)
        f = min(max((line + end - t0) / (t1 - t0), 0), 1)
        profile = (1 - f) * (levels.means[0][side] - references[0]) + f * (levels.means[1][side] - references[1])
        return (timed[line, -b:] if end else timed[line, :b]).mean(axis=0) - profile

    ends = np.zeros((last - first + 1, 2, timed.shape[2]))
    if len(ends):  # no line when the jump holds within a turn
        ends[0, 0], ends[-1, 1] = references
    for i in range(last - first):
        arrival, departure = read(first + i, True), read(first + i + 1, False)
        if (np.abs(departure - arrival) > threshold * line_noise).any():
            ends[i, 1], ends[i + 1, 0] = arrival, departure
        else:
            ends[i, 1] = ends[i + 1, 0] = (arrival + departure) / 2
    return first, ends


def _locate_ruptures(timed, forward, first: int, ends, line_noise, b: int, settings: JumpSettings) -> Dict[int, Rupture]:
    """Where the level changes in each line whose two ends differ by more than `threshold` times the noise.

    Two readings: the step between neighbours most like the difference of the levels, and the position that best joins
    the corrected line to the lines around it. The rupture is located when they fall within `window_points` of each
    other and the step holds at least `border_agreement` of the difference.
    """
    k = settings.rupture_window
    n, points, _ = timed.shape
    noise = usable_noise(line_noise, timed)
    u, positions = np.arange(points), np.arange(b, points - b + 1)
    steps = local_steps(timed.reshape(-1, timed.shape[2]), k)
    step_noise = usable_noise(robust_noise(steps), timed)
    found: Dict[int, dict] = {}
    for i, difference in enumerate(ends[:, 1] - ends[:, 0]):
        if (np.abs(difference) > settings.threshold * noise).any():
            near = steps[(first + i) * points + positions - k]
            m = int((((near - difference) / step_noise) ** 2).sum(axis=1).argmin())
            found[i] = {'line': first + i, 'difference': difference, 'by_step': int(positions[m]),
                        'share': float(near[m] @ difference / (difference @ difference)), 'by_neighbours': int(positions[m])}

    def corrected(line: int) -> np.ndarray:
        i = line - first
        if not 0 <= i < len(ends):
            reference = ends[0, 0] if i < 0 else ends[-1, 1]
        elif i in found:
            reference = np.where((u < found[i]['by_neighbours'])[:, None], ends[i, 0], ends[i, 1])
        else:
            reference = ends[i, 0] + (u[:, None] + 0.5) / points * (ends[i, 1] - ends[i, 0])
        left = timed[line] - reference
        return left if forward[line] else left[::-1]

    for _ in range(20):  # each line leans on its neighbours, which may hold a rupture too: repeated until nothing moves
        previous = [r['by_neighbours'] for r in found.values()]
        for i, r in found.items():
            line = r['line']
            around = np.mean([corrected(m) for m in (line - 1, line + 1) if 0 <= m < n], axis=0)
            around = around if forward[line] else around[::-1]
            left, right = ((((timed[line] - ends[i, j] - around) / noise) ** 2).sum(axis=1) for j in (0, 1))
            cost = np.r_[0, np.cumsum(left)] + np.r_[np.cumsum(right[::-1])[::-1], 0]
            r['by_neighbours'] = int(positions[cost[positions].argmin()])
        if previous == [r['by_neighbours'] for r in found.values()]:
            break

    ruptures = {}
    for i, r in found.items():
        located = (abs(r['by_step'] - r['by_neighbours']) <= settings.window_points
                   and r['share'] >= settings.border_agreement)
        a, z = sorted((r['by_step'], r['by_neighbours']))
        moves = np.diff(timed[r['line']], axis=0)
        moves = np.linalg.norm(moves - np.median(moves, axis=0), axis=1)
        large = np.flatnonzero(moves >= max(settings.border_agreement * np.linalg.norm(r['difference']),
                                            settings.threshold * np.median(moves)))
        large = large[(large >= a - settings.window_points) & (large < z + settings.window_points)]
        empty = (int(min([a - 1, *large])), int(max([z, *(large + 1)])) + 1)  # the level may swing before it settles
        ruptures[i] = Rupture(r['line'], r['by_step'], r['by_neighbours'], r['share'], bool(located), empty)
    return ruptures


def _references_in_the_period(points: int, ends, ruptures: Dict[int, Rupture]):
    """Reference of each point of the lines of a period (lines, points, 6), in time order, and the points left empty."""
    u = (np.arange(points)[:, None] + 0.5) / points
    references = ends[:, :1] + u * (ends[:, 1:] - ends[:, :1])
    empty = np.zeros(references.shape[:2], bool)
    for i, rupture in ruptures.items():
        if rupture.located:
            middle = (rupture.by_step + rupture.by_neighbours) / 2
            references[i] = np.where((np.arange(points) < middle)[:, None], ends[i, 0], ends[i, 1])
            empty[i, slice(*rupture.empty)] = True
    return references, empty


def _join(lines, path: ScanPath, detection: JumpDetection, b: int, settings: JumpSettings):
    """Reference of each point (lines, points, 6), NaN where it has none, those of the zones, and the jumps."""
    zones, numbers = detection.zones, detection.zone_numbers
    points = lines.shape[1]
    means, border_points = _zone_means(lines, detection, b)
    levels = [_levels_around(lines, zones, a, z, settings.window_lines, b) for a, z in zip(numbers[:-1], numbers[1:])]
    main = max(numbers, key=lambda z: (zones == z).sum())
    joined = _joined(means, levels, numbers, main)

    references = np.full(lines.shape, np.nan)
    for z, vector in joined.items():
        references[zones == z] = vector

    in_time = np.argsort(path.order, axis=1)
    timed = np.take_along_axis(lines, in_time[..., None], axis=1)
    forward = path.order[:, 0] < path.order[:, -1]
    jumps = []
    for before, after, level in zip(numbers[:-1], numbers[1:], levels):
        period = detection.periods[before]
        # The ruptures are located with the mean of each zone, as in the study; the levels come from the joined references.
        first, ends = _levels_of_the_period(timed, forward, period, level, (means[before], means[after]),
                                            detection.line_noise, b, settings.threshold)
        ruptures = _locate_ruptures(timed, forward, first, ends, detection.line_noise, b, settings)
        _, ends = _levels_of_the_period(timed, forward, period, level, (joined[before], joined[after]),
                                        detection.line_noise, b, settings.threshold)
        inside, empty = _references_in_the_period(points, ends, ruptures)
        rows = slice(first, first + len(inside))
        back = np.argsort(in_time[rows], axis=1)
        inside = np.take_along_axis(inside, back[..., None], axis=1)
        empty = np.take_along_axis(empty, back, axis=1)
        unstable = zones[rows] == UNSTABLE
        references[rows][unstable] = inside[unstable]
        references[rows][empty] = np.nan
        jumps.append(Jump(before, after, level.before, level.after, tuple(ruptures.values()),
                          int((empty & (zones[rows] != IN_LINE_FLIP)).sum())))
    return references, joined, border_points, main, tuple(jumps)


def compensate_jumps(data: np.ndarray, rank: Optional[np.ndarray], border_width: int = DEFAULT_BORDER_WIDTH,
                     settings: JumpSettings = JumpSettings()) -> JumpCompensation:
    """
    The reference of each point of a scan (H, W, 6) whose primary field jumped.

    Args:
        rank: acquisition number of each node (H, W), NaN where nothing was measured; None when it is not known
        border_width: points read at each end of a line, the rings of the border reference

    Returns:
        A compensation without `references`, with its reason, when the single border reference is to be kept as it is.
    """
    path, reason = read_scan_path(rank)
    if path is None:
        return JumpCompensation(settings, reason)
    lines = path.lines(data)
    b = border_reference(data, border_width).width
    if np.isnan(lines).any() or not enough_points(*lines.shape[:2], b, settings):
        return JumpCompensation(settings, TOO_SMALL, path)

    detection = detect_jumps(lines, path.order, b, settings)
    zones = path.to_grid(detection.zones, OUTSIDE)
    if not detection.zone_numbers:
        return JumpCompensation(settings, NO_STABLE_ZONE, path, detection, b, zones=zones)
    if (detection.zones == 0).all():
        return JumpCompensation(settings, NO_JUMP, path, detection, b, zones=zones)

    references, joined, points, main, jumps = _join(lines, path, detection, b, settings)
    return JumpCompensation(
        settings, None, path, detection, b, references=path.to_grid(references, np.nan),
        empty=path.to_grid(np.isnan(references).any(axis=2), False), zones=zones,
        zone_references=joined, zone_points=points, main_zone=main, jumps=jumps,
    )
