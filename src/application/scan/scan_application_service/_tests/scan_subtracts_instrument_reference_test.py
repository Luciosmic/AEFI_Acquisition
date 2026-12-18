"""The instrument reference chosen in the frequency sweep tab is subtracted
from the next scan's live points (`useful_*` channels), when it applies to the
scan's frequency, mode and levels — and only then, said in clear at start."""

import threading
import unittest

from application.scan.scan_application_service.dtos.scan_dtos import Scan2DConfigDTO
from application.scan.scan_application_service.ports.i_scan_output_port import IScanOutputPort
from application.scan.scan_application_service.scan_application_service import ScanApplicationService
from application.scan.scan_application_service.scan_closure_handler.scan_closure_handler import ScanClosureHandler
from application.shared.aefi_acquisition_service.aefi_acquisition_service import AefiAcquisitionService
from application.shared.exclusive_control.exclusive_control import ExclusiveControl
from application.shared.excitation_configuration_service.excitation_configuration_service import (
    ExcitationConfigurationService,
)
from domain.frequency_sweep.events.instrument_reference_for_scans_changed.instrument_reference_for_scans_changed import (
    InstrumentReferenceForScansChanged,
)
from domain.frequency_sweep.value_objects.instrument_reference.instrument_reference import InstrumentReference
from domain.shared_kernel.excitation.value_objects.excitation_mode import ExcitationMode
from infrastructure.event_bus_motion_synchronizer.event_bus_motion_synchronizer import EventBusMotionSynchronizer
from infrastructure.execution.thread_pool_task_runner import ThreadPoolTaskRunner
from infrastructure.hardware.ad9106.adapter_excitation_configuration_ad9106.fake.fake_adapter_excitation_configuration_ad9106 import MockExcitationPort
from infrastructure.hardware.ads131a04.adapter_i_acquistion_port_ads131a04.fake.fake_adapter_i_acquistion_port_ads131a04 import RandomNoiseAcquisitionPort
from infrastructure.hardware.arcus_performax_4ex.adapter_motion_port_arcus_performax4ex.fake.fake_adapter_motion_port_arcus_performax4ex import MockMotionPort
from infrastructure.in_memory_event_bus.in_memory_event_bus import InMemoryEventBus
from infrastructure.in_memory_unit_of_work.in_memory_unit_of_work import InMemoryUnitOfWork
from infrastructure.mocks.adapter_mock_i_aefi_acquisition_executor import MockAefiAcquisitionExecutor

FREQUENCY_HZ = 1000.0
CHANNELS = ("x_in_phase", "y_in_phase", "z_in_phase", "x_quadrature", "y_quadrature", "z_quadrature")


class RecordingScanOutput(IScanOutputPort):
    def __init__(self):
        self.started, self.points = [], []

    def present_scan_started(self, scan_id, config):
        self.started.append(config)

    def present_scan_progress(self, current_point_index, total_points, point_data):
        self.points.append(point_data)

    def present_scan_line_preview(self, line_index, index_in_line, point_data):
        pass

    def present_scan_line_abandoned(self, line_index, reason):
        pass

    def present_field_scan_progress(self, current_point_index, total_points, point_data):
        pass

    def present_scan_completed(self, scan_id, total_points):
        pass

    def present_scan_failed(self, scan_id, reason):
        pass

    def present_scan_cancelled(self, scan_id):
        pass

    def present_scan_paused(self, scan_id, current_point_index):
        pass

    def present_scan_resumed(self, scan_id, resume_from_point_index):
        pass


class TestScanSubtractsInstrumentReference(unittest.TestCase):
    def setUp(self) -> None:
        self.event_bus = InMemoryEventBus()
        self.excitation_service = ExcitationConfigurationService(MockExcitationPort(), self.event_bus)
        self.excitation_service.set_excitation(ExcitationMode.Y_DIR, 20.0, 20.0, FREQUENCY_HZ)
        acquisition = AefiAcquisitionService(
            MockAefiAcquisitionExecutor(self.event_bus), RandomNoiseAcquisitionPort(noise_std=0.0, seed=1), self.event_bus,
        )
        uow = InMemoryUnitOfWork(self.event_bus)
        ScanClosureHandler(self.event_bus, uow, ("aefipointacquired",))
        self.service = ScanApplicationService(
            MockMotionPort(event_bus=self.event_bus, motion_delay_ms=1),
            acquisition,
            self.event_bus,
            task_runner=ThreadPoolTaskRunner(),
            motion_sync=EventBusMotionSynchronizer(self.event_bus),
            excitation_service=self.excitation_service,
            unit_of_work=uow,
            motion_control=ExclusiveControl("moteurs du banc", lambda owner: None),
        )
        self.output = RecordingScanOutput()
        self.service.set_output_port(self.output)

    def _reference(self, mode=ExcitationMode.Y_DIR, frequencies=(100.0, 10000.0)) -> InstrumentReference:
        applied = self.excitation_service.get_applied_excitation()
        # half the scan's level: the reference is scaled ×2 at the scan
        return InstrumentReference(
            sweep_id="ref-1", mode=mode,
            applied_level_s1_s2_percent=applied.level_s1_s2_percent / 2,
            applied_level_s3_s4_percent=applied.level_s3_s4_percent / 2,
            frequencies_hz=frequencies,
            values_v=((0.1,) * 6, (0.1,) * 6),
        )

    def _choose(self, reference) -> None:
        self.event_bus.publish(
            "instrumentreferenceforscanschanged", InstrumentReferenceForScansChanged(reference=reference)
        )

    def _scan(self) -> None:
        done = threading.Event()
        self.event_bus.subscribe("scancompleted", lambda e: done.set())
        self.assertTrue(self.service.execute_scan(Scan2DConfigDTO(
            x_min=0, x_max=1, x_nb_points=2, y_min=0, y_max=1, y_nb_points=1, scan_pattern="RASTER",
            stabilization_delay_ms=0, averaging_per_position=1,
        )))
        self.assertTrue(done.wait(timeout=10.0))

    def test_without_reference_the_points_are_raw_only(self) -> None:
        self._scan()
        self.assertIsNone(self.output.started[0]["instrument_reference"])
        self.assertFalse(any(key.startswith("useful_") for key in self.output.points[0]["value"]))

    def test_useful_channels_are_measured_minus_the_scaled_reference(self) -> None:
        self._choose(self._reference())
        self._scan()

        self.assertIn("signal utile", self.output.started[0]["instrument_reference"])
        for point in self.output.points:
            value = point["value"]
            for channel in CHANNELS:
                self.assertAlmostEqual(value["useful_" + channel], value[channel] - 0.2)

    def test_a_reference_in_another_mode_is_not_subtracted_and_says_why(self) -> None:
        self._choose(self._reference(mode=ExcitationMode.X_DIR))
        self._scan()

        self.assertIn("NON soustraite", self.output.started[0]["instrument_reference"])
        self.assertIn("mode", self.output.started[0]["instrument_reference"])
        self.assertFalse(any(key.startswith("useful_") for key in self.output.points[0]["value"]))

    def test_a_frequency_outside_the_reference_is_not_subtracted(self) -> None:
        self._choose(self._reference(frequencies=(2000.0, 10000.0)))
        self._scan()
        self.assertIn("hors de la plage", self.output.started[0]["instrument_reference"])

    def test_no_longer_subtracted_once_cleared(self) -> None:
        self._choose(self._reference())
        self._choose(None)
        self._scan()
        self.assertIsNone(self.output.started[0]["instrument_reference"])
