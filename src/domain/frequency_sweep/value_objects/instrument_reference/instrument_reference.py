"""InstrumentReference value object (see instrument_reference_intention.md)."""

import math
from dataclasses import dataclass
from typing import Dict, Mapping, Optional, Tuple

from domain.frequency_sweep.errors.instrument_reference_not_applicable_error import InstrumentReferenceNotApplicableError
from domain.shared_kernel.excitation.value_objects.excitation_mode import ExcitationMode

# Order of the 6 values of every measurement tuple (sensor frame, volts) —
# the order of the sweep's points.
CHANNELS = ("x_in_phase", "y_in_phase", "z_in_phase", "x_quadrature", "y_quadrature", "z_quadrature")

# Two excitation pairs are in the same level ratio as the reference within this relative gap.
LEVEL_RATIO_TOLERANCE = 0.01
# An axis whose reference is below this fraction of the strongest axis carries almost no primary
# field (e.g. Y in X_DIR mode): a ratio to it means nothing.
WEAK_AXIS_FRACTION = 0.05
# Two table heights (operator readings, mm) are the same within this gap.
TABLE_HEIGHT_TOLERANCE_MM = 1.0
AXES = ("x", "y", "z")
_ROLE_LABELS = {"instrument_reference": "référence instrument", "background": "fond", "object_measurement": "mesure objet"}


