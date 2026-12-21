"""
PrimaryFieldAmplitudeSubtractor - Subtracts the primary field, read on the border of the scan.
See amplitude_subtractor_intention.md.
"""

from typing import Tuple

import numpy as np

from ..border_reference.border_reference import DEFAULT_BORDER_WIDTH, border_reference


class PrimaryFieldAmplitudeSubtractor:
    """Subtracts from every point the border reference of each channel, in phase and in quadrature."""

    def __init__(self, border_width: int = DEFAULT_BORDER_WIDTH):
        self.border_width = border_width

    def subtract_primary_field(self, data: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """The scan (H, W, C) without its primary field, and the vector (C,) subtracted: 0 for a channel never read."""
        vector = np.nan_to_num(border_reference(data, self.border_width).vector, nan=0.0)
        return data - vector, vector
