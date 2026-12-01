# Registre des travaux

Ce qui se fait en parallèle sur ce vault, et ce qui attend.
Le serveur du registre est le seul écrivain : ne l'édite pas à la main une fois qu'il l'a repris.

## En cours

- **2026-11-27 18:20 — Accélérer la boucle d'acquisition logicielle.** Repos : aefi-acquisition. Trace : `AEFI_Acquisition_dev\_system\ops\traces\2026-11-27-accelerer-la-boucle-d-acquisition/`. Session : `ba41e867-56a6-41db-bf6f-2257fc382482`.
  État : Essai dans l'application le 2026-12-01 (n_avg=1) : 89 points/s au départ, 30 points/s de 15 à 80 s, puis 118 points/s ; le script au banc donnait 200. Piste : readline lit octet par octet et attend le GIL tenu par le fil de l'interface. Proposition à valider : lire la réponse par blocs.
  Éviter : `src/interface/widgets/panels/aefi_continuous_reading_panel.py`, `src/infrastructure/hardware/micro_controller/mcu_serial_communicator.py`.

- **2026-11-27 19:12 — Signe quadrature et unité de conversion.** Repos : aefi-acquisition. Trace : `AEFI_Acquisition_dev\_system\ops\traces\signe-de-la-quadrature-et-unite-de-conversion/`. Session : `e782ef82-a9e2-43a8-8b9b-7e6db3577e17`.
  État : Tranches 1 et 1 bis faites (unité de conversion, signe déclaré, panneaux « Configuration du banc » et « Calibration » séparés). Attente : essai de l'humain dans l'application, puis tranche 2 (appliquer le signe à la lecture de l'ADC).

## En attente

- **2026-11-27 19:53 — Publier les drivers avec adaptateurs.** Repos : aefi-acquisition. Plan : `AEFI_Acquisition_dev\_system\ops\traces\2026-11-27-publier-les-drivers-avec-leurs-adaptateurs\plan - publier les drivers avec leurs adaptateurs.md`. Session : `a7fa5e17-d792-4063-824c-dc3e04fc4861`.
  État : Arcus fusionné dans develop (validé au banc). LIDAR : paquet v0.1.0, banc II migré, AEFI sur feature/drivers-publies (poussée), essai au banc à faire. LSM9DS1, DSO-X, Narda bloqués sur une décision (voir plan). AD9106/ADS131A04/MCU reportés.
  Éviter : `src/infrastructure/hardware/esp32_serial_lidar/`, `src/infrastructure/hardware/lsm9ds1/`, `src/infrastructure/hardware/oscilloscope_dsox2014/`, `src/infrastructure/hardware/narda_ep600/`, `pyproject.toml`, `uv.lock`.
  Prochaine action : Humain : essai au banc du LIDAR depuis AEFI_Acquisition_dev_drivers, puis trancher les questions LSM9DS1 (noms d'AEFI ?), DSO-X (nouveau repo ?) et Narda (pousser le repo Dropbox depuis le Mac ?) du plan.
