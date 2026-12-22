---
type: service-applicatif::solidai-hexagonal
tldr: "Enchaîner les six étapes du traitement d'un scan (grille, calibration de phase, soustraction d'amplitude, compensation par ligne de scan, rotation de repère, interpolation) et les ranger, sans connaître ni pandas ni h5py."
code: ["[[external_modules/aefi_post_processor_module/application/post_processing_service/post_processing_service.py]]", "[[external_modules/aefi_post_processor_module/application/post_processing_service/no_scan_plan_reader.py]]", "[[external_modules/aefi_post_processor_module/application/post_processing_service/no_acquisition_provenance_reader.py]]", "[[external_modules/aefi_post_processor_module/application/post_processing_service/jump_compensation_record.py]]", "[[external_modules/aefi_post_processor_module/application/post_processing_service/line_compensation_record.py]]"]
cause_de_changement: orchestration
ports:
  - ^: i-api-post-processing-service
    type: port::solidai-hexagonal
    tldr: "process_scan(ProcessScanDTO) : traiter un scan et ranger ses six étapes."
    sens: entrant
    code: "[[external_modules/aefi_post_processor_module/application/post_processing_service/i_api_post_processing_service.py]]"
  - ^: i-csv-scan-reader
    type: port::solidai-hexagonal
    tldr: "read(csv_path) : les points d'un fichier de scan en tableaux numpy, FileNotFoundError si le fichier est absent."
    sens: sortant
    code: "[[external_modules/aefi_post_processor_module/application/post_processing_service/ports/i_csv_scan_reader.py]]"
  - ^: i-scan-plan-reader
    type: port::solidai-hexagonal
    tldr: "planned_grid(csv_path) : la grille que l'acquisition a prévue pour ce scan, ou rien si aucune description ne la dit."
    sens: sortant
    code: "[[external_modules/aefi_post_processor_module/application/post_processing_service/ports/i_scan_plan_reader.py]]"
  - ^: i-acquisition-provenance-reader
    type: port::solidai-hexagonal
    tldr: "read(csv_path) : l'activité et l'empreinte du CSV que l'acquisition a consignées dans son fichier de paramètres, ou rien si aucune description ne les dit."
    sens: sortant
    code: "[[external_modules/aefi_post_processor_module/application/post_processing_service/ports/i_acquisition_provenance_reader.py]]"
  - ^: i-step-writer
    type: port::solidai-hexagonal
    tldr: "save_step, load_step, record_source, save_raw_scan, save_jump_compensation, save_line_compensation, save_filled_points, processing_history, close : créer le fichier d'une acquisition au besoin, y ranger les points bruts relus du CSV, les étapes, la trace des sauts et des lignes et la provenance, et les relire."
    sens: sortant
    code: "[[external_modules/aefi_post_processor_module/application/post_processing_service/ports/i_step_writer.py]]"
---
# post_processing_service — Intention

## Rationale

Le traitement d'un scan vivait dans une classe qui lisait le CSV avec pandas, appelait les calculs et écrivait l'HDF5 elle-même. Sans service, le panneau Acquisitions de la fenêtre (tranche 1.7) devrait instancier cette classe et son fichier, et aucun test ne pourrait vérifier l'enchaînement sans disque.

## Responsibility

- `process_scan(ProcessScanDTO)` : lire le scan, construire la grille (celle que l'acquisition a prévue quand sa description la donne, sinon la grille carrée), calibrer la phase et soustraire le champ primaire, tous deux lus sur les `border_width` anneaux du bord, recaler chaque ligne de scan sur ses bouts, tourner le repère si des angles sont donnés (de préférence ceux que l'acquisition a appliqués), interpoler sauf demande contraire, ranger chaque étape.
- Consigner dans le fichier d'étapes sa source : le CSV relu, son SHA-256 (que le lecteur de CSV calcule sur les octets lus), l'identifiant de l'activité et l'empreinte du CSV que l'acquisition a consignées dans son fichier de paramètres, et si les deux empreintes sont égales ; ranger avec elles les points bruts relus du CSV, une fois la grille construite. Un CSV qui n'est plus celui que l'acquisition a haché est traité quand même, avec un avertissement (`pipeline.source_changed`) et `source_sha256_matches` à faux dans le fichier.
- Consigner avec les étapes la référence qui a servi : méthode (`reference_method` = `border`), largeur effective, nombre de points, angle de chaque voie et son origine (`phase_angle_sources`), vecteur soustrait (`mean_amplitudes`) ; le journal le dit aussi (`pipeline.reference`).
- Rendre un `ProcessingSummaryDTO` : étapes faites, erreurs, succès, fichier, historique.
- Journaliser chaque étape dans les mêmes événements que l'ancien pipeline (`pipeline.started`, `pipeline.step`, `pipeline.finished`, `pipeline.failed`), et l'origine de la grille (`pipeline.grid`, en avertissement quand un point tombe hors de la grille prévue).

