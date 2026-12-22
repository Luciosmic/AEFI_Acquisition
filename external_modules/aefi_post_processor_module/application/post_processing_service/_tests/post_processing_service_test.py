import json

import numpy as np
import pytest

from ....domain.processing._tests.jumping_scan import JUMP, LINES, NOISE, POINTS, PRIMARY, scan, with_jump
from ....domain.processing._tests.synthetic_scan_generator import SyntheticScanGenerator
from ....domain.processing.frame_rotator.frame_rotator import SensorToEFSourcesFrameRotator
from ....domain.processing.processing_steps.processing_steps import LINE_COMPENSATED, STEP_NAMES, ProcessingParameters
from ....domain.processing.planned_scan_grid.planned_scan_grid import PlannedAxis, PlannedScanGrid
from ....infrastructure.acquisition_parameters_scan_plan_reader.fake.fake_acquisition_parameters_scan_plan_reader import (
    FakeAcquisitionParametersScanPlanReader,
)
from ....infrastructure.acquisition_provenance_reader.fake.fake_acquisition_provenance_reader import (
    FakeAcquisitionProvenanceReader,
)
from ....infrastructure.csv_scan_reader.fake.fake_csv_scan_reader import FakeCsvScanReader
from ....infrastructure.hdf5_step_writer.fake.fake_hdf5_step_writer import FakeHdf5StepWriter
from ..dtos.acquisition_provenance_dto import AcquisitionProvenanceDTO
from ..dtos.process_scan_dto import ProcessScanDTO
from ..dtos.scan_samples_dto import ScanSamplesDTO
from ..post_processing_service import PostProcessingService

CSV = "/scans/a/a_aefi.csv"
STORE = "/scans/a/a.h5"


def _samples():
    generator = SyntheticScanGenerator(grid_size=12, scan_range=10.0)
    data = generator.add_phase_offset(generator.generate_base_signal(), (0.3, -0.2, 0.5))
    channels = ('voltage_x_in_phase', 'voltage_x_quadrature', 'voltage_y_in_phase',
                'voltage_y_quadrature', 'voltage_z_in_phase', 'voltage_z_quadrature')
    return ScanSamplesDTO(
        x=generator.X.ravel(), y=generator.Y.ravel(), values=data.reshape(-1, 6), channel_names=channels
    )


@pytest.fixture
def parts():
    reader, writer = FakeCsvScanReader(), FakeHdf5StepWriter()
    reader.add_file(CSV, _samples())
    return PostProcessingService(reader, writer), writer


def test_a_scan_with_angles_gives_the_five_steps_in_order(parts):
    service, writer = parts
    request = ProcessScanDTO(CSV, STORE, ProcessingParameters(rotation_angles=(0.0, 0.0, 45.0)))

    summary = service.process_scan(request)

    assert summary.steps_completed == ('load_csv', 'preprocess', 'phase_calibration', 'amplitude_subtraction',
                                       'frame_rotation', 'interpolation')
    # the points are not numbered: the lines of scan are not compensated
    assert [e.split(' @ ')[0] for e in summary.processing_history] == [s for s in STEP_NAMES if s != LINE_COMPENSATED]
    assert summary.success is True and summary.errors == () and summary.output_file == STORE
    assert writer.source.csv_path == CSV


def test_each_step_is_stored_with_the_shape_its_calculation_gives(parts):
    service, writer = parts

    service.process_scan(ProcessScanDTO(CSV, STORE, ProcessingParameters(rotation_angles=(10.0, 0.0, 0.0))))

    assert writer.load_step('preprocessed')[0].shape == (12, 12, 6)
    assert writer.load_step('rotated_frame')[0].shape == (12, 12, 6)
    assert writer.load_step('interpolated')[0].shape[:2] == (200, 200)
    assert np.allclose(writer.load_step('preprocessed')[1]['extent'][:2], [-5.4545, 5.4545], atol=1e-3)


def _scan_with_a_weak_y():
    """20 x 20 points: x at 1 V and 10 deg, y at 50 mV and 40 deg, z at -0.9 V and 20 deg (I negative)."""
    x, y = np.meshgrid(np.arange(20.0), np.arange(20.0))
    voltages = [v for modulus, degrees in ((1.0, 10.0), (0.05, 40.0), (-0.9, 20.0))
                for v in (modulus * np.cos(np.deg2rad(degrees)), modulus * np.sin(np.deg2rad(degrees)))]
    return ScanSamplesDTO(x=x.ravel(), y=y.ravel(), values=np.tile(voltages, (400, 1)),
                          channel_names=_samples().channel_names)


