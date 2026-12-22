import dataclasses

import pytest

from ...processing_steps.processing_steps import (
    STEP_NAMES,
    ProcessingParameters,
    step_index,
)


def test_steps_are_the_six_closed_names_in_processing_order():
    assert STEP_NAMES == ('preprocessed', 'phase_calibrated', 'amplitude_subtracted', 'line_compensated',
                          'rotated_frame', 'interpolated')


def test_step_index_follows_the_order_and_refuses_an_unknown_name():
    assert [step_index(name) for name in STEP_NAMES] == [0, 1, 2, 3, 4, 5]
    with pytest.raises(ValueError):
        step_index('denoised')


def test_default_parameters_are_those_of_the_pipeline():
    params = ProcessingParameters()

    assert (params.border_width, params.interpolation_method, params.target_grid_size) == (5, 'cubic', None)
    assert params.rotation_angles is None and params.compensate_jumps is True
    assert params.compensate_lines is True and params.line_end_points == 3
    assert not hasattr(params, 'reference_point')  # the reference is the border, no pixel to choose


def test_parameters_are_frozen():
    params = ProcessingParameters(rotation_angles=(0.0, 0.0, 45.0))

    with pytest.raises(dataclasses.FrozenInstanceError):
        params.border_width = 2  # type: ignore[misc]
