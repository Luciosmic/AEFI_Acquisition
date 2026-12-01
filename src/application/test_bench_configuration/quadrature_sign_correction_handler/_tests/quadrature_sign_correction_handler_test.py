"""QuadratureSignCorrectionHandler: the mounted board's sign reaches the ADC reading, once, and is announced."""
from datetime import datetime, timezone

from application.test_bench_configuration.hardware_component_service.dtos.hardware_component_dto import (
    HardwareComponentDTO,
)
from application.test_bench_configuration.quadrature_sign_correction_handler.quadrature_sign_correction_handler import (
    QUADRATURE_SIGN_CORRECTION_CHANGED_TOPIC,
    QuadratureSignCorrectionHandler,
)
from infrastructure.in_memory_event_bus.in_memory_event_bus import InMemoryEventBus

BOARD = "aefi-conditionnement-differential-v1"


class _Components:
    """Mounted conditioning board only (what the handler reads)."""

    def __init__(self, sign=-1.0, name=BOARD):
        self.sign, self.name = sign, name

    def get_mounted_component(self, kind_key):
        assert kind_key == "conditioning_electronics_board"
        if self.name is None:
            return None
        return HardwareComponentDTO(
            kind_key=kind_key, component_name=self.name,
            values={"gain": 9.8, "quadrature_output_sign": self.sign}, uncharacterized=(),
            recorded_at=datetime(2026, 12, 1, tzinfo=timezone.utc),
        )


class _AdcReading:
    def __init__(self):
        self.factors = []

    def set_quadrature_correction_factor(self, factor):
        self.factors.append(factor)

    def get_quadrature_correction_factor(self):
        return self.factors[-1] if self.factors else 1


def _setup(components=None):
    bus = InMemoryEventBus()
    published = []
    bus.subscribe(QUADRATURE_SIGN_CORRECTION_CHANGED_TOPIC, published.append)
    components = components or _Components()
    adc = _AdcReading()
    handler = QuadratureSignCorrectionHandler(components, adc, bus)
    return handler, components, adc, bus, published


def test_a_board_declaring_minus_one_makes_the_adc_multiply_its_quadrature_by_minus_one():
    handler, _components, adc, _bus, published = _setup()

    status = handler.apply_current_sign()

    assert adc.factors == [-1]
    assert (status.applied_factor, status.declared_sign, status.conditioning_board_name) == (-1, -1, BOARD)
    assert status.is_declared and status.where_to_enter is None
    assert [(e.declared_sign, e.applied_factor) for e in published] == [(-1, -1)]


def test_an_undeclared_sign_corrects_nothing_and_says_where_to_declare_it():
    handler, _components, adc, _bus, published = _setup(_Components(sign=None))

    status = handler.apply_current_sign()

    assert adc.factors == [1]
    assert not status.is_declared
    assert "Configuration du banc" in status.where_to_enter
    assert [(e.conditioning_board_name, e.declared_sign, e.applied_factor) for e in published] == [(BOARD, None, 1)]


def test_no_board_mounted_corrects_nothing():
    handler, _components, adc, _bus, _published = _setup(_Components(name=None))

    status = handler.apply_current_sign()

    assert adc.factors == [1]
    assert status.conditioning_board_name is None and not status.is_declared


def test_declaring_the_sign_applies_it_without_restart():
    handler, components, adc, bus, published = _setup(_Components(sign=None))
    handler.apply_current_sign()

    components.sign = -1.0
    bus.publish("hardwarecomponentcharacterized", object())

    assert adc.factors[-1] == -1
    assert handler.get_status().applied_factor == -1
    assert len(published) == 2


def test_an_unchanged_state_is_not_announced_again():
    handler, _components, adc, bus, published = _setup()
    handler.apply_current_sign()

    bus.publish("hardwarecomponentmounted", object())  # another kind mounted: same board, same sign

    assert adc.factors == [-1, -1]
    assert len(published) == 1


def test_a_change_during_a_scan_waits_for_its_end():
    handler, components, adc, bus, _published = _setup()
    handler.apply_current_sign()

    bus.publish("scanstarted", object())
    components.sign = 1.0
    bus.publish("hardwarecomponentcharacterized", object())
    assert adc.factors == [-1]
    assert handler.get_status().applied_factor == -1

    bus.publish("scancompleted", object())
    assert adc.factors == [-1, 1]
    assert handler.get_status().applied_factor == 1


def test_before_any_evaluation_the_status_says_nothing_is_corrected():
    handler, *_ = _setup()

    status = handler.get_status()

    assert status.applied_factor == 1 and not status.is_declared
