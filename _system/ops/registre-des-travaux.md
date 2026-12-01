# Registre des travaux

Ce qui se fait en parallèle sur ce vault, et ce qui attend.
Le serveur du registre est le seul écrivain : ne l'édite pas à la main une fois qu'il l'a repris.

## En cours

- **2026-11-27 19:12 — Signe quadrature et unité de conversion.** Repos : aefi-acquisition. Trace : `AEFI_Acquisition_dev\_system\ops\traces\signe-de-la-quadrature-et-unite-de-conversion/`. Session : `e782ef82-a9e2-43a8-8b9b-7e6db3577e17`.
  État : Tranche 2 en cours, en écriture directe (accord de l'humain du 2026-12-01, gate trop lent) : domaine et port faits ; restent handler, adaptateur ADS131A04, export (schéma 1.8), avertissement panneau Scan, câblage.
  Éviter : `src/infrastructure/hardware/ads131a04/adapter_i_acquistion_port_ads131a04/`, `src/infrastructure/acquisition_conditions_reader/`, `src/infrastructure/persistence/acquisition_parameters/`, `src/application/shared/acquisition_parameters/`, `src/interface/widgets/panels/scan_control_panel.py`.

- **2026-12-01 13:19 — Publier les drivers avec adaptateurs.** Repos : aefi-acquisition. Plan : `AEFI_Acquisition_dev\_system\ops\traces\2026-11-27-publier-les-drivers-avec-leurs-adaptateurs\plan - publier les drivers avec leurs adaptateurs.md`. Session : `a7fa5e17-d792-4063-824c-dc3e04fc4861`.
  État : Pilotes et caractérisation : Desktop, copies Dropbox et GitHub alignés ; Narda sur GitHub (driver-narda-ep600). En cours : passer tout EXPERIMENTAL (sauf AEFI_Data) par GitHub, PC sur les clones du Desktop, Mac seul dans Dropbox (règle du 2026-10-30).
  Éviter : `src/infrastructure/hardware/esp32_serial_lidar/`, `src/infrastructure/hardware/lsm9ds1/`, `src/infrastructure/hardware/oscilloscope_dsox2014/`, `src/infrastructure/hardware/narda_ep600/`, `pyproject.toml`, `uv.lock`.

## En attente

- **2026-11-27 18:20 — Accélérer la boucle d'acquisition logicielle.** Repos : aefi-acquisition. Trace : `AEFI_Acquisition_dev\_system\ops\traces\2026-11-27-accelerer-la-boucle-d-acquisition/`. Session : `ba41e867-56a6-41db-bf6f-2257fc382482`.
  État : Liaison MCU validée (207 points/s). Caractérisation bloquée par le panneau Logs en DEBUG (interface saturée). Correctif logs_panel.py (lignes regroupées toutes les 100 ms) en cours d'écriture, non vérifié. Historique de la lecture continue borné à 3 M points, non testé.
  Éviter : `src/interface/widgets/panels/aefi_continuous_reading_panel.py`, `src/infrastructure/hardware/micro_controller/mcu_serial_communicator.py`, `src/infrastructure/hardware/micro_controller/mcu_link_process/`.
  Prochaine action : Vérifier les 4 modifications de logs_panel.py (QTimer, collections, _flush_pending_lines), lancer startup_view_compact_test et aefi_continuous_reading_panel_test, puis relancer la caractérisation du débit avec Debug décoché.

- **2026-12-01 14:53 — Portage Linux des pilotes matériels.** Repos : aefi-acquisition. Plan : `AEFI_Acquisition_dev\_system\ops\traces\portage-linux-des-pilotes-materiels\plan - portage linux des pilotes materiels.md`. Session : `20cd0c8e-586f-47d9-9460-28ac53d108c6`.
  État : Branche feature/portage-linux inchangée (3 commits locaux). Paquet serial_port_locator préparé dans Hardware - Drivers/Serial-Port-Locator, 16 tests verts Windows ; pas de git, pas de dépôt GitHub (commande refusée).
  Prochaine action : L'humain dit comment publier driver-serial-port-locator v0.1.0 ; puis essai au banc sous Windows depuis AEFI_Acquisition_dev_linux (usb_serial_number null, puis AL03IC37) ; corriger dans le plan : Arcus passe par pylablib, pas ctypes.

