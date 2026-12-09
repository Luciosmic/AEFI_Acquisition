"""Unit tests for HardwareComponentPresenter, against the real service on a Fake repository."""

import unittest

from application.test_bench_configuration.hardware_component_service.hardware_component_service import HardwareComponentService
from infrastructure.in_memory_event_bus.in_memory_event_bus import InMemoryEventBus
from infrastructure.persistence.calibration.fake.fake_hardware_component_repository import (
    FakeHardwareComponentRepository,
)
from interface.presenters.hardware_component_presenter import HardwareComponentPresenter


class TestHardwareComponentPresenter(unittest.TestCase):
    def setUp(self):
        self.event_bus = InMemoryEventBus()
        self.service = HardwareComponentService(FakeHardwareComponentRepository(), self.event_bus)
        kinds = {k.key: k for k in self.service.list_kinds()}
        self.adc = HardwareComponentPresenter(self.service, kinds["adc"], self.event_bus)
        self.motors = HardwareComponentPresenter(self.service, kinds["motors"], self.event_bus)
        self.adc_listed, self.adc_mounted, self.status, self.motors_listed = [], [], [], []
        self.adc.components_listed.connect(self.adc_listed.append)
        self.adc.mounted_component_updated.connect(self.adc_mounted.append)
        self.adc.status_message.connect(self.status.append)
        self.motors.components_listed.connect(self.motors_listed.append)

    def test_save_then_mount_refreshes_only_its_own_kind(self):
        self.adc.on_save_requested("ADS131A04", {"lsb_v": 2.91109e-7})
        self.adc.on_mount_requested("ADS131A04")

        self.assertEqual([c.component_name for c in self.adc_listed[-1]], ["ADS131A04"])
        self.assertEqual(self.adc_mounted[-1].component_name, "ADS131A04")
        self.assertEqual(self.motors_listed, [])

    def test_saving_an_existing_name_reports_a_non_blocking_warning(self):
        self.adc.on_save_requested("ADS131A04", {})
        self.adc.on_save_requested("ADS131A04", {"lsb_v": 2.9e-7})

        self.assertNotIn("attention", self.status[0])
        self.assertIn("attention", self.status[1])
        self.assertNotIn("Erreur", self.status[1])
        self.assertEqual(self.adc_listed[-1][0].values["lsb_v"], 2.9e-7)

    def test_mounting_another_component_on_a_set_place_asks_to_check_its_settings(self):
        adc = HardwareComponentPresenter(
            self.service, self.adc.kind, self.event_bus, place_configurations=("ADS131A04 ADC",)
        )
        status = []
        adc.status_message.connect(status.append)
        adc.on_save_requested("ADC A", {})
        adc.on_save_requested("ADC B", {})

        adc.on_mount_requested("ADC A")
        adc.on_mount_requested("ADC B")
        adc.on_mount_requested("ADC B")  # already mounted: nothing changes, nothing to check

        self.assertIn("réglages de cette place à vérifier pour 'ADC A' (configuration avancée : ADS131A04 ADC)", status[2])
        self.assertIn("réglages de cette place à vérifier pour 'ADC B'", status[3])
        self.assertNotIn("à vérifier", status[4])

    def test_a_place_without_settings_asks_nothing(self):
        self.adc.on_save_requested("ADC A", {})

        self.adc.on_mount_requested("ADC A")

        self.assertNotIn("à vérifier", self.status[-1])

    def test_errors_are_reported_not_raised(self):
        self.adc.on_mount_requested("Unknown")

        self.assertIn("Erreur", self.status[-1])
        self.assertEqual(self.adc_mounted, [])


if __name__ == "__main__":
    unittest.main()
