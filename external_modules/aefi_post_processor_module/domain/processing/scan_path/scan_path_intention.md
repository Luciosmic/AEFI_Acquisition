---
type: atome::solidai-atome
tldr: "Remettre un scan dans l'ordre où ses points ont été acquis, une ligne par parcours de l'axe rapide, ou dire pourquoi ce n'est pas possible."
code: ["[[external_modules/aefi_post_processor_module/domain/processing/scan_path/scan_path.py]]"]
cause_de_changement: regle-metier
---
# scan_path — Intention

## Rationale

Un saut du champ primaire est un événement dans le temps, pas dans l'espace. Une carte ne dit pas dans quel ordre ses points ont été mesurés : balayage selon x ou selon y, aller simple ou aller-retour, dans un sens ou dans l'autre. Sans cet ordre, une marche de la carte ne se distingue pas d'un bord d'objet, et un ordre supposé à tort en inventerait une.

## Responsibility

- Rendre les lignes dans l'ordre du temps, à partir du numéro d'acquisition de chaque nœud de la grille, quels que soient l'axe rapide, le sens du parcours et les lignes vides autour du rectangle mesuré.
- Faire l'aller et le retour entre la grille et ces lignes sans perdre de valeur.
- Refuser, avec sa raison, un scan sans numéro d'acquisition, incomplet, où deux points portent le même numéro, ou qui n'a pas été acquis ligne après ligne.

## Design

- `read_scan_path` rend un `ScanPath` gelé ou une raison ; elle ne lève pas d'erreur, car un scan refusé reste corrigé par la référence unique du bord.
- Une ligne est acceptée si ses numéros se suivent un par un, dans un sens ou dans l'autre. La calculer sur une ligne trouée demanderait de deviner l'instant des points manquants.
