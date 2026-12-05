from dataclasses import dataclass
from typing import Optional

from domain.shared_kernel.events.domain_event.domain_event import DomainEvent


@dataclass(frozen=True)
class QuadratureSignCorrectionChanged(DomainEvent):
    """Event published when the factor applied to the quadrature voltages read by
    the ADC changes, or when the mounted conditioning board's sign is found
    missing (declared_sign None: nothing is corrected)."""

    conditioning_board_name: Optional[str]
    declared_sign: Optional[int]
    applied_factor: int
