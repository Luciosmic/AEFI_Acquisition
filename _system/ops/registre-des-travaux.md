# Registre des travaux

Ce qui se fait en parallèle sur ce vault, et ce qui attend.
Le serveur du registre est le seul écrivain : ne l'édite pas à la main une fois qu'il l'a repris.

## En cours

- **2026-11-27 18:20 — Accélérer la boucle d'acquisition logicielle.** Repos : aefi-acquisition. Trace : `AEFI_Acquisition_dev\_system\ops\traces\2026-11-27-accelerer-la-boucle-d-acquisition/`. Session : `ba41e867-56a6-41db-bf6f-2257fc382482`.
  État : Bouton de caractérisation du débit réparé (dashboard_wiring : présentateurs débit et ODR rattachés à leur widget, sinon détruits par le ramasse-miettes). Vérifié avec le matériel simulé. Prochaine étape : lire la réponse série par blocs, puis rendre le coût du dessin constant.
  Éviter : `src/interface/widgets/panels/aefi_continuous_reading_panel.py`, `src/infrastructure/hardware/micro_controller/mcu_serial_communicator.py`.

- **2026-11-27 19:12 — Signe quadrature et unité de conversion.** Repos : aefi-acquisition. Trace : `AEFI_Acquisition_dev\_system\ops\traces\signe-de-la-quadrature-et-unite-de-conversion/`. Session : `e782ef82-a9e2-43a8-8b9b-7e6db3577e17`.
  État : Tranches 1 et 1 bis faites ; panneau Calibration renommé « Calibration et caractérisation » (2026-12-01), message de transmission manquante corrigé. Attente : essai de l'humain dans l'application, puis tranche 2.

- **2026-12-01 13:19 — Publier les drivers avec adaptateurs.** Repos : aefi-acquisition. Plan : `AEFI_Acquisition_dev\_system\ops\traces\2026-11-27-publier-les-drivers-avec-leurs-adaptateurs\plan - publier les drivers avec leurs adaptateurs.md`. Session : `a7fa5e17-d792-4063-824c-dc3e04fc4861`.
  État : Paquet ad9106_ads131a04 v0.1.0 publié (repo driver-ad9106-ads131a04, 23 tests verts), scripts de caractérisation S1-S4 et sphère migrés (e47aacb). Côté AEFI pas commencé : le code MCU de develop bouge (mcu_link_process, session « Accélérer la boucle »).
  Éviter : `src/infrastructure/hardware/esp32_serial_lidar/`, `src/infrastructure/hardware/lsm9ds1/`, `src/infrastructure/hardware/oscilloscope_dsox2014/`, `src/infrastructure/hardware/narda_ep600/`, `pyproject.toml`, `uv.lock`.

## En attente

