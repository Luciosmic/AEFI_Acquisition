"""Quadrature sign in mock mode: simulated board (-Q) -> ADC reading correction -> e^{+jwt} convention.

Chain under test: the real ADS131A04Adapter (simulated transport, no noise), the real
QuadratureSignCorrectionHandler and the excitation-aware simulator.
"""
import math
from types import SimpleNamespace

import pytest

from application.test_bench_configuration.quadrature_sign_correction_handler.quadrature_sign_correction_handler import (
    QuadratureSignCorrectionHandler,
)
from domain.shared_kernel.excitation.value_objects.excitation_level import ExcitationLevel
from domain.shared_kernel.excitation.value_objects.excitation_mode import ExcitationMode
from domain.shared_kernel.excitation.value_objects.excitation_parameters import ExcitationParameters
from infrastructure.hardware.ad9106.adapter_excitation_configuration_ad9106.adapter_excitation_configuration_ad9106 import (
    AdapterExcitationConfigurationAD9106,
)
from infrastructure.hardware.ad9106.adapter_excitation_configuration_ad9106.fake.fake_adapter_excitation_configuration_ad9106 import (
    MockExcitationPort,
)
from infrastructure.hardware.ads131a04.adapter_i_acquistion_port_ads131a04.adapter_i_acquistion_port_ads131a04 import (
    ADS131A04Adapter,
)
from infrastructure.in_memory_event_bus.in_memory_event_bus import InMemoryEventBus
from infrastructure.mocks._tests.point_charge_field_simulator_test import make_synthetic_config
from infrastructure.mocks.adapter_mock_excitation_aware_acquisition import (
    _S1_S2_PHASE_DEGREES,
    ExcitationAwareAcquisitionPort,
)
from infrastructure.mocks.cube_sensor_field_simulator import CubeSensorFieldSimulator

LEVEL = 50.0
CONFIG = {"channels": {str(ch): {"gain": 1} for ch in range(1, 7)}, "oversampling_ratio": 4096, "reference_voltage": 2.5}
MODES = (ExcitationMode.CIRCULAR_PLUS, ExcitationMode.CIRCULAR_MINUS)


class _SilentTransport:
    """Every channel reads 0: only the simulated field remains."""

    def send_command(self, _command):
        return True, "\t".join(["0"] * 8)


def _components(declared):
    """The mounted conditioning board, declaring `declared` (None = not declared)."""
    board = SimpleNamespace(component_name="board", values={"quadrature_output_sign": declared})
    return SimpleNamespace(get_mounted_component=lambda _kind: board)


def _acquire(mode, declared):
    adapter = ADS131A04Adapter(_SilentTransport(), n_avg_reader=lambda: 1)
    adapter.load_config(CONFIG)
    excitation = MockExcitationPort()
    port = ExcitationAwareAcquisitionPort(
        adapter, excitation,
        field_simulator=CubeSensorFieldSimulator.from_config(make_synthetic_config()),
        simulated_board_quadrature_sign=-1,
        quadrature_sign_correction=adapter,
    )
    QuadratureSignCorrectionHandler(_components(declared), adapter, InMemoryEventBus()).apply_current_sign()
    excitation.apply_excitation(ExcitationParameters(
        mode=mode, level_s1_s2=ExcitationLevel(LEVEL), level_s3_s4=ExcitationLevel(LEVEL), frequency=1000.0,
    ))
    m = port.acquire_sample()
    return (
        (m.voltage_x_in_phase, m.voltage_y_in_phase, m.voltage_z_in_phase),
        (m.voltage_x_quadrature, m.voltage_y_quadrature, m.voltage_z_quadrature),
    )


def _true_quadrature(mode):
    """Im of the e^{+jwt} phasor, from the field simulator alone."""
    simulator = CubeSensorFieldSimulator.from_config(make_synthetic_config())
    return simulator.compute_axis_voltages(LEVEL * math.sin(math.radians(_S1_S2_PHASE_DEGREES[mode])), 0.0)


def _lock_in(phi_degrees):
    """(I, Q) read of cos(wt + phi) with I reference cos(wt) and Q reference leading it by 90° (DDS3 = DDS4 + 90°)."""
    n = 1000
    t = [2 * math.pi * k / n for k in range(n)]
    x = [math.cos(a + math.radians(phi_degrees)) for a in t]
    return (
        2 * sum(v * math.cos(a) for v, a in zip(x, t)) / n,
        2 * sum(v * math.cos(a + math.pi / 2) for v, a in zip(x, t)) / n,
    )


@pytest.mark.parametrize("phi", [0.0, 30.0, 90.0, 180.0, 270.0])
def test_a_lock_in_whose_q_reference_leads_by_90_degrees_reads_the_phasor_of_the_thesis_convention(phi):
    in_phase, quadrature = _lock_in(phi)

    assert in_phase == pytest.approx(math.cos(math.radians(phi)), abs=1e-9)
    assert quadrature == pytest.approx(math.sin(math.radians(phi)), abs=1e-9)


@pytest.mark.parametrize("mode", MODES)
def test_the_simulated_phases_are_the_ones_the_real_adapter_writes(mode):
    phases = AdapterExcitationConfigurationAD9106._map_excitation_mode_to_dds(None, mode)["phases"]

    assert _S1_S2_PHASE_DEGREES[mode] == (phases[2] - phases[1]) * 360.0 / 65536


@pytest.mark.parametrize("mode", MODES)
def test_the_right_declared_sign_gives_the_true_quadrature(mode):
    _in_phase, quadrature = _acquire(mode, declared=-1.0)

    assert any(abs(q) > 0 for q in quadrature)
    assert quadrature == pytest.approx(_true_quadrature(mode))


@pytest.mark.parametrize("declared", [None, 1.0])
@pytest.mark.parametrize("mode", MODES)
def test_a_missing_or_wrong_declared_sign_shows_as_minus_q_like_on_the_bench(mode, declared):
    _in_phase, quadrature = _acquire(mode, declared)

    assert quadrature == pytest.approx(tuple(-q for q in _true_quadrature(mode)))


@pytest.mark.parametrize("mode", MODES)
def test_the_in_phase_channels_never_depend_on_the_sign(mode):
    assert _acquire(mode, -1.0)[0] == pytest.approx(_acquire(mode, None)[0])
