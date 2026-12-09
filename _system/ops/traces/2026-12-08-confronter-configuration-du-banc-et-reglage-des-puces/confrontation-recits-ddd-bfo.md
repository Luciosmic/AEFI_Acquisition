---
statut: to_validate
doc_type: modele-de-domaine
date: 2026-12-08
recits: recits-configuration-du-banc-et-reglage-des-puces.md
provenance: "S_user : la tension signalée en session le 2026-12-08 ; S_doc : _system/ops/tasks.md, traces du 2026-11-13, intentions du code ; S_retroing : lecture du code de develop (écarts, section 6). Version concise : 5 récits, sans tableau BFO par récit."
dette:
  - "Catégories BFO (objet matériel, rôle, qualité, disposition, processus) et IAO (entité de contenu informationnel) citées de mémoire, sans #: de type lu. Lever : relire les #: de racine-d-agregat, value-object et evenement-de-domaine, ou une source BFO 2020."
  - "Le réglage d'une puce rangé en qualité de la puce, la courbe caractérisée en disposition : jugement de modélisation qu'aucune source lue ne tranche."
  - "Récits écrits depuis les traces et le code, relus par aucun opérateur."
---

# Configuration du banc et réglage des puces : confrontation concise

## En une minute

- La tension vient d'un mot, « configuration », qui désigne deux choses : quelle pièce occupe chaque place du banc, et comment cette pièce est réglée.
- Le lien entre les deux est réel (un réglage vaut pour une pièce montée, une courbe caractérisée se mesure en balayant un réglage), mais il n'a ni nom ni propriétaire.
- Cinq tensions, dont une seule fuite franche : la jonction des deux se fait dans un adaptateur.
- Trois questions à trancher, en fin de note.

## Ce que cette note affirme

1. Une place du banc, la pièce qui l'occupe et le réglage de cette pièce sont trois choses distinctes, que le code confond deux à deux. Infirmé si un récit daté montre qu'une seule suffit.
2. Le réglage d'une puce n'a pas de règle métier propre : ses règles changent quand la puce change. Infirmé par une règle de réglage qui survit à un changement de puce.
3. L'état matériel d'une mesure (pièce et réglage appliqué, place par place) est une lecture de l'acquisition, en aval des deux.

## Lexique

| Catégorie | Origine | En une demi-phrase |
|---|---|---|
| objet matériel | BFO | une chose qu'on touche : cet ADC, sur cette carte |
| rôle | BFO | ce qu'une chose fait ici, et qu'elle perd si on la démonte : « l'ADC du banc » |
| qualité | BFO | un trait d'une chose à un instant : le suréchantillonnage réglé maintenant |
| disposition | BFO | ce qu'une chose ferait si : sa cadence pour chaque suréchantillonnage |
| processus | BFO | ce qui se déroule : une mesure, un réglage, un montage |
| entité de contenu informationnel | IAO | une information sur quelque chose : une fiche du catalogue, un fichier de réglage |

## Confrontation

Un tableau pour les cinq récits : ce que DDD y découpe, puis ce que les mots désignent.

| R | DDD : commande → événement, racine, invariant | BFO : les mots qui se partagent | Tensions |
|---|---|---|---|
| R1 | monter → `HardwareComponentMounted` ; racine `BenchConfiguration` ([[racine-d-agregat::solidai-ddd]]) ; I1 : une pièce non caractérisée ne se monte pas | « ADC » = une place (rôle), une pièce (objet matériel), une fiche (information) | T1 |
| R2 | régler → aucun événement commun ; pas de racine | « réglage » = la demande, le fichier enregistré, l'état de la puce (qualité) | T1, T2, T5 |
| R3 | caractériser → `HardwareComponentCharacterized` ; prendre la main → `HardwareConfigurationControlChanged` ; I2 : un réglage pris en main refuse tout réglage manuel | « suréchantillonnage » = une valeur réglée (qualité) et l'axe d'une courbe de la pièce (disposition) | T3 |
| R4 | réaction : pièce montée → `QuadratureSignCorrectionChanged` ; I3 : pas de changement au milieu d'un scan | « signe de quadrature » = une grandeur caractérisée qui agit comme un réglage de la lecture | T3 |
| R5 | lecture à l'ouverture d'une mesure → `AcquisitionExportOpened` | « état matériel » = pièce et réglage appliqué, place par place | T4 |

## Tensions révélées

