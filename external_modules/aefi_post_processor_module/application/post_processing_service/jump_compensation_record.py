"""
jump_compensation_record - What the acquisition file keeps of the search for jumps and of their compensation.
Part of the post-processing service (see post_processing_service_intention.md, "The record of the jumps").
"""

from dataclasses import asdict
from typing import Any, Dict

import numpy as np

from ...domain.processing.grid_builder.grid_builder import VOLTAGE_CHANNELS
from ...domain.processing.jump_compensator.jump_compensator import Jump, JumpCompensation
from ...domain.processing.phase_calibrator.phase_calibrator import axis_angles


def _plain(value: Any) -> Any:
    """Numbers, lists and dictionaries only, as a JSON text holds them."""
    if isinstance(value, dict):
        return {str(key): _plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(item) for item in value]
    return value.tolist() if isinstance(value, (np.ndarray, np.generic)) else value


def _jump(jump: Jump) -> Dict[str, Any]:
    return {
        'zone_before': jump.zone_before, 'zone_after': jump.zone_after,
        'before': jump.before, 'after': jump.after, 'step': jump.after - jump.before,
        'ruptures': [asdict(rupture) for rupture in jump.ruptures], 'empty_points': jump.empty_points,
    }


def _zones(compensation: JumpCompensation) -> list:
    detection, order = compensation.detection, compensation.path.order
    zones = []
    for number in detection.zone_numbers:
        numbers = order[detection.zones == number]
        zone = {'number': number, 'points': numbers.size, 'first_point': numbers.min(), 'last_point': numbers.max()}
        if compensation.applied:
            reference = compensation.zone_references[number]
            angles, sources = axis_angles(reference)
            zone.update(border_points=compensation.zone_points[number], reference=reference,
                        phase_angles=angles, phase_angle_sources=sources)
        zones.append(zone)
    return zones


def jump_compensation_record(compensation: JumpCompensation, grid_metadata: Dict[str, Any]) -> Dict[str, Any]:
    """
    Scalars, tables and arrays to store. Points are numbered in the order of acquisition, from 0.

    Args:
        grid_metadata: of the preprocessed grid; its coordinates place the points left empty
    """
    record: Dict[str, Any] = {
        'applied': compensation.applied,
        'reason': compensation.reason or '',
        'compensated_jumps': len(compensation.jumps),
        'empty_points': int(np.count_nonzero(compensation.empty)) if compensation.applied else 0,
        'channel_names': list(VOLTAGE_CHANNELS),
        'settings': _plain(asdict(compensation.settings)),
    }
    if compensation.path is not None:
        record['fast_axis'] = compensation.path.fast_axis
    detection = compensation.detection
    if detection is None:
        return record

    record.update(
        border_width=int(compensation.border_width), stable_zones=len(detection.zone_numbers),
        short_zones=int(detection.short_zones), unstable_periods=len(detection.periods),
        in_line_flips=len(detection.flips), in_line_ruptures=int(detection.in_line_ruptures),
        in_line_search=bool(detection.in_line_search),
        highest_score=float(detection.cut_scores.max()) if detection.cut_scores.size else 0.0,
        zones=_plain(_zones(compensation)),
        periods=_plain([{**asdict(p), 'channel': VOLTAGE_CHANNELS[p.channel]} for p in detection.periods]),
        flips=_plain([asdict(flip) for flip in detection.flips]),
        zone_map=compensation.zones, cut_times=detection.cut_times, cut_scores=detection.cut_scores,
        border_noise=detection.border_noise, line_noise=detection.line_noise,
    )
    if compensation.applied:
        empty = np.argwhere(compensation.empty)
        x, y = np.asarray(grid_metadata['x_coords'], float), np.asarray(grid_metadata['y_coords'], float)
        record.update(
            main_zone=int(compensation.main_zone), jumps=_plain([_jump(jump) for jump in compensation.jumps]),
            references=compensation.references, empty_points_row_column=empty,
            empty_points_xy=np.column_stack([x[empty[:, 1]], y[empty[:, 0]]]),
        )
    return record
