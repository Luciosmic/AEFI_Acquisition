# Registre des travaux

Ce qui se fait en parallèle sur ce vault, et ce qui attend.
Le serveur du registre est le seul écrivain : ne l'édite pas à la main une fois qu'il l'a repris.

## En cours

- **2026-11-27 18:20 — Accélérer la boucle d'acquisition logicielle.** Repos : aefi-acquisition. Trace : `AEFI_Acquisition_dev\_system\ops\traces\2026-11-27-accelerer-la-boucle-d-acquisition/`. Session : `ba41e867-56a6-41db-bf6f-2257fc382482`.
  État : Validé dans l'application le 2026-12-01 : 207 points/s (4,5 ms médiane), retard de publication médian 0 ms, max 125 ms, sur 13 748 points. Reste : démarrage lent (40-60 s, construction du tableau de bord + VTK), historique de la lecture continue non borné en mémoire.
  Éviter : `src/interface/widgets/panels/aefi_continuous_reading_panel.py`, `src/infrastructure/hardware/micro_controller/mcu_serial_communicator.py`, `src/infrastructure/hardware/micro_controller/mcu_link_process/`.

- **2026-11-27 19:12 — Signe quadrature et unité de conversion.** Repos : aefi-acquisition. Trace : `AEFI_Acquisition_dev\_system\ops\traces\signe-de-la-quadrature-et-unite-de-conversion/`. Session : `e782ef82-a9e2-43a8-8b9b-7e6db3577e17`.
  État : Tranche 2 en cours : signe de la quadrature appliqué dans ADS131A04Adapter.measurement_from_raw, handler applicatif, avertissement panneau Scan, signe appliqué dans l'export (schéma 1.8). Tests par mocks.
  Éviter : `src/infrastructure/hardware/ads131a04/adapter_i_acquistion_port_ads131a04/`, `src/infrastructure/acquisition_conditions_reader/`, `src/infrastructure/persistence/acquisition_parameters/`, `src/application/shared/acquisition_parameters/`, `src/interface/widgets/panels/scan_control_panel.py`.

- **2026-12-01 13:19 — Publier les drivers avec adaptateurs.** Repos : aefi-acquisition. Plan : `AEFI_Acquisition_dev\_system\ops\traces\2026-11-27-publier-les-drivers-avec-leurs-adaptateurs\plan - publier les drivers avec leurs adaptateurs.md`. Session : `a7fa5e17-d792-4063-824c-dc3e04fc4861`.
  État : Paquet ad9106_ads131a04 v0.1.0 publié (repo driver-ad9106-ads131a04, 23 tests verts), scripts de caractérisation S1-S4 et sphère migrés (e47aacb). Côté AEFI pas commencé : le code MCU de develop bouge (mcu_link_process, session « Accélérer la boucle »).
  Éviter : `src/infrastructure/hardware/esp32_serial_lidar/`, `src/infrastructure/hardware/lsm9ds1/`, `src/infrastructure/hardware/oscilloscope_dsox2014/`, `src/infrastructure/hardware/narda_ep600/`, `pyproject.toml`, `uv.lock`.

## En attente

- **2026-12-01 13:48 — Portage Linux des pilotes matériels.** Repos : aefi-acquisition. Plan : `AEFI_Acquisition_dev\_system\ops\traces\portage-linux-des-pilotes-materiels\plan - portage linux des pilotes materiels.md`. Session : `20cd0c8e-586f-47d9-9460-28ac53d108c6`.
  État : Tranches 1 à 3 codées sur feature/portage-linux (3 commits, non poussés) : recherche du port par numéro USB, port du microcontrôleur en configuration, latence USB sous Linux. 381 tests verts Windows, 169 Ubuntu. Rien essayé au banc.
  Prochaine action : Essai au banc sous Windows depuis AEFI_Acquisition_dev_linux (usb_serial_number null, puis AL03IC37), confirmer le refus, fusionner feature/portage-linux, puis lire le microcontrôleur depuis Ubuntu.

