from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class JumpCompensationDTO:
    """What was done about the jumps of the primary field during the scan of a shown step."""

    applied: bool
    reason: str = ''  # why the single reference was kept, when not applied
    compensated_jumps: int = 0
    empty_points: int = 0  # measured, but left without a value next to a jump
    filled_points: int = 0  # of the shown step: drawn by interpolation over the empty ones
