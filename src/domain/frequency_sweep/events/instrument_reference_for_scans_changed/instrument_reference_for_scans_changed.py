"""InstrumentReferenceForScansChanged event (see instrument_reference_for_scans_changed_intention.md)."""

from dataclasses import dataclass
from typing import Optional

from domain.frequency_sweep.value_objects.instrument_reference.instrument_reference import InstrumentReference
from domain.shared_kernel.events.domain_event.domain_event import DomainEvent


@dataclass(frozen=True)
class InstrumentReferenceForScansChanged(DomainEvent):
    """The operator chose the instrument reference subtracted from the next
    scans; None: no longer subtracted."""

    reference: Optional[InstrumentReference]
