import logging
from typing import Dict, Any, List, Optional
from domain.test_bench_configuration.value_objects.hardware_component_kind.hardware_component_kind import (
    HardwareComponentKind,
)
from application.shared.hardware_configuration_service.ports.i_hardware_advanced_configurator import IHardwareAdvancedConfigurator
from domain.shared_kernel.value_objects.hardware_configuration.hardware_advanced_parameter_schema import (
    HardwareAdvancedParameterSchema,
    NumberParameterSchema,
    BooleanParameterSchema,
    EnumParameterSchema
)

logger = logging.getLogger(__name__)

class MockHardwareAdvancedConfigurator(IHardwareAdvancedConfigurator):
    """
    Mock Advanced Hardware Configurator.

    Responsibility:
    - Allow testing of "Advanced Settings" UI without real hardware.
    - Exposes representative parameters matching real hardware structure:
      * Number parameters (like n_avg)
      * Boolean parameters (like high_resolution, negative_charge_pump)
      * Enum parameters (like reference_voltage, oversampling_ratio)
    - Groups parameters by category (similar to ADS131A04 and MCU configurators)
    """

    def __init__(
        self, hardware_id: str = "mock_advanced_hw", bench_place: Optional[HardwareComponentKind] = None
    ) -> None:
        self._bench_place = bench_place
        self._hardware_id = hardware_id
        self.last_config: Dict[str, Any] = {}
        # We can store state here if needed
        self.applied_params: Dict[str, Any] = {}

    @property
    def hardware_id(self) -> str:
        return self._hardware_id

    @property
    def display_name(self) -> str:
        return "Mock Advanced Hardware"

    @property
    def bench_place(self) -> Optional[HardwareComponentKind]:
        return self._bench_place

    @staticmethod
    def get_parameter_specs() -> List[HardwareAdvancedParameterSchema]:
        """
        Return mock parameter specs that represent the structure of real hardware.
        Includes examples of all parameter types used in ADS131A04 and MCU configurators.
        """
        return [
            # Number Parameter (like MCU n_avg)
            NumberParameterSchema(
                key="n_avg",
                display_name="Acquisition Averaging (n_avg)",
                description="Number of samples to average. Higher values reduce noise but increase acquisition time.",
                default_value=1,
                min_value=1,
                max_value=127,
                unit="samples",
                group="Acquisition"
            ),
            
            # Boolean Parameters (like ADS131A04 negative_charge_pump, high_resolution)
            BooleanParameterSchema(
                key="high_resolution",
                display_name="High Resolution Mode (HRM)",
                description="High-resolution mode (better accuracy) or Low-power mode (lower power consumption).",
                default_value=True,
                group="Reference Configuration"
            ),
            BooleanParameterSchema(
                key="negative_charge_pump",
                display_name="Negative Charge Pump (VNCPEN)",
                description="Enable negative charge pump for unipolar power supply.",
                default_value=False,
                group="Reference Configuration"
            ),
            
            # Enum Parameters (like ADS131A04 reference_voltage, reference_source, oversampling_ratio)
            EnumParameterSchema(
                key="reference_voltage",
                display_name="Reference Voltage Level (VREF_4V)",
                description="REFP reference voltage level when using internal reference.",
                default_value="2.442V",
                choices=("2.442V", "4.0V"),
                group="Reference Configuration"
            ),
            EnumParameterSchema(
                key="reference_source",
                display_name="Reference Source (INT_REFEN)",
                description="Internal or external reference voltage.",
                default_value="Internal",
                choices=("External", "Internal"),
                group="Reference Configuration"
            ),
            EnumParameterSchema(
                key="oversampling_ratio",
                display_name="Oversampling Ratio (OSR)",
                description="Determines data rate and noise performance.",
                default_value="4096",
                choices=("32", "48", "64", "96", "128", "192", "200", "256", "384", "400", "512", "768", "800", "1024", "2048", "4096"),
                group="Global"
            )
        ]

    def apply_config(self, config: Dict[str, Any]) -> None:
        """
        Apply configuration (mock implementation).

        Args:
            config: Dictionary of parameter values keyed by parameter key.
        """
        logger.info(f"apply_config: Applying config: {config}")
        self.last_config = dict(config)
        self.applied_params.update(config)

    def save_config_as_default(self, config: Dict[str, Any]) -> None:
        logger.info(f"save_config_as_default: Saving as default: {config}")

    def reset_to_default(self) -> None:
        """get_parameter_specs() here reads only in-memory hardcoded specs
        (no default+last resolution), so its default_value already IS the
        pure default — safe to feed straight into apply_config()."""
        flat_config = {spec.key: spec.default_value for spec in self.get_parameter_specs()}
        self.apply_config(flat_config)
