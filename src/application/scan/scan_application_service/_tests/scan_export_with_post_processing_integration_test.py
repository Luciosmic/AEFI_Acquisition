"""
Integration Test: Scan -> Export (CSV only) -> Real Post-Processing (Headless)

Responsibility:
    Verify the full downstream chain with mocked hardware but a REAL export
    port and a REAL aefi_post_processor_module pipeline:
    Scan Execution -> ScanCompleted -> CSV written (the only raw source) ->
    the post-processing creates its own HDF5 with the processing steps.

    Only the visualization launch (spawns an external GUI process) is
    stubbed out, to keep this test headless.
"""
from infrastructure.persistence.acquisition_parameters.acquisition_parameters_v1 import SCHEMA
import json
import lzma
import shutil
import tempfile
import threading
import unittest
from pathlib import Path
from typing import Any, Dict, List

import h5py

from infrastructure.in_memory_event_bus.in_memory_event_bus import InMemoryEventBus
from application.scan.scan_application_service.scan_closure_handler.scan_closure_handler import ScanClosureHandler
from infrastructure.in_memory_unit_of_work.in_memory_unit_of_work import InMemoryUnitOfWork
from infrastructure.execution.thread_pool_task_runner import ThreadPoolTaskRunner
from infrastructure.execution.fake.fake_thread_pool_task_runner import FakeThreadPoolTaskRunner
from infrastructure.event_bus_motion_synchronizer.event_bus_motion_synchronizer import EventBusMotionSynchronizer
from infrastructure.hardware.arcus_performax_4ex.adapter_motion_port_arcus_performax4ex.fake.fake_adapter_motion_port_arcus_performax4ex import MockMotionPort
from infrastructure.hardware.ads131a04.adapter_i_acquistion_port_ads131a04.fake.fake_adapter_i_acquistion_port_ads131a04 import MockAcquisitionPort
from infrastructure.mocks.adapter_mock_i_aefi_acquisition_executor import MockAefiAcquisitionExecutor
from infrastructure.hardware.ad9106.adapter_excitation_configuration_ad9106.fake.fake_adapter_excitation_configuration_ad9106 import MockExcitationPort
from infrastructure.persistence.csv_scan_export_port import CsvScanExportPort
from infrastructure.aefi_post_processor_port.aefi_post_processor_port import AefiPostProcessorPort

from application.shared.aefi_acquisition_service.aefi_acquisition_service import AefiAcquisitionService
from application.scan.scan_application_service.scan_application_service import ScanApplicationService
from application.scan.scan_application_service.dtos.scan_dtos import Scan2DConfigDTO
from application.shared.excitation_configuration_service.excitation_configuration_service import (
    ExcitationConfigurationService,
)
from application.scan.scan_export_service.scan_export_service import ScanExportService
from application.scan.scan_export_service.dtos.scan_export_dtos import ExportConfigDTO
from infrastructure.acquisition_conditions_reader.fake.fake_acquisition_conditions_reader import FakeAcquisitionConditionsPort
from infrastructure.hardware.serial_link.fake.fake_serial_link import FakeUsbLatencyTimerPort
from infrastructure.git_software_provenance_reader.fake.fake_git_software_provenance_reader import FakeSoftwareProvenancePort

from domain.shared_kernel.excitation.value_objects.excitation_mode import ExcitationMode


class _RecordingPostProcessorPort(AefiPostProcessorPort):
    """Real `_process()` (real ProcessingPipeline), but `_launch_visualizer`
    is stubbed — the real one spawns an external GUI process, which would
    make this test non-headless and flaky in CI."""

    def __init__(self, event_bus) -> None:
        super().__init__(event_bus, initial_rotation_angles=(35.3, 45.0, 0.0), initial_rotation_origin="ideal default")
        self.launched_dirs: List[Path] = []
        self.h5_files_when_run: List[Path] = []

    def run(self, csv_path: Path) -> None:
        # What the acquisition left in the folder when the post-processing starts.
        self.h5_files_when_run = list(csv_path.parent.glob("*.h5"))
        super().run(csv_path)

    def _launch_visualizer(self, acquisition_dir: Path) -> None:
        self.launched_dirs.append(acquisition_dir)


