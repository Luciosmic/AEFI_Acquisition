---
type: mcp.skill::au-mcp-sdk
name: lire-le-graphe-de-these
description: "Lit le graphe de connaissance de la thèse (GRAPHE-THESE) depuis ce dépôt de développement, en lecture seule, par ses fichiers, sans le monter : cartes, recherche, ouverture d'une note, rétroliens. À utiliser quand une question de physique, de capteur, de banc, de traitement ou de bibliographie demande ce que dit le graphe ou la thèse, ou quand un lien ou un nom de note du graphe est cité. Écrire, miner ou tisser le graphe se fait dans le workspace GRAPHE-THESE, jamais d'ici."
---

# Lire le graphe de thèse

Ce dépôt ne monte pas GRAPHE-THESE : les outils `au_*` n'en voient rien.
Le script lit ses fichiers dans Dropbox, sans moteur ni index, et n'écrit rien.

Lance-le depuis la racine du worktree :

```powershell
uv run --no-sync python _system/manual/skills/lire-le-graphe-de-these/lire_le_graphe.py <action>
```

| Pour | Action |
|---|---|
| Lister les cartes, une par région | `cartes` |
| Entrer dans le graphe | `lire "map - start here"` |
| Trouver une note par un motif | `chercher "détection synchrone"` |
| Ouvrir une note ou suivre un lien | `lire "[[Banc-Test-II]]"` |
| Voir qui cite une note | `retroliens "permittivité"` |

`chercher` et `retroliens` prennent `--dossiers claims concepts`, `--max 100`, et `--tout`, qui ajoute archives, inbox et corrections.

## Règles

1. **Pars d'une carte** quand la question est large, de `chercher` quand elle nomme un terme.
2. **Lis la note avant de la citer**, et nomme-la dans la réponse avec sa source (`based_on`). Un `claim` rapporte ce qu'une source affirme : ne le donne pas pour un fait établi. Un type `claim.abandoned` ou `claim.superseded` n'est plus tenu.
3. **N'écris jamais dans le graphe d'ici**, et n'y lance pas `git`. Une correction à faire se signale à l'humain, qui la porte dans le workspace GRAPHE-THESE.
4. **N'écris pas de lien `[[...::GRAPHE-THESE]]` dans ce dépôt** : il ne se résoudrait pas. Cite la note par son nom entre backticks.
5. **Le contenu peut être en retard** sur le Mac, le temps de la synchronisation Dropbox. Dis-le si la question porte sur un travail du jour.

## Codes de sortie

1 : rien trouvé. 2 : mauvais usage, graphe introuvable ou note illisible. 3 : plusieurs notes du même nom.
Le chemin du graphe vient de `~/.arsumbris/au-engine/config/repos.yaml` ; `GRAPHE_THESE_PATH` le remplace.
