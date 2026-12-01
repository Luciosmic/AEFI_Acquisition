---
type: evenement-de-domaine::solidai-ddd
tldr: "Événement `quadrature_sign_correction_changed` : le facteur appliqué aux voies en quadrature lues par l'ADC a changé, ou le signe de la carte de conditionnement montée manque."
code: ["[[src/domain/shared_kernel/events/quadrature_sign_correction_changed/quadrature_sign_correction_changed.py]]"]
cause_de_changement: regle-metier
part_of: "[[src/domain/test_bench_configuration/value_objects/quadrature_sign_correction/quadrature_sign_correction_intention]]"
---
# quadrature_sign_correction_changed — Intention

## Rationale

La carte de conditionnement sort ses voies en quadrature broches P et N
échangées : l'ADC lit −Q. La correction s'applique une fois, à la lecture de
l'ADC, d'après le signe déclaré sur la carte montée. Sans un fait nommé,
l'opérateur ne voit pas qu'une carte sans signe déclaré laisse la quadrature
non corrigée, ni qu'un changement de carte a changé la correction.

## Responsibility

- `conditioning_board_name` : carte de conditionnement montée (`None` si aucune).
- `declared_sign` : signe déclaré sur la carte (−1 ou +1), `None` s'il ne l'est pas.
- `applied_factor` : facteur appliqué aux trois voies en quadrature (1 quand rien n'est déclaré).

## Design

- `@dataclass(frozen=True)` héritant de `DomainEvent`, publié sous le topic `quadraturesigncorrectionchanged`.
- Publié par `QuadratureSignCorrectionHandler` au démarrage et à chaque changement de l'état ; relayé au panneau Scan par `QuadratureSignPresenter`.
