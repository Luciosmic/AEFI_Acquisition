---
type: value-object::solidai-ddd
tldr: "Turn the quadrature output sign declared on the mounted conditioning board into the factor applied to the quadrature voltages read by the ADC: the sign itself, or 1 when it is not declared."
code: ["[[src/domain/test_bench_configuration/value_objects/quadrature_sign_correction/quadrature_sign_correction.py]]"]
cause_de_changement: regle-metier
part_of: "[[src/domain/test_bench_configuration/bench_configuration_intention]]"
---
# quadrature_sign_correction — Intention

## Rationale

On 2026-11-27 the human found that every acquisition so far had its
quadrature channel inverted: the ADC reads −Q instead of Q. The conditioning
board outputs its quadrature channels with P and N pins swapped (to avoid a
track crossing) and the link to the conversion unit uses straight
connectors. The thesis keeps the convention $e^{+j\omega t}$ everywhere and
corrects the measured quadrature once, at the ADC reading. Without one rule
for that correction, each consumer (display, phase corrections, export)
would have to know the board's wiring, and a board whose sign is unknown
could be corrected on a guess.

## Responsibility

- Hold the sign the mounted conditioning board declares (−1 or +1), or
  `None` when it is not declared.
- `factor`: what multiplies each quadrature voltage read by the ADC. The ADC
  reads sign·Q and sign² = 1, so Q = sign·read. Not declared: 1, the reading
  is left as is.
- `is_declared`: whether the correction rests on a declared sign; the
  application warns the operator when it does not.
- Refuse any sign other than −1 or +1.

## Design

- `@dataclass(frozen=True)`, stdlib only.
- `from_declared(value)`: from the catalog value (`quadrature_output_sign`,
  a float or `None`).
- Applied by `QuadratureSignCorrectionHandler` (application) to the ADC
  adapter, which multiplies the three quadrature voltages of each sample.
