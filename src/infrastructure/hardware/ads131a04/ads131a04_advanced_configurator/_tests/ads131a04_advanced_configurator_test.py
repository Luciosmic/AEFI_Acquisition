"""The ADS131A04 configurator sets the ADC place of the bench."""

from domain.test_bench_configuration.value_objects.hardware_component_kind.hardware_component_kind import (
    HardwareComponentKind,
)
from infrastructure.hardware.ads131a04.ads131a04_advanced_configurator.ads131a04_advanced_configurator import (
    ADS131A04AdvancedConfigurator,
)


def test_bench_place_is_the_adc():
    configurator = ADS131A04AdvancedConfigurator(adapter=None, controller=None)

    assert configurator.bench_place is HardwareComponentKind.ADC
