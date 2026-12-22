# Architecture du post-traitement AEFI

Le post-traitement transforme le CSV d'un scan en six étapes calculées, rangées dans un `.h5` qu'il crée à côté du CSV de l'acquisition (qui n'exporte que des CSV), et les montre dans une fenêtre à panneaux.
Il suit les couches de l'acquisition. Le détail de chaque atome est dans son `<nom>_intention.md`, à côté de son code.

## Couches

```mermaid
flowchart TB
    subgraph interface["interface/"]
        shell["shell/ : fenêtre, câblage, headless_wiring"]
        panels["panneaux Acquisitions, Carte, Logs + leurs presenters"]
    end
    subgraph application["application/"]
        catalog["acquisition_catalog_service"]
        process["post_processing_service"]
        fieldmap["field_map_service"]
    end
    subgraph domain["domain/"]
        record["acquisition_record : l'état d'une acquisition"]
        calc["processing/ : grid_builder, border_reference, phase_calibrator, amplitude_subtractor, frame_rotator, interpolator, processing_steps"]
    end
    subgraph infra["infrastructure/"]
        repo["export_folder_repository"]
        reader["csv_scan_reader"]
        writer["hdf5_step_writer"]
        stepreader["hdf5_step_reader"]
        logging["logging"]
    end
    panels --> catalog & process & fieldmap
    catalog --> record
    process --> calc
    repo -.implémente.-> record
    reader -.implémente.-> process
    writer -.implémente.-> process
    stepreader -.implémente.-> fieldmap
```

Le sens des dépendances : l'interface et l'infrastructure importent l'application, l'application importe le domaine, le domaine n'importe que la bibliothèque standard et numpy/scipy. `_tests/architecture_test.py` le vérifie (ni `PySide6`, `pandas`, `h5py`, `pathlib`, ni l'acquisition dans `domain/` et `application/`).
`aefi_acquisition_upstream/` est le seul endroit qui emprunte du code à `src/` (fenêtre à panneaux, barre de tâches) : il règle `sys.path` et liste ce qu'il emprunte.

## Les six étapes

| Étape | Atome (`domain/processing/`) | Ce qu'il fait |
|---|---|---|
| `preprocessed` | `grid_builder` | CSV d'un scan, même incomplet, en grille carrée complétée de NaN, avec l'étendue |
| `phase_calibrated` | `phase_calibrator` | chaque voie tournée de l'angle qui annule la quadrature de la référence du bord, signe de I conservé ; une voie faible (moins de 20 % de la plus forte) prend l'angle moyen des autres, modulo 180° ; si le champ primaire a sauté, chaque point par la référence de son instant (voir « Les sauts du champ primaire ») |
| `amplitude_subtracted` | `amplitude_subtractor` | référence du bord du champ calé retranchée à tous les points, en phase et en quadrature ; après un saut, la référence de chaque point |
| `line_compensated` | `line_compensator` | chaque ligne de scan (un passage de l'axe rapide, dans l'ordre de `point_index`) moins la ligne de base droite qui joint la moyenne de ses 3 premiers points à celle de ses 3 derniers, points vides exclus, en repère capteur ; rangée seulement quand les lignes sont compensées (voir « Les lignes de scan ») |
| `rotated_frame` | `frame_rotator` | rotation par quaternion du repère du capteur au repère des sources, angles de montage P = Rx·Ry·Rz ; les angles sont ceux que l'acquisition a appliqués (fichier des paramètres), à défaut les angles idéaux du gabarit |
| `interpolated` | `interpolator` | grille plus fine, `linear`, `cubic` ou `nearest`, NaN respectés |

Les noms et l'ordre sont fermés dans `processing_steps` ; les paramètres (largeur du bord, méthode, taille de grille, angles) y sont gelés.

**La référence du bord** (`border_reference`) est la moyenne, voie par voie, des points mesurés des 5 anneaux extérieurs (`border_width`), comptés sur le rectangle réellement mesuré. Elle sert à la phase et à la soustraction. Du 2026-01-23 au 2026-12-21, la chaîne prenait à la place le seul pixel (0, 0) : les `.h5` de cette période portent `reference_point`, et la fenêtre dit « pixel (0, 0) ».

## Traiter une acquisition

```mermaid
sequenceDiagram
    actor Opérateur
    participant P as AcquisitionsPresenter
    participant C as acquisition_catalog_service
    participant S as post_processing_service
    participant R as csv_scan_reader
    participant A as acquisition_provenance_reader
    participant W as hdf5_step_writer
    Opérateur->>P: bouton « Traiter »
    P->>C: list_acquisitions (état de chacune)
    loop chaque acquisition à recalculer
        P->>S: process_scan(csv, fichier d'étapes, paramètres)
        S->>R: lire le CSV (points et SHA-256)
        S->>A: activité et empreinte du CSV déclarées
        S->>W: créer le .h5, consigner la source, ranger les points bruts
        loop six étapes
            S->>S: calcul du domaine
            S->>W: ranger l'étape
        end
        P->>C: report_outcome (réussite, ou étape fautive et message)
    end
    P->>P: bilan dans le journal, liste réaffichée
```

