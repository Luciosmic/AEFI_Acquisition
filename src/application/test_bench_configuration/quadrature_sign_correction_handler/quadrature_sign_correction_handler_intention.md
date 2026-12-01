---
type: atome::solidai-atome
tldr: "Module `quadrature_sign_correction_handler` : `apply_current_sign()` : donner à la lecture de l'ADC le signe de la voie en quadrature déclaré par la carte de conditionnement montée, ou ne rien corriger et l'annoncer quand il manque."
code: ["[[src/application/test_bench_configuration/quadrature_sign_correction_handler/quadrature_sign_correction_handler.py]]"]
cause_de_changement: orchestration
---
# quadrature_sign_correction_handler — Intention

## Rationale

Le 2026-11-27, l'humain constate que toutes les acquisitions ont la
quadrature inversée : la carte de conditionnement sort ses voies en
quadrature broches P et N échangées, l'ADC lit −Q. Décision validée : la
correction s'applique une fois, à la lecture de l'ADC, d'après le signe
déclaré sur la carte montée ; sans signe déclaré, l'application l'annonce et
ne corrige rien en silence. Sans ce handler, le signe déclaré au catalogue
resterait une donnée sans effet, ou chaque consommateur (affichage,
corrections de phase, export) devrait le relire et l'appliquer lui-même.

## Responsibility

- `apply_current_sign()` : lire la carte de conditionnement montée, en tirer
  le facteur (`QuadratureSignCorrection`) et le donner au port de l'ADC.
  Sans signe déclaré : facteur 1, warning dans le journal.
- Publier `QuadratureSignCorrectionChanged` à chaque changement de l'état
  (premier calcul compris), pour l'avertissement de l'interface.
- Se ré-évaluer quand une caractérisation ou un montage change : déclarer le
  signe ou monter une autre carte s'applique sans redémarrage.
- Ne rien changer pendant un scan (ses points mêleraient deux conventions) :
  le changement est reporté à la fin du scan.
- Exposer l'état courant (`get_status`), lu par l'interface et l'export.

## Design

- Process manager applicatif, calqué sur `MotionConversionHandler` : il
  appelle `IApiHardwareComponentService` et `IQuadratureSignCorrectionPort`,
  jamais un autre service depuis un service.
- La règle (facteur = signe déclaré, 1 sinon) est dans le domaine
  (`QuadratureSignCorrection`) ; le handler ne fait qu'orchestrer.
- Le facteur est redonné au port à chaque évaluation, même inchangé :
  l'adaptateur reste aligné sur l'état publié.
- `ponytail:` la lecture continue n'est pas verrouillée comme le scan ; un
  changement de carte pendant un enregistrement continu s'applique tout de
  suite.