def test_the_steps_say_the_reference_the_angles_and_the_vector_that_served():
    reader, writer = FakeCsvScanReader(), FakeHdf5StepWriter()
    reader.add_file(CSV, _scan_with_a_weak_y())

    PostProcessingService(reader, writer).process_scan(ProcessScanDTO(CSV, STORE))

    _, phase = writer.load_step('phase_calibrated')
    assert (phase['reference_method'], phase['border_width'], phase['border_points']) == ('border', 5, 300)
    assert {k: round(np.rad2deg(v), 6) for k, v in phase['phase_angles'].items()} == {'x': 10.0, 'y': 15.0, 'z': 20.0}
    assert phase['phase_angle_sources'] == {'x': 'own', 'y': 'mean_of_strong_axes', 'z': 'own'}
    subtracted, amplitude = writer.load_step('amplitude_subtracted')
    left = 0.05 * np.sin(np.deg2rad(25.0))
    assert np.allclose(amplitude['mean_amplitudes'], [1.0, 0.0, 0.05 * np.cos(np.deg2rad(25.0)), left, -0.9, 0.0])
    assert (amplitude['reference_method'], amplitude['border_width']) == ('border', 5)
    assert np.allclose(subtracted, 0.0)


def test_the_border_width_asked_for_is_the_one_used():
    reader, writer = FakeCsvScanReader(), FakeHdf5StepWriter()
    reader.add_file(CSV, _scan_with_a_weak_y())

    PostProcessingService(reader, writer).process_scan(ProcessScanDTO(CSV, STORE, ProcessingParameters(border_width=2)))

    assert writer.load_step('phase_calibrated')[1]['border_width'] == 2
    assert writer.load_step('phase_calibrated')[1]['border_points'] == 400 - 16 * 16


def test_without_angles_no_rotated_frame_is_stored_and_the_other_steps_still_are(parts):
    service, writer = parts

    summary = service.process_scan(ProcessScanDTO(CSV, STORE))

    assert 'frame_rotation' not in summary.steps_completed
    with pytest.raises(KeyError):
        writer.load_step('rotated_frame')
    assert writer.load_step('interpolated')[0].shape[:2] == (200, 200)


def test_interpolation_can_be_skipped(parts):
    service, writer = parts

    summary = service.process_scan(ProcessScanDTO(CSV, STORE, skip_interpolation=True))

    assert 'interpolation' not in summary.steps_completed
    with pytest.raises(KeyError):
        writer.load_step('interpolated')


def test_a_missing_scan_file_stops_before_anything_is_stored(parts):
    service, writer = parts

    with pytest.raises(FileNotFoundError):
        service.process_scan(ProcessScanDTO("/scans/absent.csv", STORE))

    assert writer.processing_history() == []


def test_a_failure_names_the_step_it_happened_in_without_changing_the_exception(parts):
    service, _writer = parts

    with pytest.raises(FileNotFoundError) as failure:
        service.process_scan(ProcessScanDTO("/scans/absent.csv", STORE))

    assert failure.value.processing_step == "load_csv"


def _rectangular_samples():
    """A complete scan of 6 columns (x from 0 to 10) and 3 rows (y from 0 to 4), every channel at 1."""
    xs, ys = np.linspace(0.0, 10.0, 6), np.linspace(0.0, 4.0, 3)
    x, y = np.meshgrid(xs, ys)
    channels = ('voltage_x_in_phase', 'voltage_x_quadrature', 'voltage_y_in_phase',
                'voltage_y_quadrature', 'voltage_z_in_phase', 'voltage_z_quadrature')
    return ScanSamplesDTO(x=x.ravel(), y=y.ravel(), values=np.ones((18, 6)), channel_names=channels)


def _service_with_plan(plan):
    reader, writer, plans = FakeCsvScanReader(), FakeHdf5StepWriter(), FakeAcquisitionParametersScanPlanReader()
    reader.add_file(CSV, _rectangular_samples())
    if plan is not None:
        plans.add_plan(CSV, plan)
    return PostProcessingService(reader, writer, plans), writer


