---
type: presenter::solidai-hexagonal
tldr: "Presenter `quadrature_sign_presenter` : afficher un avertissement quand la quadrature lue par l'ADC n'est pas corrigée, faute de signe déclaré sur la carte de conditionnement montée."
code: "[[src/interface/presenters/quadrature_sign_presenter.py]]"
cause_de_changement: presentation
---
# quadrature_sign_presenter — Intention

## Rationale

Décision du 2026-11-27 : sans signe renseigné pour la carte de
conditionnement montée, l'application l'affiche en avertissement et ne
corrige rien en silence. Un warning dans le journal ne suffit pas : un scan
lancé sans le voir donnerait des données à quadrature inversée sans que
l'opérateur le sache.

## Responsibility

- `warning_text(status)` : le texte du bandeau, vide quand le signe est
  déclaré ; nomme la carte et dit où déclarer le signe.
- Réémettre ce texte (`warning_changed`) à chaque
  `QuadratureSignCorrectionChanged`, et à la demande (`refresh`).

## Design

- `QObject` à signal `str` : la vue n'importe aucun type applicatif.
- Lit l'état par une requête liée (`QuadratureSignCorrectionHandler.get_status`).
- Câblé au panneau Scan (`ScanControlPanel.set_quadrature_sign_warning`) par
  `dashboard_wiring.py`. L'avertissement n'empêche pas le scan : l'humain
  peut mesurer une carte dont le signe n'est pas encore vérifié, l'export
  l'écrit (`declared_sign: null`).