@dataclass(frozen=True)
class InstrumentReference:
    """The mean response (I and Q per axis, V) measured by a completed sweep
    (instrument reference, background or object measurement), with the
    excitation it was measured under. Frequencies strictly increasing."""

    sweep_id: str
    mode: ExcitationMode
    applied_level_s1_s2_percent: float
    applied_level_s3_s4_percent: float
    frequencies_hz: Tuple[float, ...]
    values_v: Tuple[Tuple[float, ...], ...]
    # Role of the sweep it comes from (any completed sweep can serve: instrument reference,
    # background, object measurement) and the table height it was measured at (None: unknown).
    role: str = "instrument_reference"
    table_height_mm: Optional[float] = None

    def __post_init__(self) -> None:
        if not self.frequencies_hz:
            raise ValueError("an instrument reference needs at least one frequency")
        if len(self.values_v) != len(self.frequencies_hz) or any(len(v) != len(CHANNELS) for v in self.values_v):
            raise ValueError("an instrument reference needs the 6 values at each of its frequencies")
        if any(f <= 0 for f in self.frequencies_hz) or any(
            b <= a for a, b in zip(self.frequencies_hz, self.frequencies_hz[1:])
        ):
            raise ValueError("instrument reference frequencies must be positive and strictly increasing")
        if self.applied_level_s1_s2_percent <= 0 and self.applied_level_s3_s4_percent <= 0:
            raise ValueError("an instrument reference is measured with the excitation on")

    def expected_at(
        self, frequency_hz: float, mode: ExcitationMode, level_s1_s2_percent: float, level_s3_s4_percent: float
    ) -> Dict[str, float]:
        """The reference at `frequency_hz` (I and Q interpolated linearly in
        log f between its two neighbours), scaled by the applied excitation
        level: the signal is taken as linear in the primary field amplitude."""
        if mode != self.mode:
            raise InstrumentReferenceNotApplicableError(
                self.sweep_id, f"mode d'excitation {mode.name}, la référence est en {self.mode.name}"
            )
        scale = self._level_scale(level_s1_s2_percent, level_s3_s4_percent)
        low, high = self.frequencies_hz[0], self.frequencies_hz[-1]
        tolerance = 1e-9 * high
        if frequency_hz < low - tolerance or frequency_hz > high + tolerance:
            raise InstrumentReferenceNotApplicableError(
                self.sweep_id, f"{frequency_hz:g} Hz hors de la plage de la référence ({low:g} – {high:g} Hz)"
            )
        values = self._interpolate(min(max(frequency_hz, low), high))
        return {channel: scale * value for channel, value in zip(CHANNELS, values)}

    def useful_signal(
        self,
        measured: Mapping[str, float],
        frequency_hz: float,
        mode: ExcitationMode,
        level_s1_s2_percent: float,
        level_s3_s4_percent: float,
    ) -> Dict[str, float]:
        """Measured minus the reference at this frequency and level, per channel."""
        expected = self.expected_at(frequency_hz, mode, level_s1_s2_percent, level_s3_s4_percent)
        return {channel: measured[channel] - expected[channel] for channel in CHANNELS}

    def relative_change(
        self,
        measured: Mapping[str, float],
        frequency_hz: float,
        mode: ExcitationMode,
        level_s1_s2_percent: float,
        level_s3_s4_percent: float,
    ) -> Dict[str, Optional[Tuple[float, float]]]:
        """Per axis (AXES), R = S_measured / S_reference(f) − 1 with S = I + jQ,
        as (real, imaginary) fractions: the change in phase with the reference
        and in quadrature. None for an axis whose reference is weak (below
        WEAK_AXIS_FRACTION of the strongest axis at this frequency)."""
        expected = self.expected_at(frequency_hz, mode, level_s1_s2_percent, level_s3_s4_percent)
        references = {axis: complex(expected[f"{axis}_in_phase"], expected[f"{axis}_quadrature"]) for axis in AXES}
        strongest = max(abs(value) for value in references.values())
        change: Dict[str, Optional[Tuple[float, float]]] = {}
        for axis, reference in references.items():
            if strongest <= 0 or abs(reference) < WEAK_AXIS_FRACTION * strongest:
                change[axis] = None
                continue
            ratio = complex(measured[f"{axis}_in_phase"], measured[f"{axis}_quadrature"]) / reference - 1
            change[axis] = (ratio.real, ratio.imag)
        return change

    def table_height_mismatch(self, table_height_mm: Optional[float]) -> Optional[str]:
        """The two table heights in clear when they differ by more than
        TABLE_HEIGHT_TOLERANCE_MM; None when they match or one is unknown."""
        if self.table_height_mm is None or table_height_mm is None:
            return None
        if abs(table_height_mm - self.table_height_mm) <= TABLE_HEIGHT_TOLERANCE_MM:
            return None
        return f"référence à {self.table_height_mm:g} mm, mesure à {table_height_mm:g} mm"

    def describe(self) -> str:
        """One line for the operator: role, sweep, table height, mode, levels, range."""
        label = f"{_ROLE_LABELS.get(self.role, self.role)} {self.sweep_id[:8]}"
        if self.table_height_mm is not None:
            label += f", table {self.table_height_mm:g} mm"
        return (
            f"{label} — {self.mode.name}, niveaux {self.applied_level_s1_s2_percent:.3g} / "
            f"{self.applied_level_s3_s4_percent:.3g} %, {_hz(self.frequencies_hz[0])} – {_hz(self.frequencies_hz[-1])}"
        )

    # -- internals ----------------------------------------------------------------

    def _level_scale(self, level_s1_s2: float, level_s3_s4: float) -> float:
        ratios = []
        for reference_level, level in (
            (self.applied_level_s1_s2_percent, level_s1_s2),
            (self.applied_level_s3_s4_percent, level_s3_s4),
        ):
            if reference_level > 0:
                ratios.append(level / reference_level)
            elif level != 0:
                raise InstrumentReferenceNotApplicableError(
                    self.sweep_id, "niveaux : une paire éteinte dans la référence est allumée dans le scan"
                )
        scale = sum(ratios) / len(ratios)
        if scale <= 0:
            raise InstrumentReferenceNotApplicableError(self.sweep_id, "excitation éteinte")
        if any(abs(r - scale) > LEVEL_RATIO_TOLERANCE * scale for r in ratios):
            raise InstrumentReferenceNotApplicableError(
                self.sweep_id, "niveaux S1-S2 et S3-S4 pas dans le même rapport que dans la référence"
            )
        return scale

    def _interpolate(self, frequency_hz: float) -> Tuple[float, ...]:
        frequencies = self.frequencies_hz
        if len(frequencies) == 1:
            return self.values_v[0]
        for i in range(len(frequencies) - 1):
            if frequency_hz <= frequencies[i + 1]:
                break
        f0, f1 = frequencies[i], frequencies[i + 1]
        t = (math.log(frequency_hz) - math.log(f0)) / (math.log(f1) - math.log(f0))
        return tuple(a + t * (b - a) for a, b in zip(self.values_v[i], self.values_v[i + 1]))


def _hz(frequency_hz: float) -> str:
    return f"{frequency_hz / 1000:g} kHz" if frequency_hz >= 1000 else f"{frequency_hz:g} Hz"
