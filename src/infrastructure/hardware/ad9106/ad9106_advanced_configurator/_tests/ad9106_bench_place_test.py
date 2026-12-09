"""The AD9106 configurator sets the signal generation place of the bench."""

from domain.test_bench_configuration.value_objects.hardware_component_kind.hardware_component_kind import (
    HardwareComponentKind,
)
from infrastructure.hardware.ad9106.ad9106_advanced_configurator.ad9106_advanced_configurator import (
    AD9106AdvancedConfigurator,
)


def test_bench_place_is_the_signal_generation_chip():
    configurator = AD9106AdvancedConfigurator(controller=None, event_bus=None)

    assert configurator.bench_place is HardwareComponentKind.SIGNAL_GENERATION_CHIP
