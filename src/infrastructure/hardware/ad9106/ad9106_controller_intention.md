---
type: atome::solidai-atome
tldr: "Module `ad9106_controller` : Configurer les registres AD9106 via le MCU (mode SPI bridgé)."
code: ["[[src/infrastructure/hardware/ad9106/ad9106_controller.py]]"]
cause_de_changement: outil
---
# ad9106_controller — Intention

## Rationale

Controller bas-niveau de l'AD9106 (générateur de forme d'onde DDS de Analog Devices) via le MCU. Gère les registres SPI de l'AD9106 pour programmer les sorties DDS (fréquence, amplitude, pattern de forme d'onde).

## Responsibility

- Configurer les registres AD9106 via le MCU (mode SPI bridgé).
- Programmer les patterns de forme d'onde dans la RAM interne de l'AD9106.
- Activer/désactiver les sorties.
- Dire le code que la puce applique. Le gain (DACx_DGAIN), l'offset (DACxDOF) et la constante
  (DACx_CONST) tiennent sur 12 bits dans [15:4] ; les bits [3:0] sont ignorés (fiche Rev. C,
  p. 26, tables 35 à 38, 47 à 50 et 51 à 54). `set_dds_gain`, `set_dds_offset` et
  `set_dds_const` écrivent la valeur demandée, gardent en mémoire le code effectif (multiple de
  16 inférieur) et le rendent. Même règle que le pilote partagé `ad9106_ads131a04` v0.2.0, dont
  ce fichier est une copie.

## Design

- **Couche hardware-specific** : connaît le jeu de registres AD9106 (datasheet Analog Devices).
- Utilisé par `AdapterExcitationConfigurationAD9106` et `AD9106AdvancedConfigurator`.
