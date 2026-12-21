from dataclasses import dataclass
from typing import Optional, Tuple


@dataclass(frozen=True)
class PrimaryFieldReferenceDTO:
    """Where the primary field of a processed file was read: the border of the scan, or one pixel in an older file."""

    method: str  # 'border' or 'pixel'
    border_width: Optional[int] = None  # rings used, for 'border'
    pixel: Optional[Tuple[int, int]] = None  # (row, column), for 'pixel'
    axes_with_mean_angle: Tuple[str, ...] = ()  # weak axes, turned by the mean angle of the others
