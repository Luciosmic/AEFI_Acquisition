from abc import ABC, abstractmethod


class IQuadratureSignCorrectionPort(ABC):
    """Outbound port: the ADC reading multiplies its three quadrature voltages by
    the factor it was given (see i_quadrature_sign_correction_port_intention.md)."""

    @abstractmethod
    def set_quadrature_correction_factor(self, factor: int) -> None:
        """factor: -1 or +1, applied to every sample read from now on."""

    @abstractmethod
    def get_quadrature_correction_factor(self) -> int:
        """The factor applied to the samples read now."""
