# Tâches actives

## Reprise sur une autre machine : bilan git du 2026-11-10 (PC du labo)

**But :** permettre d'auditer vite l'état du dépôt depuis le Mac, sans la mémoire de Claude du PC.

**État git au 2026-11-10 :**
- `develop` = `origin/develop`, rien en attente. Les 13 commits du Mac (3 au 7 nov.) ont été fusionnés
  (`29241e8`, sans conflit, 1528 tests verts sur `src/`, 0 échec). Commits suivants : calibration → `test_bench`
  (`67e4350`) et onglet « Transmission » (`1b85d0c`).
- `main` avancé sur `develop` le 2026-12-01 (`9bdc9eda`), sans nouveau tag. Avant cette date, son passage n'avait pas
  encore été décidé.
- Tests : lancer `uv run pytest src`. Sans `src`, pytest ramasse `archives/` et `external_modules/` et s'arrête
  sur 27 erreurs d'import sans rapport avec le code.

**Fait depuis le 2026-10-30 (voir `git log`) :**
- début du retrait de StepScan ;
- rangement du domaine (`detection_devices`, `shared_kernel/motion`, `test_bench`) ;
- abandon de la calibration par barre et LIDAR, archivée dans `archive/bar-lidar-calibration` ; ses corrections
  générales sont dans `develop` ;
- transmission exprimée en µm par incrément (20,62, référence du seed) ;
- panneau de mouvement en incréments ;
- `InertialProbe` utilisé dans toutes les couches.

**À faire, noté nulle part ailleurs dans le dépôt :**
- [ ] **Suite du retrait de StepScan**, dans cet ordre, sur une branche neuve depuis `develop` :
      1. retrait du mode différentiel par point (la section `differential` de l'export v1 reste, avec
         `enabled=false`) ;
      2. index de trajectoire (`ScanTrajectory.lines()`, `global_index()`, `line_count` ; l'index global va dans
         `LineGridPoint`) ;
      3. l'export et le presenter lisent `AefiPointAcquired` et `AefiLineAcquired`.
- [ ] **Promesse au chantier `detection_devices` :** ne pas déplacer `narda_point`, `aefi_point` et `aefi_line`
      avant que les 3 étapes ci-dessus soient fusionnées dans `develop`.
- [ ] **Exclusion entre scan et moteurs :** `ExclusiveControl` existe mais n'est pas branché dans `src/main.py`.
      Le branchement vivait dans un commit propre à la barre, resté dans l'archive.
- [ ] **Ménage git :**
      - supprimer `feature/lidar-esp32-and-fixes`, en local et sur origin (entièrement dans `develop`) ;
      - sur le PC seulement, supprimer le worktree orphelin `AEFI_Acquisition/.claude/worktrees/agent-a97ccaca7cf5d7cb8`
        et la branche locale `feature/scan-remove-step-scan` (déjà dans `develop`).
- [ ] **`CLAUDE.md` :** l'import `@../../_system/manual/convention-des-notes-hors-graphe.md` ajouté depuis le Mac
      ne se résout pas sur le PC, où le dépôt est dans `C:\Users\manip\AEFI_Acquisition_dev`. À rendre valable
      sur les deux machines.
- [ ] **Rangement du domaine, question ouverte :** la phase de détection synchrone et l'analyse de débit de l'ADC,
      aujourd'hui dans l'agrégat Calibration (`domain/test_bench/calibration`), iraient-elles mieux dans
      `detection_devices/aefi_device` ?
- [ ] **`goals.md` :** le tableau « Migrations réalisées » (vers la ligne 352) est périmé : il marque comme faites
      des migrations qui n'ont jamais eu lieu.
- POC n8n (visualiser les traces par couche DDD, appeler des blocs du domaine en développement) : archivé le
  2026-10-15 sur `origin/feature/n8n-ddd-workflow-viz`, sous `tools/n8n_workflow_poc/`. Deux pannes connues à la
  reprise : le port 8765 est pris par le serveur MCP d'observabilité, et `dev_bridge.py` importe `domain.step_scan`.
  Le pont passe par un serveur HTTP local persistant, pas par le nœud Execute Command de n8n, bloqué par défaut.

**Ce qui n'est pas dans git :** les données de fonctionnement de `.aefi_acquisition/` (configs, calibrations
saisies dans l'application, scans). La mémoire native de Claude est coupée sur le PC depuis le 2026-11-16 ; son
contenu est réparti dans ce repo (`_system/ops/traces/2026-11-16-migrer-la-memoire-native-vers-les-repos/`).

## Démarrage « banc non calibré » : parcours de calibration de la transmission mécanique

**Statut** (2026-10-13, branche `fix/arcus-startup-uncalibrated`) : l'application démarre sans conversion
mm/impulsion (p. ex. moteur « IGUS-S-AN-060-035-060 » sans « Pas par tour ») ; mouvement en mm et scan sont
refusés par erreur typée (le homing, en impulsions sur les fins de course, reste autorisé), un bandeau nomme la grandeur manquante et l'onglet où la saisir. La saisie de la
grandeur (panneau Calibration, onglet « Moteurs ») applique la conversion en direct, sans redémarrage.

