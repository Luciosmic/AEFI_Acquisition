---
type: port::solidai-hexagonal
tldr: "Port sortant `i_hardware_advanced_configurator` : Déclarer les propriétés `hardware_id: str` et `display_name: str` pour l'identification."
sens: sortant
code: "[[src/application/shared/hardware_configuration_service/ports/i_hardware_advanced_configurator.py]]"
---
# i_hardware_advanced_configurator — Intention

## Rationale

Définir le contrat que chaque périphérique hardware avancé (Arcus, MCU, AD9106, ADS131A04) doit respecter pour être configurable depuis le `HardwareConfigurationService`. Permet au service d'agréger des configurateurs hétérogènes via un type commun.

## Responsibility

- Déclarer les propriétés `hardware_id: str` et `display_name: str` pour l'identification.
- Déclarer `bench_place: Optional[HardwareComponentKind]` : la place du banc dont le configurateur règle la pièce montée (ADC pour l'ADS131A04, microcontrôleur pour le MCU, génération des signaux pour l'AD9106), `None` pour le contrôleur Arcus, qui n'a pas encore de place. Le nom de puce reste dans l'adaptateur ; au-dessus, un réglage se nomme par sa place, le nom du catalogue des pièces (décision du 2026-12-09, `_system/ops/traces/2026-12-08-confronter-configuration-du-banc-et-reglage-des-puces/`).
- Déclarer `get_parameter_specs() → List[HardwareAdvancedParameterSchema]` (méthode de classe).
- Déclarer `apply_config(config: Dict[str, Any])`, `save_config_as_default(config: Dict[str, Any])`
  et `reset_to_default()` — ce dernier est le pendant de `save_config_as_default` : celui-ci
  capture une baseline, `reset_to_default()` y revient (doit réappliquer au hardware réel, pas
  seulement réécrire le fichier "last").

## Design

- **ABC** avec `@abstractmethod` exclusivement.
- `hardware_id` sert de clé dans le dictionnaire du `HardwareConfigurationService`.
- `get_parameter_specs()` est une méthode de classe statique : le service l'appelle via `type(provider).get_parameter_specs()` pour obtenir le schéma indépendamment de l'état de l'instance.
