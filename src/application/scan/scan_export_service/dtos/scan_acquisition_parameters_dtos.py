"""
Scan Acquisition Parameters DTOs — what a step scan or a time series did, in
primitives (see scan_acquisition_parameters_dtos_intention.md). The
conditions shared by every acquisition live in application/shared/acquisition_parameters/.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Optional, Tuple, Union

from application.shared.acquisition_parameters.acquisition_conditions_dtos import (
    AcquisitionConditionsDTO,
    BenchPositionDTO,
    ExportedFileDTO,
    SoftwareProvenanceDTO,
)

STEP_SCAN = "step_scan"
FLY_SCAN = "fly_scan"
TIME_SERIES = "time_series"


@dataclass(frozen=True)
class StepScanProcedureDTO:
    """The step scan as asked for (StepScanConfig, in primitives)."""

    x_min_mm: float
    x_max_mm: float
    y_min_mm: float
    y_max_mm: float
    x_nb_points: int
    y_nb_points: int
    total_points: int
    pattern: str
    fast_axis: str
    stabilization_delay_ms: float
    averaging_per_position: int
    differential_mode: bool
    differential_settle_delay_ms: float
    estimated_duration_s: float


@dataclass(frozen=True)
class FlyScanProcedureDTO:
    """The fly scan as asked for (StepScanConfig with fly_scan, in primitives):
    same grid as a step scan, swept line by line while acquiring. Averaging and
    differential mode don't apply; the stabilization delay is waited once per
    line, at its start."""

    x_min_mm: float
    x_max_mm: float
    y_min_mm: float
    y_max_mm: float
    x_nb_points: int
    y_nb_points: int
    total_points: int
    pattern: str
    fast_axis: str
    stabilization_delay_ms: float


@dataclass(frozen=True)
class LineScanProcedureDTO:
    """The line scan as asked for (LineScanConfig, in primitives): a line of
    `n_points` points, `length_mm` long, through the center at `theta_deg` from
    the x axis, run from start to end. No zone nor grid. Filed as a step scan:
    same per-point settings, read by the same scan loop."""

    center_x_mm: float
    center_y_mm: float
    length_mm: float
    theta_deg: float
    n_points: int
    start_x_mm: float
    start_y_mm: float
    end_x_mm: float
    end_y_mm: float
    stabilization_delay_ms: float
    averaging_per_position: int
    differential_mode: bool
    differential_settle_delay_ms: float


@dataclass(frozen=True)
class ExcitationStateDTO:
    """The excitation during the acquisition, as the operator set it and as applied."""

    mode: str
    level_s1_s2_percent: float
    level_s3_s4_percent: float
    # As the DDS applies it: the gain code is rounded down to a multiple of 16
    # (20 % requested -> 19.83 % applied). The effective codes themselves are
    # the signal generation chip's digital_gain codes.
    applied_level_s1_s2_percent: Optional[float] = None
    applied_level_s3_s4_percent: Optional[float] = None


@dataclass(frozen=True)
class ElectricFieldProbeDTO:
    """The auxiliary probe connected at acquisition start."""

    brand: str
    model: str
    serial_number: str
    axis_labels: Tuple[str, ...]
    battery_voltage_v: Optional[float] = None
    battery_percentage: Optional[float] = None
    battery_remaining_hours: Optional[float] = None


@dataclass(frozen=True)
class ColumnStabilizationDTO:
    """How the column was settled before each point (ColumnRestMeasured + ColumnSettled).

    Units: durations s, vibrations [g]. Criterion fields None when the rest level was
    never measured (stabilization delay 0, or no rest measurement wired).
    """

    rest_measured: bool  # a rest measurement was attempted at scan start
    rest_vibration_g: Optional[float] = None
    rest_sample_count: int = 0
    unavailable_reason: Optional[str] = None
    minimum_delay_s: Optional[float] = None
    rest_measurement_s: Optional[float] = None
    window_s: Optional[float] = None
    factor: Optional[float] = None
    timeout_s: Optional[float] = None
    waits: Tuple[Tuple[str, int], ...] = ()  # (how the wait ended, count), in first-seen order
    accelerometer_samples_written: int = 0


@dataclass(frozen=True)
class ScanActivityDTO:
    """One scan or time series as a PROV activity. `kind`: STEP_SCAN | FLY_SCAN |
    TIME_SERIES; `status`: "running" | "completed" | "failed" | "cancelled".
    Fields only known at the end are None while running."""

    activity_id: str
    kind: str
    started_at: datetime
    status: str
    excitation: ExcitationStateDTO
    owner: Optional[str]
    held_controls: Tuple[str, ...]
    procedure: Optional[Union[StepScanProcedureDTO, FlyScanProcedureDTO, LineScanProcedureDTO]] = None
    measured_object: Optional[str] = None  # chosen by the operator at start (None = not described)
    measured_object_id: Optional[str] = None  # from the measured objects registry
    # Lift-off: distance between the lowest point of the spheres and the highest point
    # of the object under test, typed at start (None = not entered).
    lift_off_mm: Optional[float] = None
    operator_id: Optional[str] = None  # from the operators registry
    operator: Optional[str] = None
    comment: Optional[str] = None  # typed by the operator at start (None = no comment)
    probe: Optional[ElectricFieldProbeDTO] = None
    bench_position_start: Optional[BenchPositionDTO] = None
    bench_position_end: Optional[BenchPositionDTO] = None
    bench_position_unknown_reason: Optional[str] = None
    usb_latency_timer_ms: Optional[float] = None
    usb_latency_unknown_reason: Optional[str] = None
    ended_at: Optional[datetime] = None
    failure_reason: Optional[str] = None
    records_written: Optional[int] = None
    column_stabilization: Optional[ColumnStabilizationDTO] = None  # known at the end of a scan


@dataclass(frozen=True)
class ScanAcquisitionParametersDTO:
    """Everything that influenced one scan or time series, handed to the export
    port — format-agnostic. `files` is filled by the port when it writes the
    final document (it is the one that knows the files and can hash them)."""

    activity: ScanActivityDTO
    conditions: AcquisitionConditionsDTO
    software: SoftwareProvenanceDTO
    files: Tuple[ExportedFileDTO, ...] = ()
