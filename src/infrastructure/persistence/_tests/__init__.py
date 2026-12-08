"""Shared test factories for the persistence tests."""

from dataclasses import replace
from datetime import datetime, timezone

from application.scan.scan_export_service.dtos.scan_acquisition_parameters_dtos import (
    FLY_SCAN,
    STEP_SCAN,
    ExcitationStateDTO,
    FlyScanProcedureDTO,
    LineScanProcedureDTO,
    ScanAcquisitionParametersDTO,
    ScanActivityDTO,
    StepScanProcedureDTO,
)
from application.shared.acquisition_parameters.acquisition_conditions_dtos import BenchPositionDTO
from infrastructure.acquisition_conditions_reader.fake.fake_acquisition_conditions_reader import make_bench_conditions
from infrastructure.git_software_provenance_reader.fake.fake_git_software_provenance_reader import CLEAN

STARTED = datetime(2026, 10, 2, 14, 0, 0, tzinfo=timezone.utc)
ENDED = datetime(2026, 10, 2, 14, 5, 0, tzinfo=timezone.utc)


def make_step_scan_procedure(**overrides) -> StepScanProcedureDTO:
    fields = dict(
        x_min_mm=435.0, x_max_mm=835.0, y_min_mm=435.0, y_max_mm=835.0, x_nb_points=21, y_nb_points=21,
        total_points=441, pattern="SERPENTINE", fast_axis="Y", stabilization_delay_ms=300.0,
        averaging_per_position=10, differential_mode=False,
        differential_settle_delay_ms=50.0, estimated_duration_s=600.0,
    )
    fields.update(overrides)
    return StepScanProcedureDTO(**fields)


def make_fly_scan_procedure() -> FlyScanProcedureDTO:
    return FlyScanProcedureDTO(
        x_min_mm=435.0, x_max_mm=835.0, y_min_mm=435.0, y_max_mm=835.0, x_nb_points=21, y_nb_points=21,
        total_points=441, pattern="SERPENTINE", fast_axis="Y", stabilization_delay_ms=300.0,
    )


def make_line_scan_procedure() -> LineScanProcedureDTO:
    """A 100 mm line along y (theta 90°) centered on (600, 600), 11 points."""
    return LineScanProcedureDTO(
        center_x_mm=600.0, center_y_mm=600.0, length_mm=100.0, theta_deg=90.0, n_points=11,
        start_x_mm=600.0, start_y_mm=550.0, end_x_mm=600.0, end_y_mm=650.0,
        stabilization_delay_ms=300.0, averaging_per_position=10, differential_mode=False,
        differential_settle_delay_ms=50.0,
    )


_PROCEDURES = {STEP_SCAN: make_step_scan_procedure, FLY_SCAN: make_fly_scan_procedure}


def make_scan_activity(kind: str = STEP_SCAN, **overrides) -> ScanActivityDTO:
    fields = dict(
        activity_id="scan-1", kind=kind, started_at=STARTED, status="running",
        excitation=ExcitationStateDTO(mode="X_DIR", level_s1_s2_percent=80.0, level_s3_s4_percent=60.0),
        owner="scan", held_controls=("excitation",),
        procedure=_PROCEDURES[kind]() if kind in _PROCEDURES else None,
        bench_position_start=BenchPositionDTO(x_mm=435.0, y_mm=435.0), usb_latency_timer_ms=1.0,
    )
    fields.update(overrides)
    return ScanActivityDTO(**fields)


def make_scan_acquisition_parameters(kind: str = STEP_SCAN, ended: bool = False, **activity) -> ScanAcquisitionParametersDTO:
    parameters = ScanAcquisitionParametersDTO(
        activity=make_scan_activity(kind, **activity), conditions=make_bench_conditions(), software=CLEAN,
    )
    if ended:
        parameters = replace(parameters, activity=replace(
            parameters.activity, ended_at=ENDED, status="completed", records_written=441,
            bench_position_end=BenchPositionDTO(x_mm=835.0, y_mm=835.0),
        ))
    return parameters