À faire (pourquoi : l'opérateur ne doit pas avoir à éditer des fichiers ni relire les logs pour calibrer) :
- [x] Parcours de calibration de la transmission mécanique : onglet « Transmission » du panneau Calibration
      (2026-11-10) — saisie µm par incrément, micro-pas, courants ; appliquée en direct hors scan, refusée pendant un scan.
- [ ] Redémarrage requis : une transmission déjà appliquée n'est pas changée en session ; ajouter un état visible
      « transmission modifiée, redémarrer l'application » (voir `_system/ops/ponytail-debt.md`).
- [ ] Mode mock : démarre non calibré avec la donnée runtime ; décider d'une transmission de test explicite.
- [ ] Valider sur banc réel : démarrage avec le contrôleur Arcus sans conversion (vérification en impulsions) et
      application en direct après saisie. Non testé sur matériel.

## Domaine scan : dette après le refactoring Scan fin + agrégats forts + Unit of Work

**Statut** (2026-10-09) : modèle implémenté côté domaine/application (steps 1-9), décision dans
`_system/documentation/adr/004_scan_thin_aggregate_strong_aggregates_unit_of_work.md`. `FlyScan` est supprimé
(remplacé par `AefiLine` + `Scan` fin) ; `Scan` fin, `AefiPoint`, `AefiLine` et `NardaPoint` sont des agrégats,
un agrégat par transaction (`IUnitOfWork`). Fly-scan et Narda en agrégat : **implémentés côté
domaine/application, à valider sur matériel** (non éprouvés au banc dans ce modèle). Le scan Z est
supprimé le 2026-10-15, à recréer quand il sera développé ; git garde l'implémentation à `c4dc0e3`.

À faire (pourquoi : fermer les écarts connus de l'ADR-004) :
- [ ] États terminaux du `Scan` fin (`CANCELLED`/`FAILED`) : aujourd'hui il reste `STARTED` après annulation ou échec.
- [ ] Commande de réconciliation opérateur (pas de retry automatique : action visible déclenchée par l'opérateur).
- [ ] Événement d'échec visible pour une source facultative qui échoue (décision actée dans l'ADR-004, pas encore implémenté).
- [ ] Enrichir `AefiPoint` (index, baseline) pour que l'export lise via les repositories au lieu des événements
      hérités (`ScanPointAcquired`, publié par `StepScan` avant le commit).
- [ ] `ScanStarted` du nouveau modèle (`Scan.start()` n'émet rien ; le `ScanStarted` hérité a la même forme de topic).
- [x] Tests fly-scan : pause/annulation en milieu de ligne (rollback de ligne sur pause, aperçu provisoire, `AefiLineAbandoned`) : implémenté côté application, à valider sur matériel.
- [x] Fly-scan, trous de l'audit du rollback (branche `feature/fly-scan-rollback-finish`) : publication + commit d'une ligne en un bloc (pause/annulation différées après le commit), arrêt moteur sur annulation/échec en cours de ligne, effacement de l'aperçu non confirmé sur la carte, aperçu absent des fichiers de mesure (présent dans `_events.jsonl`), mock moteur qui s'arrête vraiment, pas d'`AefiLineAbandoned` sans point, libération des flux idempotente : implémenté côté application, à valider sur matériel.
- [x] Valider sur banc l'arrêt immédiat du moteur par `stop()` à la pause et à l'annulation en cours de ligne de fly-scan : **validé au banc le 2026-10-30** (`develop` f826257). Pause : moteur immobile < 0,41 s après la commande, 13 mm avant la fin de ligne, ligne abandonnée puis refaite depuis son début, export sans doublon. Annulation : arrêt en 382 ms, export limité aux lignes commitées. Le cas « échec en cours de ligne » n'a pas été provoqué au banc.
- [ ] Anomalies vues au banc le 2026-10-30 :
  - Une zone de step-scan Y = 0–30 mm a été acceptée alors que le banc touche sa fin de course vers y ≈ 0 (erreur Arcus `LIMIT`). Après l'erreur, X a poursuivi son déplacement, et le CSV a enregistré la position commandée (y = 0) au lieu de la position réelle (0,17).
  - Un mouvement interrompu par `stop()` publie `MotionCompleted` au lieu d'un événement « arrêté ».
  - L'appel `stop()` n'est pas tracé dans le log de l'adaptateur Arcus.
  - Le log applicatif s'arrête au démarrage du serveur MCP. C'est corrigé par abdf1ea, qui n'est pas encore dans `develop`.
- [ ] Matériel Arcus, concurrence `stop()` / worker : un `MOVE_TO` déjà dépilé par le worker de l'adaptateur mais pas encore envoyé au contrôleur peut partir APRÈS le `STOP` (le moteur repart alors vers la fin de ligne) ; et `is_moving()` lu juste après `STOP` peut encore renvoyer l'ancien état tant que le registre n'est pas rafraîchi (attente ~0,25 s). Vérifier au banc qu'une pause/annulation en début de balayage arrête bien le moteur et que l'attente `is_moving()` du service ne conclut pas trop tôt.
- [ ] Déclarer les unités de `Position2D` dans les événements (standard de contrats auto-descriptifs).
- [ ] Mesurer sur matériel réel le coût par point du nouveau chemin (≈ +25 µs en WARNING, ≈ +150 µs en INFO mesurés en mock).
- [ ] Valider sur matériel : fly-scan par `AefiLine`, sonde Narda requise au démarrage et échec visible si elle disparaît.
- Vigilance : ne pas confondre le « line-scan » (step-scan le long d'une droite, sur `AefiPoint`) avec `AefiLine` (ligne du fly-scan).

## Capteur inertiel LSM9DS1 : panneau en direct (fait côté code), dette lidar et vérifications au banc

**Statut** (2026-10-13, branche `feature/inertial-sensor-panel`) : panneau « Capteur inertiel » en
direct (accéléromètre, gyroscope, magnétomètre, lidar) implémenté et testé avec le fake ; **non
éprouvé sur la carte réelle dans ce dépôt** (le driver a été validé sur COM5 dans le dossier de
travail `Hardware - Drivers/LSM9DS1` de la thèse). Pourquoi : à terme, ces valeurs serviront à
attendre la stabilisation mécanique du banc avant une mesure de scan — pas dans cet incrément.
Service `inertial_probe_service`, adaptateur `lsm9ds1/`, config `config_templates/lsm9ds1_config.json`.

À faire :
- [ ] **Dette lidar (non silencieuse)** : le lidar mesure une distance, ce n'est pas un capteur
      inertiel ; il est un canal du même flux (même carte, même liaison série = considération
      d'infrastructure). Lui donner un concept et un port distincts (DTO, port, événement, panneau),
      la carte partagée restant un détail d'infrastructure (un driver, deux adaptateurs). Voir
      `_system/ops/ponytail-debt.md`.
- [ ] Valider sur la carte réelle depuis cette application : connexion, démarrage du flux (≈ 0,5 s,
      dans le thread de travail), cadence mesurée ≈ 25 Hz avec lidar, arrêt `S*` à la fermeture de
      l'application (la carte garde son flux actif port fermé).
- [ ] Vérifier les valeurs signalées « non vérifiées » : plage du gyroscope (490 °/s repris d'un
      VI), diviseur 2^15 contre 2^16 du magnétomètre, lidar en mm (3 distances connues), plage de
      l'accéléromètre (6 orientations).
- [ ] Calibration au repos : facteur 0,9673 issu d'une seule orientation, **non appliqué** ; à
      refaire sur 6 orientations avant de l'appliquer.
- [ ] Sous-ensembles de capteurs sans accéléromètre (magnétomètre+lidar, gyroscope+lidar,
      magnétomètre+gyroscope) : ordre des champs supposé, jamais observé.
- [ ] Le « COM8 » du Narda est encore codé en dur dans `main.py` (`NARDA_COM_PORT`) alors que
      `config_templates/electric_field_probe_config.json` existe : même traitement que la carte
      LSM9DS1 (hors périmètre de cet incrément).
- [ ] Le LSM9DS1 de `config_templates/additional_sensors_config.json` (lu via l'ADC) est-il le même
      capteur que celui de la carte série ? Deux chemins de lecture coexistent.

## Encodeurs AMT112Q-V sur les axes X/Y

**Statut** : documentation rapatriée (2026-10-02), montage pas commencé. Faits hardware (câblage,
chiffres clés, pièges) : `_system/documentation/hardware_datasheet/motorisation/encodeur_amt11/README.md`.

### Pourquoi

Le moteur pas-à-pas tourne en boucle ouverte : rien ne prouve aujourd'hui que la position commandée
est la position réelle. Constat déjà noté (`TB6600_Working_Configuration.md`) : ~30–40 steps d'erreur
au retour à 0, cause inconnue (calibration, drift ou perte de pas), et `microns_per_step` incohérent
(config 10.9 µm vs ~21.8 µm attendu en 1/16). L'encodeur tranche ces deux questions par la mesure.

### Principe d'ordre

Tester d'abord ce qui peut tout bloquer (mécanique, câble), ensuite valider l'encodeur **hors
application** avec un script jetable (`query("EX")` via pylablib), et seulement après décider de
l'intégration logicielle. Un axe complet d'abord (X), puis on répète sur Y.

### Phase 0 — Prérequis bloquants (avant montage)

- **T0.1 Arbre arrière** : vérifier que le moteur Igus a un arbre arrière qui dépasse de ≥ 9 mm,
  Ø 8.00 mm au pied à coulisse (→ sleeve bleu). Lire aussi l'étiquette : une variante `-M-C-AAAC`
  aurait déjà un encodeur intégré 500 PPR RS-422 (dans ce cas l'AMT est peut-être inutile).
  *Si pas d'arbre arrière → stop, montage impossible sans changer de moteur ou d'architecture.*
  Constat 2026-10-02 : roulement arrière marqué « Z809 » = **608Z lu à l'envers** (8×22×7, une
  flasque) dans le flasque arrière = palier arrière du rotor (Nanotec, Lin Engineering : 2
  roulements, un par flasque, entrefer ~0.05 mm). Le garder : l'AMT ne porte pas l'arbre, il se
  monte à côté. Mesure qui décide : longueur d'arbre au-delà de la face extérieure du roulement
  (≥ 9 mm) et place libre dans le capot arrière. La variante `-M-C-AAAC` a le même L2 (110 mm) :
  l'encodeur Igus loge dans ce même capot, donc l'emplacement existe.
  **Résultat 2026-10-02 : ❌ ne passe pas** (arbre libre insuffisant derrière le roulement).
  Alternatives à trancher : (a) AMT sur un autre arbre de l'axe (renvoi, bout de vis/poulie) ;
  (b) moteur Igus `-M-C-AAAC` (même encombrement, encodeur 500 PPR RS-422 + index intégré, M12
  8 pts → PMX, 2000 counts/tour, SLR = 3200/2000 = 1.6).
- **T0.2 Fixation** : la base AMT (standard ou wide) doit se visser à plat, centrée sur l'arbre, sur
  la face arrière du moteur. Si pas de taraudage compatible → platine adaptatrice à usiner/imprimer.
- **T0.3 Câble** : pas de câble catalogue pour le 17 pts → fabriquer FI-W17S → bornier 3.81 mm PMX
  (table de câblage dans le README). Au multimètre, **avant** de brancher : continuité des 8
  conducteurs, aucun court-circuit +5 V/GND ni entre paires.

### Phase 1 — Validation sur un axe, sans code applicatif

Script jetable dans le scratchpad, PMX + un encodeur, moteur à vide puis en charge.

- **T1.1 Mise sous tension** : 5 V présent sur l'encodeur ; moteur immobile, `EX` stable (aucun count
  parasite sur 10 s). Counts parasites → problème de blindage/masse, à régler avant toute suite.
- **T1.2 Sens** : SNL off, `EX=0`, `PX=0`, +1000 pulses → `EX` doit être positif. Sinon inverser par
  `PO` bit 4, pas en recâblant.
- **T1.3 Ratio** : sur +10 000 pulses, `pulses / EX` ≈ **0.3906** (3200/8192). Un autre ratio indique
  un microstepping réel ≠ 1/16 ou une résolution ≠ 2048 PPR → à expliquer avant de continuer.
- **T1.4 Résolution par l'index** : écart entre deux fronts Z = 8192 counts (homing `Z+` ou latch).
  Valide la résolution indépendamment du moteur.
- **T1.5 Perte de pas (test qui compte le plus)** : N allers-retours au profil de scan réel, puis à
  vitesse max → `|EX_final − EX_initial|` ≤ 2 counts. Répond à la question des 30–40 steps : erreur
  visible à l'encodeur = perte de pas réelle ; pas d'erreur encodeur = problème de calibration.
- **T1.6 Calibration µm** : déplacement linéaire mesuré (comparateur/règle) vs counts →
  µm/count, d'où le vrai `microns_per_step`. Corrige la valeur incohérente actuelle.

### Phase 2 — StepNLoop (optionnel, après décision)

Ne pas activer avant la décision de la phase 3 : une fois `SL=1`, les positions **et vitesses**
d'axe individuel passent en counts encodeur, l'adaptateur Arcus (`microns_per_step`) devient faux.

- **T2.1** : `SLR=0.390625`, `SLT`/`SLE` à choisir, move → `SLS` revient à 0 (idle), `DX` ≤ `SLT`.
- **T2.2** : bloquer l'axe à la main pendant un move → `SLS=10` (stall) détecté et moteur arrêté.

### Phase 3 — Intégration logicielle (décision à prendre, après Phase 1 verte)

Deux options, à trancher avec les résultats de T1.5 :

1. **Lecture seule** (recommandé pour commencer) : lire `E[axe]` après chaque move et exposer la
   position encodeur à côté de la position commandée (log + export scan) — vérification, pas de
   correction. Plus petit changement, aucune unité modifiée.
2. **Boucle fermée StepNLoop** : correction par le PMX lui-même, mais changement d'unités dans tout
   l'adaptateur Arcus et nouveaux cas d'erreur (stall, correction range) à traduire en erreurs
   domain.

Dans les deux cas : le fake du port motion devra simuler la position encodeur (et ses écarts),
sinon les tests applicatifs passeront sans rien prouver (standard fidélité des doubles de test).
Le code hardware se fera dans le worktree `_dev_hardware`.

## Fly-scan : transmission mécanique au domaine, puis projection en direct ✅ FAIT

**Statut** (2026-10-05) : Phases A, B, C committées et mergées dans `develop` via le merge `442f812`
(commits `f60ebc1`, `3b709c`, `571586b`, `133e4c3`). Historique de la progression (2026-10-02),
worktree `dev_scan` (décision Luis : tout se fait ici, y compris calibration et hardware) :
- projection en direct (`FlyScanLineProjector`), vitesse de croisière et rampe lues sur le port moteur ;
- redessin différé des panneaux de scan : mesuré 53 ms (carte) + 333 ms (profils) par point sur 81×81, l'UI ne
  suivait que 2,6 points/s ; avec un fil de fond à 26 points/s pendant 10 s, retard 86 s en immédiat, 0,4 s max en
  différé ;
- course corrigée dans `EventBusMotionSynchronizer` (fin de mouvement perdue quand elle tombait à l'expiration
  d'une attente courte — une ligne entière en timeout lors du premier essai dans l'appli) ;
- appli réelle en mock (`main` + fake Arcus, fast) : fly-scan 81×81 complet en 348 s, 6561/6561 points, 0 point
  complété en fin de ligne, retard UI médian 12 ms / p99 28 ms / max 1,7 s (pic isolé, non analysé) ;
- suite : 918 passés.
Essai banc (2026-10-02, modèle vitesse constante + demi-rampe) : en fast la projection courait devant le moteur
(3,80 s réelles pour 3,31 s prévues → ~30 mm d'erreur en bout de ligne), ADC réel ~6 échantillons/s (≈11 mm par
échantillon en fast, ≈3 mm en slow) ; slow : 11,77 s pour 11,62 s. **Décision Luis : placer par les positions
rapportées par le contrôleur (`PositionUpdated`)**, synchronisation logicielle assumée pour un scan d'exploration.
Fait (non commité) : `FlyScanLineProjector` sur trace de positions ; sur le stack fidèle (fake Arcus, signal =
vraie position) erreur médiane 0, p95 ≤ 0,8 mm, max 8,3 mm en fast à 6 Hz — le fake n'a ni rampe ni latence USB,
la précision réelle reste à voir au banc. Suite : 916 passés.

**Mise à jour 2026-10-02 (soir)** : tout commité et poussé sur `origin/dev_scan` (fly-scan placé par les
positions du contrôleur, panneau de scan regroupé, export `flyScan`, course de l'export d'événements corrigée,
post-traitement par lot étendu aux `flyScan`). **Fusionné dans `develop` le 2026-10-05** (merge `442f812`) :
plus rien en attente côté branche.

## Autres livrés récents (non détaillés ailleurs dans ce fichier)

- Export `acquisition-parameters.json` v1, colonnes typées unité/axe/référentiel (commits `6bce240`,
  `58b6c1b`, `2db25c1`).
- Verrou anti-race-condition sur les ports d'export scan (`982adb2`).
- Registre opérateur — un seul port, une seule orthographe par personne (`a38db85`, `411a2f1`).

### Contexte

Une première version du fly-scan (non commitée) plaçait les mesures **en fin de ligne**, en
normalisant par la durée mesurée de la ligne. Lancée dans l'appli (mock), elle a fait planter
l'application au 27e balayage : le journal d'événements s'arrête net en plein balayage, sans
`ScanFailed`. Cause soupçonnée, **non prouvée** : 81 points envoyés d'un coup à des panneaux
matplotlib qui redessinent tout à chaque point. Décision Luis : projeter **en direct**, à
**vitesse constante**, la vitesse venant de la calibration.

Vitesse = facteur de conversion × fréquence de pas du mode (HS). Le facteur n'est pas propre à
Arcus : il dépend de toute la chaîne (moteur, driver et son réglage, mécanique). Il doit donc
vivre au domaine, et l'infrastructure ne parle en Hz/pas que chez elle.

**Faits (doc `_system/documentation/hardware_datasheet/motorisation/` + notes Luis)** :
- Moteur Igus MOT-AN-S-060-035-060-L-A-AAAA : 200 pas/tour, Nennstrom 4,2 A (datasheet ne
  précise pas efficace ou crête). Pas d'encodeur. Même modèle sur X et Y.
- Driver TB6600 : 1/16 de pas (3200 impulsions/tour), courant max du driver 3,5 A (4,0 A crête).
  1/32 ne fonctionne pas ; 3,0 A saute des pas sur les petits mouvements. Plus de dérive depuis
  le passage au courant max.
- 21,8 µm/impulsion pour le 1/16 = 43,6 (1/8, « probablement ») ÷ 2 — calculé, pas re-mesuré
  en 1/16. D'où une avance de 21,8 µm × 200 × 16 = **69,76 mm par tour moteur**.
- Aujourd'hui le facteur vient de `arcus_default_config.json` (lu par l'adaptateur, modifiable
  dans le panneau avancé Arcus). **Piège** : si ce fichier manque, l'adaptateur retombe sans
  rien dire sur sa constante de classe 43,6 (valeur 1/8) → positions fausses ×2.
- Le type de composant « Moteurs » déclare `step_um`, `max_speed_mm_per_s`,
  `acceleration_mm_per_s2` : jamais remplis, les deux derniers jamais demandés.

### Phase A — Transmission mécanique au domaine

Modèle calqué sur le capteur : produit au catalogue, montage dans le journal, ce qui dépend de
l'assemblage sur ce banc dans une calibration banc qui référence les montages par identité.

1. **Catalogue** (`HardwareComponentKind`) :
   - « Moteurs » : remplacer les 3 grandeurs par `full_steps_per_revolution` (pas/tour) et
     `rated_current_a` (courant nominal, A).
   - Nouveau type « Driver pas à pas » (`stepper_driver`) : `max_current_a` (A).
2. **Calibration banc « transmission mécanique »** (entité de l'agrégat `Calibration`, trio
   atomique, entrées datées, la plus récente fait foi, comme la géométrie des sources) :
   montage moteur, montage driver, micro-pas (16), courant réglé (3,5 A) et sa crête (4,0 A),
   avance par tour moteur (69,76 mm). Une seule transmission pour X et Y.
3. **Règles domaine** :
   - µm/impulsion = avance par tour ÷ (pas/tour du moteur × micro-pas) → 21,8.
     **Remplacé le 2026-11-10** : l'entrée stocke directement µm/impulsion (20,62 validé le 2026-11-10 à 1/16, après essais à 21,11 et 21,46 mesurés au lidar) ; l'avance par tour et les « pas par tour » du moteur n'existent plus.
   - Courant réglé < courant nominal du moteur → avertissement (non bloquant) affichant les
     deux valeurs du driver : « 3,5 A (4,0 A crête) < nominal moteur 4,2 A ». Permanent sur ce
     banc (le TB6600 plafonne sous 4,2 A) : c'est un fait connu, pas une erreur.
4. **Amorçage sans saisie** : un template versionné `config_templates/` contient moteur,
   driver et transmission ci-dessus ; au premier démarrage, la composition root les enregistre
   via les services (même chemin que l'UI, comme la géométrie des sources) et monte moteur et
   driver.
5. **Infrastructure** :
   - `IMotionPort` reçoit le facteur (µm/impulsion) ; la composition root le lui donne au
     démarrage, avant tout mouvement.
   - `ArcusAdapter` ne lit plus `arcus_default_config.json` pour le facteur, plus de constante
     43,6 : **refuse de bouger** tant qu'il n'a pas reçu de facteur.
   - Retrait de `microns_per_step` du template Arcus et du panneau avancé Arcus.
   - Le caractériseur de timing lit le facteur courant comme l'appli.
6. **Export** : la transmission courante (et l'avertissement de courant) dans les métadonnées
   d'acquisition, à côté des composants.

Hors périmètre de cette phase : onglet UI pour saisir une nouvelle transmission (changer de
réglage = éditer le template/registre, puis redémarrer) ; contrôleur PMX-4EX non référencé
(aucune grandeur utile aujourd'hui).

### Phase B — Projection en direct

1. `IMotionPort` expose la vitesse de croisière du mode courant en mm/s (HS lu sur le
   contrôleur × facteur reçu). Mock : idem.
2. Domaine : la règle « vitesse constante » remplace la normalisation par durée de ligne —
   position = début + vitesse × (t − t_départ − décalage) ; dit quel point de grille vient
   d'être dépassé. **Décision ouverte** : décalage = demi-rampe du mode (recommandé : sans lui,
   ~16 mm d'erreur en fast, ~5 mm en medium) ou 0.
3. Boucle fly : chaque point émis dès qu'il est dépassé (interpolation entre les deux
   échantillons qui encadrent son instant) ; points restants en fin de ligne = dernier
   échantillon.
4. Affichage : mesurer le coût de redessin des panneaux, limiter la cadence si nécessaire
   (fast, pas 2,5 mm → 24 points/s). Attention : `scan_visualization_panel.py`,
   `dashboard*.py` ont des modifications non commitées qui ne viennent pas de ce chantier.

### Phase C — Vérification

- Suite de tests.
- **Appli réelle en mode mock** (`main_mock.py`) : un fly-scan complet sur la grille par défaut
  (81 × 81) sans plantage, carte remplie en direct, avant de dire que ça marche.
- Limite connue : le fake Arcus ne valide que la plomberie (position linéaire sur tout le
  déplacement, pas de rampe, pas de latence USB) ; le calage du décalage se fait au banc.

## Observabilité : migration vers Observability-Driven Design (ODD)

**Statut** : pas commencé — prompt de démarrage prêt ci-dessous, à lancer dans une nouvelle
discussion (chantier distinct, nécessite une décision d'architecture avant tout code).

### Contexte — pourquoi ce chantier existe

Une session précédente (2026-09-18) a fait une remédiation de logging massive (commit
`c2043b6`, 136 fichiers) : conversion de ~220 `print()` en `logging.getLogger(__name__)`
sur toute la couche application/infrastructure, en suivant le standard Packmind
**"Logs-Driven Design (LDD)"** (`.packmind/standards/logs-driven-design-ldd.md`).

En cours de route, deux standards Packmind plus récents sont apparus côté org UTUKI et
n'existaient pas au moment où ce travail a été planifié :

- **"Observability-Driven Design (ODD)"**
  (`.packmind/standards/standard-observability-driven-design-odd.md`) — remplace/étend
  LDD. Reprend ses règles (logger nommé, granularité intention métier, décisions de
  branche non triviales loguées) et ajoute :
  - **3 piliers OpenTelemetry** : métriques (détectent qu'un problème existe), logs
    (diagnostiquent pourquoi), traces (montrent le chemin). Un log seul ne détecte pas
    une absence de signal.
  - **Logs structurés obligatoires** (JSON ou clé=valeur) — jamais de chaîne interpolée
    libre. Tout le travail déjà committé utilise des f-strings/`%s` en texte libre, donc
    **ne respecte pas cette règle**.
  - **`correlation_id`** généré à l'entrée de tout flux async/multi-étapes, propagé dans
    tous les logs/métriques de la chaîne — jamais recréé à mi-flux. **N'existe nulle
    part dans le code actuel.**
  - **Métriques de comptage** sur tout flux métier significatif (succès/échec) et sur
    toute exception capturée (type + contexte métier). **Aucune lib de métriques
    intégrée** (pas de `prometheus_client`, pas d'OpenTelemetry SDK) — à choisir.
  - **Subsegments de trace** par opération métier distincte dans un flux multi-étapes.
    **Aucun tracing n'existe.**

- **"SolidAI — EventStore : Création de Domain Events"** — précise la frontière domain
  event vs log ODD : une idempotence ou un rejet d'invariant domain n'est JAMAIS un
  domain event, toujours un log+métrique côté application. Déjà appliqué (voir commit 4
  ci-dessous).

Ces deux standards ont été synchronisés dans ce repo ET propagés dans les 4 autres
worktrees (`AEFI_Acquisition`, `AEFI_Acquisition_dev_hardware`,
`AEFI_Acquisition_dev_scan`, `AEFI_Acquisition_n8n-poc`) via
`npx @packmind/cli@latest install`. Si le tunnel SSH vers le serveur Packmind (port
8081, localhost via tunnel) n'est plus ouvert, la skill `get-solidai-standards`
documente comment le rétablir.

### Déjà fait (lire les commits pour le détail exact, ne pas refaire)

Sur `develop`, 4 commits de cette lignée de travail :

1. `074197a` — chore(packmind): sync standards
2. `c2043b6` — refactor(observability): migration print()→logging LDD, 136 fichiers,
   infra + application uniquement (domain volontairement exclu, voir point 4)
3. `0a24f63` — fix(scan): correction d'une race condition subscribe-after-publish dans
   `scan_differential_mode_integration_test.py` (trouvée en creusant une flakiness de
   tests révélée — pas causée — par le commit 2 ; confirmé par profiling cProfile que le
   temps perdu vient d'attentes `threading.Event.wait()` légitimes, pas du logging)
4. `cb79201` — fix(domain): 4 trous d'observabilité domain fermés (audit en 3
   sous-agents sur les 76 fichiers domain), en appliquant la règle EventStore/ODD :
   idempotence → valeur de retour observable + log côté appelant ; rejet d'invariant →
   exception ; jamais un domain event pour ces deux cas. Le domain reste pur : zéro
   `import logging` dedans, par design.

Lire `git show <sha> --stat` puis `git log -1 <sha>` pour le détail de chaque commit
avant de commencer, pour ne pas re-découvrir ce qui est déjà su.

### Périmètre de ce chantier

Amener le travail existant au niveau ODD complet :

1. **Format structuré** — convertir les logs texte libre en JSON/clé=valeur, en gardant
   la lisibilité humaine dans le panneau Logs Qt existant
   (`src/interface/widgets/panels/logs_panel.py`) — probablement deux sorties, pas une
   seule (lisible à l'écran + structuré vers un sink séparé).
2. **`correlation_id`** — génération à l'entrée de chaque flux (ex. `execute_scan()`,
   `apply_config()`), propagation à travers les threads (`ThreadPoolTaskRunner`) et les
   domain events (le standard EventStore le veut aussi comme champ optionnel sur les
   events eux-mêmes).
3. **Métriques** — aucune lib en place ; c'est un outil desktop mono-poste, pas un
   service web avec Prometheus à côté. Évaluer des pistes légères (compteurs in-process
   exposés dans un panneau UI, ou métriques déduites de logs structurés agrégables)
   avant de choisir une stack lourde.
4. **Traces** — même remarque : évaluer si OpenTelemetry complet a du sens pour un
   poste mono-utilisateur, ou si `correlation_id` + logs d'étape structurés suffisent.

### Méthode recommandée

**Ne pas commencer par écrire du code.** Il y a une vraie décision d'architecture à
trancher (quelle stack métriques/traces pour un outil desktop, quel format structuré)
avant toute exécution. Proposer un plan court, le faire valider, puis seulement lancer
des sous-agents d'exécution (comme pour le passage print()→logging).

### Point connexe, pas ce chantier

Gap de fidélité QoS trouvé en tâche annexe (audit du commit `c2043b6`) : le nouveau
standard SolidAI publié cette session-là
(`solidai-fidelite-de-promesse-des-doubles-de-test-...`) a motivé un audit des mocks qui
a trouvé `adapter_mock_i_motion_port.py::home()` retournant instantanément alors que le
vrai driver Arcus a des timeouts de homing mécanique jusqu'à 120s. Non corrigé, laissé
en advisory. À mentionner si pertinent, pas à traiter dans ce chantier ODD sauf demande
explicite.

## Caractérisation timing moteur (motion timing characterizer)

**Mise à jour 2026-10-01 (worktree `dev_scan`, à reporter dans `dev_hardware`)** : la durée des
*déplacements* est maintenant fidèle. Caractériseur banc
`infrastructure/hardware/arcus_performax_4ex/characterization/` (360 mouvements, modèle
`t = t0 + max(|dx|,|dy|)/v`, synthèse commitée dans `results/`) → constantes nommées dans
`MockMotionPort` (niveau port, exact) et `FakeArcusPerformax4EXController` (niveau contrôleur,
exact ; vu depuis le port, t0 sous-estimé d'environ 0,19 s faute de latence USB simulée). Restent
ouverts :
- `home()` non caractérisé (toujours instantané/0,2 s) ;
- rampe d'accélération en fast (environ 0,1 s d'erreur sur 2,5 mm) ;
- **extrapolé de la mesure** (non mesuré directement, déplacements ≤ 100 mm) : en slow, home → (600, 600) dure environ 35 s, au-delà des 30 s de timeout du scan
  (`wait_for_motion`) et de `ArcusAdapter._internal_wait_until_stopped` (qui publie alors un
  `MotionCompleted` alors que le moteur roule encore). Reproductible en test avec `MockMotionPort`.
- LS=0 et DEC=0 relus sur le contrôleur : le `ls=10`/`dec=300` de `arcus_default_config.json` n'est
  jamais appliqué.

## Config hardware : source unique de vérité (AD9106+MCU fait, ADS131A04 restant)

**Statut** : refonte implémentée pour AD9106 + MCU (2026-09-08, puis corrections et ajout du
lien DDS1-DDS2 le 2026-09-17-18, suite verte — 387 passed, 2 skipped, 1 flaky de timing
préexistant sans rapport). Détail complet dans
`C:\Users\manip\.claude\plans\lively-seeking-backus.md`. Reste à généraliser à l'ADS131A04
(ADC) — voir "Fait vs à faire" ci-dessous.

**Incident post-déploiement corrigé (2026-09-17)** : `AD9106AdvancedConfigurator.apply_config()`
faisait `config.get(f"ch{ch}_gain", 0)` — un dict partiel (envoyé par les tests, pas par l'UI
qui envoie toujours tout) mettait à 0 les canaux non mentionnés dans `ad9106_last_config.json`,
et comme ce fichier est réputé "complet" une fois écrit, `resolve_config()` ne pouvait plus
récupérer les valeurs default perdues. Des tests pré-existants corrompaient donc le **vrai**
fichier de config à chaque run de la suite (pas d'isolation CWD/backup). Corrigé par :
apply_config()/save_config_as_default() font maintenant un vrai read-modify-write contre
l'état résolu ; tous les tests qui appellent apply_config() sauvegardent/restaurent
`ad9106_last_config.json` réel dans setUp/tearDown (pattern déjà utilisé par
`config_persistence_test.py` pour l'ADC — l'ADC a le même risque latent, non traité).

**Fonctionnalité ajoutée (2026-09-18)** : lien DDS1-DDS2 (gain) partagé entre le panel
Excitation ("Link S1-S2 = S3-S4", jusque-là 100% local au widget) et Hardware Advanced
Config (nouveau paramètre `link_dds1_dds2`, persisté, résolu comme le reste). Nouvel event
`ExcitationDdsLinkChanged` (nommé ainsi, pas `DdsLinkChanged` générique, car une notion de
lien différente est prévue pour DDS3/DDS4 phase+fréquence — synchronisation de la détection
synchrone — à ne pas confondre). Enforcement dans `apply_config()` : si lié, un apply qui ne
touche qu'un seul de ch1_gain/ch2_gain (ou les deux avec des valeurs différentes) aligne
l'autre canal avant écriture — élimine la désync à la source, quel que soit le panel
d'origine. Sync bidirectionnelle vérifiée bout-en-bout avec de vrais widgets Qt (headless).

### Le problème (constaté sur AD9106/MCU, mais généralisable)

Chaque hardware configurable (AD9106 DDS, ADS131A04 ADC, MCU n_avg) a deux lecteurs
indépendants de "la config" :
- le panel Hardware Advanced Config lit `*_default_config.json` seul
- le boot réel (`MCUCompositionRoot._load_and_apply_config()`) fusionne
  `*_default_config.json` + `*_last_config.json` avec des règles ad hoc (parfois un
  `dict.update()` superficiel qui écrase des sous-dicts imbriqués entiers, parfois aucune
  fusion du tout)

Résultat déjà observé : le panel affiche une valeur (ex. gain DDS3/4 = 10000, n_avg = 127)
alors que le hardware réel démarre avec une autre valeur (0, ou la dernière valeur
sauvegardée), jusqu'à ce que l'utilisateur clique manuellement sur "Apply".

### Périmètre de la refonte propre (voir le plan pour le détail par fichier)

1. Module partagé `hardware_config_resolution.py` (`resolve_config()` deep-merge pur,
   testé) — remplace les fusions ad hoc dispersées.
2. Convergence sur un **écrivain unique** par hardware : `MCULifecycleAdapter` au boot doit
   appeler le même `apply_config()` que le panel manuel (`AD9106AdvancedConfigurator` pour
   l'AD9106), au lieu de dupliquer une écriture registre séparée qui ne publie pas les
   events de sync (`ExcitationFrequencyChanged`, `DdsChannelConfigChanged`).
3. Les panels (`get_parameter_specs()`) doivent lire l'état résolu (default+last), pas le
   default seul — sinon l'affichage continue de mentir sur ce qui est réellement appliqué.

### Fait vs à faire

- **AD9106 + MCU (n_avg)** : ✅ fait. Nouveau module partagé
  `infrastructure/hardware/micro_controller/hardware_config_resolution.py`
  (`resolve_config()`/`load_json_if_exists()`, testés). `MCULifecycleAdapter` au boot
  délègue à `AD9106AdvancedConfigurator.apply_config()` (écrivain unique — plus de double
  écriture registre, les events `ExcitationFrequencyChanged`/`DdsChannelConfigChanged`
  sont publiés automatiquement). `MCUAdvancedConfigurator.get_parameter_specs()` et
  `AD9106AdvancedConfigurator.get_parameter_specs()` lisent désormais l'état résolu
  (default+last), plus le default seul. Tests ajoutés :
  `_tests/hardware_config_resolution_test.py`,
  `_tests/adapter_lifecycle_MCU_dds_config_test.py` (chemin JSON-driven de `_configure_dds`,
  jusque-là jamais testé), + tests du flatten helper dans
  `ad9106/_tests/ad9106_advanced_configurator_test.py`.
- **ADS131A04 (ADC)** : la fusion default+last de la composition root utilise maintenant
  `resolve_config()` (ferme le risque d'écrasement en bloc de `channels`), mais
  `ADS131A04AdvancedConfigurator.get_parameter_specs()` lit toujours le default seul — **même
  angle mort confirmé mais non corrigé** pour l'affichage panel vs état réellement appliqué. À
  traiter dans une passe suivante (`resolve_config()` + `get_parameter_specs()` sur l'état résolu).
  *Fait 2026-09-25* : écrivain unique ADC (`apply_persisted_config`, appelé par le boot avec
  `persist=False` et par l'Apply), encodage registre seulement dans `ADS131Controller`, un nom
  physique par réglage (`reference_voltage`, `reference_source`, `high_resolution`,
  `negative_charge_pump`) — corrige Vref jamais écrite, bit réservé A_SYS_CFG, OSR mal encodé au
  boot (hors 4096) et OSR jamais écrit à l'Apply.
- Modes AC/DC des DDS (`mode_dds1_dds2`/`mode_dds3_dds4`) : pas de panel, pas de risque de
  désync — volontairement hors scope.
- Pas de vérification read-back des registres (fiabilité hardware) — chantier séparé, plus
  large, non commencé.

## Mesure différentielle (baseline sans excitation + mesure normale)

**Statut** : implémenté en TDD (2026-07-30) — mute()/unmute(), ScanPointResult/events + baseline, boucle différentielle, export CSV, checkbox UI. Suite complète verte (293 passed).

**Décision du 2026-10-15 :** ce mode par point n'a jamais servi à une acquisition réelle, et l'humain a décidé de le
retirer (étape 1 de la suite du retrait de StepScan, en tête de ce fichier). `mute()` / `unmute()` restent : ils servent
à la caractérisation du débit et au futur bouton « mute » du widget d'excitation. Ne pas ajouter de baseline à
`AefiPoint` ni à `AefiLine`.
- La mesure différentielle ne concerne que le champ primaire (voie AEFI/ADC), pas Narda ni les sondes auxiliaires.
- Piste préférée par l'humain, **non décidée et à ne pas construire** : un scan de référence complet, puis un scan de
  mesure, liés par le `Scan` (par exemple `reference_scan_id`), la différence calculée en post-traitement en appariant
  les points par position. Compromis signalé : l'alternance par point compense la dérive lente (thermique, capteur),
  deux scans successifs non.

### Principe

À chaque point de scan, en plus de la mesure normale existante (avec excitation), on
acquiert optionnellement une mesure baseline (excitation coupée juste avant) et on
l'associe à la mesure normale. C'est une **extension** : `measurement` (excité) reste
inchangé, on ajoute un champ optionnel `baseline_measurement` à côté.

Le mute/unmute de l'excitation est **électronique** (gain DDS → 0), pas mécanique — son
délai de stabilisation (`differential_settle_delay_ms`) est court et distinct du
`stabilization_delay_ms` moteur existant. Le mute se fait **une seule fois par point**,
partagé entre le canal AEFI primaire et toutes les sondes auxiliaires actives (ex. Narda
EF probe) — ne pas re-toggler l'excitation par canal.

### Fichiers à toucher

- `domain/step_scan/value_objects/scan_point_result/` : `ScanPointResult` + champ optionnel
  `baseline_measurement: AefiVoltageMeasurement | None`
- `domain/step_scan/events/scan_point_acquired/` : `ScanPointAcquired` + champ optionnel
  `baseline_measurement`
- ancien événement de champ (supprimé au profit de `NardaPointAcquired`) :
  + champ optionnel `baseline_field_measurement: FieldMeasurement | None`
- `application/shared/excitation_configuration_service/excitation_configuration_service.py` :
  + `mute()` / `unmute()` (gardent mode/fréquence, togglent juste le niveau à 0 puis
  restaurent le niveau précédent)
- `application/scan/scan_application_service/scan_application_service.py` :
  - `AuxiliaryProbeChannel.record_point_result` : signature étendue pour accepter des
    échantillons baseline optionnels (aujourd'hui `Callable[[Any, int, Any, List], None]`,
    l.114)
  - `make_electric_field_probe_channel._publish` (l.124-134) : calculer aussi
    `baseline_field_measurement` si des échantillons baseline sont fournis
  - `_execute_scan_loop` (l.279-479) : restructurer le bloc par point (aujourd'hui
    l.398-442) — si `config.differential_mode` :
    1. `excitation_service.mute()` → délai `differential_settle_delay_ms`
    2. drain + collecte baseline sur `adc_queue` ET chaque `(channel, channel_queue)` de
       `active_channels` (réutilise `_drain_queue`/`_collect_samples` existants)
    3. `excitation_service.unmute()` → délai `differential_settle_delay_ms`
    4. bloc excité existant (l.398-442), inchangé
    5. attacher les baselines aux résultats avant `ScanPointResult(...)` et
       `channel.record_point_result(...)`
- `application/scan/scan_application_service/dtos/scan_dtos.py` : `Scan2DConfigDTO` +
  `differential_mode: bool = False`, + `differential_settle_delay_ms: float`
- `application/scan/scan_export_service/scan_export_service.py` (`_flatten_point`) et
  `infrastructure/persistence/csv_scan_export_port.py` (`write_point` + `write_field_point`) :
  + colonnes `baseline_*` (vides si non différentiel)
- UI : case à cocher "Mesure différentielle" dans le panneau de config scan →
  `Scan2DConfigDTO.differential_mode`

Pas de nouveau VO type `DifferentialMeasurement` — le delta (excité − baseline) se calcule
à la volée à l'export/post-traitement, pas stocké dans le domaine.

### Validation déterministe en mode MOCK (important — priorité de ce chantier)

Le mock stack existant simule déjà le couplage excitation↔acquisition et permet de
prouver le mécanisme de mute de façon déterministe, sans hardware :

- `infrastructure/mocks/adapter_mock_i_acquisition_port.py::RandomNoiseAcquisitionPort` —
  bruit gaussien avec `seed` optionnel pour reproductibilité (mettre `noise_std=0.0` pour
  un test 100% déterministe sans bruit).
- `infrastructure/mocks/adapter_mock_i_excitation_port.py::MockExcitationPort` — stocke
  `last_parameters` à chaque `apply_excitation()`.
- `infrastructure/mocks/adapter_mock_excitation_aware_acquisition.py::ExcitationAwareAcquisitionPort` —
  lit `excitation_port.last_parameters` à chaque `acquire_sample()` et applique un offset
  3D déterministe proportionnel au niveau d'excitation (`avg_level/100.0`), **nul quand le
  niveau est à 0** (`DEFAULT_EXCITATION_OFFSET_MAP`, l.88-94 et check `avg_level > 0`,
  l.163). C'est exactement le point qui prouve que le mute fonctionne : offset=0 pendant
  la fenêtre mutée, offset≠0 pendant la fenêtre normale.
- Wiring de référence : `src/main.py::main()` (branches `hardware_config["aefi_device"] ==
  "mock"`) — c'est ainsi que ces trois mocks sont déjà composés ensemble. Lancer
  `src/main_mock.py` pour ce mode sans éditer `main.py` (le launcher réel ne doit pas
  dépendre des mocks).

Test à écrire (application ou scan_application_service niveau intégration, avec les
fakes) : construire ce même stack (`RandomNoiseAcquisitionPort(noise_std=0.0, seed=...)`
→ `ExcitationAwareAcquisitionPort` → `MockExcitationPort`), lancer un scan en mode
différentiel sur au moins un point, puis vérifier :
1. `baseline_measurement` du point == mesure brute sans offset (puisque `mute()` doit
   avoir mis le niveau à 0 avant l'acquisition baseline)
2. `measurement` (excité) == mesure brute + offset attendu du mode d'excitation configuré
3. la différence `measurement - baseline_measurement` reconstruit exactement le vecteur
   d'offset attendu (avec `noise_std=0.0`, égalité exacte ; sinon tolérance sur la moyenne
   après `averaging_per_position` échantillons)

C'est le test qui valide que le cycle mute→collecte→unmute→collecte fonctionne de bout en
bout dans `ScanApplicationService`, sans dépendre du hardware réel.

### Ordre TDD suggéré

1. `ExcitationConfigurationService.mute()/unmute()` + tests unitaires
2. `ScanPointResult` + `baseline_measurement` (VO/entité, tests domain)
3. `ScanApplicationService` : test d'intégration avec le mock stack ci-dessus (le test qui
   compte le plus — voir section précédente) avant de coder la boucle
4. Implémentation de la boucle différentielle
5. Events (`ScanPointAcquired`, `NardaPointAcquired`) + export CSV
6. UI (case à cocher)

## Skills d'instrument globaux (agent du PC du labo)

**But (2026-11-12) :** l'agent de ce PC sait piloter les instruments du labo par nos pilotes, grâce à un skill global
par instrument dans `C:\Users\manip\.claude\skills\<instrument>\`.

- [x] Oscilloscope DSO-X 2014A (2026-11-12).
- [ ] Mouvement de la colonne : Arcus Performax 4EX et LIDAR de la colonne (COM9).
- [ ] Système AEFI : AD9106 et ADS131A04.

Structure à reproduire, celle du skill de l'oscilloscope : `SKILL.md` (déroulé seul), `domain/` (règles de mesure
et de partage), `infrastructure/` (mode d'emploi et outil en ligne de commande JSON qui importe le pilote depuis
`Desktop\THESE-LUIS-EXPERIMENTAL\Hardware - Drivers\...`, avec son intention et ses `_tests/` sur une ressource fake).
Le skill importe le pilote en place et ne le copie jamais : il a déjà été perdu une fois. Un venv dédié par skill
dans `C:\Users\manip\venvs-python-hors-dropbox\<skill>` : `uv run` d'un script PEP 723 échoue ici (fichiers du
cache uv verrouillés, os error 32/396). L'humain a souvent un montage en cours sur l'instrument : lectures libres,
changement de réglage annoncé ; sortie du générateur, `*RST` et autoscale demandés.
