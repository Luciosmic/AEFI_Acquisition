# Plan : signe de la quadrature et unité de conversion

**Prochaine action :** l'humain essaie la tranche 2 au banc (carte `detection-synchrone-differential-v0`, signe −1 déjà déclaré) : vérifier le signe de Q sur une mesure connue (CIRCULAR_PLUS puis CIRCULAR_MINUS : le signe de Q doit s'inverser) ; l'humain le fera plus tard, hors de ce chantier (décision du 2026-12-01 : point considéré comme bouclé ici). Signe de `Final_v4_ASSOCE` : −1 confirmé par l'humain le 2026-12-01, remplace « non renseigné ». Calibration de phase : aucune entrée pour la signature de la carte montée dans `synchronous_detection_phase_calibration.json` tel que lu ; les entrées sont un écart de registres DDS4 − DDS1 réglé par l'opérateur, pas une phase calculée sur Q : le signe ne les fausse pas si elles viennent d'un zéro de Q (à confirmer par l'humain). Ensuite tranche 3 (post-traitement) : se fier à `components.adc.quadrature_sign_correction`, jamais au signe du catalogue, qui peut être à −1 dans un fichier 1.7 non corrigé (2026-12-01, entre 13 h 35 et la tranche 2).

**Fait (2026-12-01 au 2026-12-08, données existantes, au lieu de la tranche 3) :** décision de l'humain : toutes les acquisitions du logiciel actuel ont Q inversé, on corrige les fichiers. 96 CSV corrigés (signe changé dans le texte, chaque cellule contrôlée), 43 `.h5` refaits (29 recalculés par le post-traitement avec les réglages de l'ancien fichier, 14 anciens inversés en place). Données LabVIEW (2020-2025) non corrigées, décision du 2026-12-08 : une note par groupe dit que Q y est inversé ; les 8 `_E_all` de 2025 corrigés par erreur ont repris leur original. `ARCHIVES` et `old_data_from_labview_software` rangés en un dossier par acquisition, chacun avec sa note (`LISEZMOI-*signe-quadrature*.md`). Originaux, scripts, contrôles et table de rangement : `C:\Users\manip\Desktop\AEFI_correction-signe-quadrature_2026-12-01\`. Les 2 `.xlsx` d'avril 2026 corrigés le 2026-12-09 (signe changé dans le XML des feuilles de données, 2 646 valeurs chacun ; la feuille de comparaison ne bouge pas).

**Fait (2026-12-01, simulateur) :** le mode simulé ajoutait Q après la correction et ne prouvait rien. La carte simulée sort maintenant −Q quel que soit le signe déclaré, puis le facteur s'applique : signe faux ou absent = −Q. Convention +sin φ vérifiée contre un démodulateur numérique (DDS3 = DDS4 + 90°) et les phases du vrai adaptateur. Non vérifiable sans banc : sens (avance ou retard) de DDSx_PW, que la fiche AD9106 ne précise pas dans le passage lu, et référence qui démodule Q.

**Fait (2026-12-01, tranche 2) :** écriture directe hors gate (accord de l'humain, gate trop lent). Règle `QuadratureSignCorrection` (domaine), événement `QuadratureSignCorrectionChanged`, port `IQuadratureSignCorrectionPort` implémenté par `ADS131A04Adapter.measurement_from_raw` (seul passage de toutes les lectures), `QuadratureSignCorrectionHandler` (suit le catalogue en direct, reporté à la fin d'un scan), bandeau dans le panneau Scan quand rien n'est déclaré, `components.adc.quadrature_sign_correction` toujours écrit dans l'export (schéma 1.8). Tests par simulation verts (1334 en interface, application et domaine ; un échec étranger, `ParameterType.DISPLAY` d'une autre session) ; application complète démarrée en simulation : facteur −1 appliqué pour la carte montée.

**Fait (2026-11-27, tranche 1 bis) :** deux panneaux. « Configuration du banc » (`bench_configuration`) tient le catalogue et le montage, groupés en Capteur, Électronique (dont l'unité de conversion) et Mouvement ; « Calibration » tient la calibration du capteur, la géométrie des sources, la transmission et les deux mesures de l'unité de conversion (débit d'acquisition du microcontrôleur, cadence de sortie de l'ADC), qui pré-remplissent les formulaires du catalogue. Tests de l'interface verts (210), tableau de bord construit.

**Fait (2026-11-27) :** tranche 1 codée, tests localisés verts (260). Le DDS, l'ADC et le microcontrôleur forment l'assemblage `digital_analog_signals_processing_unit` du domaine, montré sous un onglet « Unité de conversion entre signaux numériques et analogiques » dans « Électronique ». La carte de conditionnement porte la grandeur `quadrature_output_sign` (−1 ou +1, sinon non renseignée), exportée sans dimension. `solidai verify` ne se construit pas sur le PC du labo (paquet `solid-verify-core` absent) : non joué.

## Pourquoi

Le 2026-11-27, l'humain constate que toutes les données acquises jusqu'ici ont la voie en quadrature inversée : l'ADC lit −Q au lieu de Q.
La liaison entre la carte de conditionnement et l'unité de conversion passe par des connecteurs droits ; c'est la carte de conditionnement qui sort ses voies en quadrature broches P et N échangées, pour éviter un croisement de pistes.
Le signe est donc une propriété de la carte de conditionnement.
La thèse garde la convention $e^{+j\omega t}$ partout et corrige le signe de la quadrature mesurée à l'entrée des données (GRAPHE-THESE, décision du 2026-11-26).

L'humain demande aussi de regrouper dans l'application, avec le langage du graphe, ce qui forme l'unité de conversion entre signaux numériques et analogiques (clé `digital-analog-signals-processing-unit`) : l'ADC, le DDS et le microcontrôleur.

## Décisions validées (2026-11-27)

- Le signe de la voie en quadrature se déclare sur la carte de conditionnement, dans son onglet du catalogue : −1 pour la carte montée aujourd'hui, « non renseigné » pour la V4 tant qu'elle n'est pas vérifiée.
- La correction s'applique une seule fois, à la lecture de l'ADC ; affichage, corrections de phase et export suivent alors la convention de la thèse.
- Chaque export enregistre le signe appliqué ; un fichier sans ce champ est ancien, à quadrature inversée.
- Sans signe renseigné pour la carte montée, l'application l'affiche en avertissement et ne corrige rien en silence.

## Tranches

1. Regroupement « Unité de conversion » et déclaration du signe dans le catalogue.
1 bis. Séparer la configuration et la calibration en deux panneaux (demande de l'humain du 2026-11-27 : « ne plus mélanger les contextes »). « Configuration du banc » tient le catalogue des composants et leur montage (contexte `test_bench_configuration`) ; « Calibration » tient la calibration du capteur, la géométrie des sources, la transmission et les mesures de caractérisation de l'unité de conversion (contexte `test_bench_calibration`).
2. Application du signe à la lecture de l'ADC, avertissement si non renseigné, signe dans l'export.
3. Post-traitement : corriger les fichiers anciens (worktree `dev_post_processor`).
