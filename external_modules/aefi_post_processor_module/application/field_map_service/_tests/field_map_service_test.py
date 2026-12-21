import json

import numpy as np
import pytest

from ....infrastructure.hdf5_step_reader.fake.fake_hdf5_step_reader import FakeHdf5StepReader
from ..dtos.jump_compensation_dto import JumpCompensationDTO
from ..dtos.load_step_dto import LoadStepDTO
from ..dtos.primary_field_reference_dto import PrimaryFieldReferenceDTO
from ..dtos.steps_request_dto import StepsRequestDTO
from ..field_map_service import FieldMapService

FILE = "/export/a/a.h5"
DATA = np.arange(2 * 2 * 6, dtype=float).reshape(2, 2, 6)
CHANNELS = ['voltage_x_in_phase', 'voltage_x_quadrature', 'voltage_y_in_phase',
            'voltage_y_quadrature', 'voltage_z_in_phase', 'voltage_z_quadrature']


@pytest.fixture
def reader():
    reader = FakeHdf5StepReader()
    for name in ("interpolated", "preprocessed", "phase_calibrated"):  # not in processing order
        reader.add_step(FILE, name, DATA, {'channel_names': json.dumps(CHANNELS), 'extent': np.array([0.0, 2.0, 1.0, 3.0])})
    return reader


def test_steps_are_listed_in_processing_order(reader):
    assert FieldMapService(reader).list_steps(StepsRequestDTO(FILE)) == ("preprocessed", "phase_calibrated", "interpolated")


def test_an_acquisition_without_steps_lists_none(reader):
    assert FieldMapService(reader).list_steps(StepsRequestDTO("/export/b/b.h5")) == ()


def test_a_step_gives_one_grid_per_channel_and_its_extent(reader):
    field_map = FieldMapService(reader).load_step(LoadStepDTO(FILE, "preprocessed"))

    assert list(field_map.grids) == CHANNELS
    assert np.array_equal(field_map.grids['voltage_z_quadrature'], DATA[:, :, 5])
    assert field_map.extent == (0.0, 2.0, 1.0, 3.0) and field_map.step_name == "preprocessed"


def test_missing_channel_names_fall_back_to_the_six_voltage_channels():
    reader = FakeHdf5StepReader()
    reader.add_step(FILE, "preprocessed", DATA, {})

    field_map = FieldMapService(reader).load_step(LoadStepDTO(FILE, "preprocessed"))

    assert list(field_map.grids) == CHANNELS and field_map.extent == (0.0, 1.0, 0.0, 1.0)


def test_channel_names_that_do_not_match_the_data_fall_back_too():
    reader = FakeHdf5StepReader()
    reader.add_step(FILE, "preprocessed", DATA, {'channel_names': json.dumps(['only_one'])})

    assert list(FieldMapService(reader).load_step(LoadStepDTO(FILE, "preprocessed")).grids) == CHANNELS


def _reader_calibrated_with(**phase_metadata):
    reader = FakeHdf5StepReader()
    for name in ("preprocessed", "amplitude_subtracted", "rotated_frame"):
        reader.add_step(FILE, name, DATA, {})
    reader.add_step(FILE, "phase_calibrated", DATA, phase_metadata)
    return reader


@pytest.mark.parametrize("step", ["phase_calibrated", "amplitude_subtracted", "rotated_frame"])
def test_every_step_after_the_calibration_says_it_was_set_on_the_border(step):
    reader = _reader_calibrated_with(
        reference_method='border', border_width=np.int64(4),
        phase_angle_sources=json.dumps({'x': 'own', 'y': 'mean_of_strong_axes', 'z': 'own'}))

    reference = FieldMapService(reader).load_step(LoadStepDTO(FILE, step)).primary_field_reference

    assert reference == PrimaryFieldReferenceDTO(method='border', border_width=4, axes_with_mean_angle=('y',))


@pytest.mark.parametrize("step", ["phase_calibrated", "amplitude_subtracted", "rotated_frame"])
def test_an_older_file_says_the_pixel_it_was_set_on(step):
    reader = _reader_calibrated_with(
        reference_point=np.array([0, 0]), phase_angles=json.dumps({'x': 0.1, 'y': 0.2, 'z': 0.3, 'reference_used': [2, 1]}))

    reference = FieldMapService(reader).load_step(LoadStepDTO(FILE, step)).primary_field_reference

    assert reference == PrimaryFieldReferenceDTO(method='pixel', pixel=(2, 1))


def test_the_pixel_asked_for_is_said_when_the_one_used_is_not_stored():
    reader = _reader_calibrated_with(reference_point="[0, 0]")

    reference = FieldMapService(reader).load_step(LoadStepDTO(FILE, "phase_calibrated")).primary_field_reference

    assert reference == PrimaryFieldReferenceDTO(method='pixel', pixel=(0, 0))


def test_no_reference_is_said_before_the_calibration_or_when_the_file_does_not_tell(reader):
    before = _reader_calibrated_with(reference_method='border', border_width=5)

    assert FieldMapService(before).load_step(LoadStepDTO(FILE, "preprocessed")).primary_field_reference is None
    assert FieldMapService(reader).load_step(LoadStepDTO(FILE, "phase_calibrated")).primary_field_reference is None
    assert FieldMapService(_only_interpolated()).load_step(LoadStepDTO(FILE, "interpolated")).primary_field_reference is None


def test_every_step_after_the_calibration_says_what_was_done_about_the_jumps():
    reader = _reader_calibrated_with(reference_method='border_by_zone', border_width=5)
    reader.add_step(FILE, "interpolated", DATA, {'filled_points': np.int64(7)})
    service = FieldMapService(reader)
    assert service.load_step(LoadStepDTO(FILE, "rotated_frame")).jump_compensation is None  # an older file

    reader.set_jump_compensation(FILE, {'applied': np.True_, 'reason': '', 'compensated_jumps': np.int64(1), 'empty_points': np.int64(3)})

    assert service.load_step(LoadStepDTO(FILE, "rotated_frame")).jump_compensation == JumpCompensationDTO(True, '', 1, 3)
    assert service.load_step(LoadStepDTO(FILE, "interpolated")).jump_compensation == JumpCompensationDTO(True, '', 1, 3, 7)
    assert service.load_step(LoadStepDTO(FILE, "preprocessed")).jump_compensation is None
    assert service.load_step(LoadStepDTO(FILE, "rotated_frame")).primary_field_reference.method == 'border_by_zone'


def _only_interpolated():
    reader = FakeHdf5StepReader()
    reader.add_step(FILE, "interpolated", DATA, {})
    return reader


def test_a_step_never_stored_is_refused(reader):
    with pytest.raises(KeyError):
        FieldMapService(reader).load_step(LoadStepDTO(FILE, "rotated_frame"))