def test_a_rectangular_scan_described_by_its_acquisition_keeps_its_shape_and_extent():
    plan = PlannedScanGrid(x=PlannedAxis(0.0, 10.0, 6), y=PlannedAxis(0.0, 4.0, 3))
    service, writer = _service_with_plan(plan)

    service.process_scan(ProcessScanDTO(CSV, STORE, skip_interpolation=True))

    grid, metadata = writer.load_step('preprocessed')
    assert grid.shape == (3, 6, 6) and not np.isnan(grid).any()
    assert metadata['extent'] == [-1.0, 11.0, -1.0, 5.0]
    assert metadata['grid_origin'] == 'planned'


def test_a_scan_without_description_keeps_the_square_grid():
    service, writer = _service_with_plan(None)

    service.process_scan(ProcessScanDTO(CSV, STORE, skip_interpolation=True))

    grid, metadata = writer.load_step('preprocessed')
    assert grid.shape == (6, 6, 6) and np.isnan(grid[3:, :, :]).all()
    assert 'grid_origin' not in metadata


# -- les angles que l'acquisition a appliqués passent avant les angles demandés ----------------------------------

APPLIED = (34.9, 45.7, -5.3)
IDEAL = (35.3, 45.0, 0.0)


def _steps(request, caplog=None):
    reader, writer = FakeCsvScanReader(), FakeHdf5StepWriter()
    reader.add_file(CSV, _samples())
    summary = PostProcessingService(reader, writer).process_scan(request)
    return writer, summary


def test_the_angles_the_acquisition_applied_replace_the_requested_ones():
    applied, _ = _steps(ProcessScanDTO(CSV, STORE, ProcessingParameters(rotation_angles=IDEAL), applied_rotation_angles=APPLIED))
    direct, _ = _steps(ProcessScanDTO(CSV, STORE, ProcessingParameters(rotation_angles=APPLIED)))
    ideal, _ = _steps(ProcessScanDTO(CSV, STORE, ProcessingParameters(rotation_angles=IDEAL)))

    assert applied.load_step('rotated_frame')[1]['rotation_angles'] == APPLIED
    assert applied.load_step('interpolated')[1]['rotation_angles'] == APPLIED
    for name in ('rotated_frame', 'interpolated'):
        assert np.array_equal(applied.load_step(name)[0], direct.load_step(name)[0], equal_nan=True)
    assert not np.array_equal(applied.load_step('rotated_frame')[0], ideal.load_step('rotated_frame')[0], equal_nan=True)


def test_without_applied_angles_the_requested_ones_are_used_as_before():
    plain, _ = _steps(ProcessScanDTO(CSV, STORE, ProcessingParameters(rotation_angles=IDEAL)))
    none, _ = _steps(ProcessScanDTO(CSV, STORE, ProcessingParameters(rotation_angles=IDEAL), applied_rotation_angles=None))

    assert plain.load_step('rotated_frame')[1]['rotation_angles'] == IDEAL
    assert np.array_equal(plain.load_step('rotated_frame')[0], none.load_step('rotated_frame')[0], equal_nan=True)


def test_applied_angles_rotate_the_frame_even_when_none_were_requested():
    writer, summary = _steps(ProcessScanDTO(CSV, STORE, applied_rotation_angles=APPLIED))

    assert 'frame_rotation' in summary.steps_completed
    assert writer.load_step('rotated_frame')[1]['rotation_angles'] == APPLIED


def test_the_journal_says_where_the_angles_come_from(caplog):
    import logging

    with caplog.at_level(logging.INFO):
        _steps(ProcessScanDTO(CSV, STORE, ProcessingParameters(rotation_angles=IDEAL), applied_rotation_angles=APPLIED))
        _steps(ProcessScanDTO(CSV, STORE, ProcessingParameters(rotation_angles=IDEAL)))
        _steps(ProcessScanDTO(CSV, STORE))

    sources = [r.getMessage() for r in caplog.records if r.getMessage().startswith("pipeline.rotation_source")]
    assert [s.split(" source=")[1].split(" ")[0] for s in sources] == ["acquisition_parameters", "request", "none"]
    assert "angles_deg=(34.9, 45.7, -5.3)" in sources[0]


# -- les sauts du champ primaire pendant le scan : compensés par raccord au bord -----------------------------------

STEPS_AFTER_CALIBRATION = ('phase_calibrated', 'amplitude_subtracted', 'rotated_frame', 'interpolated')
FIRST_POINT = 30 * POINTS + 20  # the jump falls inside line 30


