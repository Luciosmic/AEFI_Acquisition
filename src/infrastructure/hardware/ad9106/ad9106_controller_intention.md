---
type: atome::solidai-atome
tldr: "Contrôleur des registres de l'AD9106, publié par le paquet ad9106_ads131a04 et réexporté ici."
code: ["[[src/infrastructure/hardware/ad9106/ad9106_controller.py]]"]
cause_de_changement: outil
---
# ad9106_controller — Intention

## Rationale

Le pilote vivait en deux copies, ici et dans le repo AD9106_ADS131A04, qui divergeaient.
Depuis le 2026-11-27, la source unique est le paquet `ad9106_ads131a04` (github.com/Luciosmic/driver-ad9106-ads131a04),
dont AEFI dépend par `pyproject.toml` (tag git).

## Responsibility

- Garder le chemin d'import AEFI de `ad9106_ads131a04.ad9106_controller` : réexporter ses noms, sans code
  propre.

## Design

- Toute correction se fait dans le repo AD9106_ADS131A04, puis AEFI monte le tag dans
  `pyproject.toml`.
- Documentation, tests et intention complète : à côté du module, dans le paquet.
