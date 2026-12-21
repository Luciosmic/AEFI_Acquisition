import numpy as np
import pytest

from ..._tests.jumping_scan import JUMP, LINES, POINTS, scan, with_jump
from ...phase_calibrator.phase_calibrator import PrimaryFieldPhaseCalibrator
from ...scan_path.scan_path import MISSING_POINTS, NO_ACQUISITION_ORDER
from ..jump_compensator import NO_JUMP, TOO_SMALL, compensate_jumps


def _corrected(data, compensation):
    calibrated, turned = PrimaryFieldPhaseCalibrator.calibrate_point_by_point(data, compensation.references)
    return calibrated - turned


def _true_map(data):
    """The map of the scan before any jump, set on its single border reference."""
    band = np.ones(data.shape[:2], bool)
    band[5:-5, 5:-5] = False
    references = np.broadcast_to(data[band].mean(axis=0), data.shape)
    calibrated, turned = PrimaryFieldPhaseCalibrator.calibrate_point_by_point(data, references)
    return calibrated - turned


@pytest.mark.parametrize("serpentine", [True, False])
@pytest.mark.parametrize("first_point", [30 * POINTS, 30 * POINTS + 25])
def test_a_known_jump_is_removed_and_few_points_stay_empty(serpentine, first_point):
    data, rank = scan(serpentine=serpentine)

    compensation = compensate_jumps(with_jump(data, rank, first_point), rank)

    (jump,) = compensation.jumps
    left = _corrected(with_jump(data, rank, first_point), compensation) - _true_map(data)
    assert np.allclose(jump.after - jump.before, JUMP, atol=0.05e-3)
    assert compensation.empty.sum() == jump.empty_points <= 4
    assert np.array_equal(compensation.empty, np.isnan(left).any(axis=2))
    assert np.nanmax(np.abs(left)) < 0.2e-3 < 0.01 * np.linalg.norm(JUMP) * 2


def test_the_zones_are_joined_by_the_jump_read_and_the_longest_one_keeps_its_own_mean():
    data, rank = scan()

    compensation = compensate_jumps(with_jump(data, rank, 40 * POINTS + 25), rank)

    (jump,), references = compensation.jumps, compensation.zone_references
    assert compensation.main_zone == 0 and compensation.reason is None and compensation.applied
    assert np.allclose(references[1] - references[0], jump.after - jump.before, atol=1e-15)
    zone = compensation.zones == 0
    assert np.array_equal(compensation.references[zone], np.broadcast_to(references[0], (zone.sum(), 6)))


def test_close_ruptures_are_followed_from_turn_to_turn():
    data, rank = scan()
    ruptures = [30 * POINTS + 25, 31 * POINTS + 20, 33 * POINTS + 30]
    jumping = data
    for k, first_point in enumerate(ruptures):
        jumping = with_jump(jumping, rank, first_point, JUMP * (-1) ** k)

    compensation = compensate_jumps(jumping, rank)

    (jump,) = compensation.jumps
    assert [r.located for r in jump.ruptures] == [True] * 3
    assert np.allclose([r.line * POINTS + r.by_step for r in jump.ruptures], ruptures, atol=1)
    assert jump.empty_points <= 12 and np.nanmax(np.abs(_corrected(jumping, compensation) - _true_map(data))) < 0.2e-3


@pytest.mark.parametrize("turned", [lambda a: a.swapaxes(0, 1), lambda a: a[:, ::-1], lambda a: a[::-1]])
def test_the_references_do_not_depend_on_the_direction_of_the_scan(turned):
    data, rank = scan()
    data = with_jump(data, rank, 1520)

    straight, other = compensate_jumps(data, rank), compensate_jumps(turned(data), turned(rank))

    assert np.allclose(turned(straight.references), other.references, atol=1e-12, equal_nan=True)


def test_the_points_of_a_flip_inside_a_line_have_no_reference():
    data, rank = scan()
    inside = (rank >= 20 * POINTS + 12) & (rank < 20 * POINTS + 35)
    data[inside, 1] += 0.4e-3

    compensation = compensate_jumps(data, rank)

    assert compensation.jumps == () and compensation.applied
    assert compensation.empty[inside].sum() >= 21 and compensation.empty.sum() <= 25


def test_an_unstable_end_of_scan_is_left_empty():
    data, rank = scan()
    data = with_jump(data, rank, (LINES - 5) * POINTS + 10)
    data = with_jump(data, rank, (LINES - 7) * POINTS + 30)

    compensation = compensate_jumps(data, rank)

    assert compensation.jumps == () and compensation.empty[:, -5:].all() and not compensation.empty[:, :50].any()


def test_without_a_jump_or_a_readable_order_no_reference_is_given_and_the_reason_is_said():
    data, rank = scan()
    holed, holed_rank = data.copy(), rank.copy()
    holed[20, 20], holed_rank[20, 20] = np.nan, np.nan
    small, small_rank = scan(lines=20)

    for compensation, reason in (
        (compensate_jumps(data, rank), NO_JUMP), (compensate_jumps(data, None), NO_ACQUISITION_ORDER),
        (compensate_jumps(holed, holed_rank), MISSING_POINTS), (compensate_jumps(small, small_rank), TOO_SMALL),
    ):
        assert compensation.reason == reason and not compensation.applied and compensation.references is None
