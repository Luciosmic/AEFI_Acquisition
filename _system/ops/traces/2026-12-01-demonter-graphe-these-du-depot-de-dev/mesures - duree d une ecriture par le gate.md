# Durée d'une écriture par le gate

Moteur pid 49932, `au daemon start c:\Users\manip\AEFI_Acquisition_dev`, 19 300 fichiers montés dont 10 594 de GRAPHE-THESE.
Relevé toutes les 0,25 s : processeur du moteur, apparition du fichier, commit.

## Avant, GRAPHE-THESE monté (2026-12-01)

- 16:49 : inscription au registre ; le moteur calcule déjà à un cœur quand l'écriture suivante arrive.
- 16:50 : `write_file` de `trace.log`, réponse « engine mutate 'write_file' timed out ». Fichier présent à 16:50:01, commit 1362f23f à 16:50:02.
- Le moteur calcule ensuite à un cœur jusqu'à 16:52:10.

## Après

À mesurer, après l'accord de l'humain.
