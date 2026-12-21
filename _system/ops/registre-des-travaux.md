# Registre des travaux

Ce qui se fait en parallèle sur ce vault, et ce qui attend.
Le serveur du registre est le seul écrivain : ne l'édite pas à la main une fois qu'il l'a repris.

## En cours

- **2026-12-08 13:58 — Confronter configuration banc et avancée.** Repos : aefi-acquisition. Trace : `AEFI_Acquisition_dev\_system\ops\traces\2026-12-08-confronter-configuration-du-banc-et-reglage-des-puces/`. Session : `eacba845-a80a-4770-a144-fbe5804b588a`.
  État : Points 1 et 3 codés (place du banc par configurateur, alerte au montage d'une autre pièce) ; point 2 déjà tenu. Attend l'essai de l'alerte au banc après relance de l'application.
  Éviter : `src/application/shared/hardware_configuration_service/`, `src/infrastructure/acquisition_conditions_reader/`.

- **2026-12-18 19:51 — Compensation en fréquence par table.** Repos : aefi-acquisition. Plan : `AEFI_Acquisition_dev\_system\ops\traces\acquisition-en-frequence\plan - acquisition en frequence.md`. Session : `ab5c74f8-d2ce-44bc-bfa1-a7feb3a9ee11`.
  État : Sous-agent en cours : onglet Balayage trace mesure/référence − 1 (en phase, quadrature) ; tout balayage terminé peut servir de référence ; avertissement si la hauteur de table diffère. Livraison sur main après retour.
  Éviter : `src/domain/frequency_sweep`, `src/application/frequency_sweep`, `src/interface/presenters/frequency_sweep_presenter.py`, `src/interface/widgets/panels/frequency_sweep_panel.py`.

- **2026-12-21 17:51 — Caler le post-traitement sur le bord.** Repos : aefi-acquisition. Trace : `AEFI_Acquisition/_system/ops/traces/post-traitement-conforme/2026-12-21-caler-la-phase-et-le-champ-primaire-sur-le-bord-du-scan/`. Session : `2483a189-4eb3-4e2a-acee-b248b1849eac`.
  État : Sous-agent en cours : phase et champ primaire calés sur la moyenne des 5 anneaux du bord au lieu du pixel (0,0) ; reference_point retiré du contrat.
  Éviter : `external_modules/aefi_post_processor_module/`, `src/infrastructure/aefi_post_processor_port/`.

## En attente

- **2026-11-27 18:20 — Accélérer la boucle d'acquisition logicielle.** Repos : aefi-acquisition. Trace : `AEFI_Acquisition_dev\_system\ops\traces\2026-11-27-accelerer-la-boucle-d-acquisition/`. Session : `ba41e867-56a6-41db-bf6f-2257fc382482`.
  État : Liaison MCU validée (207 points/s). Caractérisation bloquée par le panneau Logs en DEBUG (interface saturée). Correctif logs_panel.py (lignes regroupées toutes les 100 ms) en cours d'écriture, non vérifié. Historique de la lecture continue borné à 3 M points, non testé.
  Éviter : `src/interface/widgets/panels/aefi_continuous_reading_panel.py`, `src/infrastructure/hardware/micro_controller/mcu_serial_communicator.py`, `src/infrastructure/hardware/micro_controller/mcu_link_process/`.
  Prochaine action : Vérifier les 4 modifications de logs_panel.py (QTimer, collections, _flush_pending_lines), lancer startup_view_compact_test et aefi_continuous_reading_panel_test, puis relancer la caractérisation du débit avec Debug décoché.

- **2026-12-01 14:53 — Portage Linux des pilotes matériels.** Repos : aefi-acquisition. Plan : `AEFI_Acquisition_dev\_system\ops\traces\portage-linux-des-pilotes-materiels\plan - portage linux des pilotes materiels.md`. Session : `20cd0c8e-586f-47d9-9460-28ac53d108c6`.
  État : Paquet serial_port_locator v0.1.0 publié (dépôt privé driver-serial-port-locator). Branche feature/portage-linux : 3 commits locaux, avec sa propre copie du code. Rien essayé au banc.
  Prochaine action : Essai au banc sous Windows depuis AEFI_Acquisition_dev_linux (usb_serial_number null, puis AL03IC37). Remplacer la copie par le paquet quand pyproject.toml et uv.lock sont libres. Corriger le plan : Arcus passe par pylablib.

- **2026-12-05 16:37 — Publier les drivers avec adaptateurs.** Repos : aefi-acquisition. Plan : `AEFI_Acquisition_dev\_system\ops\traces\2026-11-27-publier-les-drivers-avec-leurs-adaptateurs\plan - publier les drivers avec leurs adaptateurs.md`. Session : `a7fa5e17-d792-4063-824c-dc3e04fc4861`.
  État : AD9106/ADS131A04 v0.3.1 (ports en unités physiques) ; AEFI branché sur feature/drivers-publies (95929863, poussée), 844 tests verts comme avant. Paquets typés : Arcus et LIDAR v0.1.1. Reste : essai au banc (LIDAR et carte MCU), puis fusion dans develop.
  Éviter : `src/infrastructure/hardware/micro_controller/mcu_serial_communicator.py`, `src/infrastructure/hardware/ad9106/ad9106_controller.py`, `src/infrastructure/hardware/ads131a04/ads131_controller.py`, `src/infrastructure/hardware/micro_controller/fake/fake_micro_controller.py`.
  Prochaine action : Humain : essai au banc depuis AEFI_Acquisition_dev_drivers (LIDAR de la sonde inertielle ; carte MCU : excitation, acquisition continue, coupure). Si bon : fusionner feature/drivers-publies dans develop. Puis LSM9DS1 (noms d'AEFI ?).

