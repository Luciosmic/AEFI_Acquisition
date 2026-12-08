"""Sections common to every acquisition-parameters 1.0 document."""

import unittest

import dataclasses

from application.shared.acquisition_parameters.acquisition_conditions_dtos import (
    BenchPositionDTO,
    ExportedFileDTO,
    QuadratureSignCorrectionDTO,
)
from infrastructure.acquisition_conditions_reader.fake.fake_acquisition_conditions_reader import make_bench_conditions
from infrastructure.persistence.acquisition_parameters import acquisition_parameters_v1 as v1


def _units(node):
    """Every `unit` written anywhere in a section."""
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "unit" and isinstance(value, str):
                yield value
            else:
                yield from _units(value)
    elif isinstance(node, list):
        for item in node:
            yield from _units(item)


class TestAcquisitionParametersV1(unittest.TestCase):
    def setUp(self):
        self.warnings, self.warn = v1.new_warnings()
        self.conditions = make_bench_conditions()

    def test_an_xz_file_is_listed_with_the_sha256_of_its_decompressed_bytes(self):
        archive = ExportedFileDTO("scan_aefi.csv.xz", "CSV (xz)", 42, "a" * 64, decompressed_sha256="b" * 64)
        plain = ExportedFileDTO("scan_column-stabilization.csv", "CSV", 7, "c" * 64)

        listed = {f["name"]: f for f in v1.data((archive, plain), {})["files"]}

        self.assertEqual(listed["scan_aefi.csv.xz"]["sha256"], "a" * 64)
        self.assertEqual(listed["scan_aefi.csv.xz"]["decompressed_sha256"], "b" * 64)
        self.assertNotIn("decompressed_sha256", listed["scan_column-stabilization.csv"])

    def test_common_sections_write_only_declared_ucum_units(self):
        sections = [
            v1.components(self.conditions, self.warn),
            v1.host_link(self.conditions, 1.0, None, self.warn),
            v1.deployment(self.conditions, applies_to_data=True, notes="", warn=self.warn),
            v1.synchronous_detection_state(self.conditions, self.warn),
        ]
        undeclared = {unit for section in sections for unit in _units(section)} - v1.UCUM_UNITS
        self.assertEqual(undeclared, set())

    def test_a_sign_of_the_catalog_is_written_dimensionless(self):
        # The conditioning board's quadrature output sign (-1 or +1).
        self.assertEqual(v1.ucum("±1", "components.conditioning_electronics_board", self.warn), "1")
        self.assertEqual(self.warnings, [])

    def test_the_applied_quadrature_sign_is_written_under_the_adc(self):
        correction = v1.components(self.conditions, self.warn)["adc"]["quadrature_sign_correction"]

        self.assertEqual(correction["applied_factor"], {"value": -1, "unit": "1"})
        self.assertEqual(correction["declared_sign"], {"value": -1, "unit": "1"})
        self.assertEqual(correction["conditioning_board"], "aefi-conditionnement-differential-v1")
        self.assertIn("e^{+jωt}", correction["convention"])
        self.assertNotIn("components.adc.quadrature_sign_correction.declared_sign", [w["path"] for w in self.warnings])

    def test_an_undeclared_sign_is_written_uncorrected_with_a_warning(self):
        conditions = dataclasses.replace(
            self.conditions,
            quadrature_sign_correction=QuadratureSignCorrectionDTO(applied_factor=1, conditioning_board_name="Final_v4_ASSOCE"),
        )

        correction = v1.components(conditions, self.warn)["adc"]["quadrature_sign_correction"]

        self.assertEqual(correction["applied_factor"], {"value": 1, "unit": "1"})
        self.assertIsNone(correction["declared_sign"])
        warning = [w for w in self.warnings if w["path"] == "components.adc.quadrature_sign_correction.declared_sign"]
        self.assertEqual(len(warning), 1)
        self.assertIn("Final_v4_ASSOCE", warning[0]["message"])

    def test_an_unknown_correction_is_null_with_its_reason(self):
        conditions = dataclasses.replace(
            self.conditions, quadrature_sign_correction=None, unknown={"quadrature_sign_correction": "handler absent"}
        )

        self.assertIsNone(v1.components(conditions, self.warn)["adc"]["quadrature_sign_correction"])
        self.assertIn("handler absent", [w for w in self.warnings if w["path"] == "components.adc.quadrature_sign_correction"][0]["message"])

    def test_a_present_but_undescribed_object_is_a_warning(self):
        v1.feature_of_interest(present=True, description=None, notes=None, warn=self.warn, lift_off_mm=8.0)
        self.assertEqual([w["path"] for w in self.warnings], ["feature_of_interest.description"])

    def test_lift_off_is_written_under_its_explicit_name_with_its_unit_and_alias(self):
        section = v1.feature_of_interest(present=True, description="plaque", notes=None, warn=self.warn, lift_off_mm=8.5)
        self.assertEqual(section[v1.LIFT_OFF_KEY], {"value": 8.5, "unit": "mm", "alias": "lift_off"})
        self.assertEqual(v1.LIFT_OFF_KEY, "distance_between_lowest_point_of_sphere_and_highest_point_of_object_under_test")
        self.assertEqual(self.warnings, [])

    def test_a_present_object_without_lift_off_is_written_null_with_a_warning(self):
        section = v1.feature_of_interest(present=True, description="plaque", notes=None, warn=self.warn)
        self.assertIsNone(section[v1.LIFT_OFF_KEY])
        self.assertEqual([w["path"] for w in self.warnings], [f"feature_of_interest.{v1.LIFT_OFF_KEY}"])

    def test_no_object_by_construction_says_why(self):
        section = v1.feature_of_interest(present=False, description=None, notes=None, warn=self.warn, absent_because="excitation coupée")
        self.assertIn("(excitation coupée)", self.warnings[0]["message"])
        self.assertIsNone(section[v1.LIFT_OFF_KEY])  # no object, no distance to it: no second warning
        self.assertEqual(len(self.warnings), 1)

    def test_bench_moved_is_a_warning_only_when_motors_were_not_held(self):
        start, end = BenchPositionDTO(0.0, 0.0), BenchPositionDTO(5.0, 0.0)
        motors = self.conditions.motors
        v1.positioning_state(start, end, None, motors_held=True, warn=self.warn, motors=motors)
        self.assertEqual(self.warnings, [])
        v1.positioning_state(start, end, None, motors_held=False, warn=self.warn, motors=motors)
        self.assertEqual([w["path"] for w in self.warnings], ["measurement_chain.positioning.state"])

    def test_rotation_says_whether_it_applies_to_the_exported_values(self):
        deployment = v1.deployment(self.conditions, applies_to_data=True, notes="tournées", warn=self.warn)
        self.assertTrue(deployment["rotation_applied"]["applies_to_data"])


if __name__ == "__main__":
    unittest.main()
