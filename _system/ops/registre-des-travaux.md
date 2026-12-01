# Registre des travaux

Ce qui se fait en parallèle sur ce vault, et ce qui attend.
Le serveur du registre est le seul écrivain : ne l'édite pas à la main une fois qu'il l'a repris.

## En cours

- **2026-11-27 19:12 — Signe quadrature et unité de conversion.** Repos : aefi-acquisition. Trace : `AEFI_Acquisition_dev\_system\ops\traces\signe-de-la-quadrature-et-unite-de-conversion/`. Session : `e782ef82-a9e2-43a8-8b9b-7e6db3577e17`.
  État : Tranches 1, 1 bis, 2 et simulateur faits. V4 à −1 confirmé par l'humain ; essai au banc fait par l'humain plus tard, hors chantier. Reste : décision de l'humain sur la tranche 3 (post-traitement des fichiers anciens).

- **2026-12-01 16:49 — Démonter GRAPHE-THESE du dépôt dev.** Repos : aefi-acquisition. Trace : `AEFI_Acquisition_dev\_system\ops\traces\2026-12-01-demonter-graphe-these-du-depot-de-dev/`. Session : `d7780783-a761-45a1-8596-0a31a4710591`.
  État : Moteur redémarré (pid 69428). GRAPHE-THESE retiré mais remonté à 17:17 par discover: PILOTAGE, dont le dossier Dropbox vient d'arriver (PILOTAGE dépend de GRAPHE-THESE et MANUSCRIT). Attente : accord de l'humain pour retirer PILOTAGE, puis remesure.
  Éviter : `.arsumbris/repo.yaml`, `.arsumbris/workspace.yaml`.

## En attente

- **2026-11-27 18:20 — Accélérer la boucle d'acquisition logicielle.** Repos : aefi-acquisition. Trace : `AEFI_Acquisition_dev\_system\ops\traces\2026-11-27-accelerer-la-boucle-d-acquisition/`. Session : `ba41e867-56a6-41db-bf6f-2257fc382482`.
  État : Liaison MCU validée (207 points/s). Caractérisation bloquée par le panneau Logs en DEBUG (interface saturée). Correctif logs_panel.py (lignes regroupées toutes les 100 ms) en cours d'écriture, non vérifié. Historique de la lecture continue borné à 3 M points, non testé.
  Éviter : `src/interface/widgets/panels/aefi_continuous_reading_panel.py`, `src/infrastructure/hardware/micro_controller/mcu_serial_communicator.py`, `src/infrastructure/hardware/micro_controller/mcu_link_process/`.
  Prochaine action : Vérifier les 4 modifications de logs_panel.py (QTimer, collections, _flush_pending_lines), lancer startup_view_compact_test et aefi_continuous_reading_panel_test, puis relancer la caractérisation du débit avec Debug décoché.

- **2026-12-01 14:53 — Portage Linux des pilotes matériels.** Repos : aefi-acquisition. Plan : `AEFI_Acquisition_dev\_system\ops\traces\portage-linux-des-pilotes-materiels\plan - portage linux des pilotes materiels.md`. Session : `20cd0c8e-586f-47d9-9460-28ac53d108c6`.
  État : Paquet serial_port_locator v0.1.0 publié (dépôt privé driver-serial-port-locator). Branche feature/portage-linux : 3 commits locaux, avec sa propre copie du code. Rien essayé au banc.
  Prochaine action : Essai au banc sous Windows depuis AEFI_Acquisition_dev_linux (usb_serial_number null, puis AL03IC37). Remplacer la copie par le paquet quand pyproject.toml et uv.lock sont libres. Corriger le plan : Arcus passe par pylablib.

- **2026-12-01 13:19 — Publier les drivers avec adaptateurs.** Repos : aefi-acquisition. Plan : `AEFI_Acquisition_dev\_system\ops\traces\2026-11-27-publier-les-drivers-avec-leurs-adaptateurs\plan - publier les drivers avec leurs adaptateurs.md`. Session : `a7fa5e17-d792-4063-824c-dc3e04fc4861`.
  État : EXPERIMENTAL passe par GitHub, clones au Bureau, sauf AEFI_Data. Paquets Arcus, LIDAR et AD9106/ADS131A04 publiés ; AEFI pas encore branché sur le dernier. Note Narda modele-geometrique-convolution non commitée dans le clone.
  Éviter : `src/infrastructure/hardware/esp32_serial_lidar/`, `src/infrastructure/hardware/lsm9ds1/`, `src/infrastructure/hardware/oscilloscope_dsox2014/`, `src/infrastructure/hardware/narda_ep600/`, `pyproject.toml`, `uv.lock`.
  Prochaine action : Quand la session « Accélérer la boucle » a fini : reporter ses changements de la liaison série dans driver-ad9106-ads131a04 (v0.2.0), puis brancher AEFI sur feature/drivers-publies. Essai du LIDAR au banc avant fusion.

