import unittest

import numpy as np

from ..._tests.analytic_test_case import AnalyticTestCase
from ...amplitude_subtractor.amplitude_subtractor import PrimaryFieldAmplitudeSubtractor
from ...border_reference.border_reference import border_pixels
from ...phase_calibrator.phase_calibrator import PrimaryFieldPhaseCalibrator


class TestAmplitudeSubtraction(AnalyticTestCase):

    def test_offset_removal(self):
        """The subtractor finds known constant offsets on the border and removes them."""
        # [Ux_I, Ux_Q, Uy_I, Uy_Q, Uz_I, Uz_Q]
        known_offsets = np.array([1.5, -0.5, 2.0, 0.0, -1.0, 0.5])
        # The base signal (half a sine cycle, symmetric) averages to about 0 on the border.
        input_data = self.generator.add_dc_offset(self.base_data, known_offsets)

        subtracted_data, recovered_offsets = PrimaryFieldAmplitudeSubtractor(border_width=2).subtract_primary_field(input_data)

        self.assertArrayAlmostEqual(recovered_offsets, known_offsets, tolerance=0.1,
                                    msg="Recovered offsets diverge from injected DC offsets")
        residual_mean = np.mean(border_pixels(subtracted_data, 2), axis=0)
        self.assertArrayAlmostEqual(residual_mean, np.zeros(6), tolerance=1e-6,
                                    msg="Mean amplitude not zeroed on border")

    def test_the_quadrature_left_on_a_weak_axis_is_subtracted_too(self):
        """y is weak: the calibration leaves a quadrature on its border, which belongs to the primary field."""
        data = np.tile([1000.0, 40.0, 60.0, 30.0, -900.0, -20.0], (15, 15, 1))
        calibrated, _ = PrimaryFieldPhaseCalibrator().calibrate(data)
        self.assertGreater(abs(calibrated[0, 0, 3]), 20.0)

        subtracted, vector = PrimaryFieldAmplitudeSubtractor().subtract_primary_field(calibrated)

        self.assertScalarAlmostEqual(vector[3], calibrated[0, 0, 3], tolerance=1e-9)
        self.assertArrayAlmostEqual(subtracted, np.zeros_like(data), tolerance=1e-9)

    def test_the_corner_alone_is_not_the_reference(self):
        data = np.ones((20, 20, 6))
        data[0, 0, :] = 301.0  # 300 points in the band

        self.assertArrayAlmostEqual(PrimaryFieldAmplitudeSubtractor().subtract_primary_field(data)[1],
                                    np.full(6, 2.0), tolerance=1e-12)

    def test_a_channel_without_any_point_has_nothing_subtracted(self):
        data = np.ones((12, 12, 6))
        data[:, :, 3] = np.nan

        subtracted, vector = PrimaryFieldAmplitudeSubtractor().subtract_primary_field(data)

        self.assertEqual(vector[3], 0.0)
        self.assertTrue(np.array_equal(subtracted[:, :, 0], np.zeros((12, 12))))


if __name__ == '__main__':
    unittest.main()
