import warnings

import numpy as np
import pytest

from ...border_reference.border_reference import DEFAULT_BORDER_WIDTH, border_pixels, border_reference


def _framed(rows, cols, width, border=1.0, inside=100.0):
    """A grid of six channels: channel c is worth border + c on its `width` outer rings, `inside` within."""
    data = np.full((rows, cols, 6), inside)
    frame = np.ones((rows, cols), bool)
    frame[width:rows - width, width:cols - width] = False
    data[frame] = border + np.arange(6)
    return data


def test_the_reference_is_the_mean_of_the_five_outer_rings_channel_by_channel():
    reference = border_reference(_framed(20, 30, 5))

    assert DEFAULT_BORDER_WIDTH == 5
    assert np.array_equal(reference.vector, np.arange(1.0, 7.0))
    assert reference.width == 5 and reference.points == 20 * 30 - 10 * 20


def test_it_is_a_mean_over_the_band_and_not_the_corner_value():
    data = _framed(20, 20, 5)
    data[0, 0, :] += 300.0  # 300 points in the band

    assert np.allclose(border_reference(data).vector, np.arange(1.0, 7.0) + 1.0)


def test_the_width_asked_for_is_the_width_used():
    data = _framed(20, 20, 2)

    assert np.array_equal(border_reference(data, 2).vector, np.arange(1.0, 7.0))
    assert border_reference(data, 2).width == 2
    assert border_reference(data, 3).vector[0] > 1.0  # the third ring is already inside


def test_missing_points_are_ignored():
    data = _framed(20, 20, 5)
    data[0, :7, :] = np.nan
    data[3, 4, 2] = np.nan  # one channel only

    reference = border_reference(data)

    assert np.array_equal(reference.vector, np.arange(1.0, 7.0))
    assert reference.points == 300 - 7


def test_the_rings_of_a_partial_scan_are_counted_on_the_measured_rectangle():
    """40 rows planned, 14 measured, the last one interrupted: the band closes on the measured rows, not on the empty ones."""
    data = np.full((40, 20, 6), np.nan)
    data[:14] = _framed(14, 20, 5)
    data[13, 8:] = np.nan

    reference = border_reference(data)

    assert np.array_equal(reference.vector, np.arange(1.0, 7.0))
    assert reference.width == 5 and reference.points == 14 * 20 - 4 * 10 - 12


@pytest.mark.parametrize("rows, cols, expected", [(11, 11, 5), (10, 30, 4), (7, 7, 3), (3, 3, 1), (2, 2, 1), (1, 9, 1)])
def test_a_grid_too_small_for_five_rings_bounds_the_width(rows, cols, expected):
    assert border_reference(np.ones((rows, cols, 6))).width == expected


def test_a_small_grid_keeps_its_inside_out_of_the_reference():
    assert np.array_equal(border_reference(_framed(7, 7, 3)).vector, np.arange(1.0, 7.0))


def test_a_scan_without_any_point_gives_an_unknown_reference_without_a_warning():
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        reference = border_reference(np.full((8, 8, 6), np.nan))

    assert np.all(np.isnan(reference.vector)) and (reference.width, reference.points) == (0, 0)


def test_a_width_below_one_is_refused():
    with pytest.raises(ValueError):
        border_reference(np.ones((8, 8, 6)), 0)


def test_the_border_pixels_are_the_measured_points_of_the_band():
    data = _framed(20, 20, 5)
    data[0, 0, :] = np.nan

    assert border_pixels(data).shape == (299, 6)
