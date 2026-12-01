# Registre des travaux

Ce qui se fait en parallèle sur ce vault, et ce qui attend.
Le serveur du registre est le seul écrivain : ne l'édite pas à la main une fois qu'il l'a repris.

## En cours

- **2026-11-27 18:20 — Accélérer la boucle d'acquisition logicielle.** Repos : aefi-acquisition. Trace : `AEFI_Acquisition_dev\_system\ops\traces\2026-11-27-accelerer-la-boucle-d-acquisition/`. Session : `ba41e867-56a6-41db-bf6f-2257fc382482`.
  État : Boucle d'acquisition déplacée dans un processus séparé (mcu_link_process) : 4,0 ms par point au banc. Lecture continue : coût Python du redessin constant (4 ms contre 1650 ms à 150k points), 10 redessins/s, traits d'1 px. Tests OK. À faire : essai dans l'application (l'humain occupe COM10).
  Éviter : `src/interface/widgets/panels/aefi_continuous_reading_panel.py`, `src/infrastructure/hardware/micro_controller/mcu_serial_communicator.py`, `src/infrastructure/hardware/micro_controller/mcu_link_process/`.

- **2026-11-27 19:12 — Signe quadrature et unité de conversion.** Repos : aefi-acquisition. Trace : `AEFI_Acquisition_dev\_system\ops\traces\signe-de-la-quadrature-et-unite-de-conversion/`. Session : `e782ef82-a9e2-43a8-8b9b-7e6db3577e17`.
  État : Tranches 1 et 1 bis faites ; panneau Calibration renommé « Calibration et caractérisation » (2026-12-01), message de transmission manquante corrigé. Attente : essai de l'humain dans l'application, puis tranche 2.

- **2026-12-01 13:19 — Publier les drivers avec adaptateurs.** Repos : aefi-acquisition. Plan : `AEFI_Acquisition_dev\_system\ops\traces\2026-11-27-publier-les-drivers-avec-leurs-adaptateurs\plan - publier les drivers avec leurs adaptateurs.md`. Session : `a7fa5e17-d792-4063-824c-dc3e04fc4861`.
  État : Paquet ad9106_ads131a04 v0.1.0 publié (repo driver-ad9106-ads131a04, 23 tests verts), scripts de caractérisation S1-S4 et sphère migrés (e47aacb). Côté AEFI pas commencé : le code MCU de develop bouge (mcu_link_process, session « Accélérer la boucle »).
  Éviter : `src/infrastructure/hardware/esp32_serial_lidar/`, `src/infrastructure/hardware/lsm9ds1/`, `src/infrastructure/hardware/oscilloscope_dsox2014/`, `src/infrastructure/hardware/narda_ep600/`, `pyproject.toml`, `uv.lock`.

- **2026-12-01 13:48 — Portage Linux des pilotes matériels.** Repos : aefi-acquisition. Plan : `AEFI_Acquisition_dev\_system\ops\traces\portage-linux-des-pilotes-materiels\plan - portage linux des pilotes materiels.md`. Session : `20cd0c8e-586f-47d9-9460-28ac53d108c6`.
  État : Étape 3 conçue (conception - designer un port serie.md), aucun code écrit. Attente : l'humain tranche refus ou repli quand le port statique appartient à une autre puce USB, puis tranche 1 (serial_port_locator).

## En attente

