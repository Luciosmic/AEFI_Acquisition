# Registre des travaux

Ce qui se fait en parallèle sur ce vault, et ce qui attend.
Le serveur du registre est le seul écrivain : ne l'édite pas à la main une fois qu'il l'a repris.

## En cours

- **2026-11-27 19:12 — Signe quadrature et unité de conversion.** Repos : aefi-acquisition. Trace : `AEFI_Acquisition_dev\_system\ops\traces\signe-de-la-quadrature-et-unite-de-conversion/`. Session : `e782ef82-a9e2-43a8-8b9b-7e6db3577e17`.
  État : Données corrigées (Q inversé) : 96 CSV et 43 .h5 dans AEFI_Acquisition_Exports, note LISEZMOI par dossier + index ; originaux et scripts dans Desktop\AEFI_correction-signe-quadrature_2026-12-01. En cours : examen des .xlsx et .mat d'ARCHIVES.

- **2026-12-08 13:27 — Comprimer le CSV de données.** Repos : aefi-acquisition. Trace : `AEFI_Acquisition_dev\_system\ops\traces\2026-11-19-exporter-sans-evenements-et-compresser-accelerometre-et-logs/`. Session : `7d60c033-b265-4f6a-bec9-2c96a8668e99`.
  État : Démarrage : _aefi.csv écrit en clair puis comprimé en .csv.xz à la fermeture (vérifié avant suppression), lecteurs .csv/.csv.xz, empreinte du décomprimé dans les paramètres. Trace propre : 2026-12-08-comprimer-le-csv-de-donnees-en-xz.
  Éviter : `src/infrastructure/persistence/csv_scan_export_port.py`, `src/infrastructure/persistence/acquisition_parameters/`, `src/application/scan/scan_export_service/scan_export_service.py`, `external_modules/aefi_post_processor_module/infrastructure/`.

- **2026-12-08 13:58 — Confronter configuration banc et avancée.** Repos : aefi-acquisition. Trace : `AEFI_Acquisition_dev\_system\ops\traces\2026-12-08-confronter-configuration-du-banc-et-reglage-des-puces/`. Session : `eacba845-a80a-4770-a144-fbe5804b588a`.
  État : Confrontation concise écrite (5 récits, 5 tensions, 3 questions) ; attend les réponses de l'humain avant extension.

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

- **2026-12-08 13:42 — Réparer l'export du scan en ligne.** Repos : aefi-acquisition. Trace : `AEFI_Acquisition_dev\_system\ops\traces\2026-12-08-export-du-scan-en-ligne/`. Session : `d420e260-d3b0-42db-a685-5048a861a051`.
  État : Correctif de l'export du scan en ligne sur develop, tests verts. Pas encore sur main : l'humain est en acquisition.
  Éviter : `src/infrastructure/persistence/scan_acquisition_parameters_v1_serializer.py`, `src/application/scan/scan_export_service/`.
  Prochaine action : À la fin de l'acquisition : reporter le correctif sur main (copie jetable, tests, push, checkout du banc application fermée) ; poser le schéma 1.10 quand la session compression CSV a fini.