def _process_grid(data, rank, **parameters):
    """The stored steps of a grid (H, W, 6); without `rank`, the file does not number its points. The lines of scan are
    not compensated unless asked: the jump tests see the jumps alone."""
    parameters.setdefault('compensate_lines', False)
    rows, columns = np.mgrid[0:data.shape[0], 0:data.shape[1]]
    reader, writer = FakeCsvScanReader(), FakeHdf5StepWriter()
    reader.add_file(CSV, ScanSamplesDTO(
        x=columns.ravel() * 2.0, y=rows.ravel() * 2.0, values=data.reshape(-1, 6),
        channel_names=_samples().channel_names, acquisition_order=None if rank is None else rank.ravel()))
    PostProcessingService(reader, writer).process_scan(
        ProcessScanDTO(CSV, STORE, ProcessingParameters(rotation_angles=IDEAL, **parameters)))
    return writer


def _stored(writer):
    return [entry.split(' @ ')[0] for entry in writer.processing_history()]


def _same_steps(one, other):
    return _stored(one) == _stored(other) and all(
        np.array_equal(one.load_step(name)[0], other.load_step(name)[0], equal_nan=True)
        and str(one.load_step(name)[1]) == str(other.load_step(name)[1])
        for name in _stored(one))


@pytest.mark.parametrize("case, reason", [
    ("without a jump", "no_jump"), ("too few lines", "too_small"), ("one point missing", "missing_points"),
    ("points not numbered", "no_acquisition_order")])
def test_without_a_jump_to_compensate_the_steps_are_those_of_the_single_border_reference(case, reason):
    data, rank = scan(lines=18 if case == "too few lines" else LINES, seed=1)
    if case == "one point missing":
        data[3, 4], rank[3, 4] = np.nan, np.nan
    rank = None if case == "points not numbered" else rank

    compensated, single = _process_grid(data, rank), _process_grid(data, rank, compensate_jumps=False)

    assert _same_steps(compensated, single)
    assert compensated.load_step('phase_calibrated')[1]['reference_method'] == 'border'
    assert (compensated.jump_compensation['applied'], compensated.jump_compensation['reason']) == (False, reason)
    assert compensated.filled_points == {}


def test_a_jump_added_to_a_scan_is_compensated_in_the_phase_and_in_the_subtraction():
    data, rank = scan(seed=1)
    jumped = with_jump(data, rank, FIRST_POINT)
    truth, corrected = _process_grid(data, rank), _process_grid(jumped, rank)
    single = _process_grid(jumped, rank, compensate_jumps=False)

    measured = ~np.isnan(truth.load_step('preprocessed')[0]).any(axis=2)  # the square grid has 10 lines more than the scan
    for name in ('amplitude_subtracted', 'rotated_frame'):
        wanted, left = truth.load_step(name)[0], corrected.load_step(name)[0]
        empty = np.isnan(left).any(axis=2) & measured
        assert 0 < empty.sum() < 20 and np.array_equal(np.isnan(left).any(axis=2), np.isnan(left).all(axis=2))
        worst = np.abs(left - wanted)[measured & ~empty].max()
        assert worst < 3 * NOISE < 0.1 * np.nanmax(np.abs(single.load_step(name)[0] - wanted))


def test_the_record_tells_the_jump_its_zones_its_settings_and_the_points_left_empty():
    data, rank = scan(seed=1)
    writer = _process_grid(with_jump(data, rank, FIRST_POINT), rank)
    record, calibrated = writer.jump_compensation, writer.load_step('phase_calibrated')

    assert (record['applied'], record['reason'], record['compensated_jumps'], record['fast_axis']) == (True, '', 1, 'y')
    assert record['settings'] == {'window_lines': 5, 'threshold': 5.0, 'border_agreement': 0.5, 'window_points': 8,
                                  'rupture_window': 4, 'max_rupture_fraction': 0.01}
    period, (jump,) = record['periods'][0], record['jumps']
    assert period['last_before'] < FIRST_POINT <= period['first_after'] and period['score'] > 5
    assert np.allclose(jump['step'], JUMP, atol=3 * NOISE) and jump['ruptures'][0]['line'] == 30
    first, second = record['zones']
    assert np.allclose(np.subtract(second['reference'], first['reference']), JUMP, atol=3 * NOISE)
    assert set(first['phase_angles']) == {'x', 'y', 'z'} and first['border_points'] > 0
    empty = np.isnan(calibrated[0]).any(axis=2) & ~np.isnan(writer.load_step('preprocessed')[0]).any(axis=2)
    assert record['empty_points'] == empty.sum() == len(record['empty_points_xy'])
    assert np.array_equal(record['empty_points_row_column'], np.argwhere(empty))
    assert np.array_equal(record['empty_points_xy'], np.argwhere(empty)[:, ::-1] * 2.0)
    main = record['zones'][record['main_zone']]
    assert calibrated[1]['reference_method'] == 'border_by_zone' and calibrated[1]['phase_angles'] == main['phase_angles']
    json.dumps([record[key] for key in ('settings', 'zones', 'periods', 'jumps', 'flips')])  # as the file stores them