class ScanExportWithPostProcessingIntegrationTest(unittest.TestCase):
    def setUp(self) -> None:
        self.output_dir = Path(tempfile.mkdtemp())
        self.event_bus = InMemoryEventBus()

        motion_port = MockMotionPort(event_bus=self.event_bus, motion_delay_ms=1)
        acquisition_port = MockAcquisitionPort()
        continuous_service = AefiAcquisitionService(
            MockAefiAcquisitionExecutor(self.event_bus), acquisition_port
        )
        motion_sync = EventBusMotionSynchronizer(self.event_bus)
        scan_uow = InMemoryUnitOfWork(self.event_bus)
        ScanClosureHandler(self.event_bus, scan_uow, ("aefipointacquired",))
        self.scan_service = ScanApplicationService(
            motion_port, continuous_service, self.event_bus,
            task_runner=ThreadPoolTaskRunner(),
            motion_sync=motion_sync,
            unit_of_work=scan_uow,
        )

        excitation_service = ExcitationConfigurationService(MockExcitationPort(), self.event_bus)
        excitation_service.set_excitation(
            mode=ExcitationMode.X_DIR, level_s1_s2_percent=80.0, level_s3_s4_percent=60.0, frequency=1000.0
        )

        self.post_processing_port = _RecordingPostProcessorPort(self.event_bus)
        self.export_service = ScanExportService(
            self.event_bus,
            csv_export_port=CsvScanExportPort(),
            excitation_service=excitation_service,
            conditions_port=FakeAcquisitionConditionsPort(),
            post_processing_port=self.post_processing_port,
            # Synchronous: by the time "scancompleted" finishes propagating,
            # post-processing (real pipeline, stubbed viz launch) has run.
            task_runner=FakeThreadPoolTaskRunner(),
            software_provenance_port=FakeSoftwareProvenancePort(),
            usb_latency_timer_port=FakeUsbLatencyTimerPort(),
        )
        self.export_service.configure_export(
            ExportConfigDTO(enabled=True, output_directory=str(self.output_dir))
        )

    def tearDown(self) -> None:
        shutil.rmtree(self.output_dir, ignore_errors=True)

    def test_scan_exports_the_csv_only_and_the_post_processing_creates_the_hdf5(self):
        config = Scan2DConfigDTO(
            x_min=0, x_max=2, x_nb_points=3,
            y_min=0, y_max=2, y_nb_points=3,
            scan_pattern="RASTER",
            stabilization_delay_ms=0,
            averaging_per_position=1,
        )

        done = threading.Event()
        self.event_bus.subscribe("scancompleted", lambda e: done.set())

        self.assertTrue(self.scan_service.execute_scan(config))
        self.assertTrue(done.wait(timeout=30.0), "Scan + post-processing did not complete in time")

        acquisition_dirs = [p for p in self.output_dir.iterdir() if p.is_dir()]
        self.assertEqual(len(acquisition_dirs), 1)
        acquisition_dir = acquisition_dirs[0]

        # The data file is kept as its xz archive only: the plain CSV is gone once the archive is verified.
        self.assertEqual(list(acquisition_dir.glob("*_aefi.csv")), [])
        csv_files = list(acquisition_dir.glob("*_aefi.csv.xz"))
        h5_files = list(acquisition_dir.glob("*.h5"))
        self.assertEqual(len(csv_files), 1)
        self.assertEqual(len(h5_files), 1)

        with lzma.open(csv_files[0], "rt", encoding="utf-8") as f:
            self.assertEqual(sum(1 for _ in f) - 1, 9)  # header + 9 points (3x3 grid)

        # The acquisition wrote no HDF5: the file exists only because the post-processing created it.
        self.assertEqual(self.post_processing_port.h5_files_when_run, [])

        with h5py.File(h5_files[0], "r") as f:
            # The raw points re-read from the CSV, in the file the post-processing created.
            self.assertEqual(f["raw_scan/positions"].shape, (9, 2))
            # Real pipeline steps, written by the real ProcessingPipeline.
            for step in ("preprocessed", "phase_calibrated", "amplitude_subtracted", "rotated_frame", "interpolated"):
                self.assertIn(step, f.keys(), f"missing post-processing step '{step}' in HDF5")

        # The acquisition-parameters document (schema 1.0) ends with the
        # outcome and the produced files, hashed once every file was closed.
        documents = list(acquisition_dir.glob("*_acquisition-parameters.json"))
        self.assertEqual(len(documents), 1)
        with documents[0].open(encoding="utf-8") as f:
            document = json.load(f)
        self.assertEqual(document["schema"]["version"], SCHEMA["version"])
        self.assertEqual(document["schema"]["version"], "1.10")
        self.assertEqual(document["provenance"]["activity"]["status"], "completed")
        listed = {f["format"] for f in document["data"]["files"] if "sha256" in f}
        self.assertTrue({"CSV (xz)", "text (xz)"} <= listed, listed)
        self.assertNotIn("HDF5", listed)
        self.assertNotIn("JSON Lines", listed)

        # The provenance in the .h5: the CSV it was made from, with the SHA-256 the acquisition recorded in its
        # parameters file, and the activity that produced it.
        csv_entry = next(f for f in document["data"]["files"] if f["name"] == csv_files[0].name)
        with h5py.File(h5_files[0], "r") as f:
            self.assertEqual(f.attrs["source_csv"], str(csv_files[0]))
            self.assertEqual(f.attrs["source_sha256"], csv_entry["sha256"])
            self.assertEqual(f.attrs["source_declared_sha256"], csv_entry["sha256"])
            self.assertTrue(bool(f.attrs["source_sha256_matches"]))
            self.assertEqual(f.attrs["source_activity_id"], document["provenance"]["activity"]["id"])

        # Visualizer would have been launched on the acquisition folder
        # (stubbed here, so no real GUI process was spawned).
        self.assertEqual(self.post_processing_port.launched_dirs, [acquisition_dir])


if __name__ == "__main__":
    unittest.main()
