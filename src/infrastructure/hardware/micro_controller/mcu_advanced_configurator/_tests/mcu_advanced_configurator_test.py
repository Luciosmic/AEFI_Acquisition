"""The MCU configurator sets the microcontroller place of the bench."""

from domain.test_bench_configuration.value_objects.hardware_component_kind.hardware_component_kind import (
    HardwareComponentKind,
)
from infrastructure.hardware.micro_controller.mcu_advanced_configurator.mcu_advanced_configurator import (
    MCUAdvancedConfigurator,
)


def test_bench_place_is_the_microcontroller():
    configurator = MCUAdvancedConfigurator(serial_communicator=None)

    assert configurator.bench_place is HardwareComponentKind.MICROCONTROLLER
