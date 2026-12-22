---
type: atome::solidai-atome
tldr: "Donner à chaque point d'un scan dont le champ primaire a sauté sa propre référence, raccordée au bord, ou dire pourquoi la référence unique reste."
code: ["[[external_modules/aefi_post_processor_module/domain/processing/jump_compensator/jump_compensator.py]]"]
cause_de_changement: regle-metier
---
# jump_compensator — Intention

## Rationale

Trouver un saut ne suffit pas : chaque point doit être comparé au champ primaire qui régnait quand il a été mesuré. Moyenner le bord de chaque zone donnerait à chaque zone une référence lue sur un bord différent, et l'écart entre les deux bords resterait sur la carte. Un point mesuré pendant que le niveau changeait n'a, lui, aucune référence sûre : le présenter comme mesuré mentirait.

## Responsibility

- Rendre la référence de chaque point (H, W, 6) : celle de la zone principale, lue sur son bord, et pour les autres zones la même, décalée du saut lu sur le bord des deux côtés de la période instable (le « raccord »).
- Dans une période instable, suivre le niveau ligne par ligne sur les bouts des lignes, situer la rupture dans une ligne quand les deux lectures s'accordent, et laisser vides (NaN) les points où le niveau changeait ou une bascule que le bord ne voit pas.
- Dire pourquoi la référence unique du bord reste : scan non numéroté, incomplet, aux numéros répétés, non acquis ligne par ligne (`scan_path`), trop petit, sans saut, ou sans zone stable.

## Design

- La zone principale est la plus longue ; ses angles et son vecteur sont ceux que la chaîne range avec les étapes.
- Les ruptures se situent avec la moyenne de chaque zone, comme dans l'étude ; les niveaux viennent des références raccordées. Le résultat redonne les cartes et les points vides de l'étude sur la bouteille enterrée (2 sauts, 32 points vides), le cylindre en Téflon (1 saut, 129 points vides) et le cylindre métallique (aucun saut).
- `compensate_jumps` ne lève pas d'erreur pour un scan refusé : la raison suffit à l'appelant pour garder le calcul d'avant, inchangé.