## Design

- Le lecteur de CSV, l'écrivain d'étapes, le lecteur de la grille prévue et le lecteur de la provenance arrivent par le constructeur (sans lecteur de provenance, `NO_ACQUISITION_PROVENANCE` : la source n'est consignée que par son empreinte) ; sans lecteur de grille prévue, le service prend `NO_SCAN_PLAN` (`no_scan_plan_reader.py`), un lecteur qui ne connaît aucune grille, et chaque scan reçoit la grille carrée ; les calculs sont ceux du domaine, créés à chaque traitement avec les paramètres de la demande.
- Un échec d'étape est journalisé puis relancé, comme avant : l'appelant (l'acquisition) l'attrape.
- Sans angles de rotation, l'étape `rotated_frame` n'est pas écrite, et l'interpolation prend l'étape précédente.
- Les angles de rotation viennent d'abord de la demande `applied_rotation_angles` (ceux que l'acquisition a appliqués, lus dans son fichier de paramètres par le catalogue), à défaut de `parameters.rotation_angles` (les angles idéaux du gabarit). Le service ne lit pas le fichier : il décide seulement de la priorité, et le journal dit la source (`pipeline.rotation_source … source=acquisition_parameters|request|none`). Sans description de l'acquisition, rien ne change, ce que l'étalon `golden_master_test` prouve.

## Les sauts du champ primaire

- Active par défaut (`ProcessingParameters.compensate_jumps`, `ProcessingPipeline(compensate_jumps=False)` pour la couper), la compensation cherche les sauts dans l'ordre réel des points, que le CSV donne par sa colonne `point_index`. Le service en fait une grille des rangs, avec la même grille que les tensions.
- Un saut compensé : la phase tourne chaque point par les angles de sa référence, la soustraction retire cette référence tournée, et les étapes disent `reference_method: border_by_zone`, les angles, les amplitudes et les points de bord de la zone principale. Sans saut, scan incomplet, trop petit ou non numéroté : exactement le calcul d'avant, au bit près (tests d'identité, étalon inchangé, cylindre métallique identique à la sortie de `a635832e`).
- Le dossier `jump_compensation_record.py` construit la trace rangée dans le groupe `/jump_compensation`, à chaque traitement, appliquée ou non : la raison, les réglages, les zones avec leur référence et leurs angles, les périodes avec leur score, les sauts, les ruptures, les bascules, le nombre et la place des points vides (ligne et colonne, x et y), la carte des zones et la référence de chaque point. Les points sont numérotés dans l'ordre d'acquisition, à partir de 0.
- Les points vides restent NaN jusqu'à la rotation ; l'interpolation les remplit, et le service range avec elle le masque des points remplis (`filled_points`).

## La compensation par ligne de scan

- La ligne de scan est un concept central de la chaîne (décision de l'auteur de la thèse, 2026-12-22) : une ligne est un passage de l'axe rapide, dans l'ordre de mesure (`point_index`), et chaque ligne porte ses facteurs de correction et le champ primaire lu à ses bouts.
- Active par défaut (`ProcessingParameters.compensate_lines`, `line_end_points` = 3 ; `ProcessingPipeline(compensate_lines=False, line_end_points=k)`), l'étape vient après la soustraction de la référence, compensation des sauts comprise, et avant la rotation, donc en repère capteur. Le domaine (`line_compensator`) retire à chaque ligne la ligne de base droite qui joint la moyenne de ses k premiers points à celle de ses k derniers, points vides exclus.
- L'étape `line_compensated` n'est rangée que si les lignes ont été compensées ; la rotation part alors d'elle. Coupée, sans `point_index`, scan incomplet ou lignes trop courtes : la rotation part de `amplitude_subtracted`, et les étapes sont celles d'avant au bit près (cylindre métallique et cylindre en Téflon identiques à `8af8c549`, étalon inchangé).
- `line_compensation_record.py` construit la trace rangée dans le groupe `/line_compensation`, à chaque traitement, appliquée ou non : `applied`, la raison, `end_points`, le repère (`sensor`), l'hypothèse écrite, et par ligne, dans l'ordre du temps : rang, coordonnée, sens (+1 / −1), premier et dernier `point_index`, coordonnée et nombre de points valides de chaque bout, champ primaire de chaque bout (après calibration de phase, avant soustraction de la référence) et son angle (lu, jamais appliqué), ligne de base retirée à chaque bout. Les valeurs par voie sont complexes, I + iQ de x, y, z.
- Une ligne dont un bout n'a aucun point valide reste telle quelle ; le journal le dit (`pipeline.lines_left_as_they_are`) et la trace la nomme (`uncompensated_lines`).
- Sur les données réelles, la chaîne redonne les chiffres de l'étude « corrections du scan indépendantes de l'objet » : quadrature efficace totale du Téflon 0,0721 → 0,0515 mV, du cylindre métallique 0,212 → 0,233 mV (la raie basse fréquence y reste).
