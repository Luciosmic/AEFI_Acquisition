"""
processing_steps - Closed names and order of the processing steps, and their frozen parameters.
See processing_steps_intention.md.
"""

from dataclasses import dataclass
from typing import Optional, Tuple

from ..border_reference.border_reference import DEFAULT_BORDER_WIDTH
from ..line_compensator.line_compensator import DEFAULT_LINE_END_POINTS

PREPROCESSED = 'preprocessed'
PHASE_CALIBRATED = 'phase_calibrated'
AMPLITUDE_SUBTRACTED = 'amplitude_subtracted'
LINE_COMPENSATED = 'line_compensated'  # stored only when the lines were compensated
ROTATED_FRAME = 'rotated_frame'
INTERPOLATED = 'interpolated'

# Order in which the steps are computed; the closed list of names a processed file may hold.
STEP_NAMES: Tuple[str, ...] = (
    PREPROCESSED,
    PHASE_CALIBRATED,
    AMPLITUDE_SUBTRACTED,
    LINE_COMPENSATED,
    ROTATED_FRAME,
    INTERPOLATED,
)


def step_index(name: str) -> int:
    """Position of a step in the processing order. Raises ValueError for an unknown name."""
    if name not in STEP_NAMES:
        raise ValueError(f"Unknown processing step '{name}'. Must be one of: {list(STEP_NAMES)}")
    return STEP_NAMES.index(name)


@dataclass(frozen=True)
class ProcessingParameters:
    """Parameters of one processing run. Frozen: a run is replayed with the values it was given."""

    border_width: int = DEFAULT_BORDER_WIDTH  # outer rings whose mean is the reference of the phase and of the primary field
    compensate_jumps: bool = True  # False: one border reference for the whole scan, even if the primary field jumped
    compensate_lines: bool = True  # False: no baseline is removed from the lines, the steps are those of before
    line_end_points: int = DEFAULT_LINE_END_POINTS  # points of each end of a line whose mean sets its baseline
    interpolation_method: str = 'cubic'
    target_grid_size: Optional[int] = None
    rotation_angles: Optional[Tuple[float, float, float]] = None  # degrees (theta_x, theta_y, theta_z)
