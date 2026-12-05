---
type: atome::solidai-atome
tldr: "Contrôleur des registres de l'ADS131A04, publié par le paquet ad9106_ads131a04 et réexporté ici."
code: ["[[src/infrastructure/hardware/ads131a04/adapter_adc_oversampling_ads131a04/adapter_adc_oversampling_ads131a04.py]]", "[[src/infrastructure/hardware/ads131a04/adapter_aefi_acquisition_ads131a04/adapter_aefi_acquisition_ads131a04.py]]", "[[src/infrastructure/hardware/ads131a04/adapter_i_acquistion_port_ads131a04/adapter_i_acquistion_port_ads131a04.py]]", "[[src/infrastructure/hardware/ads131a04/ads131_controller.py]]", "[[src/infrastructure/hardware/ads131a04/ads131a04_advanced_configurator/ads131a04_advanced_configurator.py]]", "[[src/infrastructure/hardware/ads131a04/ui_adapter_ads131a04.py]]"]
cause_de_changement: outil
---
# ads131_controller — Intention

## Rationale

Le pilote vivait en deux copies, ici et dans le repo AD9106_ADS131A04, qui divergeaient.
Depuis le 2026-11-27, la source unique est le paquet `ad9106_ads131a04` (github.com/Luciosmic/driver-ad9106-ads131a04),
dont AEFI dépend par `pyproject.toml` (tag git).

## Responsibility

- Garder le chemin d'import AEFI de `ad9106_ads131a04.ads131_controller` : réexporter ses noms, sans code
  propre.

## Design

- Toute correction se fait dans le repo AD9106_ADS131A04, puis AEFI monte le tag dans
  `pyproject.toml`.
- Documentation, tests et intention complète : à côté du module, dans le paquet.
