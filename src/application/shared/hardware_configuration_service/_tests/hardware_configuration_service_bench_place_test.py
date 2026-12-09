"""The configuration of a hardware names the bench place it sets."""

from application.shared.hardware_configuration_service.dtos.bench_place_dto import BenchPlaceDTO
from application.shared.hardware_configuration_service.hardware_configuration_service import (
    HardwareConfigurationService,
)
from domain.test_bench_configuration.value_objects.hardware_component_kind.hardware_component_kind import (
    HardwareComponentKind,
)
from infrastructure.hardware.micro_controller.mcu_advanced_configurator.fake.fake_mcu_advanced_configurator import (
    MockHardwareAdvancedConfigurator,
)


def test_bench_place_is_given_with_the_catalog_kind_key_and_label():
    service = HardwareConfigurationService(
        [MockHardwareAdvancedConfigurator("ads131a04", bench_place=HardwareComponentKind.ADC)]
    )

    assert service.get_bench_place("ads131a04") == BenchPlaceDTO(
        kind_key="adc", label="Convertisseur Analogique Numérique"
    )


def test_hardware_without_bench_place_gives_none():
    service = HardwareConfigurationService([MockHardwareAdvancedConfigurator("arcus")])

    assert service.get_bench_place("arcus") is None
