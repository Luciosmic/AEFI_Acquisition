---
type: atome::solidai-atome
tldr: "Liaison série avec le microcontrôleur, publiée par le paquet ad9106_ads131a04 et réexportée ici."
code: ["[[src/infrastructure/hardware/micro_controller/mcu_serial_communicator.py]]", "[[src/infrastructure/hardware/micro_controller/adapter_acquisition_averaging_mcu/adapter_acquisition_averaging_mcu.py]]", "[[src/infrastructure/hardware/micro_controller/adapter_lifecycle_mcu/adapter_lifecycle_mcu.py]]", "[[src/infrastructure/hardware/micro_controller/hardware_config_resolution.py]]", "[[src/infrastructure/hardware/micro_controller/mcu_advanced_configurator/mcu_advanced_configurator.py]]", "[[src/infrastructure/hardware/micro_controller/mcu_composition_root.py]]"]
cause_de_changement: outil
---
# mcu_serial_communicator — Intention

## Rationale

Le pilote vivait en deux copies, ici et dans le repo AD9106_ADS131A04, qui divergeaient.
Depuis le 2026-11-27, la source unique est le paquet `ad9106_ads131a04` (github.com/Luciosmic/driver-ad9106-ads131a04),
dont AEFI dépend par `pyproject.toml` (tag git).

## Responsibility

- Garder le chemin d'import AEFI de `ad9106_ads131a04.mcu_serial_communicator` : réexporter ses noms, sans code
  propre.

## Design

- Toute correction se fait dans le repo AD9106_ADS131A04, puis AEFI monte le tag dans
  `pyproject.toml`.
- Documentation, tests et intention complète : à côté du module, dans le paquet.
