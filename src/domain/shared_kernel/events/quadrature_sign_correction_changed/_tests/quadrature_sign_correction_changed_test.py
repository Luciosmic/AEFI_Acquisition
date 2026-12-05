"""QuadratureSignCorrectionChanged: a frozen domain event carrying the applied correction."""
import dataclasses

import pytest

from domain.shared_kernel.events.domain_event.domain_event import DomainEvent
from domain.shared_kernel.events.quadrature_sign_correction_changed.quadrature_sign_correction_changed import (
    QuadratureSignCorrectionChanged,
)


def test_it_keeps_the_board_the_declared_sign_and_the_applied_factor():
    event = QuadratureSignCorrectionChanged(
        conditioning_board_name="aefi-conditionnement-differential-v1", declared_sign=-1, applied_factor=-1
    )

    assert isinstance(event, DomainEvent)
    assert event.conditioning_board_name == "aefi-conditionnement-differential-v1"
    assert (event.declared_sign, event.applied_factor) == (-1, 1 * -1)


def test_it_is_immutable():
    event = QuadratureSignCorrectionChanged(conditioning_board_name=None, declared_sign=None, applied_factor=1)

    with pytest.raises(dataclasses.FrozenInstanceError):
        event.applied_factor = -1  # type: ignore[misc]
