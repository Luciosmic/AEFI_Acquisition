import logging
from dataclasses import replace

from application.shared.excitation_configuration_service.ports.i_excitation_port import IExcitationPort
from domain.shared_kernel.excitation.value_objects.excitation_parameters import ExcitationParameters
from domain.shared_kernel.excitation.value_objects.excitation_level import ExcitationLevel
from application.shared.excitation_configuration_service.dtos.applied_excitation_dto import AppliedExcitationDTO
from infrastructure.hardware.ad9106.adapter_excitation_configuration_ad9106.adapter_excitation_configuration_ad9106 import (
    AdapterExcitationConfigurationAD9106,
)

logger = logging.getLogger(__name__)

class MockExcitationPort(IExcitationPort):
    """
    Mock implementation of the Excitation Port.
    """

    def __init__(self) -> None:
        self.last_parameters: ExcitationParameters | None = None
        self.linked: bool = True

    def apply_excitation(self, params: ExcitationParameters) -> AppliedExcitationDTO:
        logger.info(
            f"apply_excitation: {params.mode.name}, "
            f"Level S1-S2={params.level_s1_s2.value}%, Level S3-S4={params.level_s3_s4.value}%, Freq={params.frequency}Hz"
        )
        old_params = self.last_parameters
        self.last_parameters = params
        if old_params:
            logger.debug(f"apply_excitation: Previous: {old_params.mode.name} -> New: {params.mode.name}")
        logger.debug("apply_excitation: last_parameters updated, ready for next acquisition")
        # Same rounding as the real adapter: the DDS keeps multiples of 16 of the gain code.
        real = AdapterExcitationConfigurationAD9106
        code_s1_s2 = real.gain_code(params.level_s1_s2.value)
        code_s3_s4 = real.gain_code(params.level_s3_s4.value)
        return AppliedExcitationDTO(
            level_s1_s2_percent=real.applied_level_percent(code_s1_s2),
            level_s3_s4_percent=real.applied_level_percent(code_s3_s4),
            gain_code_s1_s2=code_s1_s2,
            gain_code_s3_s4=code_s3_s4,
        )

    def set_gain(self, level_s1_s2_percent: float, level_s3_s4_percent: float) -> None:
        if self.last_parameters is None:
            return
        self.last_parameters = replace(
            self.last_parameters,
            level_s1_s2=ExcitationLevel(level_s1_s2_percent),
            level_s3_s4=ExcitationLevel(level_s3_s4_percent),
        )
        logger.info(f"set_gain: S1-S2={level_s1_s2_percent}%, S3-S4={level_s3_s4_percent}%")

    def set_link_dds1_dds2(self, linked: bool) -> None:
        self.linked = linked
        logger.info(f"set_link_dds1_dds2: {linked}")
