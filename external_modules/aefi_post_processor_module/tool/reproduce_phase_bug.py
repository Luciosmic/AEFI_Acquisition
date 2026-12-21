"""A corner without a measured point used to leave the whole scan uncorrected: the border reference ignores it."""

import sys
from pathlib import Path

# tool/ est dans le module : external_modules/ doit être sur sys.path pour importer aefi_post_processor_module.
MODULE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MODULE_DIR.parent))

import unittest
import numpy as np
from aefi_post_processor_module.domain.processing.phase_calibrator.phase_calibrator import PrimaryFieldPhaseCalibrator


class TestPhaseCalibrationBug(unittest.TestCase):

    def test_a_missing_corner_does_not_leave_the_scan_uncorrected(self):
        data = np.ones((12, 12, 6))  # I = Q = 1 on each axis: 45 deg
        data[0, 0, :] = np.nan

        calibrated, calibration = PrimaryFieldPhaseCalibrator().calibrate(data)

        print(f"Angles (deg): { {axis: float(np.rad2deg(angle)) for axis, angle in calibration.angles.items()} }")
        self.assertAlmostEqual(calibration.angles['x'], np.pi / 4)
        self.assertAlmostEqual(calibrated[6, 6, 1], 0.0)


if __name__ == '__main__':
    unittest.main()
