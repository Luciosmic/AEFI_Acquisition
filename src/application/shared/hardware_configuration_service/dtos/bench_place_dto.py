"""
Bench Place DTO

Responsibility:
- Name, for the UI and the other services, the bench place a hardware
  configuration sets: its key (the component catalog's kind key) and its label.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class BenchPlaceDTO:
    kind_key: str  # HardwareComponentKind value, e.g. "adc"
    label: str  # e.g. "Convertisseur Analogique Numérique"