Une acquisition qui échoue ne stoppe pas les suivantes ; son échec nomme l'étape fautive.
Le fichier d'étapes est le `.h5` du dossier de l'acquisition, `<dossier>/<nom du dossier>.h5` (`processing_store_path`). L'acquisition ne l'écrit plus : le post-traitement le crée au premier traitement et le complète ensuite, sans toucher au CSV.

## L'état d'une acquisition

`AcquisitionRecord` décide, sans rien écrire :
- **à recalculer** si le fichier d'étapes manque, s'il ne contient pas `preprocessed`, si le CSV est plus récent que le fichier d'étapes, ou si le recalcul est forcé ;
- **traitée** sinon ;
- **en échec** pour une acquisition dont le traitement a échoué dans la session, avec son message.

Le catalogue liste ces états à l'ouverture et n'écrit aucun fichier : c'est ce que garde `_tests/launch_test.py`, en lançant la fenêtre dans un processus neuf.

## Structure du `.h5`

```
<acquisition>.h5
├── /preprocessed          data [N×N×6], attrs : extent, grid_size, channel_names, timestamp
├── /phase_calibrated      data [N×N×6], attrs : phase_angles (rad, par voie), phase_angle_sources (own | mean_of_strong_axes | none),
│                                                reference_method (border), border_width (anneaux utilisés), border_points, timestamp
├── /amplitude_subtracted  data [N×N×6], attrs : mean_amplitudes (vecteur soustrait, 6 canaux), reference_method, border_width,
│                                                border_points, timestamp
├── /rotated_frame         data [N×N×6], attrs : rotation_angles, quaternion, rotation_matrix, timestamp
└── /interpolated          data [M×M×6], attrs : interpolation_method, quality_metrics, timestamp
```

Chaque `.h5` créé par le post-traitement porte aussi, en plus des étapes :

```
├── /raw_scan              positions [n×2], values [n×6], attrs : channel_names   (les points relus du CSV, pas une étape)
└── attributs de la racine : source_csv, source_sha256, source_activity_id, source_declared_sha256,
                             source_sha256_matches, load_timestamp, processing_history
```

- `source_sha256` est l'empreinte des octets du CSV lus ; `source_declared_sha256` celle que l'acquisition a consignée dans `data.files` de son fichier de paramètres, `source_activity_id` son `provenance.activity.id`. `source_sha256_matches` dit si les deux sont égales : faux, le CSV n'est plus celui que l'acquisition a fermé (avertissement `pipeline.source_changed`), le traitement a lieu quand même. Absents quand le fichier des paramètres ne les dit pas.
- Les points de la sonde de champ restent dans leur CSV d'accompagnement : le `.h5` ne les recopie pas.
- Un `.h5` d'une acquisition antérieure à ce changement (écrit par l'acquisition, avec `/scan_data`) se complète de la même façon ; `raw_scan` s'y ajoute sans toucher à ses groupes.

Les six canaux sont les tensions en phase et en quadrature de x, y et z.

### Les sauts du champ primaire

```
├── /jump_compensation     (pas une étape ; réécrit à chaque traitement, appliqué ou non)
│     attrs    : applied, reason (vide si appliqué ; no_jump, disabled, no_acquisition_order, missing_points,
│                repeated_numbers, not_line_by_line, too_small, no_stable_zone), compensated_jumps, empty_points,
│                fast_axis, border_width, stable_zones, short_zones, unstable_periods, in_line_flips,
│                in_line_ruptures, in_line_search, highest_score, main_zone
│     JSON     : settings, channel_names, zones (référence, angles, points de bord, premier et dernier point),
│                periods (dernier point avant, premier après, score, voie), jumps (niveaux, marche, ruptures), flips
│     tableaux : zone_map [N×N], references [N×N×6], empty_points_row_column, empty_points_xy, cut_times,
│                cut_scores, border_noise, line_noise
├── /raw_scan/acquisition_order   numéro de chaque point dans le temps (colonne point_index du CSV)
└── /interpolated/filled_points_mask [M×M], attr filled_points : points tirés d'un point laissé vide
```

