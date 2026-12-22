---
type: atome::solidai-atome
tldr: "Tourner chaque voie pour annuler la quadrature du champ primaire lu au bord du scan, en gardant le signe de la composante en phase ; une voie trop faible prend l'angle moyen des autres."
code: ["[[external_modules/aefi_post_processor_module/domain/processing/phase_calibrator/phase_calibrator.py]]"]
cause_de_changement: regle-metier
---
# phase_calibrator — Intention

## Rationale

La chaîne de mesure déphase le signal de chaque axe de façon inconnue. Sans calibration, la quadrature contient une partie du signal utile et les cartes d'amplitude ne sont pas comparables d'un scan à l'autre.

L'angle d'une voie dont le champ primaire est faible est faux : quelques millivolts de quadrature s'ajoutent au champ primaire, et tournent peu une voie de 1 V, beaucoup une voie de 30 à 100 mV. Cet angle faux met dans la quadrature de l'objet une copie de sa composante en phase.

## Responsibility

- Lire la référence du bord (`border_reference`) et rendre, par voie, l'angle qui annule sa quadrature, signe de $I$ conservé.
- Donner à une voie faible la moyenne des angles des voies non faibles, prise modulo 180°, en gardant le signe de son propre $I$. Une voie est faible sous `WEAK_AXIS_FRACTION` (20 %) du module de la voie la plus forte.
- Appliquer la rotation à tout le champ, et laisser telle quelle une voie sans aucun point.
- Rendre les angles, leur origine par voie et la référence lue (`PhaseCalibration`).

## Design

- Classe `PrimaryFieldPhaseCalibrator(border_width)`. Un seul angle par voie porte le signe : une référence à 170° donne −10°, jamais 170° suivi d'une inversion.
- La moyenne modulo 180° est la moitié de l'argument de la somme des $e^{2i\varphi}$ : pas de saut autour de ±90° ni de 180°.
- Après la rotation, la quadrature du bord d'une voie faible n'est pas nulle : `amplitude_subtractor` la retire.
- La règle ne lit que le bord, jamais l'image de l'objet : elle n'efface pas une vraie quadrature. C'est la correction « E » de l'étude `correction-de-phase-qui-minimise-la-quadrature-du-cylindre-metallique` d'AEFI-THESIS-DATA-EXPERIMENTAL (2026-12-21). En excitation X_DIR, y est faible (9 % sur le cylindre métallique, 3 % sur celui en Téflon) ; en Y_DIR aucune voie ne l'est.
- `axis_angles` donne les angles d'un vecteur de référence quelconque ; `calibrate_point_by_point` tourne chaque point par les angles de sa propre référence quand le champ primaire a sauté (`jump_compensator`), et rend aussi cette référence tournée, que la soustraction retire point par point. Un point sans référence reste vide.
