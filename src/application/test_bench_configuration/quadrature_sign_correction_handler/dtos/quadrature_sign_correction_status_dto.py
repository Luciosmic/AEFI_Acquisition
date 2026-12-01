from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class QuadratureSignCorrectionStatusDTO:
    """The correction applied to the quadrature voltages read by the ADC —
    primitives only. `declared_sign` None: the mounted conditioning board (or no
    board) declares no sign, nothing is corrected, `where_to_enter` says where
    to declare it."""

    applied_factor: int = 1
    declared_sign: Optional[int] = None
    conditioning_board_name: Optional[str] = None
    where_to_enter: Optional[str] = None

    @property
    def is_declared(self) -> bool:
        return self.declared_sign is not None
