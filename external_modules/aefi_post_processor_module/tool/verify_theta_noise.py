"""Prints the border reference of the synthetic base signal and the angle the calibrator takes from it on each axis."""

import sys
from pathlib import Path

# tool/ est dans le module : external_modules/ doit être sur sys.path pour importer aefi_post_processor_module.
MODULE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MODULE_DIR.parent))

import numpy as np
from aefi_post_processor_module.domain.processing._tests.synthetic_scan_generator import SyntheticScanGenerator
from aefi_post_processor_module.domain.processing.phase_calibrator.phase_calibrator import (
    AXIS_CHANNELS,
    PrimaryFieldPhaseCalibrator,
)


def verify_hypothesis():
    data = SyntheticScanGenerator(grid_size=50, scan_range=10.0).generate_base_signal()

    _, calibration = PrimaryFieldPhaseCalibrator().calibrate(data)

    print(f"Border reference: {calibration.reference.width} rings, {calibration.reference.points} points")
    for axis, (i, q) in AXIS_CHANNELS.items():
        theta = calibration.angles[axis]
        print(f"{axis.upper()}: I={calibration.reference.vector[i]}, Q={calibration.reference.vector[q]}, "
              f"Theta={theta} rad ({np.rad2deg(theta)} deg, {calibration.angle_sources[axis]}), sin(theta)={np.sin(theta)}")

    print("\nExplanation:")
    print("If sin(theta) is not exactly 0, rotation 'leaks' I into Q: Q_new = -I*sin(theta) + ...")


if __name__ == "__main__":
    verify_hypothesis()
