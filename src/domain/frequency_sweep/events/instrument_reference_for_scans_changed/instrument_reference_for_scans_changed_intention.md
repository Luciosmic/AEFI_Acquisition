---
type: evenement-de-domaine::solidai-ddd
tldr: "Porter la référence instrument que l'opérateur a choisi de soustraire aux scans suivants, ou None quand il ne la soustrait plus."
code: ["[[src/domain/frequency_sweep/events/instrument_reference_for_scans_changed/instrument_reference_for_scans_changed.py]]"]
cause_de_changement: regle-metier
part_of: "[[src/domain/frequency_sweep/frequency_sweep_intention]]"
---
# instrument_reference_for_scans_changed — Intention

## Rationale

La référence se mesure dans l'onglet du balayage en fréquence, mais elle sert au scan. Les deux services ne s'appellent pas : ce fait passe de l'un à l'autre par le bus, et il reste lisible dans le journal des événements.

## Responsibility

- Porter la référence instrument (`InstrumentReference`) choisie pour les scans suivants, ou `None` quand l'opérateur ne la soustrait plus.

## Design

- Émis par le service du balayage en fréquence sur commande de l'opérateur, jamais automatiquement à la fin d'un balayage.