def test_the_interpolated_step_says_which_of_its_points_were_drawn_over_empty_ones():
    data, rank = scan(seed=1)
    writer = _process_grid(with_jump(data, rank, FIRST_POINT), rank)
    interpolated, metadata = writer.load_step('interpolated')
    filled = writer.filled_points['interpolated']

    assert filled.shape == interpolated.shape[:2] and metadata['filled_points'] == filled.sum() > 0
    assert not np.isnan(interpolated[filled]).any()


# -- la compensation par ligne de scan : chaque ligne recalée sur ses bouts, en repère capteur ------------------------

LINE_DRIFT = np.array([4.0, 1.5, -6.0, 0.8, 9.0, -1.1]) * 1e-3  # V over the whole scan, linear in time


def _drifting(data, rank):
    return data + (rank / np.nanmax(rank))[..., None] * LINE_DRIFT


def test_each_line_of_a_drifting_scan_is_set_on_its_ends_before_the_rotation():
    data, rank = scan(seed=1)
    truth = _process_grid(data, rank, compensate_jumps=False)
    lines = _process_grid(_drifting(data, rank), rank, compensate_jumps=False, compensate_lines=True)
    left = _process_grid(_drifting(data, rank), rank, compensate_jumps=False)

    compensated, metadata = lines.load_step(LINE_COMPENSATED)
    assert _stored(lines) == list(STEP_NAMES)
    assert (metadata['frame'], metadata['end_points'], metadata['compensated_lines']) == ('sensor', 3, LINES)
    rotated = lines.load_step('rotated_frame')[0]
    assert np.array_equal(rotated, SensorToEFSourcesFrameRotator().rotate(compensated, IDEAL)[0], equal_nan=True)
    measured = ~np.isnan(truth.load_step('preprocessed')[0]).any(axis=2)
    wanted = truth.load_step('rotated_frame')[0][measured]
    error, drifted = np.abs(rotated[measured] - wanted).max(), np.abs(left.load_step('rotated_frame')[0][measured] - wanted).max()
    assert error < 6 * NOISE < 0.1 * drifted


def test_the_record_of_the_lines_gives_each_line_its_place_its_travel_and_what_was_read_at_its_ends():
    data, rank = scan(seed=1)
    record = _process_grid(_drifting(data, rank), rank, compensate_jumps=False, compensate_lines=True).line_compensation

    assert (record['applied'], record['reason'], record['end_points'], record['frame']) == (True, '', 3, 'sensor')
    assert record['hypothesis'] == "les k points de chaque bout sont hors du champ de l'objet"
    assert (record['fast_axis'], record['lines'], record['compensated_lines'], record['uncompensated_lines']) == (
        'y', LINES, LINES, [])
    assert np.array_equal(record['line_rank'], np.arange(LINES))
    assert np.array_equal(record['line_coordinate'], np.arange(LINES) * 2.0)
    assert np.array_equal(record['direction'], np.where(np.arange(LINES) % 2, -1, 1))  # serpentine
    assert np.array_equal(record['first_point_index'], np.arange(LINES) * POINTS)
    assert np.array_equal(record['last_point_index'], np.arange(LINES) * POINTS + POINTS - 1)
    assert np.array_equal(record['start_valid_points'], np.full(LINES, 3))
    assert np.array_equal(record['end_valid_points'], np.full(LINES, 3))
    primary = np.abs(PRIMARY[0::2] + 1j * PRIMARY[1::2])
    for end in ('start', 'end'):
        field = record[f'{end}_primary_field']
        assert field.shape == (LINES, 3) and np.allclose(np.abs(field), primary, rtol=0.1)  # read before the subtraction
        assert np.array_equal(record[f'{end}_primary_phase'], np.angle(field))  # read, never applied
    drift = np.abs(LINE_DRIFT[0::2] + 1j * LINE_DRIFT[1::2])  # the baselines follow the drift, whatever the phase turned
    assert np.allclose(np.abs(record['end_baseline'][-1] - record['start_baseline'][0]), drift, atol=3 * NOISE)


