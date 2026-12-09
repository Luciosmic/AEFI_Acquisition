# Plan — publier les drivers avec leurs adaptateurs

## But

Chaque instrument du banc devient un paquet Python installable, dans son repo du dossier
`Desktop\THESE-LUIS-EXPERIMENTAL\Hardware - Drivers\`, poussé sur GitHub et tagué.
AEFI_Acquisition et les scripts de caractérisation l'installent au lieu de recopier le pilote.

## Décisions de l'humain (2026-11-27)

- Le paquet porte l'instrument seul : pilote, port en unités physiques, adaptateur réel,
  Fake, tests de contrat. Aucune dépendance à AEFI.
- Ce qui parle le langage d'AEFI (bus d'événements, scan, lifecycle, configurateurs) reste
  dans AEFI et s'appuie sur le paquet.
- AEFI dépend du paquet par une dépendance uv git, figée sur un tag.
- Un repo par instrument.
- Le port publié est le contrat commun : les modules AEFI du pilote, du port et des fakes
  réexportent le paquet. Un port AEFI différent du port de l'instrument garde un adaptateur
  de traduction dans AEFI.
- La copie Dropbox des drivers est abandonnée : tout se fait dans les clones du Desktop.
- Pousser au fur et à mesure.

## Avancement

- [x] Arcus Performax 4EX : paquet `arcus_performax_4ex` v0.1.0, caractérisation migrée,
  AEFI migré et fusionné dans `develop` (b97fa15f). Validé au banc le 2026-11-27.
- [x] LIDAR VL53L0X sur ESP32 : paquet `lidar_vl53l0x_esp32` v0.1.0 (repo
  `driver-lidar-vl53l0x-esp32`), banc II migré (FakeClock désormais propre au banc II),
  AEFI sur `feature/drivers-publies` (eb3d6a35, poussée). 516 tests verts, comme avant.
  Reste : essai au banc (canal LIDAR de la sonde inertielle, stabilisation de colonne d'un
  scan), puis fusion dans `develop`.
- [ ] LSM9DS1 — **décision de l'humain.** L'API a divergé, pas seulement les chemins : AEFI a
  renommé les voies (`"acc"` → `"accelerometer"`…) et les constantes (`ACC_FS_G` →
  `ACCELEROMETER_FULL_SCALE_G`, règle 9), retiré `lidar_raw_to_mm`, et rendu port et débit
  obligatoires dans le pilote de flux. Le repo LSM9DS1 a ses propres consommateurs sur les
  anciens noms (services d'analyse IMU, interface terminal, scripts, pont du banc II).
  Question : adopter les noms d'AEFI et migrer ces consommateurs ?
- [ ] Oscilloscope DSO-X 2014A — **décision de l'humain.** AEFI n'a pas de copie du pilote :
  son adaptateur de capture DRDY parle pyvisa directement. Le pilote partagé n'est versionné
  nulle part (ni Desktop ni Dropbox) et le skill global l'importe à plat par `sys.path`.
  Question : créer un repo GitHub `driver-oscilloscope-dsox2014`, en gardant le module racine
  pour le skill ?
- [ ] Narda EP-601 — **décision de l'humain.** Le pilote d'AEFI est un sur-ensemble de celui du
  dossier (journalisation, estimation de la pile) : c'est lui à publier ; l'adaptateur et le
  fake d'AEFI restent (port `IElectricFieldProbePort`). Le repo git de Narda est la copie
  Dropbox, écrite par le Mac, sans remote ; le Desktop n'en a qu'une copie non versionnée.
  Question : pousser ce repo sur GitHub depuis le Mac, puis le cloner ici ?
- [x] AD9106, ADS131A04 et microcontrôleur : paquet `ad9106_ads131a04` (repo
  `driver-ad9106-ads131a04`). v0.2.0 (2026-12-03) : gain, offset et constante rendus comme
  code effectif, multiple de 16. v0.3.0 (2026-12-05) : ports en unités physiques
  `IDdsExcitationPort` (Hz, degrés, code de gain appliqué) et `IAdcReadingPort` (volts,
  `AdcSettings`), leurs adaptateurs et `build_board()`, réelle ou simulée ; 43 tests verts.
  AEFI branché sur `feature/drivers-publies` (95929863, poussée) : liaison série, contrôleurs
  et Fake réexportent le paquet ; adaptateurs, configurateurs, lifecycle et `mcu_link_process`
  restent dans AEFI. 844 tests verts, 2 ignorés, comme avant.
  Reste : essai au banc (excitation, acquisition continue, coupure), puis fusion dans
  `develop`. Les scripts de caractérisation appellent encore les contrôleurs ; les passer par
  les ports est une étape à part.
- [x] Paquets typés (`py.typed`), 2026-12-05 : Arcus v0.1.1, LIDAR v0.1.1, AD9106/ADS131A04
  v0.3.1. mypy voit désormais leurs types chez AEFI : 6 défauts anciens apparaissent, non
  corrigés (faux contrôleur Arcus passé à `ArcusCompositionRoot`, `LidarDistance` rangé dans un
  champ typé tuple de l'adaptateur de la sonde inertielle).
- [x] Tout `EXPERIMENTAL` passe par GitHub (2026-12-01), clones au Bureau, sauf `AEFI_Data` ;
  Kapteos, DSO-X et impédancemètre ADS941 y sont versionnés tels quels, sans paquet.
- Hors périmètre : Kapteos et impédancemètre ADS941, sans adaptateur dans AEFI.

## Notes

- Le worktree `AEFI_Acquisition_dev_drivers` a reçu une copie de `.aefi_acquisition/configs/`
  de `AEFI_Acquisition_dev` pour l'essai au banc ; ses `calibrations/` ont été semées par
  l'application (transmission 20,62 µm/impulsion, comme `AEFI_Acquisition_dev`).
- Outil de génération des modules de renvoi : écrit à la volée dans `%TEMP%`, non versionné ;
  la forme d'un module de renvoi est visible dans
  `src/infrastructure/hardware/arcus_performax_4ex/driver_arcus_performax4ex.py`.

## Règles de travail

- AEFI : worktree `AEFI_Acquisition_dev_drivers`, branche `feature/drivers-publies`,
  poussée sur GitHub après chaque instrument. Fusion dans `develop` seulement après l'essai
  au banc par l'humain (règle 10 : code présent n'est pas fonction validée).
- Tests : base mesurée avant chaque changement, puis comparaison. Pas de matériel réel
  sans l'humain.

## Prochaine action

Humain : essai au banc depuis `AEFI_Acquisition_dev_drivers` (LIDAR de la sonde inertielle ;
carte du microcontrôleur : excitation, acquisition continue, coupure). Si bon : fusionner
`feature/drivers-publies` dans `develop`. Puis trancher LSM9DS1 (adopter les noms d'AEFI ?).
DSO-X 2014A et Narda sont versionnés sur GitHub (`driver-oscilloscope-dsox2014`,
`driver-narda-ep600`) mais pas encore en paquet.
