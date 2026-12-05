from dataclasses import dataclass
from typing import Optional

_SIGNS = (-1, 1)


@dataclass(frozen=True)
class QuadratureSignCorrection:
    """Correction of the quadrature channels read by the ADC, from the sign the
    mounted conditioning board declares for its quadrature outputs (see
    quadrature_sign_correction_intention.md)."""

    declared_sign: Optional[int]  # -1 or +1 declared on the board; None = not declared

    def __post_init__(self) -> None:
        if self.declared_sign is not None and self.declared_sign not in _SIGNS:
            raise ValueError(f"quadrature output sign must be -1 or +1, got {self.declared_sign}")

    @staticmethod
    def from_declared(value: Optional[float]) -> "QuadratureSignCorrection":
        """From the catalog value of the conditioning board (a float, or None)."""
        if value is None:
            return QuadratureSignCorrection(None)
        if value not in _SIGNS:
            raise ValueError(f"quadrature output sign must be -1 or +1, got {value}")
        return QuadratureSignCorrection(int(value))

    @property
    def is_declared(self) -> bool:
        return self.declared_sign is not None

    @property
    def factor(self) -> int:
        """What multiplies each quadrature voltage read by the ADC. The ADC reads
        sign * Q and sign * sign = 1, so Q = sign * read. Not declared: 1, the
        reading is left as is (never corrected on a guess)."""
        return self.declared_sign if self.declared_sign is not None else 1
