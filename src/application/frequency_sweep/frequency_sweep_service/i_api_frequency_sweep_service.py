from abc import ABC, abstractmethod

from application.frequency_sweep.frequency_sweep_service.dtos.frequency_sweep_dtos import (
    FrequencySweepRequestDTO,
    InstrumentReferenceStateDTO,
)
from application.frequency_sweep.frequency_sweep_service.ports.i_frequency_sweep_output_port import IFrequencySweepOutputPort


class IApiFrequencySweepService(ABC):
    """
    Responsibility:
    - Inbound API contract for FrequencySweepService (presenter -> application).

    Rationale:
    - Hexagonal inbound port: the presenter drives the sweep through this inbound port, never through the concrete service, so the UI layer does not import the application implementation.

    Design:
    - Pure ABC. The outcome of start_sweep() arrives through the output port
      (the sweep runs in the background).
    """

    @abstractmethod
    def set_output_port(self, output_port: IFrequencySweepOutputPort) -> None: ...

    @abstractmethod
    def start_sweep(self, request: FrequencySweepRequestDTO) -> None: ...

    @abstractmethod
    def stop_sweep(self) -> None:
        """Stop after the frequency being acquired; what was acquired is exported."""

    @abstractmethod
    def use_last_instrument_reference_for_scans(self) -> None:
        """Subtract the last completed instrument reference from the next scans
        (refused through the output port if there is none)."""

    @abstractmethod
    def stop_using_instrument_reference_for_scans(self) -> None:
        """The next scans no longer subtract any reference."""

    @abstractmethod
    def get_instrument_reference_state(self) -> InstrumentReferenceStateDTO:
        """Query: the reference available for the scans, and the one subtracted."""
