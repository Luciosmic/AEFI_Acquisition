"""
Hardware Composition Root

Responsibility:
- Select real vs. mock hardware per subsystem (motion, MCU, electric field probe,
  inertial probe) from a `hardware_config` dict, and assemble the resulting ports.
- Wrap the acquisition port with the excitation-aware simulation wrapper when
  the MCU subsystem runs in mock mode.

Rationale:
- Composes ArcusCompositionRoot + MCUCompositionRoot + the Narda probe adapter
  into the single hardware bundle main.py needs, the same way ArcusCompositionRoot
  and MCUCompositionRoot each compose their own subsystem — keeps main.py from
  carrying this branching logic directly.
"""

import logging
from typing import Optional

from application.test_bench_calibration.motion_control_service.ports.i_motion_port import IMotionPort
from application.shared.ports.i_acquisition_port import IAcquisitionPort
from application.shared.ports.i_quadrature_sign_correction_port import IQuadratureSignCorrectionPort
from application.shared.excitation_configuration_service.ports.i_excitation_port import IExcitationPort
from application.shared.aefi_acquisition_service.ports.i_aefi_acquisition_executor import IAefiAcquisitionExecutor
from application.electric_field_probes.electric_field_probe_service.ports.i_electric_field_probe_port import IElectricFieldProbePort
from application.inertial_probe.inertial_probe_service.ports.i_inertial_probe_stream_port import IInertialProbeStreamPort
from domain.shared_kernel.events.i_domain_event_bus.i_domain_event_bus import IDomainEventBus

from infrastructure.hardware.lsm9ds1.adapter_inertial_probe_stream_port.adapter_inertial_probe_stream_port import Lsm9ds1InertialProbeStreamAdapter
from infrastructure.hardware.lsm9ds1.lsm9ds1_config_loader import Lsm9ds1Config
from infrastructure.hardware.arcus_performax_4ex.composition_root_arcus import ArcusCompositionRoot
from infrastructure.hardware.micro_controller.mcu_composition_root import MCUCompositionRoot
from infrastructure.hardware.narda_ep600.narda_ep600 import NardaEP601ProbeAdapter

logger = logging.getLogger(__name__)