**T1. Une même pièce porte deux noms, et le réglage vise le modèle de puce, pas la pièce montée** (R1, R2).
Constat : le banc dit `adc`, `microcontroller`, `signal_generation_chip` ; le réglage dit `ads131a04`, `mcu`, `ad9106_dds`. Aucune correspondance n'existe. Le contrôleur des moteurs (Arcus) n'a aucune place au banc.
DDD : deux langages pour un seul objet, sans relation de contextes déclarée. BFO : le banc nomme un rôle, le réglage nomme un modèle de puce, c'est-à-dire un type ; aucun des deux ne nomme la pièce.
**Option A** : le réglage se range par place du banc ; il reste quand on remplace la pièce. **Option B** : le réglage se range par pièce du catalogue ; il la suit quand on la remonte. Dans les deux cas, le nom de puce ne vit plus que dans son adaptateur (règle 9). À trancher (question 1).

**T2. Le réglage d'une puce a des contraintes, pas de règle métier** (R2).
Constat : valeurs admises, écrivain unique au démarrage, lien des gains DDS1-DDS2 : tout vit dans les adaptateurs, et changerait avec la puce. Le service qui les route est dans le noyau partagé de l'application.
DDD : un contexte borné exige des règles à cycle de vie propre ([[bounded-context::solidai-ddd]]) ; ici, la cause de changement est l'outil (A18). BFO : le réglage est une qualité de la puce, enregistrée par une information.
**Option A** : un contexte « réglage des puces », avec son domaine. **Option B** : pas de contexte ; un port de réglage par place, côté application, et ses adaptateurs ; le service sort du noyau partagé. À trancher (question 2).

**T3. Un même réglage est valeur courante d'un côté, axe d'une courbe de l'autre** (R3, R4).
Constat : le suréchantillonnage et le nombre de moyennes sont réglés d'un côté et servent d'axe aux courbes du catalogue de l'autre. Le signe de quadrature fait le chemin inverse : une grandeur du catalogue devient une correction de la lecture.
DDD : le catalogue est amont ; le réglage et la lecture sont en aval. BFO : la courbe est une disposition de la pièce, le réglage une qualité ; la cadence effective est la disposition prise au réglage courant.
**Résolution** : la courbe reste au banc, la valeur courante au réglage ; la cadence effective se calcule en aval, là où les deux se lisent. Le nom de chaque grandeur (suréchantillonnage, nombre de moyennes) est partagé et identique des deux côtés.

**T4. L'état matériel d'une mesure n'a pas de propriétaire** (R5).
Constat : seul un adaptateur, `AcquisitionConditionsReader`, réunit la pièce montée et le réglage. Il importe la racine du banc, relit les fichiers de réglage et la mémoire du contrôleur.
DDD : une lecture qui croise deux contextes est une requête d'un service applicatif en aval ([[service-applicatif::solidai-hexagonal]]) ; l'adaptateur ne lit que ses ports (A14). BFO : l'état est une information sur des qualités de pièces à l'ouverture d'une mesure.
**Résolution** : une requête de l'acquisition compose la pièce montée (service du banc) et le réglage appliqué (port de réglage) ; l'adaptateur ne garde que la lecture de la mémoire de la puce.

**T5. Changer un réglage n'est un fait pour personne** (R2 ; trou de la chronologie).
Constat : l'ADC, le microcontrôleur et l'Arcus ne publient rien quand on les règle ; seule la puce d'excitation publie. Le lecteur de l'état matériel compare après coup fichier et mémoire de la puce pour découvrir un écart.
DDD : un changement d'état qui traverse des couches passe par un événement. BFO : la demande, son enregistrement et l'état de la puce portent le même nom ; la vérité de l'état est chez la puce, un tiers.
**Résolution** : un événement « réglage appliqué » par place, publié après relecture de la puce. Le domaine garde la demande, l'adaptateur rend vrai l'état.

## Chronologie

```mermaid
flowchart TD
  subgraph banc["Configuration du banc"]
    direction TB
    c1["caractériser"] --> e1(["Pièce caractérisée"])
    c2["monter"] --> e2(["Pièce montée"])
  end
  subgraph reglage["Réglage des puces"]
    direction TB
    c3["prendre la main"] --> e3(["Réglage pris en main"])
    c4["régler"] --> e4(["Réglage appliqué<br/>(absent du code)"])
  end
  subgraph acq["Acquisition"]
    direction TB
    e2 --> r1["réévaluer la correction"] --> e5(["Correction de quadrature changée"])
    c5["ouvrir une mesure"] --> e6(["Mesure ouverte"])
  end
  e3 --> c1
  T1{{"T1 deux noms"}} -.- e2
  T2{{"T2 pas de règle propre"}} -.- c4
  T3{{"T3 réglage ou axe"}} -.- e1
  T4{{"T4 jonction sans propriétaire"}} -.- e6
  T5{{"T5 aucun fait publié"}} -.- e4
```

