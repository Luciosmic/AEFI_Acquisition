"""The bench has no place for the Arcus motion controller yet."""

from infrastructure.hardware.arcus_performax_4ex.arcus_advanced_configuration.arcus_advanced_configuration import (
    ArcusPerformax4EXAdvancedConfigurator,
)


def test_arcus_has_no_bench_place():
    configurator = ArcusPerformax4EXAdvancedConfigurator(controller=None)

    assert configurator.bench_place is None
