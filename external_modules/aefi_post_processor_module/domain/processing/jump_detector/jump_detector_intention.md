---
type: atome::solidai-atome
tldr: "Trouver dans le temps les sauts du champ primaire pendant un scan, sur les seuls bouts de ses lignes, et les bascules qu'aucun bord ne voit."
code: ["[[external_modules/aefi_post_processor_module/domain/processing/jump_detector/jump_detector.py]]"]
cause_de_changement: regle-metier
---
# jump_detector — Intention

## Rationale

Le champ primaire peut sauter pendant un scan : une marche de quelques mV au milieu d'une carte dont l'objet ne donne que quelques mV. Une seule référence du bord pour tout le scan laisse alors une marche sur la carte, que la phase et la soustraction transforment en faux objet. L'objet ne touche pas le bord, le saut si : un saut se lit sur les deux bouts des lignes à la fois, et à un instant, pas à une position. Sans cet atome, on ne sait ni s'il y a eu un saut, ni quand, ni quels points ont été mesurés pendant qu'il se faisait.

## Responsibility

- Sur les lignes dans l'ordre du temps (`scan_path`), dire les périodes instables : du dernier point acquis avant le saut au premier point après, avec le score qui les a fait voir.
- Découper le scan en zones stables, numérotées dans le temps ; une zone trop courte pour avoir sa référence rejoint les périodes autour d'elle.
- Dire les bascules dans une ligne, le niveau parti puis revenu en moins d'une ligne, et marquer leurs points quand aucun bord n'y passe.
- Rendre le bruit du bord et celui d'une ligne à l'autre, pour que le raccord se juge avec la même échelle.

## Design

- Méthode et réglages de l'étude `sauts-au-cours-d-un-scan-et-correction-par-zone-de-bord-stable` d'AEFI-THESIS-DATA-EXPERIMENTAL (2026-12-21), portés sans les changer : `JumpSettings` gelé (5 lignes par fenêtre, seuil 5 fois le bruit, accord des deux bords 0,5, 8 points, rupture sur 4 points, 1 % de ruptures au plus). Le même code redonne les zones, les périodes et les points vides de l'étude sur ses trois scans, au bit près ou à 1e-12 mV.
- Une marche compte quand les deux bords d'une même coupe montent ensemble, d'au moins la moitié l'un de l'autre : un bord d'objet ne touche qu'un côté.
- `enough_points` refuse un scan de 4 fenêtres de lignes ou moins : un saut fort n'y est jamais vu jusqu'à 20 lignes, toujours à partir de 25 (essai du 2026-12-21 sur scans synthétiques).
- Une voie sans bruit, ou au bruit d'arrondi, ne signale jamais de saut (`usable_noise`) : sinon un scan constant donnerait une division par zéro.
- Limite : sur un scan de bruit blanc sans saut, environ 1 scan sur 200 dépasse le seuil ; le raccord vaut alors une fraction du bruit d'un point et ne laisse aucun point vide.
