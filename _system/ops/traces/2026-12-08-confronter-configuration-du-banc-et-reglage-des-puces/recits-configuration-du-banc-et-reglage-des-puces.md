---
doc_type: recits-utilisateurs
date: 2026-12-08
statut: to_validate
---

# Récits : configuration du banc et réglage des puces

Version concise, pour juger la valeur de la méthode avant de l'étendre.

**Cast** : l'opérateur du banc ; le physicien qui exploite une mesure ; les pièces du banc (cartes, capteur, convertisseur analogique-numérique ou ADC, puce de génération des signaux, microcontrôleur, moteurs et leur contrôleur) ; le catalogue des pièces ; les paramètres d'acquisition d'une mesure.

## Récits

**R1. Déclarer la pièce montée**
- En tant qu'opérateur, je veux déclarer quelle pièce est montée à chaque place du banc afin que chaque mesure soit rattachée au matériel qui l'a prise.
- *Critère* : la pièce montée d'une place se lit à tout moment ; monter une pièce jamais caractérisée est refusé.
- *Témoin* : séparation de la configuration et de la calibration, 2026-11-13 (`_system/ops/traces/2026-11-13-separer-test-bench-calibration-et-configuration/`).

**R2. Régler une puce et voir le réglage réellement appliqué**
- En tant qu'opérateur, je veux régler une puce (suréchantillonnage de l'ADC, nombre de moyennes du microcontrôleur, gains et phases des voies d'excitation, vitesses des moteurs) afin que le matériel fasse ce que l'écran affiche.
- *Critère* : la valeur affichée est celle que la puce applique, au démarrage comme après un réglage.
- *Témoin* : l'écran affichait 127 moyennes quand le matériel démarrait avec une autre valeur, et l'incident du 2026-09-17 a remis à zéro des voies d'excitation (`_system/ops/tasks.md`, « Config hardware : source unique de vérité »).

**R3. Caractériser une pièce en balayant un réglage**
- En tant qu'opérateur, je veux mesurer la courbe d'une pièce montée en fonction d'un réglage (cadence de sortie de l'ADC selon le suréchantillonnage, débit selon le nombre de moyennes) sans que personne ne change ce réglage pendant la mesure, afin de l'enregistrer au catalogue.
- *Critère* : pendant la mesure, tout réglage manuel de la puce est refusé ; à la fin, le réglage d'origine est rétabli et la courbe s'inscrit sur la pièce.
- *Témoin* : 2026-10-02, cadence de sortie mesurée par un script hors de l'application, application fermée, sans garantie sur le réglage en cours.

**R4. Corriger la lecture d'après un défaut déclaré de la pièce montée**
- En tant qu'opérateur, je veux qu'un défaut déclaré sur la carte de conditionnement montée (voie en quadrature inversée) corrige la lecture, afin que toutes les acquisitions soient justes sans rien refaire à la main.
- *Critère* : déclarer le signe ou monter une autre carte change la correction sans redémarrer, et jamais au milieu d'un scan.
- *Témoin* : 2026-11-27, toutes les acquisitions avaient la quadrature inversée.

**R5. Retrouver l'état matériel d'une mesure**
- En tant que physicien, je veux trouver dans les paramètres d'une mesure la pièce montée à chaque place et le réglage réellement appliqué, afin d'interpréter ou de rejouer la mesure.
- *Critère* : les paramètres d'acquisition de chaque mesure portent, pour chaque place, la pièce et son réglage appliqué.
- *Témoin* : le fichier de paramètres d'acquisition (schéma 1.0) et l'écart relevé entre le suréchantillonnage enregistré et celui de la puce (`src/infrastructure/acquisition_conditions_reader/acquisition_conditions_reader.py`). À confirmer : un cas daté où cette information a manqué.

## Tri

| R | Acteur | Verbe | Contexte candidat | Sous-domaine |
|---|---|---|---|---|
| R1 | opérateur | monter | configuration du banc | soutien |
| R2 | opérateur | régler | réglage des puces | soutien |
| R3 | opérateur | caractériser | calibration du banc | cœur |
| R4 | opérateur | corriger | configuration du banc → acquisition | cœur |
| R5 | physicien | retrouver | acquisition | cœur |

## Retenus

R1, R2, R3, R4 ; R5 à confirmer (témoin).

## Écartés

Aucun. Un récit « remplacer l'ADC par une autre pièce du même genre » n'a pas de témoin : il devient la question 1 de la confrontation.
