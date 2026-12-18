---
type: atome::solidai-atome
tldr: "DTO `frequency_sweep_dtos` : `FrequencySweepRequestDTO` : la demande de l'opérateur (rôle, bornes et nombre de fréquences, N par fréquence, hauteur de la table, opérateur)."
code: ["[[src/application/frequency_sweep/frequency_sweep_service/dtos/frequency_sweep_dtos.py]]"]
cause_de_changement: orchestration
---
# frequency_sweep_dtos — Intention

## Rationale

Le panneau et l'export ne doivent dépendre ni de l'agrégat `FrequencySweep` ni de ses value objects : la frontière du service ne laisse passer que des primitives.

## Responsibility

- `FrequencySweepRequestDTO` : la demande de l'opérateur (rôle, bornes et nombre de fréquences, N par fréquence, hauteur de la table, opérateur). Ses valeurs par défaut sont la seule source des valeurs pré-remplies du panneau.
- `FrequencyPointDTO` : une fréquence acquise (moyenne et écart-type des 6 voies, décalage de phase de la référence de détection synchrone appliqué à cette fréquence) et, quand une référence active s'applique au balayage, `relative_to_reference` : par axe X, Y, Z, la variation relative (partie réelle, partie imaginaire) en fractions, `None` pour un axe faible ou une fréquence hors de la plage de la référence ; le champ entier est `None` quand aucune référence ne s'applique.
- `FrequencySweepSampleDTO` : un échantillon brut gardé, pour l'export.
- `FrequencySweepResultDTO` : le balayage tel qu'il s'est terminé, avec son statut, son dossier d'export et `reference_note` : ce que l'opérateur doit lire sur la référence du tracé (référence non appliquée et pourquoi, hauteur de table différente), `None` sans référence active.
- `InstrumentReferenceStateDTO` : la référence proposée (dernier balayage terminé, quel que soit son rôle) et la référence active, en clair.
- `VALUE_CHANNELS` : l'ordre des 6 valeurs de chaque tuple ; `ROLE_LABELS` : identifiants stables des rôles et leurs libellés.

## Design

- `@dataclass(frozen=True)`, primitives seulement.
- Les nouveaux champs (`relative_to_reference`, `reference_note`) ont une valeur par défaut `None` : l'export, qui nomme ses colonnes une à une, ne les voit pas et reste brut.
- Le rôle voyage par son identifiant stable (valeur de `FrequencySweepRole`) ; le service le traduit.
- Bornes par défaut (100 Hz à 10 kHz, 21 fréquences) : point de départ à corriger au premier essai au banc.
