---
type: value-object::solidai-ddd
tldr: "La réponse moyenne (I et Q par axe) d'un balayage terminé — référence instrument, fond ou mesure objet —, avec son mode, ses niveaux d'excitation, son rôle et sa hauteur de table ; la rend à une fréquence et un niveau donnés, la soustrait d'une mesure (signal utile) ou y rapporte une mesure (variation relative en phase et en quadrature)."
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
- `relative_change(mesure, f, mode, niveau S1-S2, niveau S3-S4)` : par axe x, y, z, R = S_mesure / S_référence(f) − 1 avec S = I + jQ, rendu en fractions (partie réelle : variation en phase avec la référence ; partie imaginaire : quadrature). `None` pour un axe dont la référence à `f` est faible (module < `WEAK_AXIS_FRACTION` = 5 % de l'axe le plus fort, par exemple Y en mode X_DIR) : un rapport à un signal presque nul ne veut rien dire. Mêmes refus que `expected_at`.
- Porter le rôle du balayage dont elle vient (`role` : référence instrument, fond, mesure objet — tout balayage terminé peut servir de référence) et la hauteur de table de ce balayage (`table_height_mm`, `None` si inconnue).
- `table_height_mismatch(hauteur)` : la phrase « référence à 600 mm, mesure à 982 mm » quand la hauteur de table d'une mesure diffère de celle de la référence de plus de `TABLE_HEIGHT_TOLERANCE_MM` (1 mm), sinon `None` (aussi quand l'une des deux hauteurs est inconnue). C'est un avertissement, pas un refus : la référence s'applique quand même.
- `describe()` : une ligne pour l'opérateur, qui dit le rôle et la hauteur de table : « fond f6abab00, table 982 mm — X_DIR, niveaux … ».

## Design

- `@dataclass(frozen=True)` ; l'invariant de construction refuse une référence vide, des fréquences non croissantes, des valeurs qui ne sont pas 6 par fréquence, une excitation éteinte.
- Interpolation de I et Q (pas du module et de la phase) : stable sur un axe dont le signal est proche de zéro.
- Pas d'extrapolation : hors plage, on refuse plutôt que deviner.
- Rapport complexe plutôt que différence : la variation relative en phase et en quadrature se lit directement en %, quel que soit le niveau du champ primaire à cette fréquence. L'axe faible est jugé sur la référence à la fréquence demandée, pas sur la mesure.
- Le nom `InstrumentReference` est gardé même quand la référence vient d'un fond ou d'une mesure objet : le rôle le dit.
- Domaine pur : bibliothèque standard et noyau partagé seulement.
