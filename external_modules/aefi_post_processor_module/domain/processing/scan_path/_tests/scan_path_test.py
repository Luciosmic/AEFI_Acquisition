import numpy as np
import pytest

from ..scan_path import MISSING_POINTS, NOT_LINE_BY_LINE, NO_ACQUISITION_ORDER, REPEATED_NUMBERS, read_scan_path


def _serpentine(lines, points):
    """Acquisition rank of each point (points, lines): y is the fast axis, up then down."""
    j, i = np.mgrid[0:points, 0:lines]
    return (i * points + np.where(i % 2 == 0, j, points - 1 - j)).astype(float)


@pytest.mark.parametrize("turned", [lambda a: a, np.transpose, np.fliplr, np.flipud])
def test_the_lines_follow_the_time_whatever_the_axes_and_their_direction(turned):
    rank = turned(_serpentine(4, 3))

    path, reason = read_scan_path(rank)

    assert reason is None and path.order.shape == (4, 3)
    assert [sorted(line) for line in path.order.tolist()] == [[0, 1, 2], [3, 4, 5], [6, 7, 8], [9, 10, 11]]
    assert np.array_equal(path.lines(rank), path.order)
    assert np.array_equal(path.to_grid(path.lines(rank), np.nan), rank)


def test_the_fast_axis_is_said():
    assert read_scan_path(_serpentine(4, 3))[0].fast_axis == 'y'
    assert read_scan_path(_serpentine(4, 3).T)[0].fast_axis == 'x'


def test_ranks_that_do_not_start_at_zero_are_ranked_again():
    assert np.array_equal(read_scan_path(_serpentine(4, 3) * 2 + 100)[0].order, read_scan_path(_serpentine(4, 3))[0].order)


def test_empty_rows_around_the_measured_rectangle_are_left_out_and_come_back_filled():
    rank = np.full((6, 4), np.nan)
    rank[1:4] = _serpentine(4, 3)

    path, _ = read_scan_path(rank)
    back = path.to_grid(path.lines(rank), np.nan)

    assert path.order.shape == (4, 3) and np.array_equal(back, rank, equal_nan=True)


def test_a_scan_whose_time_order_cannot_be_read_line_by_line_says_why():
    holed, diagonal = _serpentine(4, 3), np.add.outer(np.arange(4) * 7 % 16, np.arange(4) * 5).astype(float)
    holed[1, 1] = np.nan
    twice = _serpentine(4, 3)
    twice[1, 1] = twice[0, 1]

    assert read_scan_path(None) == (None, NO_ACQUISITION_ORDER)
    assert read_scan_path(np.full((3, 3), np.nan)) == (None, MISSING_POINTS)
    assert read_scan_path(holed) == (None, MISSING_POINTS)
    assert read_scan_path(twice) == (None, REPEATED_NUMBERS)
    assert read_scan_path(np.random.default_rng(0).permutation(16).reshape(4, 4).astype(float)) == (None, NOT_LINE_BY_LINE)
    assert read_scan_path(diagonal)[0] is None
