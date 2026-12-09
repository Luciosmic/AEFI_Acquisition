import json
import unittest
from datetime import datetime, timezone

from application.scan.scan_export_service.dtos.scan_acquisition_parameters_dtos import (
    FLY_SCAN,
    TIME_SERIES,
    ElectricFieldProbeDTO,
)
from application.shared.acquisition_parameters.acquisition_conditions_dtos import BenchPositionDTO
from infrastructure.persistence._tests import make_line_scan_procedure, make_scan_acquisition_parameters
from infrastructure.persistence.acquisition_parameters.acquisition_parameters_v1 import UCUM_UNITS
from infrastructure.persistence.scan_acquisition_parameters_v1_serializer import (
    SCAN_COLUMNS,
    TIME_SERIES_COLUMNS,
    serialize_scan_acquisition_parameters_v1,
)

GENERATED = datetime(2026, 10, 2, 14, 9, 41, tzinfo=timezone.utc)


def serialize(parameters):
    return serialize_scan_acquisition_parameters_v1(parameters, GENERATED)


def units(node):
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "unit" and isinstance(value, str):
                yield value
            else:
                yield from units(value)
    elif isinstance(node, list):
        for item in node:
            yield from units(item)


def warning_paths(document):
    return [w["path"] for w in document["warnings"]]


