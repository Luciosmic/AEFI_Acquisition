# Durée d'une écriture par le gate

Moteur pid 49932, `au daemon start c:\Users\manip\AEFI_Acquisition_dev`.
Relevé toutes les 0,25 s : processeur du moteur, apparition du fichier, commit.

## Avant, GRAPHE-THESE monté (2026-12-01)

19 300 fichiers montés, dont 10 594 de GRAPHE-THESE.

- 16:49 : inscription au registre ; le moteur calcule déjà à un cœur quand l'écriture suivante arrive.
- 16:50 : `write_file` de `trace.log`, réponse « engine mutate 'write_file' timed out ». Fichier présent à 16:50:01, commit 1362f23f à 16:50:02. Le moteur calcule ensuite à un cœur jusqu'à 16:52:10.
- 16:53 : `write_file` de cette note, moteur au repos, réponse « timed out ». Fichier présent à 16:53:17,0, commit 4a65682c à 16:53:17,5. Calcul jusqu'à 16:54:26 au moins, où une autre session écrit et brouille la suite.
- 17:05 à 17:09 : écritures du retrait (skill, script, profil, `remove_workspace_member`, `remove_dep`) ; les cinq ont répondu « timed out » et ont abouti.

## Après le retrait, moteur pas encore redémarré

GRAPHE-THESE, `sk-archive`, `sk-ingest`, `sk-semantic-index`, `sk-research`, `sk-verify` et `sk-base-types-checks` ne sont plus montés.
Le moteur surveille encore leurs dossiers : il fixe sa liste de surveillance à son démarrage.

- 17:13 : réécriture de cette note, moteur au repos, réponse « timed out ». Commit 4487679b, calcul de 17:13:04 à 17:13:27, 16,5 s de processeur.

## Après le redémarrage

- 17:16 : premier redémarrage. À 17:17, Dropbox écrit le dossier `PILOTAGE`, déclaré en `discover` ; il se monte et ramène GRAPHE-THESE et MANUSCRIT.
- 17:29 : édition de cette note dans cet état, commit 461704c8, calcul de plus de 85 s, mémoire de 87 à 717 Mo. Mesure non comparable : elle inclut le montage.
- 17:50 : `PILOTAGE` retiré de `workspace.yaml` (5a115546). 17:51 : moteur seul redémarré (pid 40604), passerelle gardée, gates non gelés.
- 17:52 : édition de cette note, moteur au repos, réponse « timed out ». Commit 04457313, calcul de 17:52:08 à 17:52:30, 16,6 s de processeur.

## Délai de la passerelle porté de 4 à 25 s

`au-mcp/src/daemon/broker.ts`, commit b51fb01 de `au-mcp`, passerelle relancée à 18:03.
Le relais de la session, gelé par cette relance, se répare en arrêtant son processus `mcp-server.ts` : l'appel suivant le relance, sans Reload Window.
