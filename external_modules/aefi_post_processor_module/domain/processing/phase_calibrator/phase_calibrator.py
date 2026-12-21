"""
PrimaryFieldPhaseCalibrator - Turns each axis so that the primary field, read on the border of the scan, is in phase.
See phase_calibrator_intention.md.
"""

from dataclasses import dataclass
from typing import Dict, Tuple

import numpy as np

from ..border_reference.border_reference import DEFAULT_BORDER_WIDTH, BorderReference, border_reference

# (I, Q) channels of each axis.
AXIS_CHANNELS = {'x': (0, 1), 'y': (2, 3), 'z': (4, 5)}

# An axis whose border modulus is below this fraction of the strongest axis does not set its own angle. A quadrature of
# a few mV adds to the primary field: on 1 V it turns the angle by 0.2 to 0.4 deg, on 30 to 100 mV by 2 to 4 deg.
# In X_DIR, y is at 9 % (metal cylinder) and 3 % (Teflon cylinder); in Y_DIR the weakest axis is at 39 %.
WEAK_AXIS_FRACTION = 0.20

# Where the angle of an axis comes from.
OWN_ANGLE = 'own'
MEAN_OF_STRONG_AXES = 'mean_of_strong_axes'
NO_ANGLE = 'none'  # no point read on this axis: left as it is


@dataclass(frozen=True, eq=False)
class PhaseCalibration:
    """What a calibration did: the angle (rad) removed from each axis, where it comes from, and the reference read."""

    angles: Dict[str, float]
    angle_sources: Dict[str, str]
    reference: BorderReference  # before the rotation


def _keeping_the_sign(angle: float, voltage: complex) -> float:
    """The angle, or its opposite direction, whichever keeps the sign of I once removed from the voltage."""
    turned = (voltage * np.exp(-1j * angle)).real
    if turned * voltage.real < 0:
        return angle - np.pi if angle > 0 else angle + np.pi
    return angle


def _mean_modulo_180(angles) -> float:
    """Mean of directions, an angle and its opposite being the same one: halves of the mean of the doubled angles."""
    return float(np.angle(np.sum(np.exp(2j * np.asarray(angles)))) / 2)


def axis_angles(reference: np.ndarray) -> Tuple[Dict[str, float], Dict[str, str]]:
    """The angle (rad) to remove from each axis for a reference vector (6,), and where each comes from."""
    voltages = {axis: complex(reference[i], reference[q]) for axis, (i, q) in AXIS_CHANNELS.items()}
    read = {axis: voltage for axis, voltage in voltages.items() if not np.isnan(voltage)}
    strongest = max((abs(voltage) for voltage in read.values()), default=0.0)
    strong = {
        axis: _keeping_the_sign(float(np.angle(voltage)), voltage)
        for axis, voltage in read.items() if abs(voltage) >= WEAK_AXIS_FRACTION * strongest
    }
    angles, sources = {}, {}
    for axis in AXIS_CHANNELS:
        if axis in strong:
            angles[axis], sources[axis] = strong[axis], OWN_ANGLE
        elif axis in read:
            mean = _mean_modulo_180(list(strong.values()))
            angles[axis], sources[axis] = _keeping_the_sign(mean, read[axis]), MEAN_OF_STRONG_AXES
        else:
            angles[axis], sources[axis] = 0.0, NO_ANGLE
    return angles, sources


def turned(data: np.ndarray, angles) -> np.ndarray:
    """Voltages (..., 6) with each axis turned by minus its angle, one for all the points or one per point."""
    result = data.copy()
    for axis, (i, q) in AXIS_CHANNELS.items():
        cos, sin = np.cos(angles[axis]), np.sin(angles[axis])
        result[..., i] = data[..., i] * cos + data[..., q] * sin
        result[..., q] = data[..., q] * cos - data[..., i] * sin
    return result


class PrimaryFieldPhaseCalibrator:
    """Removes from each axis the angle that zeroes the quadrature of its border reference, the sign of I being kept."""

    def __init__(self, border_width: int = DEFAULT_BORDER_WIDTH):
        self.border_width = border_width

    def calibrate(self, data: np.ndarray) -> Tuple[np.ndarray, PhaseCalibration]:
        """The scan (H, W, 6) with each axis turned by minus its angle, and the calibration."""
        reference = border_reference(data, self.border_width)
        angles, sources = axis_angles(reference.vector)
        return turned(data, angles), PhaseCalibration(angles=angles, angle_sources=sources, reference=reference)

    @staticmethod
    def calibrate_point_by_point(data: np.ndarray, references: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """The scan and the reference of each of its points (H, W, 6), both turned by the angles of that reference.
        A point without a reference (NaN) is left empty."""
        known = ~np.isnan(references).any(axis=2)
        distinct, which = np.unique(references[known], axis=0, return_inverse=True)
        per_reference = [axis_angles(reference)[0] for reference in distinct]
        angles = {axis: np.array([a[axis] for a in per_reference])[which.ravel()] for axis in AXIS_CHANNELS}
        calibrated, primary_field = np.full(data.shape, np.nan), np.full(data.shape, np.nan)
        calibrated[known], primary_field[known] = turned(data[known], angles), turned(references[known], angles)
        return calibrated, primary_field