class TestScanAcquisitionParametersV1Serializer(unittest.TestCase):
    def test_step_scan_document_has_every_schema_section_and_is_plain_json(self):
        document = serialize(make_scan_acquisition_parameters(ended=True))
        self.assertEqual(
            list(document),
            ["schema", "provenance", "feature_of_interest", "procedure", "components", "measurement_chain", "data", "warnings"],
        )
        json.dumps(document)  # no custom encoder needed

    def test_document_units_are_declared_ucum_codes(self):
        document = serialize(make_scan_acquisition_parameters(ended=True))
        column_units = {c["unit"] for c in document["data"]["columns"].values() if "unit" in c}
        self.assertEqual(set(units(document)) - column_units - UCUM_UNITS, set())

    def test_procedure_carries_what_was_asked_with_units(self):
        procedure = serialize(make_scan_acquisition_parameters())["procedure"]["step_scan"]
        self.assertEqual(procedure["zone"]["x_min"], {"value": 435.0, "unit": "mm"})
        self.assertEqual(procedure["averaging_per_position"], {"value": 10, "unit": "{sample}"})
        self.assertEqual(procedure["differential"]["enabled"], False)

    def test_a_step_scan_declares_no_measurement_uncertainty_because_none_is_measured(self):
        # The 0.001 V once exported was a hard-coded default nothing applied; the real dispersion
        # is the per-point std_dev_* columns.
        procedure = serialize(make_scan_acquisition_parameters())["procedure"]["step_scan"]
        self.assertNotIn("measurement_uncertainty", procedure)

    def test_a_line_scan_describes_its_line_instead_of_a_grid(self):
        # 2026-12-08: a line scan has no zone nor grid; the document crashed on it and nothing was exported.
        document = serialize(make_scan_acquisition_parameters(procedure=make_line_scan_procedure(), ended=True))
        json.dumps(document)
        procedure = document["procedure"]["step_scan"]
        self.assertNotIn("zone", procedure)
        self.assertNotIn("grid", procedure)
        line = procedure["line"]
        self.assertEqual(line["center"], {"x": {"value": 600.0, "unit": "mm"}, "y": {"value": 600.0, "unit": "mm"}})
        self.assertEqual(line["start"]["y"], {"value": 550.0, "unit": "mm"})
        self.assertEqual(line["end"]["y"], {"value": 650.0, "unit": "mm"})
        self.assertEqual(line["length"], {"value": 100.0, "unit": "mm"})
        self.assertEqual(line["theta"], {"value": 90.0, "unit": "deg"})
        self.assertEqual(line["n_points"], 11)
        self.assertEqual(procedure["averaging_per_position"], {"value": 10, "unit": "{sample}"})
        self.assertEqual(procedure["stabilization_delay"], {"value": 300.0, "unit": "ms"})
        self.assertEqual(procedure["differential"]["enabled"], False)
        column_units = {c["unit"] for c in document["data"]["columns"].values() if "unit" in c}
        self.assertEqual(set(units(document)) - column_units - UCUM_UNITS, set())

    def test_a_scan_kind_the_document_does_not_describe_is_a_warning_not_a_crash(self):
        document = serialize(make_scan_acquisition_parameters(procedure=None))
        self.assertIn("procedure.step_scan", warning_paths(document))
        self.assertNotIn("zone", document["procedure"]["step_scan"])

    def test_a_fly_scan_procedure_is_filed_under_fly_scan_without_the_step_scan_only_settings(self):
        document = serialize(make_scan_acquisition_parameters(FLY_SCAN))
        self.assertEqual(document["provenance"]["activity"]["kind"], "fly_scan")
        self.assertEqual(list(document["procedure"]), ["fly_scan"])
        procedure = document["procedure"]["fly_scan"]
        self.assertEqual(procedure["zone"]["x_min"], {"value": 435.0, "unit": "mm"})
        self.assertEqual(procedure["stabilization_delay"]["unit"], "ms")
        self.assertIn("une fois par ligne", procedure["stabilization_delay"]["notes"])
        for absent in ("averaging_per_position", "differential", "measurement_uncertainty", "estimated_duration"):
            self.assertNotIn(absent, procedure)

    def test_a_fly_scan_holds_the_motors_and_describes_the_scan_columns(self):
        document = serialize(make_scan_acquisition_parameters(FLY_SCAN, ended=True))
        self.assertTrue(document["measurement_chain"]["positioning"]["state"]["motors_held_by_activity"])
        self.assertNotIn("measurement_chain.positioning.state", warning_paths(document))
        self.assertEqual(set(document["data"]["columns"]), set(SCAN_COLUMNS))

    def test_reproducibility_settings_are_present(self):
        components = serialize(make_scan_acquisition_parameters())["components"]
        self.assertEqual(components["microcontroller"]["settings"]["n_avg"], {"value": 127, "unit": "{sample}"})
        self.assertEqual(components["adc"]["settings"]["oversampling_ratio"], {"value": 4096, "unit": "1"})
        self.assertEqual(components["motors"]["settings"]["step_size"], {"value": 21.8, "unit": "um/{step}"})
        self.assertEqual(components["microcontroller"]["settings"]["host_link"]["usb_latency_timer"], {"value": 1.0, "unit": "ms"})

    def test_the_bench_frame_is_the_limit_switches_with_the_extent_of_each_axis(self):
        document = serialize(make_scan_acquisition_parameters())
        state = document["measurement_chain"]["positioning"]["state"]

        self.assertIn("homing limit switch", state["frame_definition"])
        self.assertEqual(state["axes_extent"]["x"]["min"]["increments"], {"value": 0, "unit": "{step}"})
        self.assertEqual(state["axes_extent"]["x"]["max"]["increments"], {"value": 58233, "unit": "{step}"})
        self.assertEqual(state["axes_extent"]["y"]["max"]["position"], {"value": 1228.3428, "unit": "mm"})
        self.assertEqual(state["axes_extent"]["derived_from"], "components.motors.settings.step_size")
        self.assertNotIn("referential", document["components"]["motors"]["settings"])

    def test_increment_columns_are_described_with_their_unit_and_how_they_were_obtained(self):
        for column in ("x_increments_commanded", "y_increments_commanded", "x_increments_read", "y_increments_read"):
            self.assertEqual(SCAN_COLUMNS[column]["unit"], "{step}")
            self.assertEqual(SCAN_COLUMNS[column]["frame"], "bench")
        self.assertIn("commanded", SCAN_COLUMNS["x_increments_commanded"]["observed_property"])
        self.assertIn("fly scan", SCAN_COLUMNS["x_increments_read"]["observed_property"])

    def test_exported_voltages_are_declared_in_the_sensor_frame(self):
        deployment = serialize(make_scan_acquisition_parameters())["measurement_chain"]["sensor"]["deployment"]
        self.assertFalse(deployment["rotation_applied"]["applies_to_data"])
        self.assertEqual(SCAN_COLUMNS["voltage_x_in_phase"]["frame"], "sensor")

    def test_undescribed_measured_object_is_a_warning(self):
        document = serialize(make_scan_acquisition_parameters())
        self.assertTrue(document["feature_of_interest"]["present"])
        self.assertIn("feature_of_interest.description", warning_paths(document))

    def test_described_object_and_operator_are_written_without_warning(self):
        document = serialize(make_scan_acquisition_parameters(
            measured_object="plaque de cuivre 20 mm", measured_object_id="id-plaque", operator_id="id-luis", operator="Luis",
        ))
        self.assertEqual(document["feature_of_interest"]["description"], "plaque de cuivre 20 mm")
        self.assertEqual(document["feature_of_interest"]["id"], "id-plaque")
        self.assertEqual(document["provenance"]["operator"], {"id": "id-luis", "name": "Luis"})
        self.assertNotIn("feature_of_interest.description", warning_paths(document))
        self.assertNotIn("provenance.operator.name", warning_paths(document))

    def test_operator_comment_is_written_in_the_activity_and_is_optional(self):
        document = serialize(make_scan_acquisition_parameters(comment="scan de fond"))
        self.assertEqual(document["provenance"]["activity"]["operator_comment"], "scan de fond")
        document = serialize(make_scan_acquisition_parameters())
        self.assertIsNone(document["provenance"]["activity"]["operator_comment"])
        self.assertFalse([p for p in warning_paths(document) if "operator_comment" in p])

    def test_lift_off_typed_at_start_is_written_with_the_object(self):
        document = serialize(make_scan_acquisition_parameters(measured_object="plaque", lift_off_mm=8.0))
        lift_off = document["feature_of_interest"][
            "distance_between_lowest_point_of_sphere_and_highest_point_of_object_under_test"
        ]
        self.assertEqual(lift_off, {"value": 8.0, "unit": "mm", "alias": "lift_off"})
        self.assertFalse([p for p in warning_paths(document) if p.startswith("feature_of_interest")])

    def test_a_running_document_says_so_and_the_final_one_does_not(self):
        self.assertIn("provenance.activity.ended_at", warning_paths(serialize(make_scan_acquisition_parameters())))
        self.assertNotIn("provenance.activity.ended_at", warning_paths(serialize(make_scan_acquisition_parameters(ended=True))))

    def test_step_scan_moves_the_bench_without_a_warning(self):
        positioning = serialize(make_scan_acquisition_parameters(ended=True))["measurement_chain"]["positioning"]["state"]
        self.assertTrue(positioning["motors_held_by_activity"])
        self.assertEqual(positioning["position_at_end"]["x"], {"value": 835.0, "unit": "mm"})

    def test_time_series_has_its_own_columns_and_warns_if_the_bench_moved(self):
        document = serialize(make_scan_acquisition_parameters(TIME_SERIES, ended=True))
        self.assertEqual(document["procedure"], {"time_series": {}})
        self.assertEqual(set(document["data"]["columns"]), set(TIME_SERIES_COLUMNS))
        self.assertIn("measurement_chain.positioning.state", warning_paths(document))

    def test_connected_probe_is_a_component_and_an_absent_one_is_noted_not_unknown(self):
        absent = serialize(make_scan_acquisition_parameters())
        self.assertEqual(absent["measurement_chain"]["auxiliary_probes"]["uses"], [])
        self.assertNotIn("components.electric_field_probe", " ".join(warning_paths(absent)))

        probe = ElectricFieldProbeDTO("Narda", "EP-601", "SN123", ("x", "y", "z"), battery_percentage=62.0)
        present = serialize(make_scan_acquisition_parameters(probe=probe))
        self.assertEqual(present["components"]["electric_field_probe"]["component"]["serial_number"], "SN123")
        self.assertEqual(present["components"]["electric_field_probe"]["state"]["battery_percentage"], {"value": 62.0, "unit": "%"})


if __name__ == "__main__":
    unittest.main()
