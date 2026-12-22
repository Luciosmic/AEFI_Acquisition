"""
line_compensation_record - What the acquisition file keeps of the compensation by line of scan.
Part of the post-processing service (see post_processing_service_intention.md, "La compensation par ligne de scan").
"""

from typing import Any, Dict

import numpy as np

from ...domain.processing.line_compensator.line_compensator import HYPOTHESIS, LineCompensation

FRAME = 'sensor'  # the lines are compensated before the rotation, in the frame of the sensor
AXES = ('x', 'y', 'z')  # columns of the complex per-line values: I + iQ of each axis of the sensor


def line_compensation_record(compensation: LineCompensation) -> Dict[str, Any]:
    """
    Scalars and per-line arrays to store, one row per line in time order. Points are numbered as the acquisition
    numbered them (`point_index`). The phase angles of the primary field are read only, never applied.
    """
    record: Dict[str, Any] = {
        'applied': compensation.applied,
        'reason': compensation.reason or '',
        'end_points': int(compensation.end_points),
        'frame': FRAME,
        'hypothesis': HYPOTHESIS,
        'axes': list(AXES),
    }
    if not compensation.applied:
        return record

    c = compensation
    record.update(
        fast_axis=c.path.fast_axis,
        lines=int(c.line_compensated.size),
        compensated_lines=int(c.line_compensated.sum()),
        uncompensated_lines=[int(line) for line in c.uncompensated_lines],
        line_rank=np.arange(c.line_compensated.size),
        line_coordinate=np.asarray(c.line_coordinate, float),
        direction=np.asarray(c.direction, int),
        first_point_index=np.asarray(c.first_point, int),
        last_point_index=np.asarray(c.last_point, int),
        line_compensated=np.asarray(c.line_compensated, bool),
        start_coordinate=np.asarray(c.start_coordinate, float),
        end_coordinate=np.asarray(c.end_coordinate, float),
        start_valid_points=np.asarray(c.start_valid_points, int),
        end_valid_points=np.asarray(c.end_valid_points, int),
        start_primary_field=c.start_primary_field,
        end_primary_field=c.end_primary_field,
        start_primary_phase=np.angle(c.start_primary_field),
        end_primary_phase=np.angle(c.end_primary_field),
        start_baseline=c.start_baseline,
        end_baseline=c.end_baseline,
    )
    return record
