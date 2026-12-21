import unittest

import numpy as np

from ..._tests.analytic_test_case import AnalyticTestCase
from ...border_reference.border_reference import border_pixels, border_reference
from ...phase_calibrator.phase_calibrator import (
    MEAN_OF_STRONG_AXES,
    OWN_ANGLE,
    WEAK_AXIS_FRACTION,
    PrimaryFieldPhaseCalibrator,
)


def _uniform(x, y, z, size=12):
    """A scan where every point reads the same complex voltage on each axis."""
    voltages = np.array([x.real, x.imag, y.real, y.imag, z.real, z.imag])
    return np.tile(voltages, (size, size, 1))


def _at(modulus, degrees):
    return modulus * np.exp(1j * np.deg2rad(degrees))


class TestPhaseCalibration(AnalyticTestCase):

    def test_phase_recovery(self):
        """The calibrator recovers a known phase offset and zeroes the mean quadrature of the border."""
        known_phases = (np.deg2rad(10.0), np.deg2rad(-25.0), np.deg2rad(45.0))
        # A constant primary field, in phase only, plus a small perturbation: the border mean is not zero.
        primary_field = np.ones_like(self.base_data)
        primary_field[:, :, [1, 3, 5]] = 0.0
        input_data = self.generator.add_phase_offset(primary_field + 0.1 * self.base_data, known_phases)

        calibrated_data, calibration = PrimaryFieldPhaseCalibrator(border_width=2).calibrate(input_data)

        for axis, expected in zip('xyz', known_phases):
            self.assertScalarAlmostEqual(calibration.angles[axis], expected, tolerance=1e-3,
                                         msg=f"Phase mismatch on axis {axis}")
        mean_q = np.mean(border_pixels(calibrated_data, 2)[:, [1, 3, 5]], axis=0)
        self.assertArrayAlmostEqual(mean_q, np.zeros(3), tolerance=1e-6, msg="Quadrature not zeroed on border")

    def test_the_corner_alone_does_not_set_the_angle(self):
        data = _uniform(_at(1.0, 10.0), _at(1.0, 20.0), _at(1.0, 30.0))
        data[0, 0, :] = [0.0, 1.0, 0.0, 1.0, 0.0, 1.0]

        angles = PrimaryFieldPhaseCalibrator().calibrate(data)[1].angles

        self.assertScalarAlmostEqual(angles['x'], np.deg2rad(10.0), tolerance=np.deg2rad(0.6))

    def test_the_sign_of_the_in_phase_component_is_kept(self):
        """170 deg is 10 deg away from the negative I axis: the voltage is brought to -1, not to +1."""
        calibrated, calibration = PrimaryFieldPhaseCalibrator().calibrate(
            _uniform(_at(1.0, 170.0), _at(1.0, -170.0), _at(1.0, 10.0)))

        self.assertArrayAlmostEqual(calibrated[0, 0], np.array([-1.0, 0.0, -1.0, 0.0, 1.0, 0.0]), tolerance=1e-12)
        for axis, degrees in zip('xyz', (-10.0, 10.0, 10.0)):
            self.assertScalarAlmostEqual(calibration.angles[axis], np.deg2rad(degrees), tolerance=1e-12)

    def test_a_weak_axis_takes_the_mean_angle_of_the_others(self):
        """y at 9 % of the strongest axis, as in X_DIR: x and z give it the mean of their angles."""
        calibrated, calibration = PrimaryFieldPhaseCalibrator().calibrate(
            _uniform(_at(1.0, 2.0), _at(0.09, 40.0), _at(0.9, 6.0)))

        self.assertScalarAlmostEqual(calibration.angles['y'], np.deg2rad(4.0), tolerance=1e-12)
        self.assertEqual(calibration.angle_sources,
                         {'x': OWN_ANGLE, 'y': MEAN_OF_STRONG_AXES, 'z': OWN_ANGLE})
        # 40 deg read, 4 deg removed: the quadrature of the weak axis' reference is not zero.
        self.assertScalarAlmostEqual(calibrated[0, 0, 3], 0.09 * np.sin(np.deg2rad(36.0)), tolerance=1e-12)

    def test_the_mean_angle_is_taken_modulo_180_degrees(self):
        """89 and 91 deg (stored as -89, I negative) average to 90 deg, never to 0; 1 and 181 deg to 1 deg."""
        around_90 = PrimaryFieldPhaseCalibrator().calibrate(
            _uniform(_at(1.0, 89.0), _at(0.05, 90.0), _at(1.0, 91.0)))[1].angles['y']
        opposite = PrimaryFieldPhaseCalibrator().calibrate(
            _uniform(_at(1.0, 1.0), _at(0.05, 0.0), _at(1.0, 181.0)))[1].angles['y']

        self.assertScalarAlmostEqual(abs(np.rad2deg(around_90)), 90.0, tolerance=1e-9)
        self.assertScalarAlmostEqual(np.rad2deg(opposite), 1.0, tolerance=1e-9)

    def test_a_weak_axis_keeps_the_sign_of_its_own_in_phase_component(self):
        for degrees in (100.0, -170.0, 80.0, -80.0, 0.0):
            weak = _at(0.05, degrees)
            calibrated, _ = PrimaryFieldPhaseCalibrator().calibrate(_uniform(_at(1.0, 60.0), weak, _at(1.0, 60.0)))
            self.assertEqual(np.sign(calibrated[0, 0, 2]), np.sign(weak.real), f"y read at {degrees} deg")

    def test_no_axis_is_weak_when_the_excitation_reaches_the_three_of_them(self):
        """Projections of the primary field in Y_DIR: 0.33, 0.85 and -0.40."""
        calibration = PrimaryFieldPhaseCalibrator().calibrate(
            _uniform(_at(0.33, 5.0), _at(0.85, 6.0), _at(0.40, 187.0)))[1]

        self.assertEqual(set(calibration.angle_sources.values()), {OWN_ANGLE})
        self.assertScalarAlmostEqual(np.rad2deg(calibration.angles['z']), 7.0, tolerance=1e-9)

    def test_the_threshold_is_a_fifth_of_the_strongest_axis(self):
        self.assertEqual(WEAK_AXIS_FRACTION, 0.20)
        for modulus, source in ((0.199, MEAN_OF_STRONG_AXES), (0.201, OWN_ANGLE)):
            calibration = PrimaryFieldPhaseCalibrator().calibrate(_uniform(1.0 + 0j, _at(modulus, 30.0), 1.0 + 0j))[1]
            self.assertEqual(calibration.angle_sources['y'], source)

    def test_it_says_the_width_and_the_points_it_used(self):
        data = _uniform(1.0 + 0j, 1.0 + 0j, 1.0 + 0j, size=7)
        calibration = PrimaryFieldPhaseCalibrator(border_width=5).calibrate(data)[1]

        self.assertEqual((calibration.reference.width, calibration.reference.points), (3, 48))
        self.assertTrue(np.array_equal(calibration.reference.vector, border_reference(data, 5).vector))

    def test_a_scan_or_an_axis_without_any_point_is_left_as_it_is(self):
        empty = np.full((8, 8, 6), np.nan)
        self.assertEqual(PrimaryFieldPhaseCalibrator().calibrate(empty)[1].angles, {'x': 0.0, 'y': 0.0, 'z': 0.0})

        data = _uniform(_at(1.0, 10.0), 0j, _at(1.0, 20.0))
        data[:, :, 2:4] = np.nan
        calibrated, calibration = PrimaryFieldPhaseCalibrator().calibrate(data)
        self.assertEqual(calibration.angles['y'], 0.0)
        self.assertScalarAlmostEqual(calibrated[0, 0, 1], 0.0, tolerance=1e-12)


if __name__ == '__main__':
    unittest.main()