class HardwareCompositionRoot:
    """
    Composes the three hardware subsystems (motion, MCU, electric field probe)
    per `hardware_config`, and exposes the ports/roots the application
    composition root (main.py) injects into its services.
    """

    def __init__(
        self,
        hardware_config: dict,
        event_bus: IDomainEventBus,
        narda_com_port: str,
        inertial_probe_config: Optional[Lsm9ds1Config] = None,
    ):
        self.lifecycle_adapters: list = []

        # --- Motion (Arcus) ---
        # "mock" still builds a real ArcusCompositionRoot — just with a faked
        # controller instead of the real DLL/USB one — so Hardware Config, the
        # startup/shutdown lifecycle, and ArcusAdapter's real worker/monitor
        # threads all run identically to the real-hardware path.
        if hardware_config["motion"] == "real":
            logger.info("Motion -> real (ArcusCompositionRoot)")
            self.arcus_root = ArcusCompositionRoot(event_bus=event_bus)
        else:
            from infrastructure.hardware.arcus_performax_4ex.fake.fake_arcus_performax_4ex import (
                FakeArcusPerformax4EXController,
            )
            # ponytail: the mock reads the same runtime calibration as the real
            # path, so it starts "not calibrated" when the motor file lacks its
            # steps per revolution — no test transmission injected here (to decide).
            logger.info("Motion -> mock (ArcusCompositionRoot, simulated controller)")
            self.arcus_root = ArcusCompositionRoot(event_bus=event_bus, controller=FakeArcusPerformax4EXController())
        self.motion_port: IMotionPort = self.arcus_root.motion
        self.raw_increment_motion_port = self.arcus_root.raw_increment_motion
        self.position_increments_port = self.arcus_root.position_increments
        self.lifecycle_adapters.append(self.arcus_root.lifecycle)

        # --- Acquisition (ADS131) + Excitation (AD9106) + Continuous — all part of MCU ---
        # Same principle: "mock" builds a real MCUCompositionRoot with a faked
        # serial transport, so AD9106/ADS131 controllers, configurators (Hardware
        # Config entries), and the excitation frequency-sync event all behave
        # exactly like real hardware.
        if hardware_config["aefi_device"] == "real":
            logger.info("Acquisition -> real (MCUCompositionRoot)")
            self.mcu_root = MCUCompositionRoot(event_bus=event_bus)
        else:
            from infrastructure.hardware.micro_controller.fake.fake_micro_controller import (
                FakeMCUSerialCommunicator,
            )
            logger.info("Acquisition -> mock (MCUCompositionRoot, simulated communicator)")
            # T(n) = 10 ms + n/1 kHz, 30 counts (~9 µV) per conversion: plausible
            # until the bench throughput characterization measures the real values.
            # 10 ms keeps n_avg=1 under ~100 samples/s (faster saturates the UI).
            self.mcu_root = MCUCompositionRoot(
                event_bus=event_bus,
                communicator=FakeMCUSerialCommunicator(
                    acquisition_delay_s=0.01, adc_output_rate_hz=1000.0, noise_std_counts=30.0
                ),
            )
        self.acquisition_averaging = self.mcu_root.acquisition_averaging
        self.adc_oversampling = self.mcu_root.adc_oversampling
        # The ADS131A04 adapter itself (real or simulated transport): where the quadrature
        # sign of the mounted conditioning board is applied, once, to every reading.
        self.quadrature_sign_correction: IQuadratureSignCorrectionPort = self.mcu_root.acquisition

        # --- Oscilloscope on the ADC's DRDY pin (ODR characterization) ---
        # "real" (default): first VISA instrument naming the DSO-X 2014A, opened
        # only when a measurement runs; "mock": DRDY edges at f_MOD / OSR.
        if hardware_config.get("oscilloscope", "real") == "real":
            from infrastructure.hardware.oscilloscope_dsox2014.oscilloscope_dsox2014 import (
                AdapterDrdyCaptureDsox2014,
            )
            self.drdy_capture = AdapterDrdyCaptureDsox2014()
        else:
            from infrastructure.hardware.oscilloscope_dsox2014.fake.fake_oscilloscope_dsox2014 import FakeDrdyCapturePort
            self.drdy_capture = FakeDrdyCapturePort(self.adc_oversampling.get_oversampling_ratio)
        logger.info("Oscilloscope -> %s (DRDY capture)", hardware_config.get("oscilloscope", "real"))

        base_acquisition_port = self.mcu_root.acquisition
        self.excitation_port: IExcitationPort = self.mcu_root.excitation
        self.continuous_executor: IAefiAcquisitionExecutor = self.mcu_root.continuous
        self.lifecycle_adapters.append(self.mcu_root.lifecycle)
        logger.info(f"Excitation -> {hardware_config['aefi_device']} (from MCUCompositionRoot)")
        logger.info(f"Continuous -> {hardware_config['aefi_device']} (from MCUCompositionRoot)")

        # --- Wrap acquisition port with excitation-aware wrapper (only in mock mode) ---
        # This simulates the physical coupling between excitation and acquisition —
        # the fake serial transport itself only returns noise, it doesn't model this.
        # For real hardware, the coupling is physical and doesn't need simulation.
        if hardware_config["aefi_device"] == "mock":
            from infrastructure.mocks.adapter_mock_excitation_aware_acquisition import ExcitationAwareAcquisitionPort
            # Field simulation (4-sphere point-charge model + 8mm cube sensor,
            # empty-bench baseline) loads its geometry/gain/orientation from
            # .aefi_acquisition/configs/aefi_device_config.json — including
            # sensor.calibration.sources_to_sensor_rotation (ideal mounting
            # angles), not an arbitrary demo angle.
            self.acquisition_port: IAcquisitionPort = ExcitationAwareAcquisitionPort(
                base_acquisition_port=base_acquisition_port,
                excitation_port=self.excitation_port,
                # The simulated board is wired like the bench one (quadrature P/N swapped).
                simulated_board_quadrature_sign=-1,
                quadrature_sign_correction=self.quadrature_sign_correction,
            )
            logger.info("Acquisition -> wrapped with ExcitationAwareAcquisitionPort (simulation)")
        else:
            # Use base acquisition port directly for real hardware
            self.acquisition_port: IAcquisitionPort = base_acquisition_port
            logger.info("Acquisition -> using base port directly (real hardware)")

        # --- Electric Field Probe (Narda EP-601) ---
        # Deliberately NOT added to lifecycle_adapters: this probe is auto-off and
        # times out often, so it must never block or fail app startup. Connection
        # is a manual action from the panel (Connect button), not a startup step.
        if hardware_config["electric_field_probe"] == "real":
            logger.info(f"Electric field probe -> real (Narda EP-601 on {narda_com_port})")
            self.probe_port: IElectricFieldProbePort = NardaEP601ProbeAdapter(port=narda_com_port)
        else:
            from infrastructure.hardware.narda_ep600.fake.fake_narda_ep600 import FakeElectricFieldProbeAdapter
            logger.info("Electric field probe -> mock")
            self.probe_port: IElectricFieldProbePort = FakeElectricFieldProbeAdapter()

        # Rule-6: non-obvious branch decision, per the "Deliberately NOT added to
        # lifecycle_adapters" comment above — worth a log line since a future
        # reader debugging a startup hang/failure needs to know the probe is not
        # part of the startup sequence at all.
        logger.debug(
            "Electric field probe deliberately excluded from hardware lifecycle "
            "(auto-off, frequent timeouts) — connection is manual via the panel."
        )

        # --- Inertial probe (LSM9DS1 behind a serial board) ---
        # Deliberately NOT added to lifecycle_adapters: an unplugged board must
        # never block or fail app startup. Connection and stream start are manual
        # actions from the panel. A missing key means "mock", so launchers that
        # predate this subsystem keep working.
        inertial_probe_mode = hardware_config.get("inertial_probe", "mock")
        if inertial_probe_mode == "real":
            if inertial_probe_config is None:
                raise ValueError(
                    "hardware_config['inertial_probe'] is 'real' but no Lsm9ds1Config was given "
                    "(config_templates/lsm9ds1_config.json)"
                )
            logger.info(
                "Inertial probe -> real (LSM9DS1 board on %s, %d baud)",
                inertial_probe_config.com_port,
                inertial_probe_config.baudrate,
            )
            self.inertial_probe_port: IInertialProbeStreamPort = Lsm9ds1InertialProbeStreamAdapter(
                port=inertial_probe_config.com_port,
                baudrate=inertial_probe_config.baudrate,
                rate_hz=inertial_probe_config.rate_hz,
            )
        else:
            from infrastructure.hardware.lsm9ds1.adapter_inertial_probe_stream_port.fake.fake_adapter_inertial_probe_stream_port import (
                FakeInertialProbeStreamAdapter,
            )
            logger.info("Inertial probe -> mock (25 Hz, real time)")
            self.inertial_probe_port: IInertialProbeStreamPort = FakeInertialProbeStreamAdapter(
                realtime=True
            )
        logger.debug(
            "Inertial probe deliberately excluded from hardware lifecycle "
            "(unplugged board must not block startup) — connection is manual via the panel."
        )
