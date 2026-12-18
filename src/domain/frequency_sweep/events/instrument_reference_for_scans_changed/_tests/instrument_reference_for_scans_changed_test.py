import dataclasses

import pytest

from domain.frequency_sweep.events.instrument_reference_for_scans_changed.instrument_reference_for_scans_changed import (
    InstrumentReferenceForScansChanged,
)
from domain.shared_kernel.events.domain_event.domain_event import DomainEvent


def test_porte_la_reference_ou_none_et_reste_immuable() -> None:
    event = InstrumentReferenceForScansChanged(reference=None)
    assert isinstance(event, DomainEvent)
    assert event.reference is None
    with pytest.raises(dataclasses.FrozenInstanceError):
        event.reference = None  # type: ignore[misc]
