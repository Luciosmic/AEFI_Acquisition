from dataclasses import dataclass, field
from typing import Any, Dict, Optional, Tuple

import numpy as np

from .jump_compensation_dto import JumpCompensationDTO
from .primary_field_reference_dto import PrimaryFieldReferenceDTO


@dataclass(frozen=True, eq=False)
class FieldMapDTO:
    """A stored step ready to draw: one 2D grid per channel, the extent [left, right, bottom, top] and the metadata stored with it."""

    step_name: str
    grids: Dict[str, np.ndarray]
    extent: Tuple[float, float, float, float]
    metadata: Dict[str, Any] = field(default_factory=dict)  # as stored: rotation angles among others
    primary_field_reference: Optional[PrimaryFieldReferenceDTO] = None  # None before the calibration, or not stored
    jump_compensation: Optional[JumpCompensationDTO] = None  # None before the calibration, or for an older file
