import numpy as np
import pytest

from ..._tests.jumping_scan import JUMP, LINES, NOISE, POINTS, scan, with_jump
from ...scan_path.scan_path import read_scan_path
from ..jump_detector import IN_LINE_FLIP, UNSTABLE, JumpSettings, detect_jumps, enough_points


def _detect(data, rank):
    path, _ = read_scan_path(rank)
    return detect_jumps(path.lines(data), path.order, 5)


def test_the_settings_are_those_of_the_study():
    assert JumpSettings() == JumpSettings(window_lines=5, threshold=5.0, border_agreement=0.5, window_points=8,
                                          rupture_window=4, max_rupture_fraction=0.01)


@pytest.mark.parametrize("serpentine", [True, False])
@pytest.mark.parametrize("first_point", [30 * POINTS, 30 * POINTS + 25, 13 * POINTS + 10])  # between lines, inside one
def test_a_jump_is_found_where_it_happened(serpentine, first_point):
    data, rank = scan(serpentine=serpentine)

    found = _detect(with_jump(data, rank, first_point), rank)

    (period,) = found.periods
    assert period.last_before < first_point <= period.first_after and period.first_after - period.last_before <= POINTS
    assert found.zone_numbers == (0, 1) and period.score > 5


def test_a_scan_without_jump_is_one_stable_zone():
    found = _detect(*scan())

    assert found.periods == () and found.flips == () and (found.zones == 0).all()
    assert found.cut_scores.max() < 5 and found.cut_scores.shape == (len(found.cut_times), 6)
    assert np.all(found.border_noise > 0) and np.all(found.line_noise < 3 * NOISE)


def test_a_change_on_one_border_only_is_not_a_jump():
    data, rank = scan(seed=1)  # white noise alone passes the threshold on 1 scan in 200, seed 0 is that one here
    data[:10, 30:] += JUMP

    assert _detect(data, rank).periods == ()


def test_a_flip_inside_a_line_is_missed_by_the_border_and_found_point_by_point():
    data, rank = scan()
    data[(rank >= 20 * POINTS + 12) & (rank < 20 * POINTS + 35), 1] += 0.4e-3

    found = _detect(data, rank)

    (flip,) = found.flips
    assert found.periods == () and flip.axis == 'x' and np.isclose(abs(flip.step), 0.4e-3, atol=1e-4)
    assert abs(flip.first - 1012) <= 1 and abs(flip.last - 1034) <= 1
    assert (found.zones == IN_LINE_FLIP).sum() == flip.blind_points == flip.last - flip.first + 1


def test_an_object_that_varies_sharply_in_quadrature_stops_the_search_inside_the_lines():
    data, rank = scan()
    data[15:35, 10:50, 1] += 3e-3

    found = _detect(data, rank)

    assert found.in_line_search is False and found.flips == () and (found.zones == 0).all()


def test_a_level_that_never_settles_again_leaves_the_end_of_the_scan_unstable():
    data, rank = scan()

    found = _detect(with_jump(data, rank, (LINES - 7) * POINTS + 20), rank)
    data = with_jump(with_jump(data, rank, 40 * POINTS + 20), rank, 43 * POINTS + 20)

    assert len(found.periods) == 1
    assert len(_detect(data, rank).periods) == 1 and (_detect(data, rank).zones == UNSTABLE).sum() > 2 * POINTS


def test_a_scan_without_noise_signals_nothing():
    data, rank = scan()
    data[:] = data[0, 0]
    data[..., 1] = 0.0

    assert _detect(data, rank).periods == ()


@pytest.mark.parametrize("lines, points, enough", [(20, 50, False), (21, 50, True), (60, 10, False), (60, 11, True)])
def test_a_jump_needs_enough_lines_to_stand_out(lines, points, enough):
    assert enough_points(lines, points, 5, JumpSettings()) is enough