Choix et raisons :
- la caractérisation suit la prise en main : c'est I2 qui protège la courbe ;
- « Réglage appliqué » figure en pointillé de fait : il manque au code, d'où T5 ;
- la correction de quadrature est une réaction de l'acquisition au montage, pas une règle du banc.

## Modèle proposé (si option B à la question 2)

```mermaid
flowchart TD
  subgraph infra["infra"]
    direction TB
    a1["adaptateurs de réglage<br/>(un par puce)"]
    a2["lecteur de l'état<br/>de la puce"]
  end
  subgraph app["application"]
    direction TB
    s1["service du banc"]
    p1["port de réglage<br/>par place"]
    q1["requête : état matériel<br/>d'une mesure"]
  end
  subgraph dom["domain"]
    direction TB
    d1["BenchConfiguration<br/>places, pièces, courbes"]
  end
  a1 --> p1
  a2 --> p1
  q1 --> s1
  q1 --> p1
  s1 --> d1
  p1 --> d1
```

Choix et raisons :
- le port de réglage parle en places du banc (genres de `BenchConfiguration`) : un seul langage ;
- la requête d'état matériel vit dans l'application de l'acquisition, en aval ;
- aucun nom de puce au-dessus de l'infrastructure.

**Invariant central**

> Une valeur de réglage vaut pour une place du banc et la pièce qui l'occupe, et ce que l'écran affiche est ce que la puce applique.

- DDD : la place et la pièce sont portées par `BenchConfiguration` ; la valeur appliquée, par le port de réglage.
- BFO : porte sur un rôle (la place), un objet matériel (la pièce) et sa qualité (le réglage).
- Garantie : le domaine refuse un réglage sans place connue ; seule la relecture de la puce par l'adaptateur rend vrai l'affichage.

## Écarts avec le code

| Bloc du modèle | Dans le code |
|---|---|
| places du banc | `HardwareComponentKind` ; le contrôleur des moteurs manque |
| port de réglage par place | `IHardwareAdvancedConfigurator`, rangé par nom de puce, dans `application/shared/` |
| événement « réglage appliqué » | absent, sauf pour la puce d'excitation |
| requête d'état matériel | absente ; faite par `AcquisitionConditionsReader` (infrastructure) |
| pont caractérisation ↔ réglage | identifiant texte rendu par les ports de caractérisation (`get_configuration_hardware_id`) |

## Décision simplifiée (2026-12-09)

L'humain : certains réglages dépendent directement de la pièce du catalogue, et c'est toute la difficulté ; il faut simplifier, sans partir dans un modèle compliqué. Les trois questions de la première version sont retirées.

Le minimum qui lève la tension, sans nouveau contexte ni nouveau domaine :
1. **Rendre le lien explicite** : chaque configurateur de réglage déclare la place du banc qu'il règle (`ads131a04` → `adc`, `mcu` → `microcontroller`, `ad9106_dds` → `signal_generation_chip`). Le contrôleur des moteurs reste sans place pour l'instant.
2. **Rattacher le réglage à la pièce dans la mesure** : déjà tenu (constaté le 2026-12-09). Le fichier des paramètres d'acquisition range, sous chaque place (`components.adc`, `components.signal_generation_chip`, `components.microcontroller`, `components.motors`), la pièce montée, sa caractérisation et le réglage appliqué, pour les scans, la caractérisation du débit et le balayage en fréquence (`src/infrastructure/persistence/acquisition_parameters/acquisition_parameters_v1.py`). Rien à coder.
3. **Prévenir au changement de pièce** : monter une autre pièce sur une place qui a des réglages affiche « réglages de cette place à vérifier pour la nouvelle pièce ». L'humain vérifie, rien ne change seul (règle 8).

Reportés à l'extension : T2 (sortir le réglage du noyau partagé), T4 (déplacer la jonction hors de l'adaptateur), T5 (événement « réglage appliqué »), et un réglage mémorisé par pièce.

## Hors modèle (volontairement)

- La calibration (transmission, capteur, phase) : elle lit le banc, elle n'est pas confrontée ici.
- Le format des fichiers de réglage et leur fusion « défaut + dernier ».
