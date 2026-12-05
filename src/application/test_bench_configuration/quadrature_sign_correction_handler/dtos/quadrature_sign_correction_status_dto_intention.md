---
type: dto::solidai-hexagonal
tldr: "DTO `quadrature_sign_correction_status_dto` : le facteur appliqué aux voies en quadrature lues par l'ADC, le signe déclaré par la carte de conditionnement montée, et où le déclarer quand il manque."
code: "[[src/application/test_bench_configuration/quadrature_sign_correction_handler/dtos/quadrature_sign_correction_status_dto.py]]"
cause_de_changement: contrat
---
# quadrature_sign_correction_status_dto — Intention

## Rationale

L'interface doit avertir l'opérateur quand la quadrature n'est pas corrigée
faute de signe déclaré, et l'export doit écrire le signe appliqué. Les deux
lisent le même état, sans importer de type du domaine.

## Responsibility

- `applied_factor` : −1 ou +1, appliqué à chaque échantillon lu.
- `declared_sign` : signe déclaré sur la carte montée, `None` s'il ne l'est pas.
- `conditioning_board_name` : carte montée, `None` si aucune.
- `where_to_enter` : où déclarer le signe quand il manque.
- `is_declared` : la correction repose sur un signe déclaré.

## Design

- `@dataclass(frozen=True)`, primitives seulement. Valeur par défaut : aucune
  correction, rien de déclaré (l'état avant la première évaluation).
