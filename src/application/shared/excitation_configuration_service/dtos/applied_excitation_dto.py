"""The excitation the DDS really applies, after the hardware rounding."""

from dataclasses import dataclass


@dataclass(frozen=True)
class AppliedExcitationDTO:
    """Levels the excitation hardware applies, for one requested excitation.

    The DDS gain is a register code: the AD9106 keeps only its multiples of 16
    (bits [3:0] ignored), so a requested level of 20 % is applied as 19.83 %.
    `level_*_percent` is the applied level, on the same scale as the requested
    one; `gain_code_*` is the effective DDS gain code behind it, as written by
    the adapter (S1/S2 = DDS2 generator, S3/S4 = DDS1 generator).
    """

    level_s1_s2_percent: float
    level_s3_s4_percent: float
    gain_code_s1_s2: int
    gain_code_s3_s4: int

    @staticmethod
    def off() -> "AppliedExcitationDTO":
        return AppliedExcitationDTO(0.0, 0.0, 0, 0)
