---
type: atome::solidai-atome
tldr: "Retrancher à tout le champ le champ primaire lu au bord du scan, en phase et en quadrature, pour ne garder que la perturbation."
code: ["[[external_modules/aefi_post_processor_module/domain/processing/amplitude_subtractor/amplitude_subtractor.py]]"]
cause_de_changement: regle-metier
---
# amplitude_subtractor — Intention

## Rationale

Le champ primaire de la source domine la mesure. Sans le soustraire, la perturbation due à l'objet reste noyée dans un fond plusieurs fois plus grand, et deux scans ne se comparent pas.

## Responsibility

- Lire la référence du bord (`border_reference`) du champ qu'on lui donne, déjà calé en phase dans la chaîne.
- La soustraire à chaque point, voie par voie, en phase et en quadrature : celle que la calibration laisse au bord d'une voie faible appartient aussi au champ primaire.
- Rendre le champ soustrait et le vecteur retranché ; un canal sans aucun point compte pour zéro.

## Design

- Classe `PrimaryFieldAmplitudeSubtractor(border_width)`. La rotation de phase est linéaire et garde les points manquants : la moyenne du bord du champ calé est la référence de la calibration, tournée.
