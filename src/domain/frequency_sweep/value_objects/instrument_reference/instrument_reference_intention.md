---
type: value-object::solidai-ddd
tldr: "La réponse propre de l'instrument (I et Q par axe) mesurée par un balayage référence instrument terminé, avec son mode et ses niveaux d'excitation ; la rend à une fréquence et un niveau donnés, et la soustrait d'une mesure pour donner le signal utile."
code: ["[[src/domain/frequency_sweep/value_objects/instrument_reference/instrument_reference.py]]"]
cause_de_changement: regle-metier
part_of: "[[src/domain/frequency_sweep/frequency_sweep_intention]]"
---
# instrument_reference — Intention

## Rationale

Sans objet, le capteur mesure déjà un signal : le champ primaire que l'instrument produit lui-même, qui varie avec la fréquence (×0,4 et +58° de phase à 1 kHz par rapport à 10 kHz, mesuré le 2026-12-09). Sur un scan, ce signal masque celui de l'objet. Sans une référence soustraite au bon niveau et à la bonne fréquence, l'opérateur ne voit le signal utile qu'après un post-traitement.

## Responsibility

- Porter la référence : id du balayage, mode d'excitation, niveaux appliqués S1-S2 et S3-S4, fréquences croissantes et les 6 valeurs moyennes (ordre `CHANNELS`) à chacune.
- `expected_at(f, mode, niveau S1-S2, niveau S3-S4)` : la référence à `f`, I et Q interpolés linéairement en log f entre les deux fréquences voisines, multipliée par le rapport des niveaux appliqués (hypothèse : signal linéaire en l'amplitude du champ primaire, vérifiée à 1-2 % près entre les niveaux 3 et 20 le 2026-12-09).
- Refuser (`InstrumentReferenceNotApplicableError`) : un autre mode, une fréquence hors de la plage mesurée, des niveaux S1-S2 et S3-S4 qui ne sont pas dans le même rapport qu'à la référence (1 % près), une paire éteinte dans la référence et allumée ensuite, une excitation éteinte.
- `useful_signal(mesure, …)` : la mesure moins la référence, voie par voie.
- `describe()` : une ligne pour l'opérateur.

## Design

- `@dataclass(frozen=True)` ; l'invariant de construction refuse une référence vide, des fréquences non croissantes, des valeurs qui ne sont pas 6 par fréquence, une excitation éteinte.
- Interpolation de I et Q (pas du module et de la phase) : stable sur un axe dont le signal est proche de zéro.
- Pas d'extrapolation : hors plage, on refuse plutôt que deviner.
- Domaine pur : bibliothèque standard et noyau partagé seulement.