**Les sauts** (`scan_path`, `jump_detector`, `jump_compensator`) : quand le champ primaire saute pendant le scan, les bouts des lignes, lus dans l'ordre réel des points, le montent ensemble des deux côtés. Chaque zone stable reçoit la référence de la zone principale (la plus longue), décalée du saut lu sur le bord ; dans la période instable, la référence suit le niveau ligne par ligne, et les points où il changeait restent vides (NaN) jusqu'à l'interpolation, qui les remplit et le dit. Les étapes portent alors `reference_method: border_by_zone` et les angles de la zone principale. Méthode et réglages : étude `sauts-au-cours-d-un-scan-et-correction-par-zone-de-bord-stable` d'AEFI-THESIS-DATA-EXPERIMENTAL (2026-12-21). Active par défaut ; `ProcessingPipeline(compensate_jumps=False)` la coupe. Sans saut, sans `point_index`, scan incomplet ou de 20 lignes ou moins : le calcul d'avant, au bit près. Un `.h5` d'avant n'a pas le groupe, et la fenêtre dit « N/A ».

### Les lignes de scan

La ligne de scan est un concept central : un passage de l'axe rapide, dans l'ordre de mesure, avec ses facteurs de correction et le champ primaire lu à ses bouts (décision de l'auteur de la thèse, 2026-12-22).

```
├── /line_compensation     (pas une étape ; réécrit à chaque traitement, appliqué ou non)
│     attrs    : applied, reason (vide si appliqué ; disabled, no_acquisition_order, missing_points, repeated_numbers,
│                not_line_by_line, lines_too_short), end_points, frame (sensor), hypothesis, fast_axis, lines,
│                compensated_lines
│     JSON     : axes (x, y, z), uncompensated_lines (rangs des lignes laissées telles quelles)
│     tableaux : une ligne par ligne de scan, dans l'ordre du temps : line_rank, line_coordinate, direction (+1/−1),
│                first_point_index, last_point_index, line_compensated, start_/end_coordinate,
│                start_/end_valid_points, start_/end_primary_field [L×3 complexe], start_/end_primary_phase [L×3],
│                start_/end_baseline [L×3 complexe]
└── /line_compensated      l'étape, seulement quand les lignes ont été compensées
```

**Les lignes** (`scan_path`, `line_compensator`) : après la soustraction de la référence (sauts compris), chaque ligne perd la ligne de base droite, selon la coordonnée de parcours, qui passe par la moyenne de ses `line_end_points` premiers points et par celle de ses derniers, points vides exclus. L'hypothèse, écrite dans le fichier : ces points sont hors du champ de l'objet. Le champ primaire de chaque bout est lu après la calibration de phase, avant la soustraction ; son angle par voie est un diagnostic, jamais appliqué. Une ligne dont un bout n'a aucun point valide reste telle quelle et la trace la nomme. Méthode : étude `corrections-du-scan-independantes-de-l-objet` d'AEFI-THESIS-DATA-EXPERIMENTAL (2026-12-22), qui ramène la quadrature efficace totale du Téflon de 0,0721 à 0,0515 mV. Active par défaut ; `ProcessingPipeline(compensate_lines=False)` la coupe, et alors, comme sans `point_index`, les étapes sont celles d'avant au bit près.

## Tests

- **Étalon** (`_tests/golden_master_test.py`) : trois scans synthétiques traités par le service, chaque étape comparée octet pour octet à `_tests/golden/` (`np.array_equal`, NaN égaux). Il ne change qu'avec une décision sur les chiffres.
- **Atomes** : chaque dossier de `domain/processing/` a son `_tests/`, avec des fonctions analytiques à résultat connu (phase décalée, fond constant, rotation, convergence O(h²) en linéaire et O(h⁴) en cubique, grille incomplète).
- **Adaptateurs** : chaque adaptateur a son Fake et une suite de contrat que le réel et le Fake passent.
- **Presenters** : testés avec une vue Fake, le vrai catalogue et le vrai service sur des Fakes.
- **Lancement** (`_tests/launch_test.py`) : `composition_root.py` en sous-processus, Qt hors écran.
- **Le `.h5` naît du CSV seul** (`_tests/h5_created_from_the_csv_alone_test.py`) : un dossier avec le CSV et son fichier de paramètres, sans `.h5`, donne le `.h5` complet (cinq étapes, points bruts, source), avec une empreinte égale à celle du fichier des paramètres.
- **Côté acquisition** : `src/infrastructure/aefi_post_processor_port`, `scan_export_with_post_processing_integration_test.py` (un scan simulé exporté, un seul CSV, aucun `.h5` avant le traitement, puis le `.h5` du traitement avec la provenance) et `external_modules_panel_test.py` figent l'appel de l'adaptateur et le fichier produit.

## Diagrammes

`diagrams/class_diagrams.puml` (classes des couches), `diagrams/test_*.puml` (stratégie de test analytique). `diagrams/sequence_diagrams.puml` décrit l'analyse du bruit, pas le post-traitement.