def test_without_compensation_of_the_lines_the_steps_are_those_of_before():
    data, rank = scan(seed=1)
    off = _process_grid(_drifting(data, rank), rank)
    on = _process_grid(_drifting(data, rank), rank, compensate_lines=True)

    assert _stored(off) == [s for s in STEP_NAMES if s != LINE_COMPENSATED]
    assert (off.line_compensation['applied'], off.line_compensation['reason']) == (False, 'disabled')
    subtracted = off.load_step('amplitude_subtracted')[0]
    assert np.array_equal(off.load_step('rotated_frame')[0], SensorToEFSourcesFrameRotator().rotate(subtracted, IDEAL)[0],
                          equal_nan=True)
    for name in ('preprocessed', 'phase_calibrated', 'amplitude_subtracted'):  # the lines come after them
        assert np.array_equal(off.load_step(name)[0], on.load_step(name)[0], equal_nan=True)


def test_points_not_numbered_leave_the_lines_as_they_are_and_say_why():
    data, _ = scan(seed=1)

    asked, off = _process_grid(data, None, compensate_lines=True), _process_grid(data, None)

    assert (asked.line_compensation['applied'], asked.line_compensation['reason']) == (False, 'no_acquisition_order')
    assert _same_steps(asked, off)


# -- la source du traitement : empreinte du CSV relu, activité et empreinte déclarées par l'acquisition ---------------

SHA = "ab" * 32


def _service_with_provenance(provenance, sha256=SHA):
    reader, writer, provenances = FakeCsvScanReader(), FakeHdf5StepWriter(), FakeAcquisitionProvenanceReader()
    samples = _samples()
    reader.add_file(CSV, ScanSamplesDTO(samples.x, samples.y, samples.values, samples.channel_names, sha256=sha256))
    if provenance is not None:
        provenances.add_provenance(CSV, provenance)
    service = PostProcessingService(reader, writer, acquisition_provenance_reader=provenances)
    return service, writer


def test_the_source_records_the_hash_of_the_csv_read_and_the_activity_of_its_acquisition():
    service, writer = _service_with_provenance(AcquisitionProvenanceDTO("act-7", declared_csv_sha256=SHA))

    service.process_scan(ProcessScanDTO(CSV, STORE, skip_interpolation=True))

    assert (writer.source.csv_path, writer.source.sha256) == (CSV, SHA)
    assert (writer.source.activity_id, writer.source.declared_sha256) == ("act-7", SHA)


def test_the_raw_points_re_read_from_the_csv_are_stored_before_the_steps():
    service, writer = _service_with_provenance(None)

    service.process_scan(ProcessScanDTO(CSV, STORE, skip_interpolation=True))

    assert writer.raw_scan.values.shape == (144, 6) and writer.raw_scan.sha256 == SHA


def test_a_csv_changed_since_the_acquisition_closed_is_still_processed_and_the_mismatch_is_logged(caplog):
    service, writer = _service_with_provenance(AcquisitionProvenanceDTO("act-7", declared_csv_sha256="cd" * 32))

    with caplog.at_level("WARNING"):
        summary = service.process_scan(ProcessScanDTO(CSV, STORE, skip_interpolation=True))

    assert summary.success is True
    assert (writer.source.sha256, writer.source.declared_sha256) == (SHA, "cd" * 32)
    assert any("pipeline.source_changed" in r.message for r in caplog.records)


def test_a_scan_without_description_records_its_hash_alone():
    service, writer = _service_with_provenance(None)

    service.process_scan(ProcessScanDTO(CSV, STORE, skip_interpolation=True))

    assert (writer.source.sha256, writer.source.activity_id, writer.source.declared_sha256) == (SHA, None, None)


def test_a_file_that_makes_no_grid_leaves_no_raw_points_behind():
    reader, writer = FakeCsvScanReader(), FakeHdf5StepWriter()
    reader.add_file(CSV, ScanSamplesDTO(x=np.zeros(0), y=np.zeros(0), values=np.zeros((0, 0)), channel_names=()))

    with pytest.raises(ValueError):
        PostProcessingService(reader, writer).process_scan(ProcessScanDTO(CSV, STORE))

    assert writer.raw_scan is None
