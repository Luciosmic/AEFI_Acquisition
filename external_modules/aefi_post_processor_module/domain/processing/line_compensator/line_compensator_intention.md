---
type: atome::solidai-atome
tldr: "Retirer de chaque ligne de scan la ligne de base droite qui joint ses deux bouts, et dire pour chaque ligne le champ primaire et la ligne de base lus à ses bouts, ou pourquoi aucune ligne n'est compensée."
code: ["[[external_modules/aefi_post_processor_module/domain/processing/line_compensator/line_compensator.py]]"]
cause_de_changement: regle-metier
---
# line_compensator — Intention

## Rationale

Le champ primaire dérive pendant un scan : chaque passage de l'axe rapide est mesuré à un autre moment, sur un autre niveau, et la référence unique du bord laisse cet écart sur la carte, en bandes d'une ligne à l'autre et en pente le long d'une ligne. Une correction qui supposerait la forme de l'objet ne vaudrait que pour cet objet. La ligne de scan est l'unité de temps du banc : sans elle, la dérive ne se lit nulle part, et la thèse ne peut pas dire quel champ primaire régnait au début et à la fin de chaque passage.

## Responsibility

- Pour chaque ligne et chaque voie, retirer la ligne de base linéaire selon la coordonnée de parcours qui passe par la moyenne des `end_points` premiers points et par celle des `end_points` derniers, les points vides (NaN) laissés hors des moyennes.
- Laisser telle quelle, et signaler, une ligne dont un bout n'a aucun point valide.
- Rendre pour chaque ligne : son rang dans le temps, sa coordonnée, son sens de parcours, le premier et le dernier numéro d'acquisition, et à chaque bout la coordonnée, le nombre de points valides, le champ primaire lu avant la soustraction de la référence et la ligne de base retirée, en complexe I + iQ par voie.
- Dire pourquoi rien n'est compensé : scan non numéroté, incomplet, aux numéros répétés, non acquis ligne par ligne (`scan_path`), ou lignes plus courtes que leurs deux bouts.

## Design

- L'hypothèse est écrite (`HYPOTHESIS`) : les `end_points` points de chaque bout sont hors du champ de l'objet. Si elle tombe, l'objet entre dans la ligne de base et la compensation l'efface en partie.
- Les bouts suivent l'ordre du temps (`scan_path`) ; la ligne de base ne dépend que de la coordonnée, donc du même résultat dans les deux sens. Elle est linéaire : la retirer avant ou après la rotation du repère revient au même, sauf pour les points vides, qui ne comptent pas dans les moyennes.
- `compensate_lines` ne lève pas d'erreur pour un scan refusé : la raison suffit à l'appelant pour garder la carte d'avant, inchangée. `end_points` < 1 lève `ValueError`.
- La valeur par défaut, 3 points, est celle de l'étude « corrections du scan indépendantes de l'objet » d'AEFI-THESIS-DATA-EXPERIMENTAL, qui ramène la quadrature efficace totale du cylindre en Téflon de 0,072 à 0,0515 mV.
