---
type: atome::solidai-atome
tldr: "Donner la référence d'un scan : la moyenne des points mesurés de la bande des anneaux extérieurs, là où l'objet perturbe le moins le champ primaire."
code: ["[[external_modules/aefi_post_processor_module/domain/processing/border_reference/border_reference.py]]"]
cause_de_changement: regle-metier
---
# border_reference — Intention

## Rationale

La calibration de phase et la soustraction du champ primaire ont besoin d'une tension mesurée sans l'objet. Un seul pixel porte tout le bruit d'un point et sa position, le coin, est la plus éloignée du centre : l'erreur du coin se reporte sur toute l'image. Sur un cylindre métallique et un cylindre en Téflon, dont aucune quadrature n'est attendue, la moyenne du bord en laisse moins que le coin. Si chaque étape choisissait sa référence, la phase et la soustraction pourraient ne plus parler de la même.

## Responsibility

- Prendre la bande des `border_width` anneaux extérieurs (`DEFAULT_BORDER_WIDTH`, 5) du plus petit rectangle qui contient tous les points mesurés : les lignes prévues et jamais mesurées d'un scan interrompu ne comptent pas.
- Rendre la moyenne de chaque canal sur cette bande, NaN ignorés, avec la largeur effective et le nombre de points mesurés.
- Borner la largeur quand la grille est trop petite, pour qu'il reste un intérieur : au plus `(plus petit côté − 1) // 2` anneaux, jamais moins d'un.
- Refuser une largeur inférieure à 1. Un scan sans aucun point rend une référence NaN, de largeur 0.

## Design

- Fonctions pures `border_reference`, qui rend une `BorderReference` gelée, et `border_pixels`, les points de la bande.
- Limites : sur une ou deux lignes mesurées, tous les points sont du bord ; un scan arrêté au-dessus de l'objet a ses dernières lignes, donc une partie de sa bande, sur l'objet.
