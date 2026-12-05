---
type: port-sortant::solidai-hexagonal
tldr: "Port sortant `i_quadrature_sign_correction_port` : donner à la lecture de l'ADC le facteur (−1 ou +1) qui multiplie ses trois voies en quadrature."
code: "[[src/application/shared/ports/i_quadrature_sign_correction_port.py]]"
cause_de_changement: contrat
---
# i_quadrature_sign_correction_port — Intention

## Rationale

La quadrature lue par l'ADC a le signe de la carte de conditionnement montée
(−Q pour une carte qui échange les broches P et N de ses voies en
quadrature). La thèse veut Q, convention $e^{+j\omega t}$, et la correction
doit se faire une seule fois, à la lecture : affichage, corrections de phase
et export reçoivent alors la même convention. Sans ce port, l'application
devrait connaître l'adaptateur ADC concret pour lui donner le facteur.

## Responsibility

- `set_quadrature_correction_factor(factor)` : −1 ou +1, appliqué à chaque
  échantillon lu à partir de maintenant.
- `get_quadrature_correction_factor()` : le facteur appliqué maintenant.

## Design

- ABC, contrat pur. Implémenté par `ADS131A04Adapter`, à l'endroit où les codes
  bruts deviennent des volts (`measurement_from_raw`), seul passage de toutes
  les lectures (échantillon isolé et flux du processus de lien MCU).
- Appelé par `QuadratureSignCorrectionHandler` ; rien d'autre ne corrige le signe.
