import unittest
import sys
from pathlib import Path

src_path = Path(__file__).resolve().parent.parent.parent.parent
if str(src_path) not in sys.path:
    sys.path.append(str(src_path))

from infrastructure.hardware.hardware_composition_root import HardwareCompositionRoot
from infrastructure.in_memory_event_bus.in_memory_event_bus import InMemoryEventBus
from application.test_bench_calibration.motion_control_service.ports.i_motion_port import IMotionPort
from application.shared.ports.i_acquisition_port import IAcquisitionPort
from application.shared.ports.i_quadrature_sign_correction_port import IQuadratureSignCorrectionPort
from application.shared.excitation_configuration_service.ports.i_excitation_port import IExcitationPort
from application.electric_field_probes.electric_field_probe_service.ports.i_electric_field_probe_port import IElectricFieldProbePort


class TestHardwareCompositionRoot(unittest.TestCase):
    def test_all_mock_wiring(self):
        hw = HardwareCompositionRoot(
            hardware_config={"motion": "mock", "aefi_device": "mock", "electric_field_probe": "mock"},
            event_bus=InMemoryEventBus(),
            narda_com_port="COM_TEST",
        )

        self.assertIsInstance(hw.motion_port, IMotionPort)
        self.assertIsInstance(hw.acquisition_port, IAcquisitionPort)
        self.assertIsInstance(hw.excitation_port, IExcitationPort)
        self.assertIsInstance(hw.probe_port, IElectricFieldProbePort)
        self.assertEqual(len(hw.lifecycle_adapters), 2)
        # The quadrature sign is applied by the ADC adapter the MCU root built, under the simulation wrapper.
        self.assertIsInstance(hw.quadrature_sign_correction, IQuadratureSignCorrectionPort)
        self.assertIs(hw.quadrature_sign_correction, hw.mcu_root.acquisition)
        # Mock mode goes through the sign path too: board wired -Q, corrected by that same adapter.
        self.assertEqual(hw.acquisition_port._board_quadrature_sign, -1)
        self.assertIs(hw.acquisition_port._quadrature_sign_correction, hw.quadrature_sign_correction)


if __name__ == '__main__':
    unittest.main()
