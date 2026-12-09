import json
import logging
from dataclasses import replace
import os
import sys
import traceback
import threading
from pathlib import Path

# Add src to sys.path to allow imports from any location.
# main.py lives in src/interface/ : root_dir is src/, whose parent is the project root.
root_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root_dir))

from PySide6.QtWidgets import QApplication, QDialog, QVBoxLayout, QLabel, QProgressBar
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QIcon

logger = logging.getLogger(__name__)


def main(hardware_config: dict | None = None):
    """
    Main entry point for Interface V2.
    Composition root that builds the dependency graph.

    hardware_config defaults to all-"real" — this is the launcher that ships
    on main. For an all-mock dev launch, use main_mock.py instead of editing
    this default.
    """
    # 0. Bootstrap runtime configs (.aefi_acquisition/configs/ ← config_templates/)
    from infrastructure.config.config_bootstrapper import ConfigBootstrapper
    repo_root = root_dir.parent
    bootstrapper = ConfigBootstrapper(
        templates_dir=repo_root / "config_templates",
        runtime_dir=repo_root / ".aefi_acquisition" / "configs",
    )
    seeded = bootstrapper.ensure_configs_exist()
    if seeded:
        logger.info(f"Configs initialisées depuis templates : {seeded}")

    # Splash-first: only PySide6 + the few light modules below are imported
    # before the StartupView shows; the heavy imports follow in _compose_and_start,
    # one phase label each (4 s of silence looked like a crash).
    from interface.qt_gl_format import configure_qt_opengl
    from interface.styles.theme import apply_dark_theme
    from interface.widgets.panels.logs_panel import LogsPanel, install_console_capture
    from interface.ui_system_lifecycle.presenter_system_lifecycle import SystemLifecyclePresenter
    from interface.ui_system_lifecycle.view_startup import StartupView
    from infrastructure.mcp.ring_buffer_log_handler import RingBufferLogHandler

    # 1. Create QApplication (GL setup first: the splash is a top-level window
    # created before the 3D sensor view of the calibration panel)
    configure_qt_opengl()
    app = QApplication(sys.argv)
    app.setApplicationName("AEFI Acquisition - Interface V2")
    app.setWindowIcon(QIcon(str(root_dir / "interface" / "assets" / "app_icon.ico")))

    if sys.platform == "win32":
        import ctypes
        # Windows groups taskbar entries by AppUserModelID; without it, python.exe's own icon wins.
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("AEFI.Acquisition.InterfaceV2")
    
    # Apply Dark Theme
    apply_dark_theme(app)

    # 1bis. Logs panel + splash: shown first, capture everything from here on
    splash_logs_panel = LogsPanel()
    log_stream = install_console_capture(splash_logs_panel)
    # After install_console_capture: its basicConfig(force=True) removes every existing root handler.
    mcp_log_handler = RingBufferLogHandler()
    logging.getLogger().addHandler(mcp_log_handler)

    lifecycle_presenter = SystemLifecyclePresenter()
    startup_view = StartupView(lifecycle_presenter, logs_panel=splash_logs_panel, icon=app.windowIcon())
    startup_view.show()
    startup_view.set_phase("Démarrage...")
    app.processEvents()

    try:
        _compose_and_start(hardware_config, app, startup_view, lifecycle_presenter, splash_logs_panel, log_stream, repo_root, mcp_log_handler)
    except Exception:
        # No auto-close: the splash stays open with the traceback until the operator clicks "Fermer".
        logger.exception("Startup failed")
        startup_view.show_failure(traceback.format_exc())

    sys.exit(app.exec())


