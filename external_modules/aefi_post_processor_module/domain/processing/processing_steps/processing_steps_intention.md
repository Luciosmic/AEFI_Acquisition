---
type: atome::solidai-atome
tldr: "Fixer les noms, l'ordre et les paramètres gelés des six étapes du traitement, pour que tous les couches parlent des mêmes."
code: ["[[external_modules/aefi_post_processor_module/domain/processing/processing_steps/processing_steps.py]]"]
cause_de_changement: regle-metier
---
# processing_steps — Intention

## Rationale

Les noms d'étapes étaient des chaînes écrites à la main dans le pipeline, le lecteur de fichiers et la visualisation. Une faute de frappe ne donnait aucune erreur, et l'ordre des étapes n'existait qu'à l'intérieur d'une méthode du pipeline.

## Responsibility

- Nommer les six étapes (`preprocessed`, `phase_calibrated`, `amplitude_subtracted`, `line_compensated`, `rotated_frame`, `interpolated`) et leur ordre, liste fermée. `line_compensated` n'est rangée que si les lignes ont été compensées, comme `rotated_frame` que si des angles sont donnés.
- Refuser un nom inconnu (`step_index`).
- Porter les paramètres d'un traitement dans un objet gelé : largeur du bord qui sert de référence, compensation des sauts, compensation par ligne de scan et nombre de points de chaque bout, méthode d'interpolation, taille de grille, angles de rotation.

## Design

- Constantes et un tuple `STEP_NAMES` ; `ProcessingParameters` est une `@dataclass(frozen=True)`.
- Les valeurs par défaut sont celles de `ProcessingPipeline`, pour que le service de la tranche 1.4 rejoue le même traitement.
