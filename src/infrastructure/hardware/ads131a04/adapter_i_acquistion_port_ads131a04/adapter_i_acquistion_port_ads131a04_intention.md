---
type: adaptateur::solidai-hexagonal
tldr: "Adaptateur `adapter_i_acquistion_port_ads131a04` : Implémenter `acquire_sample() → AefiVoltageMeasurement` : déclencher une acquisition ADS131A04, lire les 6 canaux (X/Y/Z × In-Phase/Quadrature), convertir en volts, retourner."
code: ["[[src/infrastructure/hardware/ads131a04/adapter_i_acquistion_port_ads131a04/adapter_i_acquistion_port_ads131a04.py]]"]
cause_de_changement: outil
implements: ["[[src/application/shared/ports/i_acquisition_port_intention]]", "[[src/application/shared/ports/i_quadrature_sign_correction_port_intention]]"]
---
# adapter_i_acquisition_port_ads131a04 — Intention

## Rationale

Adaptateur Real implémentant `IAcquisitionPort` pour l'ADC ADS131A04 via le MCU. C'est l'unique point de liaison entre l'abstraction d'acquisition domain et le hardware ADC réel — un échantillon synchrone 6-canaux par appel.

## Responsibility

- Implémenter `acquire_sample() → AefiVoltageMeasurement` : déclencher une acquisition ADS131A04, lire les 6 canaux (X/Y/Z × In-Phase/Quadrature), convertir en volts, retourner.
- Implémenter `IQuadratureSignCorrectionPort` : multiplier les trois voies en quadrature (canaux 2, 4, 6) par le facteur reçu, dans `measurement_from_raw`, seul passage de toutes les lectures (échantillon isolé et flux du processus de lien MCU). Facteur 1 tant que `QuadratureSignCorrectionHandler` n'a rien donné : jamais de correction devinée (décision du 2026-11-27, quadrature inversée par la carte de conditionnement).
- Gérer les erreurs de communication MCU et les convertir en exceptions Python claires.

## Design

- Dépend de `ADS131Controller` pour les commandes ADC.
- La conversion ADC → volts (facteur de gain, référence) est encapsulée ici, pas dans le domain.
- Chaque échantillon est daté au retour de sa réponse par `precise_now()` : l'heure murale lue une fois, puis `time.perf_counter`. Sous Windows avec Python 3.11, `datetime.now()` n'avance que par pas de 1 à 15,6 ms, plus que l'aller-retour du MCU : deux échantillons consécutifs portaient la même heure, et la caractérisation du débit s'arrêtait sur une période nulle (2026-12-04). L'horloge s'injecte (`clock`) pour les tests.
