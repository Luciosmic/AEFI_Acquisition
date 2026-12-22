import numpy as np
import pytest

from ..._tests.jumping_scan import LINES, NOISE, POINTS, PRIMARY, scan
from ...scan_path.scan_path import NO_ACQUISITION_ORDER
from ..line_compensator import LINES_TOO_SHORT, compensate_lines

DRIFT = np.array([4.0, 1.5, -6.0, 0.8, 9.0, -1.1]) * 1e-3  # V over the whole scan, in time
STEP = 0.5  # mm between two points


def _coordinates(points=POINTS, lines=LINES):
    return np.arange(lines) * STEP, np.arange(points) * STEP  # x along the columns (lines), y along the rows (points)


def _drifting(data, rank):
    """The scan whose level drifts linearly in time, with a different offset on each line."""
    offsets = np.random.default_rng(3).normal(size=(data.shape[1], 6)) * 2e-3
    return data + (rank / rank.max())[..., None] * DRIFT + offsets[None, :, :]


def _compensated(drifted, rank, **kwargs):
    return compensate_lines(drifted - PRIMARY, drifted, rank, *_coordinates(*drifted.shape[:2]), **kwargs)


@pytest.mark.parametrize("serpentine", [True, False])
def test_the_drift_of_each_line_is_removed_and_the_object_is_kept(serpentine):
    data, rank = scan(serpentine=serpentine)
    truth = data - PRIMARY  # the object, its ends at zero

    compensation = _compensated(_drifting(data, rank), rank)

    left = compensation.compensated - truth
    assert compensation.applied and compensation.reason is None and compensation.line_compensated.all()
    assert np.abs(left).max() < 5 * NOISE < 0.01 * np.abs(_drifting(data, rank) - data).max()
    assert np.ptp(compensation.compensated[..., 0]) == pytest.approx(np.ptp(truth[..., 0]), rel=0.01)


def test_each_line_says_where_it_lies_its_travel_its_points_and_its_two_ends():
    data, rank = scan()
    drifted = _drifting(data, rank)

    compensation = _compensated(drifted, rank)

    assert compensation.path.fast_axis == 'y'
    assert np.array_equal(compensation.line_coordinate, np.arange(LINES) * STEP)
    assert np.array_equal(compensation.direction, np.where(np.arange(LINES) % 2, -1, 1))  # serpentine
    assert np.array_equal(compensation.first_point, np.arange(LINES) * POINTS)
    assert np.array_equal(compensation.last_point, np.arange(LINES) * POINTS + POINTS - 1)
    line = 1  # travelled toward decreasing y: its start is at the bottom of the column
    start, stop = drifted[-3:, line], drifted[:3, line]
    assert np.allclose(compensation.start_primary_field[line], start.mean(0)[0::2] + 1j * start.mean(0)[1::2])
    assert np.allclose(compensation.end_primary_field[line], stop.mean(0)[0::2] + 1j * stop.mean(0)[1::2])
    removed = (start - PRIMARY).mean(0)
    assert np.allclose(compensation.start_baseline[line], removed[0::2] + 1j * removed[1::2])
    assert compensation.start_coordinate[line] == pytest.approx((POINTS - 2) * STEP)
    assert np.array_equal(compensation.start_valid_points, np.full(LINES, 3))


def test_empty_points_are_left_out_of_an_end_and_a_line_without_one_end_is_left_as_it_is():
    data, rank = scan()
    drifted = _drifting(data, rank)
    drifted[0, 4] = np.nan  # line 4 goes up: its start loses one point of three
    drifted[:3, 6] = np.nan  # line 6 goes up too: its start loses all of them

    compensation = _compensated(drifted, rank)
    out = compensation.compensated

    assert compensation.start_valid_points[4] == 2 and compensation.line_compensated[4]
    assert np.allclose(out[1:3, 4].mean(0), 0, atol=3 * NOISE)
    assert compensation.start_valid_points[6] == 0 and not compensation.line_compensated[6]
    assert list(compensation.uncompensated_lines) == [6]
    assert np.array_equal(out[:, 6], (drifted - PRIMARY)[:, 6], equal_nan=True)
    assert np.isnan(compensation.start_baseline[6]).all() and np.isnan(out[0, 4]).all()


def test_without_the_order_of_the_points_nothing_is_compensated():
    data, _ = scan()

    compensation = compensate_lines(data, data, None, *_coordinates())

    assert not compensation.applied and compensation.reason == NO_ACQUISITION_ORDER


def test_lines_shorter_than_their_two_ends_are_not_compensated():
    data, rank = scan(points=5)

    compensation = compensate_lines(data, data, rank, *_coordinates(points=5), end_points=3)

    assert not compensation.applied and compensation.reason == LINES_TOO_SHORT


def test_the_padding_of_the_grid_around_the_scan_stays_empty():
    data, rank = scan()
    padded, padded_rank = np.full((54, 64, 6), np.nan), np.full((54, 64), np.nan)
    padded[2:52, 2:62], padded_rank[2:52, 2:62] = _drifting(data, rank), rank

    compensation = compensate_lines(padded - PRIMARY, padded, padded_rank, np.arange(64) * STEP, np.arange(54) * STEP)

    assert np.isnan(compensation.compensated[:2]).all() and np.isnan(compensation.compensated[:, 62:]).all()
    assert np.abs(compensation.compensated[2:52, 2:62] - (data - PRIMARY)).max() < 5 * NOISE
