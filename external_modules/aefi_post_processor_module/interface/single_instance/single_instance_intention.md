---
type: atome::solidai-atome
tldr: "Une seule fenêtre du post-traitement pour le banc : la fenêtre ouverte écoute sur un canal local, et l'application d'acquisition lui demande d'afficher la nouvelle acquisition avant d'en ouvrir une autre."
code: ["[[external_modules/aefi_post_processor_module/interface/single_instance/single_instance.py]]"]
cause_de_changement: outil
---
# single_instance — Intention

## Rationale

À la fin de chaque scan, l'application d'acquisition ouvrait une nouvelle
fenêtre du post-traitement, sur le dossier de cette seule acquisition. Une
journée de mesures laissait une fenêtre par scan (huit le 2026-12-09), chacune
avec son processus, et l'opérateur devait les fermer une à une avant toute
mise à jour du logiciel. Il veut une seule fenêtre, qui montre chaque nouvelle
mesure à son arrivée.

## Responsibility

- `SingleInstanceChannel(show_acquisition, channel_name)` : tant que la
  fenêtre vit, écoute sur le canal local `CHANNEL_NAME` ; chaque demande y
  apporte le dossier d'une acquisition, que `show_acquisition(folder)` affiche
  et dont il dit s'il le couvre. Le canal répond oui ou non ; une erreur de
  l'affichage répond non, jamais un silence.
- `ask_running_window(folder, channel_name)` : le côté de l'application.
  Demande à la fenêtre ouverte d'afficher ce dossier ; vrai seulement si une
  fenêtre a répondu oui. Sans fenêtre, faux tout de suite. Appel bloquant, fait
  depuis le fil de fond qui lance le post-traitement en fin de scan.

## Design

- `QLocalServer` / `QLocalSocket` de Qt : un tube nommé sous Windows, une
  socket locale sous Linux. Une ligne UTF-8 par demande (le dossier), une
  ligne en réponse (`yes` ou `no`).
- La fenêtre rafraîchit sa liste avant de répondre : l'attente de la réponse
  (`ANSWER_TIMEOUT_MS`, 30 s) couvre la lecture d'un gros dossier d'export.
  La connexion, elle, échoue en 0,5 s s'il n'y a pas de fenêtre.
- Un nom encore pris au démarrage (fichier de socket laissé par une fenêtre
  arrêtée net, sous Linux) est retiré puis repris : l'application ne lance une
  fenêtre que si aucune n'a répondu.
- Les deux côtés du protocole vivent ici, ensemble : ils changent ensemble.
  L'adaptateur `AefiPostProcessorPort` de l'application, seul point de contact
  avec ce module, importe `ask_running_window`.
