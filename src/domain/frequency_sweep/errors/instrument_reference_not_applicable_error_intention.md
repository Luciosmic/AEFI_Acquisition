---
type: atome::solidai-atome
tldr: "Nommer la promesse refusée : « une référence instrument ne s'applique que dans le mode, la plage de fréquences et le rapport de niveaux où elle tient »."
code: ["[[src/domain/frequency_sweep/errors/instrument_reference_not_applicable_error.py]]"]
cause_de_changement: regle-metier
---
# instrument_reference_not_applicable_error — Intention

## Rationale

Soustraire une référence acquise dans un autre mode d'excitation, ou hors de sa plage de fréquences, donnerait un « signal utile » faux sans que rien ne le signale à l'opérateur.

## Responsibility

- Nommer la promesse refusée : « une référence instrument ne s'applique que dans le mode, la plage de fréquences et le rapport de niveaux où elle tient ».

## Design

- Hérite de `ValueError` (convention `FrequencyNotInGridError`) ; porte l'id du balayage de référence et la raison, en clair pour l'opérateur.