def _compose_and_start(hardware_config, app, startup_view, lifecycle_presenter, splash_logs_panel, log_stream, repo_root, mcp_log_handler):
    """Steps 2-12 of main(): compose the dependency graph and start the app."""
    # Heavy imports, grouped by phase so the splash shows what is loading.
    # Inside the caller's try/except: an ImportError lands in the splash panel.
    startup_view.set_phase("Domaine et services...")
    app.processEvents()
    from application.scan.scan_application_service.scan_application_service import (
        ScanApplicationService,
        make_electric_field_probe_channel,
    )
    from application.shared.excitation_configuration_service.excitation_configuration_service import ExcitationConfigurationService
    from application.test_bench_calibration.synchronous_detection_service.synchronous_detection_service import SynchronousDetectionService
    from application.test_bench_calibration.sensor_calibration_service.sensor_calibration_service import SensorCalibrationService
    from application.frequency_sweep.frequency_sweep_service.frequency_sweep_service import FrequencySweepService
    from infrastructure.persistence.frequency_sweep.csv_frequency_sweep_export_port import CsvFrequencySweepExportPort
    from interface.presenters.frequency_sweep_presenter import FrequencySweepPresenter
    from application.test_bench_calibration.acquisition_throughput_characterization_service.acquisition_throughput_characterization_service import (
        AcquisitionThroughputCharacterizationService,
    )
    from application.test_bench_calibration.source_geometry_calibration_service.source_geometry_calibration_service import SourceGeometryCalibrationService
    from application.test_bench_configuration.hardware_component_service.hardware_component_service import HardwareComponentService
    from application.test_bench_configuration.quadrature_sign_correction_handler.quadrature_sign_correction_handler import (
        QuadratureSignCorrectionHandler,
    )
    from application.test_bench_calibration.mechanical_transmission_calibration_service.mechanical_transmission_calibration_service import (
        MechanicalTransmissionCalibrationService,
    )
    from application.shared.event_log_maintenance_service.event_log_maintenance_service import EventLogMaintenanceService
    from domain.test_bench_configuration.bench_configuration import BenchConfiguration
    from application.shared.aefi_acquisition_service.aefi_acquisition_service import AefiAcquisitionService
    from application.test_bench_calibration.motion_control_service.motion_control_service import MotionControlService
    from application.test_bench_calibration.motion_control_service.motion_conversion_handler import MotionConversionHandler
    from application.electric_field_probes.electric_field_probe_service.electric_field_probe_service import ElectricFieldProbeService
    from application.inertial_probe.inertial_probe_service.inertial_probe_service import InertialProbeService
    from application.scan.scan_export_service.scan_export_service import ScanExportService
    from application.scan.scan_application_service.scan_closure_handler.scan_closure_handler import ScanClosureHandler
    from application.scan.scan_application_service.column_stabilization.column_stabilization import ColumnStabilization
    from application.shared.system_lifecycle_service.system_lifecycle_service import (
        SystemStartupApplicationService,
        SystemShutdownApplicationService,
        StartupConfig
    )
    from application.operator_registry.operator_service.operator_service import OperatorService
    from application.measured_object_registry.measured_object_service.measured_object_service import MeasuredObjectService
    from application.test_bench_calibration.adc_output_rate_characterization_service.adc_output_rate_characterization_service import (
        AdcOutputRateCharacterizationService,
    )
    from application.test_bench_calibration.transformation_service.transformation_service import TransformationService
    from application.test_bench_calibration.transformation_service.dtos.transformation_dtos import SetRotationAnglesDTO
    from application.aefi_signal_processing.aefi_signal_processing_service.aefi_signal_processing_service import (
        AefiSignalProcessingService,
    )
    from application.shared.hardware_configuration_service.hardware_configuration_service import HardwareConfigurationService
    from application.shared.hardware_configuration_service.ports.i_hardware_advanced_configurator import IHardwareAdvancedConfigurator

    startup_view.set_phase("Pilotes...")
    app.processEvents()
    from infrastructure.persistence.acquisition_throughput.csv_acquisition_throughput_export_port import (
        CsvAcquisitionThroughputExportPort,
    )
    from infrastructure.acquisition_conditions_reader.acquisition_conditions_reader import AcquisitionConditionsReader
    from infrastructure.hardware.serial_link.serial_link import FtdiUsbLatencyTimerReader
    from infrastructure.git_software_provenance_reader.git_software_provenance_reader import GitSoftwareProvenanceReader
    from infrastructure.in_memory_event_bus.in_memory_event_bus import InMemoryEventBus
    from application.closing_guard_service.closing_guard_service import ClosingGuardService
    from infrastructure.null_system_session_guard.null_system_session_guard import NullSystemSessionGuard
    from infrastructure.null_system_session_guard.fake.fake_null_system_session_guard import FakeNullSystemSessionGuard
    from infrastructure.events.event_audit_log import EventAuditLog
    from infrastructure.file_event_log_storage.file_event_log_storage import FileEventLogStorage
    from infrastructure.execution.thread_pool_task_runner import ThreadPoolTaskRunner
    from infrastructure.event_bus_motion_synchronizer.event_bus_motion_synchronizer import EventBusMotionSynchronizer
    from infrastructure.persistence.csv_scan_export_port import CsvScanExportPort
    from infrastructure.persistence.acquisition_snapshot_reader import AcquisitionSnapshotReader
    from infrastructure.persistence.calibration.hardware_signature_reader import HardwareSignatureReader
    from infrastructure.persistence.calibration.geometric_configuration_reader import GeometricConfigurationReader
    from infrastructure.persistence.calibration.ideal_sensor_rotation_reader import IdealSensorRotationReader
    from infrastructure.persistence.calibration.real_synchronous_detection_phase_calibration_repository import (
        RealSynchronousDetectionPhaseCalibrationRepository,
    )
    from infrastructure.persistence.calibration.real_sensor_calibration_repository import (
        RealSensorCalibrationRepository,
    )
    from infrastructure.persistence.calibration.real_source_geometry_calibration_repository import (
        RealSourceGeometryCalibrationRepository,
    )
    from infrastructure.persistence.calibration.real_hardware_component_repository import RealHardwareComponentRepository
    from infrastructure.persistence.calibration.real_mechanical_transmission_calibration_repository import (
        RealMechanicalTransmissionCalibrationRepository,
    )
    from infrastructure.hardware.ad9106.adapter_synchronous_detection_ad9106.adapter_synchronous_detection_ad9106 import (
        AdapterSynchronousDetectionAD9106,
    )
    from infrastructure.aefi_post_processor_port.aefi_post_processor_port import AefiPostProcessorPort, rotation_origin
    from infrastructure.in_memory_unit_of_work.in_memory_unit_of_work import InMemoryUnitOfWork
    from infrastructure.electric_field_probe_acquisition_executor.electric_field_probe_acquisition_executor import ElectricFieldProbeAcquisitionExecutor
    from infrastructure.inertial_probe_acquisition_executor.inertial_probe_acquisition_executor import InertialProbeAcquisitionExecutor
    from infrastructure.hardware.lsm9ds1.lsm9ds1_config_loader import load_lsm9ds1_config
    from infrastructure.mcp.observability_mcp_server import run_observability_mcp_server
    from infrastructure.events.event_ring_buffer import EventRingBuffer
    from infrastructure.hardware.hardware_composition_root import HardwareCompositionRoot
    from infrastructure.persistence.operator_registry.real_operator_repository import RealOperatorRepository
    from infrastructure.persistence.measured_object_registry.real_measured_object_repository import RealMeasuredObjectRepository
    from infrastructure.persistence.adc_output_rate.csv_adc_output_rate_export_port import CsvAdcOutputRateExportPort

    startup_view.set_phase("Interface...")
    app.processEvents()
    from interface.shell.dashboard import Dashboard
    from interface.shell.dashboard_wiring import wire_closing_guard, wire_dashboard
    from interface.close_request_adapter.close_request_adapter import CloseRequestAdapter
    from interface.presenters.closing_guard_presenter import ClosingGuardPresenter
    from interface.presenters.mechanical_transmission_presenter import MechanicalTransmissionPresenter
    from interface.presenters.motion_presenter import MotionPresenter
    from interface.presenters.excitation_presenter import ExcitationPresenter
    from interface.presenters.synchronous_detection_presenter import SynchronousDetectionPresenter
    from interface.presenters.sensor_calibration_presenter import SensorCalibrationPresenter
    from interface.presenters.acquisition_throughput_characterization_presenter import (
        AcquisitionThroughputCharacterizationPresenter,
    )
    from interface.presenters.source_geometry_calibration_presenter import SourceGeometryCalibrationPresenter
    from interface.presenters.hardware_component_presenter import HardwareComponentPresenter
    from interface.presenters.event_log_presenter import EventLogPresenter
    from interface.presenters.operator_presenter import OperatorPresenter
    from interface.presenters.measured_object_presenter import MeasuredObjectPresenter
    from interface.presenters.adc_output_rate_characterization_presenter import AdcOutputRateCharacterizationPresenter
    from interface.presenters.aefi_continuous_reading_presenter import AefiContinuousReadingPresenter
    from interface.presenters.electric_field_probe_presenter import ElectricFieldProbePresenter
    from interface.presenters.inertial_probe_presenter import InertialProbePresenter
    from interface.presenters.scan_presenter import ScanPresenter
    from interface.presenters.hardware_advanced_config_presenter import HardwareAdvancedConfigPresenter
    from interface.presenters.quadrature_sign_presenter import QuadratureSignPresenter

    startup_view.set_phase("Configuration matérielle...")
    app.processEvents()

    # 2. Configuration: Hardware Adapter Registry
    # Simple dict-based configuration: port_name -> adapter_type ("mock" | "real")
    # "mock" builds the REAL composition root/adapters with a faked transport
    # (FakeMCUSerialCommunicator / FakeArcusPerformax4EXController) — not a
    # bare stub — so Hardware Config, lifecycle, and event sync all behave
    # like real hardware. Excitation/continuous always follow "aefi_device"
    # (same MCUCompositionRoot, real or simulated) — no separate entry.
    if hardware_config is None:
        hardware_config = {
            "motion": "real",
            "aefi_device": "real",   # whole MCU stack (ADS131A04 acquisition + AD9106 excitation + lifecycle + continuous)
            "electric_field_probe": "real",  # picks the adapter only, connection is manual (cf. panel)
            "inertial_probe": "real",  # LSM9DS1 board: opened and streamed once the startup succeeded (column stabilization)
            "oscilloscope": "real",  # DSO-X 2014A on DRDY, opened only during an ODR measurement
        }
    NARDA_COM_PORT = "COM8"  # cf. config_templates/electric_field_probe_config.json
    print("--- Starting Interface V2 ---")
    logger.info(f"Hardware config: {hardware_config}")
    
    # 3. Infrastructure Setup (Event Bus)
    event_bus = InMemoryEventBus()

    # 3bis. Event audit log — persists every domain event to JSONL, for later
    # traceability/audit (see _system/self/event_store.md).
    audit_log = EventAuditLog(repo_root / ".aefi_acquisition" / "logs" / "events")
    event_bus.subscribe("*", audit_log.record)
    event_ring_buffer = EventRingBuffer()  # tail served by the observability MCP (get_recent_events)
    event_bus.subscribe("*", event_ring_buffer.record)

    # 3ter. Closing guard — follows the open acquisition exports from the bus, before any service publishes.
    # All-mock: the in-memory fake (its holds show in the log). Otherwise the neutral guard: Windows'
    # shutdown block reason and anti-sleep come with their own adapter (next step of the plan).
    if all(backend == "mock" for backend in hardware_config.values()):
        system_session_guard = FakeNullSystemSessionGuard()
    else:
        system_session_guard = NullSystemSessionGuard()
    closing_guard_service = ClosingGuardService(event_bus, system_session_guard)
    logger.info("Services -> ClosingGuardService created (session guard=%s)", type(system_session_guard).__name__)

    # 4. Instantiate Adapters
    print("\n--- Initializing Hardware Adapters ---")
    # LSM9DS1 board: port/baudrate/channels come from the runtime copy of
    # config_templates/lsm9ds1_config.json (seeded by the ConfigBootstrapper).
    inertial_probe_config = load_lsm9ds1_config(
        repo_root / ".aefi_acquisition" / "configs" / "lsm9ds1_config.json"
    )
    hw = HardwareCompositionRoot(
        hardware_config, event_bus, NARDA_COM_PORT, inertial_probe_config=inertial_probe_config
    )

    # 5. Create Hardware Initialization Port
    if hw.lifecycle_adapters:
        from infrastructure.hardware.composite_hardware_initialization_port import CompositeHardwareInitializationPort
        init_port = CompositeHardwareInitializationPort(hw.lifecycle_adapters)
    else:
        from infrastructure.hardware.micro_controller.adapter_lifecycle_mcu.fake.fake_adapter_lifecycle_mcu import MockHardwareInitializationPort
        init_port = MockHardwareInitializationPort()
    
    # 6. Create Application Services
    startup_view.set_phase("Services applicatifs...")
    app.processEvents()
    print("\n--- Creating Application Services ---")
    
    # Shared task runner + motion synchronizer (one instance, reused by both services)
    task_runner = ThreadPoolTaskRunner()
    motion_sync = EventBusMotionSynchronizer(event_bus)

    # Continuous Acquisition Service - PASS acquisition_port NOT event_bus!
    # Built before ScanApplicationService: the scan drives its acquisition
    # through this service's stream (start/stop + subscribe) instead of
    # pulling acquisition_port directly, so it needs the service, not the
    # raw port.
    continuous_service = AefiAcquisitionService(hw.continuous_executor, hw.acquisition_port, event_bus)
    logger.info("Services -> AefiAcquisitionService created (continuous acquisition)")

    # Electric Field Probe Service
    # Same reasoning: built before ScanApplicationService, which subscribes
    # to its sample stream rather than pulling probe_port directly.
    electric_field_probe_executor = ElectricFieldProbeAcquisitionExecutor(event_bus)
    electric_field_probe_service = ElectricFieldProbeService(
        executor=electric_field_probe_executor,
        probe_port=hw.probe_port,
        event_bus=event_bus,
    )
    logger.info("Services -> ElectricFieldProbeService created")

    # Inertial Probe Service (LSM9DS1 board). Opened and streamed once the hardware
    # startup succeeded (see on_startup_finished), for the column stabilization of the
    # scans; the panel shows the result and keeps the operator's buttons. Safety stream
    # stop at application exit — the board keeps its stream active with the port closed.
    inertial_probe_service = InertialProbeService(
        executor=InertialProbeAcquisitionExecutor(event_bus),
        stream_port=hw.inertial_probe_port,
        event_bus=event_bus,
        channels=inertial_probe_config.channels,
    )
    app.aboutToQuit.connect(inertial_probe_service.shutdown)
    logger.info("Services -> InertialProbeService created")

    # Scan Application Service — auxiliary probes (currently: Narda EF probe)
    # are registered as blocking channels; see AuxiliaryProbeChannel for what
    # "blocking" means and make_electric_field_probe_channel for the Narda wiring.
    scan_unit_of_work = InMemoryUnitOfWork(event_bus)
    narda_channel = make_electric_field_probe_channel(
        probe_port=hw.probe_port,
        probe_service=electric_field_probe_service,
        event_bus=event_bus,
        unit_of_work=scan_unit_of_work,
    )
    # Excitation Service
    excitation_service = ExcitationConfigurationService(hw.excitation_port, event_bus)
    logger.info("Services -> ExcitationConfigurationService created")

    # Source Geometry Calibration Service (4-sphere caliper measurements) —
    # now the live source of geometric configuration; GeometricConfigurationReader
    # is only used below, once, to seed this registry's first entry from the
    # legacy device config JSON when it has never been recorded yet.
    source_geometry_calibration_repository = RealSourceGeometryCalibrationRepository()
    source_geometry_calibration_service = SourceGeometryCalibrationService(
        calibration_repository=source_geometry_calibration_repository,
        event_bus=event_bus,
    )
    if not source_geometry_calibration_repository.find_all():
        legacy_geometry = GeometricConfigurationReader().read()
        source_geometry_calibration_service.record_calibration(
            sphere_diameters_m=list(legacy_geometry.sphere_diameters_m),
            pairwise_distances_ext_m=list(legacy_geometry.pairwise_distances_ext_m),
        )
        logger.info(
            "SourceGeometryCalibrationService: seeded initial entry from legacy aefi_device_config.json"
        )
    source_geometry_entry_id = source_geometry_calibration_service.get_current_entry_id()
    logger.info("Services -> SourceGeometryCalibrationService created (current geometry entry=%s)", source_geometry_entry_id)

    # Hardware components (sensor, boards, signal generation chip, ADC,
    # microcontroller, motors): catalog of characterized components (unique
    # name + history, any quantity may be "not characterized") and the
    # component mounted per kind. The mounted sensor and boards make up the
    # hardware signature; the device config template (generic names) only
    # fills a kind nothing is mounted for yet — WARNING, incomplete config.
    hardware_component_repository = RealHardwareComponentRepository()
    hardware_component_service = HardwareComponentService(repository=hardware_component_repository, event_bus=event_bus)
    hardware_signature = BenchConfiguration.resolve_current_hardware_signature(
        HardwareSignatureReader().read(),
        hardware_component_service.get_mounted_component_name("conditioning_electronics_board"),
        hardware_component_service.get_mounted_component_name("excitation_electronics_board"),
        hardware_component_service.get_mounted_component_name("sensor"),
    )
    logger.info("Services -> HardwareComponentService created (hardware signature=%s)", hardware_signature)

    # Quadrature sign: the mounted conditioning board declares the sign of its quadrature
    # outputs (P/N swapped on the bench board: the ADC reads -Q). Applied once, at the ADC
    # reading, so display, phase corrections and export follow e^{+jwt}; not declared = not
    # corrected, shown on the Scan panel and written in every export. Follows the catalog live.
    quadrature_sign_handler = QuadratureSignCorrectionHandler(
        hardware_component_service, hw.quadrature_sign_correction, event_bus
    )
    quadrature_sign_status = quadrature_sign_handler.apply_current_sign()
    logger.info(
        "Services -> QuadratureSignCorrectionHandler created (board=%s, declared=%s, applied factor=%+d)",
        quadrature_sign_status.conditioning_board_name, quadrature_sign_status.declared_sign,
        quadrature_sign_status.applied_factor,
    )

    # Mechanical transmission (motor + stepper driver + their setting): the
    # only source of the mm/pulse conversion the motion controller needs.
    # First boot: motor and driver are recorded and mounted, then the
    # transmission, from the versioned template — same service calls as any
    # other caller, nothing to type in the UI.
    transmission_seed = json.loads(
        (repo_root / "config_templates" / "mechanical_transmission_seed.json").read_text(encoding="utf-8")
    )
    for kind_key, component in (("motors", transmission_seed["motor"]), ("stepper_driver", transmission_seed["stepper_driver"])):
        if not hardware_component_service.list_components(kind_key):
            hardware_component_service.record_characterization(kind_key, component["name"], component["characterization"])
            hardware_component_service.mount_component(kind_key, component["name"])
            logger.info("Seeded %s '%s' from mechanical_transmission_seed.json", kind_key, component["name"])
    transmission_repository = RealMechanicalTransmissionCalibrationRepository()
    transmission_service = MechanicalTransmissionCalibrationService(
        transmission_repository, hardware_component_repository, event_bus
    )
    if not transmission_repository.find_all():
        transmission_service.record_calibration(**transmission_seed["transmission"])
        logger.info("Seeded mechanical transmission from mechanical_transmission_seed.json")
    # The bench starts even without mm/pulse conversion (motor steps per
    # revolution not characterized, ...): motion and scan are then REFUSED with
    # the missing quantity named on the dashboard, never run on a guessed value.
    # Entering the quantity (Calibration panel, "Moteurs" tab) applies the
    # conversion live, no restart.
    motion_conversion_handler = MotionConversionHandler(hw.motion_port, transmission_service, event_bus)
    motion_conversion_handler.apply_current_transmission()
    logger.info(
        "Services -> MotionConversionHandler created (calibrated=%s)",
        motion_conversion_handler.get_status().is_available,
    )

    # Sensor Calibration Service (mounting angles P of the mounted sensor).
    # Each angle calibration references the sensor's current mounting and the
    # current source geometry entry. Also owns the active rotation applied to
    # sensor readings: latest calibration for that mounting + geometry, else
    # the ideal angles (sensor.calibration.sources_to_sensor_rotation of the
    # device config).
    sensor_calibration_repository = RealSensorCalibrationRepository()
    sensor_calibration_service = SensorCalibrationService(
        calibration_repository=sensor_calibration_repository,
        sensor_mounting_id=hardware_component_service.get_current_mounting_id("sensor"),
        source_geometry_entry_id=source_geometry_entry_id,
        default_angles=IdealSensorRotationReader().read(),
        event_bus=event_bus,
        # Automatic calibration: drives the excitation, reads the ADC stream.
        excitation_service=excitation_service,
        acquisition_service=continuous_service,
        task_runner=task_runner,
    )
    logger.info("Services -> SensorCalibrationService created (geometry entry=%s)", source_geometry_entry_id)

    # Synchronous Detection Service (DDS3/DDS1 phase calibration)
    synchronous_detection_hardware_port = AdapterSynchronousDetectionAD9106(
        hw.mcu_root.ad9106_controller, hw.mcu_root.ad9106_configurator
    )
    synchronous_detection_calibration_repository = RealSynchronousDetectionPhaseCalibrationRepository()
    synchronous_detection_service = SynchronousDetectionService(
        hardware_port=synchronous_detection_hardware_port,
        calibration_repository=synchronous_detection_calibration_repository,
        hardware_signature=hardware_signature,
        event_bus=event_bus,
    )
    logger.info("Services -> SynchronousDetectionService created (signature=%s)", hardware_signature)

    # Handler before service: ScanCompleted must come out during the dispatch of AefiPointAcquired.
    # One topic per probe aggregate whose acquisitions the Scan references (its source is declared in the Scan).
    scan_closure_handler = ScanClosureHandler(event_bus, scan_unit_of_work, ("aefipointacquired", "aefilineacquired", "nardapointacquired"))
    scan_service = ScanApplicationService(
        hw.motion_port, continuous_service, event_bus,
        unit_of_work=scan_unit_of_work,
        task_runner=task_runner,
        motion_sync=motion_sync,
        auxiliary_probes=[narda_channel],
        excitation_service=excitation_service,
        conversion_status=motion_conversion_handler,
        # Settles on the accelerometer (streamed from startup, inertial probe panel),
        # fixed stabilization delay when it does not stream.
        column_stabilization=ColumnStabilization(event_bus),
    )
    logger.info("Services -> ScanApplicationService created (auxiliary_probes=1, column stabilization on the accelerometer)")

    # Scan Export Service
    csv_export_port = CsvScanExportPort()
    acquisition_snapshot_port = AcquisitionSnapshotReader(
        hardware_component_repository=hardware_component_repository,
        sensor_calibration_repository=sensor_calibration_repository,
        source_geometry_calibration_repository=source_geometry_calibration_repository,
        mechanical_transmission_calibration_repository=transmission_repository,
    )
    # Facts of every acquisition-parameters.json (schema 1.0) — scans, time
    # series and the throughput sweep: catalog + resolved chip configs (snapshot),
    # controller memories, active rotation, phase compensation, motors, serial
    # link, real/mock backends; code provenance (git, read once at startup) and
    # the USB latency of the serial link.
    acquisition_conditions = AcquisitionConditionsReader(
        snapshot_reader=acquisition_snapshot_port,
        hardware_component_repository=hardware_component_repository,
        sensor_calibration_repository=sensor_calibration_repository,
        active_rotation=sensor_calibration_service.get_active_rotation,
        compensation_enabled=synchronous_detection_service.is_compensation_enabled,
        ad9106_memory_state=hw.mcu_root.ad9106_controller.get_memory_state,
        oversampling_ratio=hw.acquisition_averaging.get_oversampling_ratio,
        serial_communicator=hw.mcu_root.lifecycle.get_communicator(),
        motion_port=hw.motion_port,
        hardware_backends=hardware_config,
        applied_microns_per_pulse=lambda: motion_conversion_handler.get_status().microns_per_pulse,
        quadrature_sign_correction=quadrature_sign_handler.get_status,
    )
    software_provenance = GitSoftwareProvenanceReader()
    usb_latency_timer = FtdiUsbLatencyTimerReader()
    active_rotation = sensor_calibration_service.get_active_rotation()
    post_processing_port = AefiPostProcessorPort(
        event_bus,
        initial_rotation_angles=(
            active_rotation.theta_x_degrees, active_rotation.theta_y_degrees, active_rotation.theta_z_degrees,
        ),
        initial_rotation_origin=rotation_origin(
            active_rotation.is_trial, active_rotation.is_calibrated, active_rotation.recorded_at
        ),
    )
    scan_export_service = ScanExportService(
        event_bus, csv_export_port,
        excitation_service=excitation_service,
        conditions_port=acquisition_conditions,
        post_processing_port=post_processing_port,
        task_runner=task_runner,
        software_provenance_port=software_provenance,
        usb_latency_timer_port=usb_latency_timer,
        position_increments_port=hw.position_increments_port,
    )
    logger.info("Services -> ScanExportService created")

    # Motion Control Service
    motion_control_service = MotionControlService(
        hw.motion_port, event_bus, conversion_status=motion_conversion_handler,
        raw_increment_port=hw.raw_increment_motion_port,
    )
    logger.info("Services -> MotionControlService created")

    # Transformation Service — applies E_sources = P·E_sensor with the active
    # angles (trial, calibrated or ideal) to every sample; follows ActiveSensorRotationChanged afterwards.
    transformation_service = TransformationService(event_bus)
    active_rotation = sensor_calibration_service.get_active_rotation()
    transformation_service.set_rotation_angles(SetRotationAnglesDTO(
        theta_x=active_rotation.theta_x_degrees,
        theta_y=active_rotation.theta_y_degrees,
        theta_z=active_rotation.theta_z_degrees,
    ))
    logger.info(
        "Services -> TransformationService created (active rotation %s, is_calibrated=%s)",
        (active_rotation.theta_x_degrees, active_rotation.theta_y_degrees, active_rotation.theta_z_degrees),
        active_rotation.is_calibrated,
    )

    # Hardware Configuration Service
    print("\n--- Creating Hardware Configuration Service ---")
    configurators: list[IHardwareAdvancedConfigurator] = []
    
    # hw.arcus_root/hw.mcu_root always exist now (mock mode = same composition
    # roots, simulated transport) — Hardware Config lists everything either way.
    configurators.append(hw.arcus_root.config)
    logger.info("Config -> added Arcus configurator")

    configurators.extend(hw.mcu_root.configurators)
    logger.info(f"Config -> added {len(hw.mcu_root.configurators)} MCU configurator(s)")

    hardware_config_service = HardwareConfigurationService(configurators, event_bus)
    logger.info(f"Config -> service created with {len(configurators)} configurator(s)")

    # Throughput / noise vs MCU n_avg (microcontroller tab of the Calibration panel).
    # Holds the excitation, the acquisition stream and the n_avg / OSR configuration
    # (Hardware Advanced Config) while it runs.
    acquisition_throughput_service = AcquisitionThroughputCharacterizationService(
        excitation_service=excitation_service,
        acquisition_service=continuous_service,
        averaging_port=hw.acquisition_averaging,
        export_port=CsvAcquisitionThroughputExportPort(),
        task_runner=task_runner,
        event_bus=event_bus,
        hardware_configuration=hardware_config_service,
        conditions_port=acquisition_conditions,
        software_provenance_port=software_provenance,
        usb_latency_timer_port=usb_latency_timer,
    )
    logger.info("Services -> AcquisitionThroughputCharacterizationService created")

    # Frequency sweep (Frequency Sweep panel): instrument reference and background
    # vs excitation frequency. Holds the excitation and the acquisition stream while it runs.
    frequency_sweep_service = FrequencySweepService(
        excitation_service=excitation_service,
        acquisition_service=continuous_service,
        export_port=CsvFrequencySweepExportPort(),
        task_runner=task_runner,
        event_bus=event_bus,
        conditions_port=acquisition_conditions,
        software_provenance_port=software_provenance,
        usb_latency_timer_port=usb_latency_timer,
    )
    logger.info("Services -> FrequencySweepService created")

    # ADC output data rate on DRDY (ADC tab of the Calibration panel): holds the
    # ads131a04 configuration and the acquisition stream while it runs.
    adc_output_rate_service = AdcOutputRateCharacterizationService(
        oversampling_port=hw.adc_oversampling,
        capture_port=hw.drdy_capture,
        export_port=CsvAdcOutputRateExportPort(),
        acquisition_service=continuous_service,
        hardware_configuration=hardware_config_service,
        task_runner=task_runner,
    )
    logger.info("Services -> AdcOutputRateCharacterizationService created")

    # 7. Create Lifecycle Services (only if real hardware is used)
    # For mock-only, we skip startup
    use_startup = len(hw.lifecycle_adapters) > 0
    
    if use_startup:
        startup_service = SystemStartupApplicationService(
            hardware_initializer=init_port,
            calibration_service=None,
            event_bus=event_bus,
            output_port=lifecycle_presenter
        )
        
        shutdown_service = SystemShutdownApplicationService(
            scan_service=scan_service,
            acquisition_service=None,
            hardware_initializer=init_port,
            event_bus=event_bus,
            output_port=lifecycle_presenter
        )
        lifecycle_presenter.set_services(startup_service, shutdown_service)
    
    # 8. Create Dashboard (View Shell)
    startup_view.set_phase("Construction de l'interface...")
    app.processEvents()
    print("\n--- Creating Dashboard ---")
    dashboard = Dashboard()

    # Dashboard's permanent Logs panel picks up the splash's history so far,
    # then stays live via the same stream for the rest of the app's life.
    dashboard.panels["logs"].text_edit.setPlainText(splash_logs_panel.text_edit.toPlainText())
    log_stream.text_written.connect(dashboard.panels["logs"].append_line)

    # 9. Create UI Presenters (Interface V2)
    # Note: Presenters now depend on Services AND Dashboard panels (Views)
    # But some Presenters are View-agnostic? 
    # AefiContinuousReadingPresenter is View-Agnostic regarding instantiation, but needs wiring later.
    print("\n--- Creating UI Presenters ---")
    
    motion_presenter = MotionPresenter(motion_control_service, event_bus)
    excitation_presenter = ExcitationPresenter(excitation_service, event_bus)
    synchronous_detection_presenter = SynchronousDetectionPresenter(synchronous_detection_service, event_bus)
    sensor_calibration_presenter = SensorCalibrationPresenter(
        sensor_calibration_service, event_bus
    )
    source_geometry_calibration_presenter = SourceGeometryCalibrationPresenter(
        source_geometry_calibration_service, event_bus
    )
    hardware_component_presenters = [
        HardwareComponentPresenter(
            hardware_component_service, kind, event_bus,
            # The advanced configurations that set this bench place: mounting
            # another component there asks the operator to check them.
            place_configurations=tuple(
                hardware_config_service.get_hardware_display_name(hardware_id)
                for hardware_id in hardware_config_service.list_hardware_ids()
                if (place := hardware_config_service.get_bench_place(hardware_id)) is not None
                and place.kind_key == kind.key
            ),
        )
        for kind in hardware_component_service.list_kinds()
    ]
    acquisition_throughput_presenter = AcquisitionThroughputCharacterizationPresenter(acquisition_throughput_service)
    adc_output_rate_presenter = AdcOutputRateCharacterizationPresenter(adc_output_rate_service)
    frequency_sweep_presenter = FrequencySweepPresenter(frequency_sweep_service)

    # Signal correction (noise/phase/primary) — reacts to the continuous
    # acquisition stream via the event bus, built before the presenters that
    # consume its events.
    signal_processing_service = AefiSignalProcessingService(event_bus, transformation_service)
    logger.info("Services -> AefiSignalProcessingService created")

    # Continuous Presenter needs Transformation Service and AefiSignalProcessingService now
    aefi_continuous_reading_presenter = AefiContinuousReadingPresenter(
        continuous_service, event_bus, transformation_service, signal_processing_service,
        export_service=scan_export_service
    )

    # Electric Field Probe Presenter
    electric_field_probe_presenter = ElectricFieldProbePresenter(electric_field_probe_service, event_bus)

    # Inertial Probe Presenter
    inertial_probe_presenter = InertialProbePresenter(inertial_probe_service, event_bus)
    
    
    
    # Scan Presenter
    scan_presenter = ScanPresenter(scan_service, scan_export_service, event_bus)
    quadrature_sign_presenter = QuadratureSignPresenter(quadrature_sign_handler.get_status, event_bus)
    
    # Hardware Advanced Config Presenter
    hardware_config_presenter = HardwareAdvancedConfigPresenter(hardware_config_service, event_bus)

    # Event log maintenance — shown in the Logs panel, nothing deleted without the user
    event_log_presenter = EventLogPresenter(
        EventLogMaintenanceService(FileEventLogStorage(audit_log.path.parent, live_session=audit_log.path))
    )

    # 10. Wire Presenters to Panels
    # Operators registry (.aefi_acquisition/operators/) — chosen in the Scan and
    # Continuous Reading panels, exported in acquisition-parameters.json.
    operator_presenter = OperatorPresenter(OperatorService(RealOperatorRepository(), event_bus), event_bus)
    # Measured objects registry (.aefi_acquisition/measured_objects/) — same pattern.
    measured_object_presenter = MeasuredObjectPresenter(
        MeasuredObjectService(RealMeasuredObjectRepository(), event_bus), event_bus
    )
    mechanical_transmission_presenter = MechanicalTransmissionPresenter(transmission_service, event_bus)

    wire_dashboard(
        dashboard,
        motion_presenter,
        excitation_presenter,
        synchronous_detection_presenter,
        aefi_continuous_reading_presenter,
        electric_field_probe_presenter,
        inertial_probe_presenter,
        scan_presenter,
        hardware_config_presenter,
        sensor_calibration_presenter,
        source_geometry_calibration_presenter,
        hardware_component_presenters,
        event_log_presenter,
        acquisition_throughput_presenter,
        adc_output_rate_presenter,
        operator_presenter,
        mechanical_transmission_presenter,
        measured_object_presenter,
        frequency_sweep_presenter,
        quadrature_sign_presenter,
    )
    closing_guard_presenter = ClosingGuardPresenter()
    wire_closing_guard(app, dashboard, CloseRequestAdapter(closing_guard_service, closing_guard_presenter), closing_guard_presenter)

    # 11. Observability MCP server (read-only) — lets an LLM client (e.g.
    # Claude) query scan status in parallel with the UI, over the same
    # scan_service instance built above (no duplicated services, no state
    # copy). Scope is deliberately read-only: no mutation tool is exposed,
    # so a connected LLM cannot drive hardware without human supervision.
    # Started once startup has finished (success or failure), after
    # dashboard.show(): its thread imports compete for the GIL with the
    # first paint of the dashboard.
    def _scan_config_with_export_directory():
        snapshot = scan_service.get_current_config()
        export_config = scan_export_service.get_export_config()
        if snapshot is None or export_config is None:
            return snapshot
        return replace(snapshot, export_directory=export_config.output_directory)

    mcp_thread = threading.Thread(
        target=run_observability_mcp_server,
        args=(scan_service,),
        kwargs=dict(
            recent_events_provider=event_ring_buffer.recent,
            recent_logs_provider=mcp_log_handler.recent,
            scan_config_provider=_scan_config_with_export_directory,
        ),
        daemon=True,
    )

    def start_mcp_server_once():
        if mcp_thread.ident is None:  # startup_finished may fire again (retry)
            mcp_thread.start()

    # 12. Startup Sequence (hardware init if real hardware) or Direct Launch (if mocks only)
    # StartupView has been visible since the very start of main(); the log
    # panel it hosted moves into the Dashboard once it's shown.
    def on_startup_finished(success: bool, errors: list):
        if success:
            logger.info("Hardware initialization successful.")
            motion_presenter.on_speed_mode_requested(dashboard.panels["motion"].get_current_speed_mode())
            # Accelerometer opened and streamed for the column stabilization of the scans;
            # a missing board leaves the error in its panel and the scans on the fixed delay.
            inertial_probe_presenter.open_at_startup()
            startup_view.close()

            print("\n--- Launching Dashboard ---")
            dashboard.show()
            logger.info("Dashboard launched successfully.")
        else:
            logger.error(f"Hardware initialization failed: {errors}")
            # StartupView will display the error
            # User can close the window manually
        # Next event-loop turn: the dashboard gets its first paint before the MCP imports.
        QTimer.singleShot(0, start_mcp_server_once)

    lifecycle_presenter.startup_finished.connect(on_startup_finished)

    if use_startup:
        startup_view.set_phase("Initialisation matérielle...")
        app.processEvents()
        startup_view.start_hardware_init()
    else:
        # No hardware lifecycle to run for mocks - finish immediately
        logger.info("No real hardware in lifecycle (mock-only) — skipping startup sequence.")
        on_startup_finished(success=True, errors=[])


if __name__ == "__main__":
    main()