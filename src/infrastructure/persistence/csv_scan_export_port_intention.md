---
type: adaptateur::solidai-hexagonal
tldr: "Adaptateur `csv_scan_export_port` : Exporter les résultats de scan 2D en CSV avec une ligne par point (position X, Y, et les 6 composantes de tension)."
code: ["[[src/infrastructure/persistence/csv_scan_export_port.py]]"]
cause_de_changement: outil
implements: ["[[src/application/scan/scan_export_service/ports/i_scan_export_port_intention]]"]
---
# csv_scan_export_port — Intention

## Rationale

Implémentation CSV de `IScanExportPort` : la source brute unique de l'acquisition, lisible par des outils tiers (Excel, MATLAB, Python basique) et par le post-traitement, qui en tire son propre HDF5.

Une acquisition longue fait un CSV trop gros pour git : une série temporelle de 15 h pèse 429 Mo, au-delà des 100 Mo par fichier de GitHub. Le dépôt de données de la thèse garde pourtant ces fichiers dans git, parce que le graphe de thèse les cite par commit : sans compression, une telle acquisition ne peut plus y entrer. En xz (preset 6) elle tombe à 42 Mo, et pandas la relit seul d'après l'extension.

## Responsibility

- Exporter les résultats de scan 2D en CSV avec une ligne par point (position X, Y, et les 6 composantes de tension).
- Inclure un en-tête de colonnes.
- Écrire le fichier de données `_aefi.csv` en clair pendant l'acquisition : une coupure laisse un CSV lisible, et la compression ne prend pas de calcul pendant la mesure.
- À l'arrêt, remplacer le fichier de données (`_aefi.csv`, tous types d'acquisition), le journal du scan (`_logs.log`) et le flux de l'accéléromètre (`_accelerometer.csv`) par une archive `.xz` chacun, avant le document des paramètres qui liste et hache ce qui est dans le dossier. Le fichier en clair n'est supprimé qu'une fois l'archive décomprimée en ses octets exacts (même SHA-256). Un échec de compression ou de vérification garde le fichier en clair. N'écrire aucun fichier d'événements.
- `get_output_path` rend le fichier de données tel qu'il est : le CSV en cours d'écriture, puis, après l'arrêt, le fichier gardé (l'archive, ou le CSV si l'archivage a échoué).



## Design

- Implémente `IScanExportPort`, le seul port d'export de l'acquisition.
- Utilise le module `csv` standard Python, sans dépendance externe.
- L'archivage se fait dans `stop()`, sur le fil qui ferme l'export (le fil d'acquisition), jamais sur celui de l'interface. Il dure environ 22 minutes pour 429 Mo (preset 6, 0,32 Mo/s mesurés le 2026-12-08 sur le PC du labo, sur une vraie série temporelle) ; l'export reste ouvert jusque-là, et le garde de fermeture, libéré par `AcquisitionExportClosed`, l'attend.
